from flask import Blueprint, render_template, request
from db.oracle import get_connection

gagal_pdl = Blueprint(
    "gagal_pdl",
    __name__,
    url_prefix="/gagal_pdl"
)

# daftar tabel billing
BILL_TABLES = [
    "emulsion.billap2t",
    "emulsion.bill51",
    "emulsion.bill52",
    "emulsion.bill53",
    "emulsion.bill54"
]

# daftar tabel proses
PROSES_TABLES = [
    "emulsion.billap2t_tab_proses_up",
    "emulsion.bill51_tab_proses_up",
    "emulsion.bill52_tab_proses_up",
    "emulsion.bill53_tab_proses_up",
    "emulsion.bill54_tab_proses_up"
]


@gagal_pdl.route("/", methods=["GET","POST"])
def index():

    data_pdl = []
    data_bill = []
    data_blthmut = []
    data_proses = []

    if request.method == "POST":

        idpel = request.form.get("idpel")

        conn = get_connection()
        cur = conn.cursor()

        # =======================
        # TRANS_PDL
        # =======================

        cur.execute("""
        SELECT UNITUP, UNITAP, NOAGENDA, IDPEL, NOMORPDL,
               NAMA, TARIF, DAYA,
               THBLMUT, JENIS_MK,
               TGLRUBAH_MK, TGLCATAT,
               TGLUPDATE, TGLPEREMAJAAN,
               JENIS_TRANSAKSI, POSTINGPDL,
               ALASAN, MSG1, KDPROSES, KDKLP
        FROM bill52.trans_pdl
        WHERE IDPEL = :idpel
        ORDER BY TGLPEREMAJAAN DESC
        """, idpel=idpel)

        cols = [c[0] for c in cur.description]
        data_pdl = [dict(zip(cols,row)) for row in cur.fetchall()]

        if data_pdl:

            unitup = data_pdl[0].get("UNITUP")
            thblmut = data_pdl[0].get("THBLMUT")
            kdproses = data_pdl[0].get("KDPROSES")
            kdklp = data_pdl[0].get("KDKLP")

            # =======================
            # BILLING (loop semua tabel)
            # =======================

            if thblmut:

                for table in BILL_TABLES:

                    cur.execute(f"""
                    SELECT idpel, thblrek, kdproses, kdklp, POSTINGBILLING
                    FROM {table}
                    WHERE idpel = :idpel
                    AND thblrek = :thblrek
                    """, idpel=idpel, thblrek=thblmut)

                    cols = [c[0] for c in cur.description]
                    rows = cur.fetchall()

                    if rows:
                        data_bill = [dict(zip(cols,row)) for row in rows]
                        break

            # fallback ambil 5 terakhir
            if not data_bill:

                for table in BILL_TABLES:

                    cur.execute(f"""
                    SELECT *
                    FROM (
                        SELECT idpel, thblrek, kdproses, kdklp, POSTINGBILLING
                        FROM {table}
                        WHERE idpel = :idpel
                        ORDER BY thblrek DESC
                    )
                    WHERE ROWNUM <= 5
                    """, idpel=idpel)

                    cols = [c[0] for c in cur.description]
                    rows = cur.fetchall()

                    if rows:
                        data_bill = [dict(zip(cols,row)) for row in rows]
                        break

            # =======================
            # BLTHMUT
            # =======================

            if unitup and thblmut:

                cur.execute("""
                SELECT *
                FROM bill52.blthmut
                WHERE unitup = :unitup
                AND blthmut = :blthmut
                ORDER BY blthmut DESC
                """, unitup=unitup, blthmut=thblmut)

                cols = [c[0] for c in cur.description]
                data_blthmut = [dict(zip(cols,row)) for row in cur.fetchall()]

            # =======================
            # PROSES UP (loop tabel)
            # =======================

            try:
                thblrek_n = int(thblmut)
            except:
                thblrek_n = None

            if thblrek_n and unitup and kdproses and kdklp:

                for table in PROSES_TABLES:

                    cur.execute(f"""
                    SELECT THBLREK, KDPROSESKLP, UNITAP, UNITUP,
                        KDPROSES, KDKLP, KETPROSESKLP,
                        AKTIF,
                        SUPLAI_DIL, SUPLAI_STAND,
                        HITUNG, SAH,
                        TGLAKTIF,
                        TGLSUPLAI_DIL,
                        TGLSUPLAI_STAND,
                        TGLHITUNG,
                        TGLSAH
                    FROM {table}
                    WHERE thblrek IN (:t1,:t2)
                    AND unitup = :unitup
                    AND kdproses = :kdproses
                    AND kdklp = :kdklp
                    """, t1=thblrek_n,
                        t2=thblrek_n+1,
                        unitup=unitup,
                        kdproses=kdproses,
                        kdklp=kdklp)

                    cols = [c[0] for c in cur.description]
                    rows = cur.fetchall()

                    if rows:
                        data_proses = [dict(zip(cols,row)) for row in rows]
                        break

        cur.close()
        conn.close()

    return render_template(
        "gagal_pdl.html",
        data_pdl=data_pdl,
        data_bill=data_bill,
        data_blthmut=data_blthmut,
        data_proses=data_proses
    )