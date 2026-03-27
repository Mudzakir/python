from flask import Blueprint, render_template, request, send_file
from openpyxl import Workbook
from io import BytesIO
from db.postgres import get_pg_connection

monitoring_pg = Blueprint(
    "monitoring_pg",
    __name__,
    url_prefix="/monitoring-pg"
)

# =========================================================
# MAIN PAGE
# =========================================================
@monitoring_pg.route("/", methods=["GET"])
def index():
    keyword = request.args.get("id_user", "").strip()

    conn = get_pg_connection()
    cur = conn.cursor()

    # ================= SUMMARY =================
    cur.execute("""
        SELECT 
            'DIGITAIL' AS service_group,
            COUNT(*) FILTER (WHERE username NOT LIKE '%dummy%') AS user_aktif,
            COUNT(*) FILTER (WHERE username LIKE '%dummy%') AS user_non_aktif,
            COUNT(*) AS total_user
        FROM users
    """)
    summary = cur.fetchone()

    # ================= USER PENSIUN / NON AKTIF =================
    sql_pensiun = """
        SELECT 
            username AS id_user,
            nama_lengkap AS nama_pegawai,
            updated_at::date AS tgl_berhenti,
            updated_at::date AS tgl_penonaktifan
        FROM users
        WHERE username ILIKE %s
    """

    params_pensiun = ["%dummy%"]

    if keyword:
        sql_pensiun += " AND username ILIKE %s"
        params_pensiun.append(f"%{keyword}%")

    cur.execute(sql_pensiun, tuple(params_pensiun))
    user_pensiun = cur.fetchall()

    # ================= USER TIDAK LOGIN > 90 HARI =================
    sql_90 = """
        WITH last_login AS (
            SELECT 
                u.username AS id_user,
                u.nama_lengkap AS nama_pegawai,
                MAX(th.token_created_at)::date AS last_login_date
            FROM users u
            LEFT JOIN token_history th 
                ON u.id = th.user_id
            GROUP BY u.username, u.nama_lengkap
        )
        SELECT
            id_user,
            nama_pegawai,
            CURRENT_DATE - last_login_date AS jumlah_hari_tidak_login,
            last_login_date AS tgl_penonaktifan
        FROM last_login
        WHERE last_login_date < CURRENT_DATE - INTERVAL '90 days'
    """

    params_90 = []

    if keyword:
        sql_90 += " AND id_user ILIKE %s"
        params_90.append(f"%{keyword}%")

    if params_90:
        cur.execute(sql_90, tuple(params_90))
    else:
        cur.execute(sql_90)

    user_90_hari = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        "monitoring_pg.html",
        summary=summary,
        user_pensiun=user_pensiun,
        user_90_hari=user_90_hari,
        keyword=keyword
    )

# =========================================================
# EXPORT EXCEL
# =========================================================
@monitoring_pg.route("/export", methods=["GET"])
def export_excel():
    keyword = request.args.get("id_user", "").strip()

    conn = get_pg_connection()
    cur = conn.cursor()

    sql = """
        WITH last_login AS (
            SELECT 
                u.username AS id_user,
                u.nama_lengkap AS nama_pegawai,
                MAX(th.token_created_at)::date AS last_login_date
            FROM users u
            LEFT JOIN token_history th 
                ON u.id = th.user_id
            GROUP BY u.username, u.nama_lengkap
        )
        SELECT
            id_user,
            nama_pegawai,
            CURRENT_DATE - last_login_date AS jumlah_hari_tidak_login,
            last_login_date
        FROM last_login
        WHERE last_login_date < CURRENT_DATE - INTERVAL '90 days'
    """

    if keyword:
        sql += " AND id_user ILIKE %s"
        cur.execute(sql, (f"%{keyword}%",))
    else:
        cur.execute(sql)

    data = cur.fetchall()

    cur.close()
    conn.close()

    # ================= CREATE EXCEL =================
    wb = Workbook()
    ws = wb.active
    ws.title = "User Tidak Login >90 Hari"

    ws.append([
        "ID User",
        "Nama Pegawai",
        "Hari Tidak Login",
        "Login Terakhir"
    ])

    for row in data:
        ws.append([
            row["id_user"],
            row["nama_pegawai"],
            row["jumlah_hari_tidak_login"],
            row["last_login_date"]
        ])

    file_stream = BytesIO()
    wb.save(file_stream)
    file_stream.seek(0)

    return send_file(
        file_stream,
        download_name="monitoring_user_postgres.xlsx",
        as_attachment=True
    )
