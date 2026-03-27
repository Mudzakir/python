from flask import Blueprint, render_template, request
from db.oracle import get_connection
from datetime import datetime

kompen_sblm_pdl = Blueprint('kompen_sblm_pdl', __name__)

@kompen_sblm_pdl.route('/cek-tglbaca', methods=['GET', 'POST'])
def cek_tglbaca():
    data_pdl = []
    data_dpp = []
    sumber_sip3 = None
    status_validasi = None
    idpel = None
    blth = None

    if request.method == 'POST':
        idpel = request.form['idpel'].strip()
        blth = request.form.get('blth', '').strip()

        conn = get_connection()
        cur = conn.cursor()

        # ===== QUERY TRANS_PDL =====
        cur.execute("""
            SELECT
                TO_CHAR(UNITUPI),
                UNITAP,
                TO_CHAR(UNITUP),
                TO_CHAR(IDPEL),
                TO_CHAR(NOAGENDA),
                TARIF,
                TO_CHAR(DAYA),
                JENIS_MK,
                TO_CHAR(TGLRUBAH_MK,'DD/MM/YYYY'),
                TO_CHAR(TGLUPDATE,'DD/MM/YYYY HH24:MI:SS'),
                TO_CHAR(TGLCATAT,'DD/MM/YYYY HH24:MI:SS'),
                TO_CHAR(TGLPEREMAJAAN,'DD/MM/YYYY HH24:MI:SS'),
                JENIS_TRANSAKSI,
                POSTINGPDL,
                MSG1
            FROM BILL52.TRANS_PDL
            WHERE IDPEL = :idpel
            ORDER BY TGLPEREMAJAAN DESC
        """, {'idpel': idpel})

        data_pdl = cur.fetchall()

        # ===== QUERY SIP3 DPP =====
        if blth and data_pdl:
            blth_sip3 = int(blth)

            SIP3_TABLES = [
                'SIP3SINGLEBARAT.DPP',
                'SIP3SINGLETIMUR.DPP',
                'SIP3SINGLETENGAH.DPP',
                'SIP3SINGLEJABAR.DPP',
                'SIP3SINGLEJATENG.DPP',
                'SIP3SINGLEJAYA.DPP',
                'SIP3SINGLEBALI.DPP',
                'SIP3SINGLE.DPP'
            ]

            for table in SIP3_TABLES:
                try:
                    cur.execute(f"""
                        SELECT
                            BLTH,
                            IDPEL,
                            TO_CHAR(KDGERAKMASUK),
                            NVL(TO_CHAR(KDGERAKKELUAR), '-'),
                            KDKELOMPOK,
                            SUBSTR(TGLJTTEMPO,7,2)||'-'||SUBSTR(TGLJTTEMPO,5,2)||'-'||SUBSTR(TGLJTTEMPO,1,4),
                            SUBSTR(TGLBACA,7,2)||'-'||SUBSTR(TGLBACA,5,2)||'-'||SUBSTR(TGLBACA,1,4),
                            LPAD(TO_CHAR(SLALWBP), 16, '0'),
                            LPAD(TO_CHAR(SAHLWBP), 16, '0')
                        FROM {table}
                        WHERE IDPEL = :idpel
                        AND BLTH = :blth
                    """, {
                        'idpel': idpel,
                        'blth': blth_sip3
                    })

                    rows = cur.fetchall()

                    if rows:
                        data_dpp = rows
                        sumber_sip3 = table

                        tgl_baca = datetime.strptime(rows[0][6], "%d-%m-%Y")
                        tgl_rubah_mk = datetime.strptime(data_pdl[0][8], "%d/%m/%Y")

                        status_validasi = (
                            "SUKSES" if tgl_rubah_mk > tgl_baca else "TIDAK_SUKSES"
                        )
                        break

                except Exception:
                    continue

        cur.close()
        conn.close()

    return render_template(
        'kompen_sblm_pdl/cek_tglbaca.html',
        data_pdl=data_pdl,
        data_dpp=data_dpp,
        sumber_sip3=sumber_sip3,
        idpel=idpel,
        blth=blth,
        status_validasi=status_validasi
    )
