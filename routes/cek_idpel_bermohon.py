from flask import Blueprint, render_template, request
from db.oracle import get_connection
from db.postgres import get_pg_conn

idpel_bermohon = Blueprint(
    'idpel_bermohon', __name__, url_prefix=''
)

@idpel_bermohon.route('/cek-idpel-bermohon', methods=['GET', 'POST'])
def cek_idpel_bermohon():
    data_oracle = []
    data_pg = []
    idpel = None

    if request.method == 'POST':
        idpel = request.form['idpel'].strip()

        # ================= ORACLE =================
        conn_oracle = get_connection()
        cur_oracle = conn_oracle.cursor()

        cur_oracle.execute("""
            SELECT
                TO_CHAR(IDPEL),
                TO_CHAR(NOAGENDA),
                JENIS_TRANSAKSI,
                JML
            FROM opharapp.vw_idpel_bermohon
            WHERE IDPEL = :idpel
        """, {'idpel': idpel})

        data_oracle = cur_oracle.fetchall()

        cur_oracle.close()
        conn_oracle.close()


        # ================= POSTGRES (FULL QUERY TANPA VIEW) =================
        conn_pg = get_pg_conn()
        cur_pg = conn_pg.cursor()

        cur_pg.execute("""
        SELECT *
        FROM
        (
        -- ================= PERMOHONAN 101 =================
        SELECT A.IDPEL,
            A.NOAGENDA,
            'PERMOHONAN 101' AS jenis_transaksi,
            COUNT(1) AS jumlah
        FROM bill52.TRANS_101 A
        LEFT JOIN bill52.TRANS_pdl B
            ON A.NOAGENDA = B.NOAGENDA
        LEFT JOIN bill52.TRANS_restitusi_bp C
            ON A.NOAGENDA = C.NOAGENDA
        WHERE
            (B.IDPEL IS NULL
            OR B.POSTINGPDL NOT IN ('2')
            OR (B.POSTINGPDL NOT IN ('9') AND C.NOAGENDA IS NOT NULL))
        AND A.TGLBATAL IS NULL
        AND C.NOAGENDA IS NULL
        AND A.JENIS_TRANSAKSI <> 'PELUNASAN PRR'
        GROUP BY A.IDPEL, A.NOAGENDA
        UNION ALL
        -- ================= PENGADUAN 1 =================
        SELECT A.IDPEL,
            A.NOAGENDA,
            'PENGADUAN 1' AS jenis_transaksi,
            COUNT(1)
        FROM bill52.TRANS_I14 A
        LEFT JOIN bill52.TRANS_pdl B
            ON A.NOAGENDA = B.NOAGENDA
        WHERE (B.IDPEL IS NULL OR B.POSTINGPDL <> '2')
        AND TRIM(A.JENIS_MK) IS NOT NULL
        AND A.IDPEL <> 'NON-PLG'
        AND A.TGLBATAL IS NULL
        AND A.KD_JENIS_PENGADUAN <> '17'
        GROUP BY A.IDPEL, A.NOAGENDA
        UNION ALL
        -- ================= PENGADUAN 2 =================
        SELECT A.IDPEL,
            A.NOAGENDA,
            'PENGADUAN 2' AS jenis_transaksi,
            COUNT(1)
        FROM bill52.TRANS_I14 A
        LEFT JOIN bill52.TRANS_109 B
            ON A.NOAGENDA = B.NOAGENDA
        WHERE B.IDPEL IS NULL
        AND TRIM(A.JENIS_MK) IS NOT NULL
        AND A.IDPEL <> 'NON-PLG'
        AND A.TGLBATAL IS NULL
        AND A.KD_JENIS_PENGADUAN = '17'
        GROUP BY A.IDPEL, A.NOAGENDA
        UNION ALL
        -- ================= BONGKAR PASANG =================
        SELECT A.IDPEL,
            A.NOAGENDA,
            'BONGPAS' AS jenis_transaksi,
            COUNT(1)
        FROM bill52.TRANS_bongkar A
        LEFT JOIN bill52.TRANS_pdl B
            ON A.NOAGENDA = B.NOAGENDA
        WHERE (B.IDPEL IS NULL OR B.POSTINGPDL <> '2')
        AND A.TGLBATAL IS NULL
        GROUP BY A.IDPEL, A.NOAGENDA
        UNION ALL
        -- ================= BERHENTI SEMENTARA =================
        SELECT A.IDPEL,
            A.NOAGENDA,
            'BERHENTI SEMENTARA' AS jenis_transaksi,
            COUNT(1)
        FROM bill52.TRANS_PUTUS_SEMENTARA A
        WHERE POSTING IN ('ENTRI','SETUJU','LUNAS')
        GROUP BY A.IDPEL, A.NOAGENDA
        UNION ALL
        -- ================= GESER METER =================
        SELECT A.IDPEL,
            A.NOAGENDA,
            'GESER METER' AS jenis_transaksi,
            COUNT(1)
        FROM bill52.TRANS_GESER_METER A
        WHERE POSTING IN ('ENTRI','SETUJU','LUNAS')
        GROUP BY A.IDPEL, A.NOAGENDA
        UNION ALL
        -- ================= P2TL =================
        SELECT A.IDPEL,
            A.NOAGENDA,
            'P2TL' AS jenis_transaksi,
            COUNT(1)
        FROM SIP3NONREK.P2TL A
        LEFT JOIN SIP3NONREK.DPPNONREKBARU B
            ON A.NOAGENDA = B.NO_AGENDA
        WHERE B.NO_AGENDA IS NULL
        AND A.TGLBATAL IS NULL
        AND A.JENISPENETAPAN IS NULL
        AND A.TGLENTRI >= CURRENT_DATE - INTERVAL '30 days'
        GROUP BY A.IDPEL, A.NOAGENDA
        UNION ALL
        -- ================= PESTA =================
        SELECT B.IDPEL,
            A.NOAGENDA,
            'PESTA' AS jenis_transaksi,
            COUNT(1)
        FROM SIP3NONREK.PESTA A
        JOIN SIP3NONREK.DPPNONREKBARU B
            ON A.NOAGENDA = B.NO_AGENDA
        WHERE B.TGLBAYAR IS NULL
        AND A.TGLBATAL IS NULL
        AND B.IDPEL <> 'NONPELANGGAN'
        GROUP BY B.IDPEL, A.NOAGENDA
        UNION ALL
        -- ================= PDL =================
        SELECT A.IDPEL,
            A.NOAGENDA,
            'PDL' AS jenis_transaksi,
            COUNT(1)
        FROM bill52.TRANS_pdl A
        LEFT JOIN bill52.TRANS_restitusi_bp C
            ON A.NOAGENDA = C.NOAGENDA
        WHERE A.POSTINGPDL NOT IN ('2','9')
        AND C.NOAGENDA IS NULL
        GROUP BY A.IDPEL, A.NOAGENDA
        UNION ALL
        -- ================= MUTASI KOREKSI =================
        SELECT A.IDPEL,
            A.NOAGENDA,
            'MUTASI KOREKSI' AS jenis_transaksi,
            COUNT(1)
        FROM bill52.trans_mutasi_koreksi A
        LEFT JOIN bill52.TRANS_pdl B
            ON A.NOAGENDA = B.NOAGENDA
        WHERE (B.IDPEL IS NULL OR B.POSTINGPDL <> '2')
        AND A.TGLBATAL IS NULL
        GROUP BY A.IDPEL, A.NOAGENDA) X
        WHERE IDPEL = %s
        ORDER BY IDPEL;
        """, (idpel,))

        data_pg = cur_pg.fetchall()

        cur_pg.close()
        conn_pg.close()

    return render_template(
        'idpel_bermohon/cek_idpel_bermohon.html',
        data_oracle=data_oracle,
        data_pg=data_pg,
        idpel=idpel
    )