from flask import Blueprint, render_template, request, send_file
from datetime import datetime
import time
import pandas as pd
from io import BytesIO
import oracledb
import warnings
from db.postgres import get_pg_prod_conn

warnings.filterwarnings("ignore", category=UserWarning)

compare_bp = Blueprint(
    "compare_kolom",
    __name__,
    url_prefix="/compare-kolom"
)

# ======================================================
# ORACLE THICK MODE
# ======================================================
oracledb.init_oracle_client(lib_dir=r"C:\instantclient_23_4")

# ======================================================
# KONEKSI DATABASE
# ======================================================
def get_oracle_conn():
    return oracledb.connect(
        user="MDARAJATUNMUDZAKIR",
        password="Januari@2026",
        dsn="""
        (DESCRIPTION=
    (LOAD_BALANCE=yes)
    (ADDRESS_LIST=
      (ADDRESS=
        (PROTOCOL=TCP)
        (HOST=10.14.159.10)
        (PORT=1521)
      )
      (ADDRESS=
        (PROTOCOL=TCP)
        (HOST=10.14.159.11)
        (PORT=1521)
      )
      (ADDRESS=
        (PROTOCOL=TCP)
        (HOST=10.14.159.12)
        (PORT=1521)
      )
      (ADDRESS=
        (PROTOCOL=TCP)
        (HOST=10.14.159.13)
        (PORT=1521)
      )
      (ADDRESS=
        (PROTOCOL=TCP)
        (HOST=10.14.159.14)
        (PORT=1521)
      )
      (ADDRESS=
        (PROTOCOL=TCP)
        (HOST=10.14.159.15)
        (PORT=1521)
      )
      (ADDRESS=
        (PROTOCOL=TCP)
        (HOST=10.14.159.16)
        (PORT=1521)
      )
      (ADDRESS=
        (PROTOCOL=TCP)
        (HOST=10.14.159.17)
        (PORT=1521)
      )
    )
    (CONNECT_DATA=
      (SERVER=dedicated)
      (SERVICE_NAME=ap2tdr)
    )
  )
        """
    )

# ======================================================
# HELPER METADATA
# ======================================================
def oracle_metadata(conn, schema, table):
    col_sql = """
        SELECT COLUMN_NAME, DATA_TYPE
        FROM ALL_TAB_COLUMNS
        WHERE OWNER = :p_schema
          AND TABLE_NAME = :p_table
        ORDER BY COLUMN_ID
    """
    df = pd.read_sql(
        col_sql,
        conn,
        params={
            "p_schema": schema.upper(),
            "p_table": table.upper()
        }
    )
    cols = dict(df.values)

    count_sql = f'SELECT COUNT(*) AS JML FROM "{schema.upper()}"."{table.upper()}"'
    start = time.time()
    count = pd.read_sql(count_sql, conn).iloc[0]["JML"]
    elapsed = round(time.time() - start, 3)

    return count, cols, elapsed


def pg_metadata(conn, schema, table):
    # 🔑 WAJIB: PostgreSQL pakai lowercase
    schema = schema.lower()
    table = table.lower()

    col_sql = """
        SELECT column_name, data_type
        FROM information_schema.columns
        WHERE table_schema = %s
          AND table_name = %s
        ORDER BY ordinal_position
    """
    df = pd.read_sql(col_sql, conn, params=(schema, table))
    cols = dict(df.values)

    # 🔥 JANGAN pakai double quote
    count_sql = f"SELECT COUNT(*) AS jml FROM {schema}.{table}"
    start = time.time()
    count = pd.read_sql(count_sql, conn).iloc[0]["jml"]
    elapsed = round(time.time() - start, 3)

    return count, cols, elapsed


# ======================================================
# ROUTE UTAMA
# ======================================================
@compare_bp.route("/", methods=["GET", "POST"])
def compare():
    hasil = []
    error = None

    # ⛔ JANGAN ketimpa
    oracle_table_input = request.form.get("oracle_table", "")
    pg_table_input = request.form.get("pg_table", "")

    if request.method == "POST":
        ora_tables = [t.strip() for t in oracle_table_input.splitlines() if t.strip()]
        pg_tables = [t.strip() for t in pg_table_input.splitlines() if t.strip()]

        if len(ora_tables) != len(pg_tables):
            error = "Jumlah tabel Oracle dan PostgreSQL harus sama"
        else:
            ora_conn = pg_conn = None
            try:
                ora_conn = get_oracle_conn()
                pg_conn = get_pg_prod_conn()

                for i, (ora, pg) in enumerate(zip(ora_tables, pg_tables), start=1):

                    if "." not in ora or "." not in pg:
                        raise ValueError(
                            f"Format tabel salah (schema.table): {ora} / {pg}"
                        )

                    ora_schema, ora_tbl = ora.split(".", 1)
                    pg_schema, pg_tbl = pg.split(".", 1)

                    ora_count, ora_cols, t_ora = oracle_metadata(
                        ora_conn, ora_schema, ora_tbl
                    )
                    pg_count, pg_cols, t_pg = pg_metadata(
                        pg_conn, pg_schema, pg_tbl
                    )

                    only_ora = sorted(set(ora_cols) - set(pg_cols))
                    only_pg = sorted(set(pg_cols) - set(ora_cols))
                    diff_type = sorted(
                        c for c in ora_cols
                        if c in pg_cols and ora_cols[c] != pg_cols[c]
                    )

                    selisih = ora_count - pg_count
                    status = "OK" if not (only_ora or only_pg or diff_type or selisih) else "NOT_MATCH"

                    hasil.append({
                    "NO": int(i),
                    "ORACLE_TABLE": ora,
                    "POSTGRES_TABLE": pg,

                    "ORACLE_ROWCOUNT": int(ora_count),
                    "POSTGRES_ROWCOUNT": int(pg_count),
                    "SELISIH_ROWCOUNT": int(selisih),

                    "ORACLE_COLUMNS": int(len(ora_cols)),
                    "POSTGRES_COLUMNS": int(len(pg_cols)),

                    "ONLY_ORACLE_COLUMNS": ", ".join(only_ora),
                    "ONLY_POSTGRES_COLUMNS": ", ".join(only_pg),
                    "SELISIH_TIPE_DATA": ", ".join(diff_type),

                    "STATUS": status,
                    "MESSAGE": "MATCH" if status == "OK" else "ADA PERBEDAAN",

                    "TIME_COUNT_ORA_SEC": float(t_ora),
                    "TIME_COUNT_PG_SEC": float(t_pg),

                    "PROCESSED_AT": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                })


            except Exception as e:
                error = str(e)

            finally:
                if ora_conn:
                    ora_conn.close()
                if pg_conn:
                    pg_conn.close()

    return render_template(
        "compare/compare_kolom.html",
        hasil=hasil,
        oracle_table=oracle_table_input,
        pg_table=pg_table_input,
        error=error
    )

# ======================================================
# EXPORT EXCEL
# ======================================================
@compare_bp.route("/export-excel", methods=["POST"])
def export_excel():
    data = request.get_json()
    df = pd.DataFrame(data)

    output = BytesIO()
    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        df.to_excel(writer, index=False, sheet_name="COMPARE_RESULT")

    output.seek(0)

    return send_file(
        output,
        as_attachment=True,
        download_name="compare_oracle_postgres.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
