import json
import re
from decimal import Decimal, InvalidOperation

from flask import Blueprint, Response, render_template, request

from db.oracle import get_oracle_prod_conn, get_oracle_staging_conn

insert_stagging_oracle_bp = Blueprint(
    "insert_stagging_oracle",
    __name__,
    url_prefix="/insert-stagging-oracle",
)

REQUIRED_TABLES = [
    "BILL52.TRANS_101",
    "BILL52.TRANS_101_BP",
    "BILL52.TRANS_101_DATALAMA",
    "BILL52.TRANS_101_KEMENSOS",
    "BILL52.TRANS_101_PEMOHON",
    "BILL52.TRANS_SIP",
    "BILL52.TRANS_SURVEY",
    "BILL52.TRANS_VOUCHER_DISKON_PD",
    "BILL52.TRANS_FTUL235",
    "BILL52.TRANS_KEPUTUSAN",
    "BILL52.TRANS_NOMETER_LPB",
    "BILL52.TRANS_SLA_SAMBUNG",
    "BILL52.TRANS_NOMETER_LPB_FSO",
    "BILL52.TRANS_I14",
    "BILL52.TRANS_I14_JAWABAN",
    "BILL52.TRANS_101_SUBSIDI",
    "BILL52.TRANS_101_3T",
    "BILL52.TRANS_101_SLO",
    "BILL52.TRANS_KIRIM_KE_LITTR",
    "BILL52.TRANS_106",
    "BILL52.TRANS_109",
    "BILL52.TRANS_110",
    "BILL52.TRANS_REALISASI_SAMBUNG",
    "BILL52.TRANS_BEA",
    "BILL52.TRANS_TITIPAN_BP",
    "BILL52.TRANS_RESTITUSI_BP",
    "BILL52.TRANS_101_ANGSURAN_DETIL",
    "BILL52.TRANS_101_ANGSURAN",
    "BILL52.TRANS_KIRIM_MOHON",
    "BILL52.TRANS_PDL",
    "BILL52.TRANS_MOHON_PLNPAY",
    "BILL52.TRANS_PUTUS_SEMENTARA",
    "BILL52.TRANS_101_PLTS_ATAP",
    "BILL52.TRANS_101_PLTS_ATAP_NEW",
    "BILL52.TRANS_MUTASI_KOREKSI",
    "BILL52.TRANS_PDL_KWH_SISA",
    "BILL52.TRANS_TS",
]

IDPEL_TABLES = [
    "BILL52.DIL_MAIN",
    "BILL52.DIL_PDL",
    "BILL52.DIL_ALAMAT",
    "BILL52.DIL_BPUJL",
    "BILL52.DIL_FTUL235",
    "BILL52.DIL_ANGSURAN",
    "BILL52.DIL_BPTRAFO",
    "BILL52.DIL_FAKMKWH",
    "BILL52.DIL_KVAMAKS",
    "BILL52.DIL_FAKMKVAM",
    "BILL52.DIL_KWH",
    "BILL52.DIL_LOKASIDESA",
    "BILL52.DIL_PEMBATAS_APP",
    "BILL52.DIL_PREPAID",
    "BILL52.DIL_SL",
    "BILL52.DIL_SAKLARWAKTU",
    "BILL52.DIL_LAMA",
    "BILL52.DIL_KOORDINAT",
    "BILL52.DIL_FROMCIS",
    "BILL52.DIL_LOG_PINDAH_TARIF",
    "BILL52.DIL_NYALA_TAHAP",
    "BILL52.MASTER_NEDISYS",
    "BILL52.DIL_KVARH",
    "BILL52.DIL_PLTS_ATAP",
    "BILL52.DIL_PLTS_ATAP_NEW",
    "BILL52.DIL_FAKMKVARH",
]

FIELD_LABELS = {
    "noagenda": "No Agenda",
    "idpel": "IDPEL",
}

TABLES_BY_FIELD = {
    "noagenda": REQUIRED_TABLES,
    "idpel": IDPEL_TABLES,
}

KEY_CANDIDATES_BY_FIELD = {
    "noagenda": ["NOAGENDA", "NO_AGENDA", "NOMORAGENDA", "NO_REG"],
    "idpel": ["IDPEL", "ID_PELANGGAN", "IDPELANGGAN"],
}

SAFE_IDENTIFIER_RE = re.compile(r"^[A-Z0-9_]+$")
NUMERIC_ORACLE_TYPES = {"NUMBER", "FLOAT", "BINARY_FLOAT", "BINARY_DOUBLE", "DECIMAL", "INTEGER", "INT", "SMALLINT"}
INSERT_BATCH_SIZE = 500


def _schema_table(qualified_table):
    owner, table_name = qualified_table.split(".", 1)
    if not SAFE_IDENTIFIER_RE.match(owner.upper()) or not SAFE_IDENTIFIER_RE.match(table_name.upper()):
        raise ValueError(f"Nama tabel tidak valid: {qualified_table}")
    return owner.upper(), table_name.upper()


def _table_exists(cursor, qualified_table):
    owner, table_name = _schema_table(qualified_table)
    cursor.execute(
        """
        SELECT 1
        FROM ALL_TABLES
        WHERE OWNER = :owner
          AND TABLE_NAME = :table_name
        """,
        {"owner": owner, "table_name": table_name},
    )
    return cursor.fetchone() is not None


def _table_columns(cursor, qualified_table):
    owner, table_name = _schema_table(qualified_table)
    cursor.execute(
        """
        SELECT COLUMN_NAME
        FROM ALL_TAB_COLS
        WHERE OWNER = :owner
          AND TABLE_NAME = :table_name
          AND HIDDEN_COLUMN = 'NO'
        ORDER BY COLUMN_ID
        """,
        {"owner": owner, "table_name": table_name},
    )
    return [row[0] for row in cursor.fetchall()]


def _table_column_type(cursor, qualified_table, column_name):
    owner, table_name = _schema_table(qualified_table)
    if not SAFE_IDENTIFIER_RE.match(column_name.upper()):
        raise ValueError(f"Nama kolom tidak valid: {column_name}")
    cursor.execute(
        """
        SELECT DATA_TYPE
        FROM ALL_TAB_COLS
        WHERE OWNER = :owner
          AND TABLE_NAME = :table_name
          AND COLUMN_NAME = :column_name
        """,
        {"owner": owner, "table_name": table_name, "column_name": column_name.upper()},
    )
    row = cursor.fetchone()
    return (row[0] or "").upper() if row else ""


def _table_insertable_columns(cursor, qualified_table):
    owner, table_name = _schema_table(qualified_table)
    cursor.execute(
        """
        SELECT COLUMN_NAME
        FROM ALL_TAB_COLS
        WHERE OWNER = :owner
          AND TABLE_NAME = :table_name
          AND HIDDEN_COLUMN = 'NO'
          AND VIRTUAL_COLUMN = 'NO'
        ORDER BY COLUMN_ID
        """,
        {"owner": owner, "table_name": table_name},
    )
    return [row[0] for row in cursor.fetchall()]


def _resolve_key_column(key_field, prod_columns, stg_columns):
    prod_set = {c.upper() for c in (prod_columns or [])}
    stg_set = {c.upper() for c in (stg_columns or [])}
    for candidate in KEY_CANDIDATES_BY_FIELD.get(key_field, []):
        if candidate in prod_set and candidate in stg_set:
            return candidate
    return None


def _coerce_key_value(raw_value, data_type):
    data_type = (data_type or "").upper()
    if data_type in NUMERIC_ORACLE_TYPES:
        try:
            return Decimal(raw_value)
        except (InvalidOperation, ValueError):
            raise ValueError(f"Nilai key '{raw_value}' tidak valid untuk tipe numerik {data_type}.")
    return raw_value


def _fetch_rows_by_key(cursor, qualified_table, key_field, key_value):
    owner, table_name = _schema_table(qualified_table)
    query = f'SELECT * FROM "{owner}"."{table_name}" WHERE "{key_field}" = :key_value'
    cursor.execute(query, {"key_value": key_value})
    rows = cursor.fetchall()
    columns = [desc[0] for desc in cursor.description] if cursor.description else []
    return columns, rows


def _delete_rows_by_key(cursor, qualified_table, key_field, key_value):
    owner, table_name = _schema_table(qualified_table)
    query = f'DELETE FROM "{owner}"."{table_name}" WHERE "{key_field}" = :key_value'
    cursor.execute(query, {"key_value": key_value})
    return cursor.rowcount


def _project_rows(source_columns, source_rows, target_columns):
    index_map = {col.upper(): idx for idx, col in enumerate(source_columns)}
    common_columns = [col for col in target_columns if col.upper() in index_map]
    projected_rows = []
    for row in source_rows:
        projected_rows.append(tuple(row[index_map[col.upper()]] for col in common_columns))
    return common_columns, projected_rows


def _insert_rows(cursor, qualified_table, columns, rows, batch_size=INSERT_BATCH_SIZE):
    if not rows or not columns:
        return 0, []
    owner, table_name = _schema_table(qualified_table)
    column_sql = ", ".join(f'"{col}"' for col in columns)
    bind_sql = ", ".join(f":{idx}" for idx in range(1, len(columns) + 1))
    query = f'INSERT INTO "{owner}"."{table_name}" ({column_sql}) VALUES ({bind_sql})'
    inserted = 0
    chunk_sizes = []
    for start in range(0, len(rows), batch_size):
        chunk = rows[start:start + batch_size]
        cursor.executemany(query, chunk)
        inserted += len(chunk)
        chunk_sizes.append(len(chunk))
    return inserted, chunk_sizes


def _parse_table_list(raw_text, key_field):
    lines = [line.strip().upper() for line in (raw_text or "").splitlines() if line.strip()]
    seen = set()
    cleaned = []
    for line in lines:
        if "." not in line:
            continue
        owner, table_name = line.split(".", 1)
        if not SAFE_IDENTIFIER_RE.match(owner) or not SAFE_IDENTIFIER_RE.match(table_name):
            continue
        if line not in seen:
            seen.add(line)
            cleaned.append(line)
    if not cleaned:
        return TABLES_BY_FIELD[key_field].copy()
    return cleaned


def _parse_key_values(raw_text):
    values = []
    seen = set()
    for raw_line in (raw_text or "").splitlines():
        for chunk in raw_line.replace(";", ",").split(","):
            value = chunk.strip()
            if value and value not in seen:
                seen.add(value)
                values.append(value)
    return values


@insert_stagging_oracle_bp.route("/", methods=["GET"])
def index():
    key_field = "noagenda"
    return render_template(
        "compare/insert_stagging_oracle.html",
        key_field=key_field,
        key_value="",
        table_list_text="\n".join(TABLES_BY_FIELD[key_field]),
        table_lists=TABLES_BY_FIELD,
        error=None,
        success=None,
        results=[],
    )


@insert_stagging_oracle_bp.route("/process-stream", methods=["POST"])
def process_stream():
    key_field = (request.form.get("key_field") or "noagenda").strip().lower()
    key_values = _parse_key_values(request.form.get("key_value") or "")
    table_list_text = request.form.get("table_list") or ""
    if key_field not in TABLES_BY_FIELD:
        key_field = "noagenda"
    key_label = FIELD_LABELS.get(key_field, key_field.upper())
    tables = _parse_table_list(table_list_text, key_field)

    def _line(payload):
        return json.dumps(payload, ensure_ascii=True) + "\n"

    def generate():
        if not key_values:
            yield _line({"type": "error", "message": f"{key_label} wajib diisi, bisa lebih dari satu baris."})
            return

        prod_conn = None
        staging_conn = None
        total_inserted = 0
        total_deleted = 0
        total_error = 0
        total_processed = 0

        try:
            prod_conn = get_oracle_prod_conn()
            staging_conn = get_oracle_staging_conn()
            prod_exists_cache = {}
            stg_exists_cache = {}
            prod_cols_cache = {}
            stg_cols_cache = {}
            stg_insertable_cols_cache = {}
            prod_key_type_cache = {}
            stg_key_type_cache = {}

            def _cached_exists(cur, cache, table):
                if table not in cache:
                    cache[table] = _table_exists(cur, table)
                return cache[table]

            def _cached_cols(cur, cache, table):
                if table not in cache:
                    cache[table] = _table_columns(cur, table)
                return cache[table]

            def _cached_insertable_cols(cur, cache, table):
                if table not in cache:
                    cache[table] = _table_insertable_columns(cur, table)
                return cache[table]

            def _cached_key_type(cur, cache, table, key_col):
                cache_key = (table, key_col)
                if cache_key not in cache:
                    cache[cache_key] = _table_column_type(cur, table, key_col)
                return cache[cache_key]

            yield _line(
                {
                    "type": "init",
                    "tables": tables,
                    "key_values": key_values,
                    "total": len(tables) * len(key_values),
                    "key_field": key_field,
                    "key_value": ", ".join(key_values),
                }
            )

            with prod_conn.cursor() as prod_cur, staging_conn.cursor() as stg_cur:
                for key_idx, key_value in enumerate(key_values, start=1):
                    for table_idx, table in enumerate(tables, start=1):
                        total_processed += 1
                        savepoint_name = f"SP_{key_idx}_{table_idx}"
                        stg_cur.execute(f"SAVEPOINT {savepoint_name}")
                        yield _line(
                            {
                                "type": "table_start",
                                "table": table,
                                "key_value": key_value,
                                "message": "Sedang diproses...",
                            }
                        )
                        try:
                            if not _cached_exists(prod_cur, prod_exists_cache, table):
                                yield _line(
                                    {
                                        "type": "progress",
                                        "table": table,
                                        "key_value": key_value,
                                        "status": "null",
                                        "message": "Table tidak ada di prod.",
                                    }
                                )
                                continue

                            if not _cached_exists(stg_cur, stg_exists_cache, table):
                                yield _line(
                                    {
                                        "type": "progress",
                                        "table": table,
                                        "key_value": key_value,
                                        "status": "null",
                                        "message": "Table tidak ada di staging.",
                                    }
                                )
                                continue

                            prod_columns = _cached_cols(prod_cur, prod_cols_cache, table)
                            stg_columns = _cached_cols(stg_cur, stg_cols_cache, table)
                            key_column = _resolve_key_column(key_field, prod_columns, stg_columns)

                            if not key_column:
                                candidate_text = ", ".join(KEY_CANDIDATES_BY_FIELD.get(key_field, []))
                                yield _line(
                                    {
                                        "type": "progress",
                                        "table": table,
                                        "key_value": key_value,
                                        "status": "null",
                                        "message": f"Kolom key tidak cocok (cari: {candidate_text}).",
                                    }
                                )
                                continue

                            prod_key_type = _cached_key_type(prod_cur, prod_key_type_cache, table, key_column)
                            stg_key_type = _cached_key_type(stg_cur, stg_key_type_cache, table, key_column)
                            prod_key_value = _coerce_key_value(key_value, prod_key_type)
                            stg_key_value = _coerce_key_value(key_value, stg_key_type)

                            source_columns, prod_rows = _fetch_rows_by_key(prod_cur, table, key_column, prod_key_value)
                            yield _line(
                                {
                                    "type": "stage",
                                    "table": table,
                                    "key_value": key_value,
                                    "status": "proses",
                                    "stage": "fetch",
                                    "message": f"Prod ditemukan {len(prod_rows)} baris.",
                                    "fetched_prod": len(prod_rows),
                                }
                            )
                            deleted = _delete_rows_by_key(stg_cur, table, key_column, stg_key_value)
                            yield _line(
                                {
                                    "type": "stage",
                                    "table": table,
                                    "key_value": key_value,
                                    "status": "proses",
                                    "stage": "delete",
                                    "message": f"Delete staging {deleted} baris lama.",
                                    "deleted_staging": deleted,
                                }
                            )
                            target_columns = _cached_insertable_cols(stg_cur, stg_insertable_cols_cache, table)
                            insert_columns, insert_rows = _project_rows(source_columns, prod_rows, target_columns)

                            if prod_rows and not insert_columns:
                                yield _line(
                                    {
                                        "type": "progress",
                                        "table": table,
                                        "key_value": key_value,
                                        "status": "error",
                                        "message": "Tidak ada kolom yang bisa diinsert ke staging.",
                                    }
                                )
                                stg_cur.execute(f"ROLLBACK TO SAVEPOINT {savepoint_name}")
                                continue

                            inserted = 0
                            if insert_rows:
                                owner, table_name = _schema_table(table)
                                column_sql = ", ".join(f'"{col}"' for col in insert_columns)
                                bind_sql = ", ".join(f":{idx}" for idx in range(1, len(insert_columns) + 1))
                                query = f'INSERT INTO "{owner}"."{table_name}" ({column_sql}) VALUES ({bind_sql})'
                                for batch_index, start in enumerate(range(0, len(insert_rows), INSERT_BATCH_SIZE), start=1):
                                    chunk = insert_rows[start:start + INSERT_BATCH_SIZE]
                                    stg_cur.executemany(query, chunk)
                                    inserted += len(chunk)
                                    yield _line(
                                        {
                                            "type": "insert_progress",
                                            "table": table,
                                            "key_value": key_value,
                                            "status": "proses",
                                            "stage": "insert",
                                            "message": f"Insert batch {batch_index}: {inserted}/{len(insert_rows)} baris.",
                                            "batch_index": batch_index,
                                            "batch_inserted": len(chunk),
                                            "inserted_so_far": inserted,
                                            "insert_target": len(insert_rows),
                                        }
                                    )
                            status = "null" if len(prod_rows) == 0 else ("update" if deleted > 0 else "baru")

                            total_deleted += deleted
                            total_inserted += inserted
                            yield _line(
                                {
                                    "type": "progress",
                                    "table": table,
                                    "key_value": key_value,
                                    "status": status,
                                    "fetched_prod": len(prod_rows),
                                    "deleted_staging": deleted,
                                    "inserted_staging": inserted,
                                }
                            )
                        except Exception as table_exc:
                            stg_cur.execute(f"ROLLBACK TO SAVEPOINT {savepoint_name}")
                            total_error += 1
                            yield _line(
                                {
                                    "type": "progress",
                                    "table": table,
                                    "key_value": key_value,
                                    "status": "error",
                                    "message": str(table_exc),
                                }
                            )

            staging_conn.commit()
            yield _line(
                {
                    "type": "done",
                    "message": (
                        f"Sinkron {key_field} selesai untuk {len(key_values)} value. "
                        f"Total task: {total_processed}, Deleted staging: {total_deleted}, Inserted staging: {total_inserted}, Error task: {total_error}."
                    ),
                    "deleted_staging": total_deleted,
                    "inserted_staging": total_inserted,
                    "error_tables": total_error,
                }
            )
        except Exception as exc:
            if staging_conn:
                staging_conn.rollback()
            yield _line({"type": "error", "message": str(exc)})
        finally:
            if prod_conn:
                prod_conn.close()
            if staging_conn:
                staging_conn.close()

    return Response(generate(), mimetype="application/x-ndjson")
