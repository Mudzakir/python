from flask import Blueprint, render_template, request
from db.oracle import get_connection
from db.postgres import get_pg_conn

cek_blocking_token_bp = Blueprint(
    "cek_blocking_token",
    __name__,
    url_prefix="/cek-blocking-token"
)

@cek_blocking_token_bp.route("/", methods=["GET", "POST"])
def cek_blocking_token():

    hasil_oracle = []
    hasil_pg_log = []
    hasil_pg_dil = []

    oracle_columns = []
    pg_log_columns = []
    pg_dil_columns = []

    error_oracle = None
    error_pg = None
    idpel = None

    if request.method == "POST":
        idpel = request.form.get("idpel")

        # ===============================
        # CEK ORACLE
        # ===============================
        try:
            conn_oracle = get_connection()
            cur_oracle = conn_oracle.cursor()

            query_oracle = """
                SELECT *
                FROM bill52.log_bongkar_prepaid
                WHERE idpel = :idpel and tgllunas is null
                ORDER BY tglkirimbongkar DESC
            """

            cur_oracle.execute(query_oracle, {"idpel": idpel})
            hasil_oracle = cur_oracle.fetchall()

            # Ambil nama kolom otomatis
            oracle_columns = [col[0] for col in cur_oracle.description]

            cur_oracle.close()
            conn_oracle.close()

        except Exception as e:
            error_oracle = str(e)

        # ===============================
        # CEK POSTGRES
        # ===============================
        try:
            conn_pg = get_pg_conn()
            cur_pg = conn_pg.cursor()

            # LOG BONGKAR
            query_pg_log = """
                SELECT *
                FROM bill52.log_bongkar_prepaid
                WHERE idpel = %s and tgllunas is null
                ORDER BY tglkirimbongkar DESC
            """
            cur_pg.execute(query_pg_log, (idpel,))
            hasil_pg_log = cur_pg.fetchall()

            pg_log_columns = [desc[0] for desc in cur_pg.description]

            # DIL PREPAID
            query_pg_dil = """
                SELECT idpel, kd_trf, tarif, daya, statusdownload
                FROM bill52.dil_prepaid
                WHERE idpel = %s
            """
            cur_pg.execute(query_pg_dil, (idpel,))
            hasil_pg_dil = cur_pg.fetchall()

            pg_dil_columns = [desc[0] for desc in cur_pg.description]


            cur_pg.close()
            conn_pg.close()

        except Exception as e:
            error_pg = str(e)

    return render_template(
        "cek_blocking_token.html",
        hasil_oracle=hasil_oracle,
        hasil_pg_log=hasil_pg_log,
        hasil_pg_dil=hasil_pg_dil,
        oracle_columns=oracle_columns,
        pg_log_columns=pg_log_columns,
        pg_dil_columns=pg_dil_columns,
        error_oracle=error_oracle,
        error_pg=error_pg,
        idpel=idpel
    )
