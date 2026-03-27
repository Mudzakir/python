from flask import Blueprint, render_template, request
from db.oracle import get_connection

cek_nik_bp = Blueprint("cek_nik", __name__, url_prefix="/cek-nik")

# ================= CEK STATUS SUBSIDI =================
@cek_nik_bp.route("/", methods=["GET", "POST"])
def cek_nik():
    nik = ""
    result_status = None
    detail_data = []
    bdt_data = []

    if request.method == "POST":
        nik = (request.form.get("nik") or "").strip()

        conn = get_connection()
        cur = conn.cursor()

        # ===== QUERY STATUS SUBSIDI =====
        query_status = """
        WITH dtks AS (
        SELECT DISTINCT
        m.NIK,
        CASE 
        WHEN m.IDPEL IS NOT NULL AND m.NOAGENDA IS NOT NULL AND m.TGLPEREMAJAAN IS NOT NULL AND
        EXISTS (SELECT * FROM BILL52.DIL_MAIN d WHERE d.IDPEL = m.IDPEL AND (d.TARIF IN ('R1M', 'R1MT') OR d.DAYA > 900)) THEN 'KONDISI 2: MENDAPATKAN QUOTA SUBSIDI'
        WHEN m.IDPEL IS NULL AND m.NOAGENDA IS NULL AND m.TGLPEREMAJAAN IS NULL AND
        (SELECT COUNT(DISTINCT i.KODERUMAHTANGGA) FROM APLIKASI.TNP2KINDIVIDU i WHERE i.NIK = m.NIK) > 1 AND
        EXISTS (SELECT * FROM APLIKASI.TNP2KINDIVIDU i1 WHERE i1.NIK = m.NIK AND 
        EXISTS (SELECT * FROM APLIKASI.TNP2KRUMAHTANGGA r1 WHERE r1.KODERUMAHTANGGA = i1.KODERUMAHTANGGA AND r1.IDPEL IS NULL)) THEN 'KONDISI 4: MENDAPATKAN 2 QUOTA SUBSIDI'
        WHEN m.IDPEL IS NULL AND m.NOAGENDA IS NULL AND m.TGLPEREMAJAAN IS NULL AND
        EXISTS (SELECT * FROM APLIKASI.TNP2KINDIVIDU i WHERE i.NIK = m.NIK AND
        EXISTS (SELECT * FROM APLIKASI.TNP2KRUMAHTANGGA r WHERE r.KODERUMAHTANGGA = i.KODERUMAHTANGGA AND r.IDPEL IS NOT NULL AND
        EXISTS (SELECT * FROM BILL52.DIL_MAIN d WHERE d.IDPEL = r.IDPEL AND (d.TARIF IN ('R1M', 'R1MT') OR d.DAYA > 900)))) THEN 'KONDISI 5: MENDAPATKAN QUOTA SUBSIDI'
        WHEN m.IDPEL IS NOT NULL AND m.NOAGENDA IS NOT NULL AND m.TGLPEREMAJAAN IS NOT NULL AND
        EXISTS (SELECT * FROM BILL52.DIL_MAIN d WHERE d.IDPEL = m.IDPEL AND d.TARIF IN ('R1', 'R1T') AND d.DAYA IN (450, 900)) THEN
        'KONDISI 6: TIDAK MENDAPATKAN QUOTA SUBSIDI, SUBSIDI SUDAH DIGUNAKAN IDPEL: ' || m.IDPEL || ' DENGAN TARIF/DAYA: ' ||
        (SELECT d.TARIF || '/' || d.DAYA FROM BILL52.DIL_MAIN d WHERE d.IDPEL = m.IDPEL AND d.TARIF IN ('R1', 'R1T') AND d.DAYA IN (450, 900))
        WHEN EXISTS (SELECT * FROM BILL52.DIL_ALAMAT p WHERE p.NOIDENTITAS = m.NIK) AND 
        EXISTS (SELECT * FROM BILL52.DIL_MAIN d WHERE d.IDPEL = (SELECT p.IDPEL FROM BILL52.DIL_ALAMAT p WHERE p.NOIDENTITAS = m.NIK) AND d.TARIF IN ('R1', 'R1T') AND d.DAYA IN (450, 900)) AND
        NOT EXISTS (SELECT * FROM BILL52.MASTER_DTKS_KEMENSOS m1 WHERE m1.NIK = m.NIK) THEN
        'KONDISI 8: NIK HANYA ADA DI DIL DENGAN IDPEL: ' || (SELECT p.IDPEL FROM BILL52.DIL_ALAMAT p WHERE p.NOIDENTITAS = m.NIK) || 
        ' TARIF/DAYA: ' || (SELECT d.TARIF || '/' || d.DAYA FROM BILL52.DIL_MAIN d WHERE d.IDPEL = (SELECT p.IDPEL FROM BILL52.DIL_ALAMAT p WHERE p.NOIDENTITAS = m.NIK) AND d.TARIF IN ('R1', 'R1T') AND d.DAYA IN (450, 900)) ||
        ', TAPI TIDAK ADA DI MASTER DTKS KEMENSOS'
        WHEN m.IDPEL IS NULL AND m.NOAGENDA IS NULL AND m.TGLPEREMAJAAN IS NULL AND
        EXISTS (SELECT * FROM APLIKASI.TNP2KINDIVIDU i WHERE i.NIK = m.NIK) AND
        EXISTS (SELECT * FROM APLIKASI.TNP2KRUMAHTANGGA r WHERE r.KODERUMAHTANGGA = (SELECT i.KODERUMAHTANGGA FROM APLIKASI.TNP2KINDIVIDU i WHERE i.NIK = m.NIK) AND r.IDPEL IS NOT NULL AND
        EXISTS (SELECT * FROM BILL52.DIL_MAIN d WHERE d.IDPEL = r.IDPEL AND (d.TARIF IN ('R1', 'R1T') OR d.DAYA IN (450, 900)))) THEN
        'KONDISI 9: TIDAK MENDAPATKAN QUOTA SUBSIDI, SUBSIDI SUDAH DIGUNAKAN IDPEL: ' || 
        (SELECT r.IDPEL FROM APLIKASI.TNP2KRUMAHTANGGA r WHERE r.KODERUMAHTANGGA = (SELECT i.KODERUMAHTANGGA FROM APLIKASI.TNP2KINDIVIDU i WHERE i.NIK = m.NIK)) || 
        ' DENGAN TARIF/DAYA: ' || (SELECT d.TARIF || '/' || d.DAYA FROM BILL52.DIL_MAIN d WHERE d.IDPEL = (SELECT r.IDPEL FROM APLIKASI.TNP2KRUMAHTANGGA r WHERE r.KODERUMAHTANGGA = (SELECT i.KODERUMAHTANGGA FROM APLIKASI.TNP2KINDIVIDU i WHERE i.NIK = m.NIK)) AND d.TARIF IN ('R1', 'R1T') AND d.DAYA IN (450, 900))
        WHEN m.IDPEL IS NULL AND m.NOAGENDA IS NULL AND m.TGLPEREMAJAAN IS NULL AND
        EXISTS (SELECT * FROM APLIKASI.TNP2KINDIVIDU i WHERE i.NIK = m.NIK) AND
        EXISTS (SELECT * FROM APLIKASI.TNP2KRUMAHTANGGA r WHERE r.KODERUMAHTANGGA = (SELECT i.KODERUMAHTANGGA FROM APLIKASI.TNP2KINDIVIDU i WHERE i.NIK = m.NIK) AND r.IDPEL IS NOT NULL AND
        EXISTS (SELECT * FROM BILL52.DIL_MAIN d WHERE d.IDPEL = r.IDPEL AND (d.TARIF IN ('R1', 'R1T') OR d.DAYA IN (450, 900)))) AND
        EXISTS (SELECT * FROM BILL52.DIL_ALAMAT p WHERE p.IDPEL = (
        SELECT r.IDPEL FROM APLIKASI.TNP2KRUMAHTANGGA r WHERE r.KODERUMAHTANGGA = (
        SELECT i.KODERUMAHTANGGA FROM APLIKASI.TNP2KINDIVIDU i WHERE i.NIK = m.NIK
        )
        ) AND EXISTS (
        SELECT * FROM APLIKASI.TNP2KINDIVIDU i WHERE i.NIK = p.NOIDENTITAS
        )
        ) THEN
        'KONDISI *0: NIK: ' || m.NIK || ' KODERUMAHTANGGA: ' || (
        SELECT i.KODERUMAHTANGGA FROM APLIKASI.TNP2KINDIVIDU i WHERE i.NIK = m.NIK
        ) || ' BERBEDA DENGAN NIK YANG ADA DI DIL NIK: ' || (
        SELECT p.NOIDENTITAS FROM BILL52.DIL_ALAMAT p WHERE p.IDPEL = (
        SELECT r.IDPEL FROM APLIKASI.TNP2KRUMAHTANGGA r WHERE r.KODERUMAHTANGGA = (
        SELECT i.KODERUMAHTANGGA FROM APLIKASI.TNP2KINDIVIDU i WHERE i.NIK = m.NIK
        )
        )
        ) || ' KODERUMAHTANGGA: ' || (
        SELECT r2.KODERUMAHTANGGA FROM APLIKASI.TNP2KRUMAHTANGGA r2 WHERE r2.IDPEL = (
        SELECT p.IDPEL FROM BILL52.DIL_ALAMAT p WHERE p.IDPEL = (
        SELECT r.IDPEL FROM APLIKASI.TNP2KRUMAHTANGGA r WHERE r.KODERUMAHTANGGA = (
        SELECT i.KODERUMAHTANGGA FROM APLIKASI.TNP2KINDIVIDU i WHERE i.NIK = p.NOIDENTITAS
        )
        )
        )
        )
        WHEN m.IDPEL IS NULL AND m.NOAGENDA IS NULL AND m.TGLPEREMAJAAN IS NULL THEN 'KONDISI *: MENDAPATKAN QUOTA SUBSIDI'
        WHEN m.IDPEL IS NULL AND m.NOAGENDA IS NULL AND m.TGLPEREMAJAAN IS NULL AND
        EXISTS (SELECT * FROM APLIKASI.TNP2KINDIVIDU i WHERE i.NIK = m.NIK AND
        EXISTS (SELECT * FROM APLIKASI.TNP2KRUMAHTANGGA r WHERE r.KODERUMAHTANGGA = i.KODERUMAHTANGGA AND r.IDPEL IS NULL)) THEN 'KONDISI 3: MENDAPATKAN QUOTA SUBSIDI'
        ELSE 'KONDISI 7: TIDAK MENDAPATKAN QUOTA SUBSIDI, NIK TIDAK ADA DI MASTER DTKS KEMENSOS'
        END AS STATUS_SUBSIDI
        FROM 
        BILL52.MASTER_DTKS_KEMENSOS m
        WHERE 
        m.NIK = :NIK
        ),
        nik_check AS (
        SELECT 
        :NIK AS NIK,
        CASE 
        WHEN EXISTS (SELECT * FROM BILL52.MASTER_DTKS_KEMENSOS m WHERE m.NIK = :NIK) THEN 'ADA DI MASTER_DTKS_KEMENSOS'
        WHEN EXISTS (SELECT * FROM BILL52.DIL_ALAMAT p WHERE p.NOIDENTITAS = :NIK) AND
        EXISTS (SELECT * FROM APLIKASI.TNP2KINDIVIDU i WHERE i.NIK = :NIK) THEN 'NIK ADA DI BDT DAN DIL'
        WHEN EXISTS (SELECT * FROM BILL52.DIL_ALAMAT p WHERE p.NOIDENTITAS = :NIK) THEN 'NIK HANYA ADA DI DIL'
        WHEN EXISTS (SELECT * FROM APLIKASI.TNP2KINDIVIDU i WHERE i.NIK = :NIK) THEN 'NIK HANYA ADA DI BDT'
        ELSE 'KONDISI 7: NIK TIDAK ADA DI MASTER DTKS KEMENSOS, TIDAK MENDAPATKAN SUBSIDI'
        END AS STATUS_NIK
        FROM DUAL
        )
        SELECT 
        COALESCE(dtks.NIK, nc.NIK) AS NIK,
        COALESCE(dtks.STATUS_SUBSIDI, nc.STATUS_NIK) AS STATUS_SUBSIDI
        FROM 
        dtks
        RIGHT JOIN 
        nik_check nc ON dtks.NIK = nc.NIK
        """

        cur.execute(query_status, {"NIK": nik})
        row = cur.fetchone()
        if row:
            result_status = row[1]

        # ===== QUERY DETAIL NIK =====
        query_detail = """
        SELECT NOIDENTITAS,IDPEL,TARIF,DAYA,STATUS FROM 
    (Select NOIDENTITAS,IDPEL ,TARIF,DAYA,'DIL' STATUS FROM 
    (select a.noidentitas, a.idpel,b.nama,b.tarif,b.daya,c.TGLNYALA_PB 
        from bill52.dil_alamat a, BILL52.dil_main b, BILL52.dil_pdl c
        where a.idpel=b.idpel and b.idpel=c.idpel
        and b.Tarif in ('R1','R1T','R1MT')
        and b.daya in ('450','900'))
    UNION ALL
    Select NOIDENTITAS,'0' AS IDPEL,TARIF,DAYA, 'TRANS 101' STATUS 
        from bill52.trans_101 WHERE tglbatal is nulL
    UNION ALL
    Select NOIDENTITAS,IDPEL,TARIF,DAYA, 'TRANS_PDL' STATUS FROM 
        (select a.noagenda,b.idpel,a.noidentitas,a.tarif,a.daya 
        from bill52.trans_101 a, bill52.trans_pdl b
        where a.noagenda=b.noagenda
        and a.tglbatal is null
        and b.postingpdl<>'2')
    union all
    select nik as noidentitas, idpel,'' tarif, 000 AS DAYA ,'DTKS KEMENSOS' STATUS  
        from bill52.MASTER_DTKS_KEMENSOS 
    union all
    Select NOIDENTITAS,IDPEL ,'' TARIF,000 AS DAYA,'INFO BDT' STATUS FROM 
        (select a.nik AS NOIDENTITAS,b.idpel
         from APLIKASI.TNP2KINDIVIDU a,
              APLIKASI.TNP2KRUMAHTANGGA b
         where a.koderumahtangga=b.koderumahtangga)
    ) 
    WHERE noidentitas = :noidentitas
        """

        cur.execute(query_detail, {"noidentitas": nik})
        cols = [c[0] for c in cur.description]
        for r in cur.fetchall():
            detail_data.append(dict(zip(cols, r)))

        # ===== QUERY DETAIL BDT / RUMAH TANGGA =====
        query_bdt = """
        SELECT
            a.nik,
            a.koderumahtangga,
            a.namaindividu AS nama,
            b.provinsi,
            b.kabupatenkota AS kabupaten,
            b.kecamatan,
            b.kelurahan,
            b.alamat,
            b.idpel
                || ' '
                || (
                    SELECT x.tarif || ' ' || x.daya
                    FROM bill52.dil_main x
                    WHERE x.idpel = b.idpel
                )
                || ' ' AS idpel,
            b.status_listrik,
            b.koderumahtangga AS koderumahtangga_bdt,
            b.rid_rumahtangga
        FROM aplikasi.tnp2kindividu a
        JOIN aplikasi.tnp2krumahtangga b
            ON a.koderumahtangga = b.koderumahtangga
        WHERE a.nik = :nik
        """

        cur.execute(query_bdt, {"nik": nik})
        bdt_cols = [c[0] for c in cur.description]
        for r in cur.fetchall():
            bdt_data.append(dict(zip(bdt_cols, r)))

        cur.close()
        conn.close()

    return render_template(
        "cek_nik_result.html",
        nik=nik,
        status=result_status,
        data=detail_data,
        bdt_data=bdt_data,
    )
