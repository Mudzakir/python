from flask import Blueprint, render_template, request
from db.oracle import get_connection

ceknomet = Blueprint(
    'ceknomet',
    __name__,
    url_prefix='/ceknomet'
)

@ceknomet.route('/', methods=['GET', 'POST'])
def index():
    keyword = None
    idpel = None
    meter = []
    transaksi = None
    detail_meter = None
    error = None

    if request.method == 'POST':
        keyword = request.form.get('keyword', '').strip()

        if not keyword:
            error = "Input tidak boleh kosong"

        elif not keyword.isdigit():
            error = "Input harus berupa angka"

        else:
            panjang = len(keyword)

            # ================= VALIDASI PANJANG =================
            if panjang < 11:
                error = "Nomor Meter minimal 11 digit / IDPEL minimal 12 digit"

            else:
                conn = get_connection()
                cur = conn.cursor()

                try:
                    # ======================================================
                    # 0. RESOLUSI INPUT → IDPEL
                    # ======================================================

                    # Kalau >=12 digit → coba sebagai IDPEL dulu
                    if panjang >= 12:
                        cur.execute("""
                            SELECT id_pelanggan
                            FROM bill52.master_nedisys
                            WHERE id_pelanggan = :val
                        """, val=keyword)

                        row = cur.fetchone()
                        if row:
                            idpel = keyword

                    # Kalau belum ketemu → coba sebagai NOMOR METER
                    if not idpel and panjang >= 11:
                        cur.execute("""
                            SELECT id_pelanggan
                            FROM bill52.master_nedisys
                            WHERE nomor_meter = :val
                        """, val=keyword)

                        row = cur.fetchone()
                        if row:
                            idpel = row[0]

                    # Tetap tidak ketemu
                    if not idpel:
                        error = "Data IDPEL / Nomor Meter tidak ditemukan"
                        return render_template(
                            'ceknomet.html',
                            idpel=None,
                            meter=[],
                            transaksi=None,
                            detail_meter=None,
                            error=error
                        )

                    # ======================================================
                    # 1. KONSOLIDASI NOMOR METER
                    # ======================================================
                    cur.execute("""
                        SELECT tabel, idpel, nomormeter FROM (
                            SELECT 'master_nedisys' AS tabel,
                                   id_pelanggan AS idpel,
                                   nomor_meter AS nomormeter
                            FROM bill52.master_nedisys
                            WHERE id_pelanggan = :idpel

                            UNION ALL
                            SELECT 'trans_nometer_lpb',
                                   idpel,
                                   nomorkwh
                            FROM bill52.trans_nometer_lpb
                            WHERE idpel = :idpel
                              AND tglcatat = (
                                  SELECT MAX(tglcatat)
                                  FROM bill52.trans_nometer_lpb
                                  WHERE idpel = :idpel
                              )

                            UNION ALL
                            SELECT 'dil_kwh',
                                   idpel,
                                   nometer_kwh
                            FROM bill52.dil_kwh
                            WHERE idpel = :idpel

                            UNION ALL
                            SELECT 'dil_prepaid',
                                   idpel,
                                   nomorkwh
                            FROM bill52.dil_prepaid
                            WHERE idpel = :idpel

                            UNION ALL
                            SELECT 'trans_pdl',
                                   idpel,
                                   nometer_kwh
                            FROM bill52.trans_pdl
                            WHERE idpel = :idpel
                              AND tglperemajaan = (
                                  SELECT MAX(tglperemajaan)
                                  FROM bill52.trans_pdl
                                  WHERE idpel = :idpel
                              )
                        )
                    """, idpel=idpel)

                    meter = cur.fetchall()
                    nomor_meter = meter[0][2] if meter else None

                    # ======================================================
                    # 2. TRANSAKSI TERAKHIR
                    # ======================================================
                    cur.execute("""
                        SELECT *
                        FROM (
                            SELECT tglcatat, noagenda, idpel, nama, tarif, daya,
                                   nomorkwh, nomorkwh_lm,
                                   tarifindex, tarifindex_lm,
                                   krn, vkrn, krn_lm, vkrn_lm,
                                   jenis_transaksi,
                                   kwh, rptoken, statusagenda, rc, tglkirimkargo
                            FROM bill52.trans_nometer_lpb
                            WHERE idpel = :idpel
                            ORDER BY tglcatat DESC
                        )
                        WHERE ROWNUM = 1
                    """, idpel=idpel)

                    transaksi = cur.fetchone()

                    # ======================================================
                    # 3. DETAIL METER
                    # ======================================================
                    if nomor_meter:
                        cur.execute("""
                            SELECT a.nomor_meter,
                                   b.kode_pabrikan,
                                   a.type_meter,
                                   mm.merk_meter,
                                   b.kode_fase,
                                   mm.vending_key_register,
                                   a.tarif_index,
                                   a.supply_group_code
                            FROM bill52.master_nedisys a
                            JOIN bill52.master_type_meter b
                              ON a.type_meter = b.type_meter
                            LEFT JOIN bill52.master_merk_meter mm
                              ON b.kode_pabrikan = mm.kode_pabrikan
                            WHERE a.nomor_meter = :nm
                        """, nm=nomor_meter)

                        detail_meter = cur.fetchone()

                finally:
                    cur.close()
                    conn.close()

    return render_template(
        'ceknomet.html',
        idpel=idpel,
        meter=meter,
        transaksi=transaksi,
        detail_meter=detail_meter,
        error=error
    )

