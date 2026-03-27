from pathlib import Path
import csv
import time
import oracledb

# =============================
# AKTIFKAN THICK MODE (WAJIB)
# =============================
oracledb.init_oracle_client(
    lib_dir=r"C:\oreclient_install_dir\instantclient-basic-windows.x64-23.7.0.25.01\instantclient_23_7"
)

# =============================
# CONFIG
# =============================
DB_USER = "FRANSISCUSD"
DB_PASSWORD = "Frnspry%14januari"
DB_DSN = "AP2T_GANDUL"

OUTPUT_FILE = Path("DATA_SURVEY_BPS_SUMKAL_2026.csv")
BATCH_SIZE = 50000

SQL_QUERY = """
SELECT *
FROM indiarto_wirayuda.DATA_SURVEY_BPS_SUMKAL_2026
"""

# =============================
# CONNECT
# =============================
print("Connecting to database...")

start_time = time.time()
total_rows = 0

with oracledb.connect(
    user=DB_USER,
    password=DB_PASSWORD,
    dsn=DB_DSN
) as conn:

    with conn.cursor() as cursor:
        cursor.arraysize = BATCH_SIZE

        print("Executing query...")
        cursor.execute(SQL_QUERY)

        print("Start exporting...")

        with OUTPUT_FILE.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(
                f,
                delimiter="|",
                quoting=csv.QUOTE_MINIMAL
            )

            # Header kolom
            columns = [col[0] for col in cursor.description]
            writer.writerow(columns)

            while True:
                rows = cursor.fetchmany(BATCH_SIZE)
                if not rows:
                    break

                writer.writerows(rows)
                total_rows += len(rows)

                print(f"Exported: {total_rows:,} rows")

end_time = time.time()

print("====================================")
print(f"FINISHED ✅ Total rows: {total_rows:,}")
print(f"Time taken: {(end_time - start_time)/60:.2f} minutes")
print("====================================")