from flask import Blueprint, render_template, request
from db.oracle import get_connection

cek_pengembalian_kwh_bp = Blueprint(
    "cek_pengembalian_kwh",
    __name__,
    url_prefix="/pengecekan"
)

@cek_pengembalian_kwh_bp.route("/pengembalian_kwh", methods=["GET", "POST"])
def cek_pengembalian_kwh():

    data_nometer = []
    data_pengembalian = []
    idpel = None

    if request.method == "POST":
        idpel = request.form.get("idpel")

        if idpel:
            conn = get_connection()
            cursor = conn.cursor()

            # Query 1
            cursor.execute("""
                SELECT a.tglcatat, a.tgledit, a.unitup, a.noagenda,
                       a.idpel, a.nama, a.tarif, a.tarif_lm,
                       a.daya, a.daya_lm, a.nomorkwh, a.nomorkwh_lm,
                       a.tarifindex, a.tarifindex_lm,
                       a.krn, a.vkrn, a.krn_lm, a.vkrn_lm,
                       a.jenis_transaksi, a.kwh_lm, a.kwh,
                       a.rptoken, a.statusagenda, a.rc, a.tglkirimkargo,
                       CASE
                            WHEN a.statusagenda = 0 THEN 'PROSES INSERT KARGO'
                            WHEN a.statusagenda = 1 THEN 'PROSES FLAG KARGO'
                            WHEN a.statusagenda = 2 THEN 'PROSES TOKEN'
                            WHEN a.statusagenda = 3 THEN 'SUKSES TOKEN'
                            WHEN a.statusagenda = 88 THEN 'AKTIVASI SISTEM LAMA'
                            WHEN a.statusagenda = 99 THEN 'GAGAL PROSES'
                            ELSE 'BELUM'
                       END AS ketstatusagenda
                FROM bill52.trans_nometer_lpb a
                WHERE a.idpel = :idpel
                ORDER BY a.tglcatat DESC
            """, idpel=idpel)

            columns1 = [col[0] for col in cursor.description]
            data_nometer = [
                dict(zip(columns1, row))
                for row in cursor.fetchall()
            ]

            # Query 2
            cursor.execute("""
                SELECT IDTRANSAKSI, NOAGENDA, IDPEL, NAMA, UNITUP,
                       TARIF_BARU, DAYA_BARU, TARIF_LAMA, DAYA_LAMA,
                       KWH_SISA, PEM_KWH, RP_KWH, RP_KWH_SISA,
                       RP_TOKEN, RP_TOTAL, JENIS_TRANSAKSI,
                       JENIS_PENGEMBALIAN, PTGCATAT,
                       TGLCATAT, KWH_TOTAL, POSTING
                FROM bill52.TRANS_PENGEMBALIAN_KWH_SISA
                WHERE IDPEL = :idpel
            """, idpel=idpel)

            columns2 = [col[0] for col in cursor.description]
            data_pengembalian = [
                dict(zip(columns2, row))
                for row in cursor.fetchall()
            ]

            cursor.close()
            conn.close()

    return render_template(
        "cek_pengembalian_kwh.html",
        data_nometer=data_nometer,
        data_pengembalian=data_pengembalian,
        idpel=idpel
    )