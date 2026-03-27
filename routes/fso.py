from flask import Blueprint, render_template, request
from db.oracle import get_connection

fso = Blueprint("fso", __name__, url_prefix="/fso")

# ================= DATA TEKNIK =================
@fso.route("/data-teknik", methods=["GET", "POST"])
def trans_data_teknik():
    data = None

    if request.method == "POST":
        raw_noagenda = request.form.get("noagenda", "")

        noagenda_list = [
            x.strip()
            for x in raw_noagenda.replace(",", "\n").splitlines()
            if x.strip()
        ]

        if noagenda_list:
            conn = get_connection()
            cur = conn.cursor()

            bind_vars = {f"a{i}": v for i, v in enumerate(noagenda_list)}
            placeholders = ", ".join(f":a{i}" for i in range(len(noagenda_list)))

            query = f"""
                SELECT
                    idpel,
                    noagenda,
                    tglagenda,
                    tglcatat,
                    tgl_nyala,
                    panjang_sr,
                    nometer_kwh,
                    petugas_penerima,
                    kdgardu,
                    tglpasang_kwh,
                    tglpasang_pembatas,
                    tglpasang_sl,
                    thbuat_pembatas,
                    thtera_pembatas,
                    kdpembmeter_kwh,
                    merek_kwh,
                    type_kwh,
                    send_ap2t,
                    idpel_terdekat,
                    status
                FROM fso.trans_data_teknik@link_dbfso_truno
                WHERE TRIM(noagenda) IN ({placeholders})
                ORDER BY tglagenda
            """

            cur.execute(query, bind_vars)

            cols = [c[0].lower() for c in cur.description]
            data = [dict(zip(cols, r)) for r in cur.fetchall()]

            cur.close()
            conn.close()

    return render_template("fso/data_teknik.html", data=data)


# ================= DATA SL =================
@fso.route("/data-sl", methods=["GET", "POST"])
def dil_sl():
    data = None

    if request.method == "POST":
        raw_noagenda = request.form.get("noagenda", "")

        noagenda_list = [
            x.strip()
            for x in raw_noagenda.replace(",", "\n").splitlines()
            if x.strip()
        ]

        if noagenda_list:
            conn = get_connection()
            cur = conn.cursor()

            bind_vars = {f"a{i}": v for i, v in enumerate(noagenda_list)}
            placeholders = ", ".join(f":a{i}" for i in range(len(noagenda_list)))

            query = f"""
                SELECT DISTINCT
                    sl.idpel,
                    sl.tglpasang_sl,
                    sl.kdgardu,
                    sl.notiang,
                    sl.nosl,
                    sl.kdpsl,
                    sl.kdjenis_sl,
                    sl.panjang_sl,
                    sl.fasa_sl,
                    sl.tegangan_sl,
                    sl.notrafo
                FROM bill52.dil_sl sl
                JOIN fso.trans_data_teknik@link_dbfso_truno td
                    ON TRIM(sl.idpel) = TRIM(td.idpel)
                WHERE TRIM(td.noagenda) IN ({placeholders})
                ORDER BY sl.tglpasang_sl DESC
            """

            cur.execute(query, bind_vars)

            cols = [c[0].lower() for c in cur.description]
            data = [dict(zip(cols, r)) for r in cur.fetchall()]

            cur.close()
            conn.close()

    return render_template("fso/data_sl.html", data=data)


# ================= AUTH PETUGAS =================
@fso.route("/auth-petugas", methods=["GET", "POST"])
def auth_petugas():
    data = []

    if request.method == "POST":
        raw_username = request.form.get("username", "")

        username_list = [
            x.strip()
            for x in raw_username.replace(",", "\n").splitlines()
            if x.strip()
        ]

        if username_list:
            conn = get_connection()
            cur = conn.cursor()

            bind_vars = {f"u{i}": v for i, v in enumerate(username_list)}
            placeholders = ", ".join(f":u{i}" for i in range(len(username_list)))

            query = f"""
                SELECT
                    TRIM(TO_CHAR(a.disable_user)) AS disable_user,
                    CASE
                        WHEN TRIM(TO_CHAR(a.disable_user)) = '1' THEN 'NON AKTIF'
                        WHEN TRIM(TO_CHAR(a.disable_user)) = '0' THEN 'AKTIF'
                        ELSE 'UNKNOWN'
                    END AS status_user,
                    b.username,
                    b.app_version,
                    b.auth_date,
                    'AP2T EXISTING Menu Master Mitra Penyambungan' AS keterangan
                FROM fso.master_petugas@link_dbfso_truno a
                JOIN fso.t_auth_petugas@link_dbfso_truno b
                    ON TRIM(a.id_user) = TRIM(b.username)
                WHERE TRIM(b.username) IN ({placeholders})
                ORDER BY b.auth_date DESC
            """


            cur.execute(query, bind_vars)

            cols = [c[0].lower() for c in cur.description]
            data = [dict(zip(cols, r)) for r in cur.fetchall()]

            cur.close()
            conn.close()

    return render_template("fso/auth_petugas.html", data=data)


# ================= CEK WILAYAH NIK =================
@fso.route("/cek-wilayah-nik", methods=["GET", "POST"])
def cek_wilayah_nik():
    nik = ""
    alamat_data = []
    wilayah_data = []

    if request.method == "POST":
        nik = (request.form.get("nik") or "").strip()

        if nik:
            conn = get_connection()
            cur = conn.cursor()

            query_alamat = """
                SELECT
                    kd_prov,
                    kd_kab,
                    kd_kec,
                    kd_kel
                FROM bill52.dil_alamat
                WHERE nik = :nik
            """

            cur.execute(query_alamat, {"nik": nik})
            alamat_cols = [c[0].lower() for c in cur.description]
            alamat_data = [dict(zip(alamat_cols, row)) for row in cur.fetchall()]

            query_wilayah = """
                SELECT
                    kd_prov,
                    nama_prov,
                    kd_kab,
                    nama_kab,
                    kd_kec,
                    nama_kec,
                    kd_kel,
                    nama_kel,
                    unitupi,
                    unitap,
                    unitup,
                    kdpemda
                FROM bill52.reff_kelurahan
                WHERE kd_kel IN (
                    SELECT kd_kel
                    FROM bill52.dil_alamat
                    WHERE nik = :nik
                )
            """

            cur.execute(query_wilayah, {"nik": nik})
            wilayah_cols = [c[0].lower() for c in cur.description]
            wilayah_data = [dict(zip(wilayah_cols, row)) for row in cur.fetchall()]

            cur.close()
            conn.close()

    return render_template(
        "fso/cek_wilayah_nik.html",
        nik=nik,
        alamat_data=alamat_data,
        wilayah_data=wilayah_data,
    )
