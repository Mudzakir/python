import json
from datetime import datetime

from flask import Blueprint, Response, render_template, request
from psycopg2 import sql
from psycopg2.extras import execute_values

from db.postgres import get_pg_prod_conn, get_pg_staging_conn

insert_stagging_postgre_bp = Blueprint(
    "insert_stagging_postgre",
    __name__,
    url_prefix="/insert-stagging-postgre",
)


@insert_stagging_postgre_bp.route("/oracle", methods=["GET"])
@insert_stagging_postgre_bp.route("/oracle/", methods=["GET"])
def oracle_index_alias():
    # Alias Oracle di blueprint yang sudah pasti aktif.
    from routes.insert_stagging_oracle import index as oracle_index
    return oracle_index()


@insert_stagging_postgre_bp.route("/oracle/process-stream", methods=["POST"])
@insert_stagging_postgre_bp.route("/oracle/process-stream/", methods=["POST"])
def oracle_process_stream_alias():
    from routes.insert_stagging_oracle import process_stream as oracle_process_stream
    return oracle_process_stream()

BASE_TABLES = [
    "bill52.trans_101",
    "bill52.trans_101_pemohon",
    "bill52.trans_101_nidi",
    "bill52.trans_101_slo",
    "bill52.trans_101_angsuran",
    "bill52.trans_bea",
    "bill52.trans_keputusan",
    "bill52.trans_sip",
    "bill52.trans_106",
    "bill52.trans_109",
    "bill52.trans_110",
    "bill52.trans_pdl",
    "bill52.trans_nometer_lpb",
    "bill52.trans_101_datalama",
    "bill52.trans_101_angsuran_detil",
    "bill52.trans_101_bp",
    "bill52.trans_101_dokumen",
    "bill52.trans_101_bpbl",
    "bill52.trans_101_3t",
    "bill52.trans_101_dokumen_ail",
    "bill52.trans_101_iwoods",
    "bill52.trans_101_plts_atap",
    "bill52.trans_101_kblbb",
    "bill52.trans_101_nonsubsidi",
    "bill52.trans_101_kemensos",
    "bill52.trans_101_plts_atap_new",
    "bill52.trans_101_subsidi",
    "bill52.trans_101_tm_5_gawang",
    "bill52.trans_bongkar",
    "bill52.trans_101_ujl",
    "bill52.trans_kirim_wo_littr",
    "bill52.trans_i14",
    "bill52.trans_flow_fso",
    "bill52.trans_kirim_ke_littr",
    "bill52.trans_i14_jawaban",
    "bill52.trans_101_instalatir",
    "bill52.trans_flow_sambung",
    "bill52.trans_kwh_sisa",
    "bill52.trans_kirim_p2apst",
    "bill52.trans_survey",
    "bill52.trans_kwh_sisa_ujl_detil",
    "bill52.trans_mohon_plnpay",
    "bill52.trans_sla_sambung",
    "bill52.trans_ts",
    "bill52.trans_nyala_tahap",
    "bill52.trans_nyala_tahap_detil",
    "bill52.trans_update_angsuran",
]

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

IDPEL_TABLES_RAW = [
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
    "BILL52.DIL_NYALA_TAHAP",
    "BILL52.MASTER_NEDISYS",
    "BILL52.DIL_KVARH",
    "BILL52.DIL_PLTS_ATAP",
    "BILL52.DIL_PLTS_ATAP_NEW",
    "BILL52.DIL_FAKMKVARH",
    "bill52.trans_kwh_terbang",
]

FIELD_LABELS = {
    "noagenda": "No Agenda",
    "idpel": "IDPEL",
    "billing": "BILLING",
    "unitap": "UNITAP",
}

INSERT_BATCH_SIZE = 500


def _unique_tables(*groups):
    seen = set()
    merged = []
    for group in groups:
        for table in group:
            key = (table or "").strip().lower()
            if key and key not in seen:
                seen.add(key)
                merged.append(key)
    return merged


NOAGENDA_TABLES = _unique_tables(BASE_TABLES, REQUIRED_TABLES)
IDPEL_TABLES = _unique_tables(IDPEL_TABLES_RAW)
BILLING_TABLES = _unique_tables(
    [
        "otc.bill_plts_atap",
        "otc.data_bill",
        "otc.data_bill_720jn",
        "otc.bill_dpp_ppn",
        "otc.data_bill_energi",
        "otc.data_bill_energi_720jn",
        "otc.data_bill_koreksi",
        "otc.data_bill_new",
        "otc.dpm",
        "otc.dpm_cbtpsg",
        "otc.dpm_koreksi",
        "otc.dpm_pecahan",
        "otc.trans_dpm_pdl",
        "otc.koreksi_dpp_ppn",
        "otc.dil_plts_atap",
        "otc.dil_plts_atap_new",
        "otc.dil_tahap",
        "otc.lpb_dil_ap2t",
    ]
)
UNITAP_TABLES = _unique_tables(
    [
        "BILL52.blthmut",
        "otc.billap2t_tab_proses",
        "otc.billap2t_tab_proses_up",
    ]
)

TABLES_BY_FIELD = {
    "noagenda": NOAGENDA_TABLES,
    "idpel": IDPEL_TABLES,
    "billing": BILLING_TABLES,
    "unitap": UNITAP_TABLES,
}

KEY_CANDIDATES_BY_FIELD = {
    "noagenda": ["noagenda", "no_agenda", "nomoragenda", "no_reg"],
    "idpel": ["idpel", "id_pelanggan", "idpelanggan"],
    "billing": ["billing", "no_bill", "nobilling", "idpel"],
    "unitap": ["unitap", "unit_ap", "kdunitap"],
}


def _schema_table(qualified_table):
    schema_name, table_name = qualified_table.split(".", 1)
    return schema_name.lower(), table_name.lower()


def _resolve_key_column(key_field, prod_columns, stg_columns):
    prod_set = {c.lower() for c in (prod_columns or [])}
    stg_set = {c.lower() for c in (stg_columns or [])}
    candidates = KEY_CANDIDATES_BY_FIELD.get(key_field, [])
    for candidate in candidates:
        if candidate in prod_set and candidate in stg_set:
            return candidate
    return None


def _table_exists(cursor, qualified_table):
    schema_name, table_name = _schema_table(qualified_table)
    cursor.execute("SELECT to_regclass(%s)", (f"{schema_name}.{table_name}",))
    return cursor.fetchone()[0] is not None


def _table_columns(cursor, qualified_table):
    schema_name, table_name = _schema_table(qualified_table)
    cursor.execute(
        """
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = %s
          AND table_name = %s
        ORDER BY ordinal_position
        """,
        (schema_name, table_name),
    )
    return [row[0] for row in cursor.fetchall()]


def _table_insertable_columns(cursor, qualified_table):
    schema_name, table_name = _schema_table(qualified_table)
    cursor.execute(
        """
        SELECT column_name, is_identity, identity_generation, is_generated
        FROM information_schema.columns
        WHERE table_schema = %s
          AND table_name = %s
        ORDER BY ordinal_position
        """,
        (schema_name, table_name),
    )
    insertable = []
    for column_name, is_identity, identity_generation, is_generated in cursor.fetchall():
        # Skip generated columns and identity ALWAYS columns.
        generated_flag = str(is_generated or "NEVER").upper()
        if generated_flag != "NEVER":
            continue
        if str(is_identity or "").upper() == "YES" and str(identity_generation or "").upper() == "ALWAYS":
            continue
        insertable.append(column_name)
    return insertable


def _fetch_rows_by_key(cursor, qualified_table, key_field, key_value):
    schema_name, table_name = _schema_table(qualified_table)
    if schema_name == "bill52" and table_name == "blthmut":
        cols = [c.lower() for c in _table_columns(cursor, qualified_table)]
        month_col = None
        for candidate in ("thblmut", "thbl", "thblrek", "periode", "blth"):
            if candidate in cols:
                month_col = candidate
                break

        if month_col:
            now_yyyymm = int(datetime.now().strftime("%Y%m"))
            allowed_months = [
                _shift_month(now_yyyymm, -2),
                _shift_month(now_yyyymm, -1),
                _shift_month(now_yyyymm, 0),
                _shift_month(now_yyyymm, 1),
            ]
            query = sql.SQL(
                """
                SELECT *
                FROM {}.{}
                WHERE {}::text = %s
                  AND NULLIF(
                        SUBSTRING(
                          REGEXP_REPLACE(COALESCE({}::text, ''), '[^0-9]', '', 'g')
                          FROM 1 FOR 6
                        ),
                        ''
                      )::int = ANY(%s)
                """
            ).format(
                sql.Identifier(schema_name),
                sql.Identifier(table_name),
                sql.Identifier(key_field),
                sql.Identifier(month_col),
            )
            cursor.execute(query, (key_value, allowed_months))
        else:
            query = sql.SQL("SELECT * FROM {}.{} WHERE {}::text = %s").format(
                sql.Identifier(schema_name),
                sql.Identifier(table_name),
                sql.Identifier(key_field),
            )
            cursor.execute(query, (key_value,))
    else:
        query = sql.SQL("SELECT * FROM {}.{} WHERE {}::text = %s").format(
            sql.Identifier(schema_name),
            sql.Identifier(table_name),
            sql.Identifier(key_field),
        )
        cursor.execute(query, (key_value,))

    rows = cursor.fetchall()
    columns = [desc[0] for desc in cursor.description] if cursor.description else []
    return columns, rows


def _delete_rows_by_key(cursor, qualified_table, key_field, key_value):
    schema_name, table_name = _schema_table(qualified_table)
    if schema_name == "bill52" and table_name == "blthmut":
        cols = [c.lower() for c in _table_columns(cursor, qualified_table)]
        month_col = None
        for candidate in ("thblmut", "thbl", "thblrek", "periode", "blth"):
            if candidate in cols:
                month_col = candidate
                break

        if month_col:
            now_yyyymm = int(datetime.now().strftime("%Y%m"))
            allowed_months = [
                _shift_month(now_yyyymm, -2),
                _shift_month(now_yyyymm, -1),
                _shift_month(now_yyyymm, 0),
                _shift_month(now_yyyymm, 1),
            ]
            query = sql.SQL(
                """
                DELETE FROM {}.{}
                WHERE {}::text = %s
                  AND NULLIF(
                        SUBSTRING(
                          REGEXP_REPLACE(COALESCE({}::text, ''), '[^0-9]', '', 'g')
                          FROM 1 FOR 6
                        ),
                        ''
                      )::int = ANY(%s)
                """
            ).format(
                sql.Identifier(schema_name),
                sql.Identifier(table_name),
                sql.Identifier(key_field),
                sql.Identifier(month_col),
            )
            cursor.execute(query, (key_value, allowed_months))
            return cursor.rowcount

    query = sql.SQL("DELETE FROM {}.{} WHERE {}::text = %s").format(
        sql.Identifier(schema_name),
        sql.Identifier(table_name),
        sql.Identifier(key_field),
    )
    cursor.execute(query, (key_value,))
    return cursor.rowcount


def _insert_rows(cursor, qualified_table, columns, rows, batch_size=INSERT_BATCH_SIZE):
    if not rows or not columns:
        return 0, []

    schema_name, table_name = _schema_table(qualified_table)
    query = sql.SQL("INSERT INTO {}.{} ({}) VALUES %s").format(
        sql.Identifier(schema_name),
        sql.Identifier(table_name),
        sql.SQL(", ").join(sql.Identifier(col) for col in columns),
    )
    # db.postgres membungkus cursor psycopg2; execute_values butuh raw cursor saat render SQL.
    raw_cursor = getattr(cursor, "_cursor", cursor)
    inserted = 0
    chunk_sizes = []
    for start in range(0, len(rows), batch_size):
        chunk = rows[start:start + batch_size]
        execute_values(raw_cursor, query.as_string(raw_cursor), chunk, page_size=batch_size)
        inserted += len(chunk)
        chunk_sizes.append(len(chunk))
    return inserted, chunk_sizes


def _project_rows(source_columns, source_rows, target_columns):
    index_map = {col.lower(): idx for idx, col in enumerate(source_columns)}
    common_columns = [col for col in target_columns if col.lower() in index_map]
    projected_rows = []
    for row in source_rows:
        projected_rows.append(tuple(row[index_map[col.lower()]] for col in common_columns))
    return common_columns, projected_rows


def _shift_month(yyyymm, delta):
    year = yyyymm // 100
    month = yyyymm % 100
    month += delta
    while month > 12:
        month -= 12
        year += 1
    while month < 1:
        month += 12
        year -= 1
    return year * 100 + month


def _filter_blthmut_rows(qualified_table, columns, rows):
    schema_name, table_name = _schema_table(qualified_table)
    if not (schema_name == "bill52" and table_name == "blthmut"):
        return rows, 0

    col_index = {col.lower(): idx for idx, col in enumerate(columns)}
    month_col = None
    for candidate in ("thblmut", "thbl", "thblrek", "periode", "blth"):
        if candidate in col_index:
            month_col = candidate
            break

    if month_col is None:
        return rows, 0

    now_yyyymm = int(datetime.now().strftime("%Y%m"))
    allowed = {
        _shift_month(now_yyyymm, -2),
        _shift_month(now_yyyymm, -1),
        _shift_month(now_yyyymm, 0),
        _shift_month(now_yyyymm, 1),
    }

    idx = col_index[month_col]
    filtered = []
    skipped = 0
    for row in rows:
        raw = row[idx]
        if raw is None:
            skipped += 1
            continue
        digits = "".join(ch for ch in str(raw) if ch.isdigit())
        if len(digits) < 6:
            skipped += 1
            continue
        yyyymm = int(digits[:6])
        if yyyymm in allowed:
            filtered.append(row)
        else:
            skipped += 1

    return filtered, skipped


def _parse_table_list(raw_text, key_field):
    lines = [line.strip().lower() for line in (raw_text or "").splitlines() if line.strip()]
    seen = set()
    cleaned = []
    for line in lines:
        # Wajib format schema.table agar query builder aman dan konsisten.
        if "." not in line:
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


@insert_stagging_postgre_bp.route("/", methods=["GET", "POST"])
def index():
    key_field = "noagenda"
    key_value = ""
    table_list_text = "\n".join(TABLES_BY_FIELD[key_field])

    return render_template(
        "compare/insert_stagging_postgre.html",
        key_field=key_field,
        key_value=key_value,
        table_list_text=table_list_text,
        table_lists=TABLES_BY_FIELD,
        error=None,
        success=None,
        results=[],
    )


@insert_stagging_postgre_bp.route("/process-stream", methods=["POST"])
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
            prod_conn = get_pg_prod_conn()
            staging_conn = get_pg_staging_conn()
            prod_exists_cache = {}
            stg_exists_cache = {}
            prod_cols_cache = {}
            stg_cols_cache = {}
            stg_insertable_cols_cache = {}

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
                        savepoint_name = f"sp_{key_idx}_{table_idx}"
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
                                stg_cur.execute(f"RELEASE SAVEPOINT {savepoint_name}")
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
                                stg_cur.execute(f"RELEASE SAVEPOINT {savepoint_name}")
                                continue

                            prod_columns = [c.lower() for c in _cached_cols(prod_cur, prod_cols_cache, table)]
                            stg_columns = [c.lower() for c in _cached_cols(stg_cur, stg_cols_cache, table)]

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
                                stg_cur.execute(f"RELEASE SAVEPOINT {savepoint_name}")
                                continue

                            columns, prod_rows = _fetch_rows_by_key(prod_cur, table, key_column, key_value)
                            prod_rows, skipped_rows = _filter_blthmut_rows(table, columns, prod_rows)
                            yield _line(
                                {
                                    "type": "stage",
                                    "table": table,
                                    "key_value": key_value,
                                    "status": "proses",
                                    "stage": "fetch",
                                    "message": f"Prod ditemukan {len(prod_rows)} baris, skip {skipped_rows}.",
                                    "fetched_prod": len(prod_rows),
                                    "skipped_rows": skipped_rows,
                                }
                            )
                            deleted = _delete_rows_by_key(stg_cur, table, key_column, key_value)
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
                            insert_columns, insert_rows = _project_rows(columns, prod_rows, target_columns)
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
                                stg_cur.execute(f"RELEASE SAVEPOINT {savepoint_name}")
                                continue

                            inserted = 0
                            if insert_rows:
                                schema_name, table_name = _schema_table(table)
                                query = sql.SQL("INSERT INTO {}.{} ({}) VALUES %s").format(
                                    sql.Identifier(schema_name),
                                    sql.Identifier(table_name),
                                    sql.SQL(", ").join(sql.Identifier(col) for col in insert_columns),
                                )
                                raw_cursor = getattr(stg_cur, "_cursor", stg_cur)
                                sql_text = query.as_string(raw_cursor)
                                for batch_index, start in enumerate(range(0, len(insert_rows), INSERT_BATCH_SIZE), start=1):
                                    chunk = insert_rows[start:start + INSERT_BATCH_SIZE]
                                    execute_values(raw_cursor, sql_text, chunk, page_size=INSERT_BATCH_SIZE)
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
                            if len(prod_rows) == 0:
                                status = "null"
                            else:
                                status = "update" if deleted > 0 else "baru"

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
                                    "skipped_rows": skipped_rows,
                                }
                            )
                            stg_cur.execute(f"RELEASE SAVEPOINT {savepoint_name}")
                        except Exception as table_exc:
                            stg_cur.execute(f"ROLLBACK TO SAVEPOINT {savepoint_name}")
                            stg_cur.execute(f"RELEASE SAVEPOINT {savepoint_name}")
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
