from flask import Blueprint, render_template, request
from db.oracle import get_connection
from db.postgres import get_pg_conn

cek_user_bp = Blueprint("cek_user", __name__)

@cek_user_bp.route("/cek_user", methods=["GET", "POST"])
def cek_user():
    hasil_oracle_usertab = []
    hasil_oracle_usrgroup = []
    oracle_columns_usertab = []
    oracle_columns_usrgroup = []
    error_oracle = None

    hasil_pg_usertab = []
    hasil_pg_usrgroup = []
    pg_columns_usertab = []
    pg_columns_usrgroup = []
    error_pg = None

    status_usertab = None
    status_usrgroup = None

    # tambahan untuk highlight
    diff_usertab = {}
    diff_usrgroup_oracle_only = []
    diff_usrgroup_pg_only = []

    id_user = None

    if request.method == "POST":
        id_user = request.form.get("id_user")

        # ===============================
        # CEK ORACLE - USERTAB
        # ===============================
        try:
            conn_oracle = get_connection()
            cur_oracle = conn_oracle.cursor()

            query_oracle_usertab = """
                select ID_USER, UNITUP, NAMA_USER, NO_TELP1, EMAIL1, DISABLE_USER, PASSWD, 
                TGLAWALIJIN, TGLAKHIRIJIN, JAMAWALIJIN, JAMAKHIRIJIN, JENISPP, LEVELUSER, NIP, 
                JABATAN, TGLUBAHPASSWORD, SALAHPASSWORD, TGLAKHIRLOGIN, TGLAKHIRLOGOUT, 
                KODE_STATUS_PEGAWAI, KODE_DEPARTEMEN, KODE_JABATAN 
                from secman.usertab where id_user = :id_user
            """

            cur_oracle.execute(query_oracle_usertab, {"id_user": id_user})
            hasil_oracle_usertab = cur_oracle.fetchall()
            oracle_columns_usertab = [col[0] for col in cur_oracle.description]

            cur_oracle.close()
            conn_oracle.close()

        except Exception as e:
            error_oracle = str(e)

        # ===============================
        # CEK ORACLE - USRGROUP
        # ===============================
        try:
            conn_oracle = get_connection()
            cur_oracle = conn_oracle.cursor()

            query_oracle_usrgroup = """
                select *
                from secman.usrgroup where id_user = :id_user
            """

            cur_oracle.execute(query_oracle_usrgroup, {"id_user": id_user})
            hasil_oracle_usrgroup = cur_oracle.fetchall()
            oracle_columns_usrgroup = [col[0] for col in cur_oracle.description]

            cur_oracle.close()
            conn_oracle.close()

        except Exception as e:
            error_oracle = str(e)

        # ===============================
        # CEK POSTGRES - USERTAB
        # ===============================
        try:
            conn_pg = get_pg_conn()
            cur_pg = conn_pg.cursor()

            query_pg_usertab = """
                select ID_USER, UNITUP, NAMA_USER, NO_TELP1, EMAIL1, DISABLE_USER, PASSWD, 
                TGLAWALIJIN, TGLAKHIRIJIN, JAMAWALIJIN, JAMAKHIRIJIN, JENISPP, LEVELUSER, NIP, 
                JABATAN, TGLUBAHPASSWORD, SALAHPASSWORD, TGLAKHIRLOGIN, TGLAKHIRLOGOUT, 
                KODE_STATUS_PEGAWAI, KODE_DEPARTEMEN, KODE_JABATAN 
                from secman.usertab where id_user = %s
            """

            cur_pg.execute(query_pg_usertab, (id_user,))
            hasil_pg_usertab = cur_pg.fetchall()
            pg_columns_usertab = [desc[0] for desc in cur_pg.description]

            cur_pg.close()
            conn_pg.close()

        except Exception as e:
            error_pg = str(e)

        # ===============================
        # CEK POSTGRES - USRGROUP
        # ===============================
        try:
            conn_pg = get_pg_conn()
            cur_pg = conn_pg.cursor()

            query_pg_usrgroup = """
                select *
                from secman.usrgroup where id_user = %s
            """

            cur_pg.execute(query_pg_usrgroup, (id_user,))
            hasil_pg_usrgroup = cur_pg.fetchall()
            pg_columns_usrgroup = [desc[0] for desc in cur_pg.description]

            cur_pg.close()
            conn_pg.close()

        except Exception as e:
            error_pg = str(e)

        # ===============================
        # STATUS MATCH / NOT MATCH - USERTAB + DIFF PER KOLOM
        # ===============================
        if hasil_oracle_usertab and hasil_pg_usertab:
            oracle_row = hasil_oracle_usertab[0]
            pg_row = hasil_pg_usertab[0]

            status_usertab = "MATCH" if oracle_row == pg_row else "NOT MATCH"

            # diff per kolom
            for i, col in enumerate(oracle_columns_usertab):
                val_oracle = str(oracle_row[i]).strip() if oracle_row[i] is not None else ""
                val_pg = str(pg_row[i]).strip() if pg_row[i] is not None else ""

                diff_usertab[col] = (val_oracle != val_pg)

        else:
            status_usertab = "NOT MATCH"
            for col in oracle_columns_usertab:
                diff_usertab[col] = True

        # ===============================
        # STATUS MATCH / NOT MATCH - USRGROUP + HIGHLIGHT ROW BEDA
        # ===============================
        if hasil_oracle_usrgroup and hasil_pg_usrgroup:
            oracle_set = set(tuple(x) for x in hasil_oracle_usrgroup)
            pg_set = set(tuple(x) for x in hasil_pg_usrgroup)

            diff_usrgroup_oracle_only = list(oracle_set - pg_set)
            diff_usrgroup_pg_only = list(pg_set - oracle_set)

            status_usrgroup = "MATCH" if len(diff_usrgroup_oracle_only) == 0 and len(diff_usrgroup_pg_only) == 0 else "NOT MATCH"
        else:
            status_usrgroup = "NOT MATCH"
            diff_usrgroup_oracle_only = hasil_oracle_usrgroup
            diff_usrgroup_pg_only = hasil_pg_usrgroup

    return render_template(
        "cek_user.html",
        id_user=id_user,

        hasil_oracle_usertab=hasil_oracle_usertab,
        oracle_columns_usertab=oracle_columns_usertab,

        hasil_oracle_usrgroup=hasil_oracle_usrgroup,
        oracle_columns_usrgroup=oracle_columns_usrgroup,

        hasil_pg_usertab=hasil_pg_usertab,
        pg_columns_usertab=pg_columns_usertab,

        hasil_pg_usrgroup=hasil_pg_usrgroup,
        pg_columns_usrgroup=pg_columns_usrgroup,

        status_usertab=status_usertab,
        status_usrgroup=status_usrgroup,

        diff_usertab=diff_usertab,
        diff_usrgroup_oracle_only=diff_usrgroup_oracle_only,
        diff_usrgroup_pg_only=diff_usrgroup_pg_only,

        error_oracle=error_oracle,
        error_pg=error_pg
    )
