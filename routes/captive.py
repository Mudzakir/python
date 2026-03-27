from flask import Blueprint, render_template, request, send_file
from db.oracle import get_connection
from db.postgres import get_pg_conn
from openpyxl import Workbook
from io import BytesIO


captive_bp = Blueprint("captive", __name__)

# =========================
# CONFIG
# =========================
SCHEMAS = [
    'sip3single',
    'sip3singlejateng',
    'sip3singlejabar',
    'sip3singlejaya',
    'sip3singlebali',
    'sip3singletimur',
    'sip3singletengah',
    'sip3singlebarat'
]


# =========================
# UTIL
# =========================
def build_union_query(blth, idpels):
    idpel_list = ",".join(f"'{i}'" for i in idpels)

    return " UNION ALL ".join(f"""
        SELECT *
        FROM {schema}.DPP a
        WHERE a.BLTH = '{blth}'
          AND a.IDPEL IN ({idpel_list})
    """ for schema in SCHEMAS)


PG_EV_PASCA_SQL = """
SELECT
  THBL,
  UNITUPI,
  NAMAUPI,
  UNITAP,
  NAMAAP,
  UNITUP,
  NAMAUP,
  IDPEL,
  NAMA,
  TARIFDAYA,
  TARIF_KWH,
  KWH_TOTAL,
  KWH_CSMS,
  ROUND(KWH_CSMS * TARIF_KWH, 2) AS RP_CMSS,
  RUPIAH_DISKON_EV,
  RP_NON_CSMS,
  RPTOTAL,
  RPTAG
FROM (
    SELECT
      a.thblrek AS thbl,
      a.unitupi,
      u1.nama AS namaupi,
      a.unitap,
      u2.nama AS namaap,
      a.unitup,
      u3.nama AS namaup,
      a.idpel,
      a.nama,
      concat_ws('/', a.tarif, a.daya) AS tarifdaya,
      COALESCE(b.trflwbp_reg, 0) + COALESCE(b.trflwbp_premium, 0) + COALESCE(b.trflwbp_btob, 0) AS tarif_kwh,
      a.pemkwh AS kwh_total,
      d.kwhdiskon AS kwh_csms,
      d.rpdiskon AS rp_cmss,
      COALESCE(d.rpdiskon, 0) AS rupiah_diskon_ev,
      a.rpptl - COALESCE(d.rpdiskon, 0) AS rp_non_csms,
      a.rpptl AS rptotal,
      a.rptag
    FROM otc.data_bill a
    JOIN otc.data_bill_energi b
      ON a.thblrek = b.thblrek
     AND a.idpel = b.idpel
    JOIN otc.master_diskon_ev d
      ON d.thbl = a.thblrek
     AND d.idpel = a.idpel
    LEFT JOIN bill52.unitupi u1 ON u1.unitupi = a.unitupi
    LEFT JOIN bill52.unitap u2 ON u2.unitap = a.unitap
    LEFT JOIN bill52.unitup u3 ON u3.unitup = a.unitup
    WHERE a.thblrek = %s
) x
"""


ORACLE_EV_JOIN_SQL = """
SELECT ROWNUM no, a.*
FROM (
    SELECT
           b.thbl,
           b.UNITUPI,
           b.NAMAUPI,
           b.UNITAP,
           b.NAMAAP,
           b.UNITUP,
           b.NAMAUP,
           b.IDPEL,
           b.NAMA,
           SUBSTR(b.tarifdaya, 1, INSTR(b.tarifdaya, '/') - 1) AS tarif,
           TO_NUMBER(REPLACE(SUBSTR(b.tarifdaya, INSTR(b.tarifdaya, '/') + 1), 'VA', '')) AS daya,
           b.TARIF_KWH,
           b.KWH_TOTAL,
           b.KWH_CSMS,
           b.RP_CMSS,
           b.RUPIAH_DISKON_EV,
           b.RP_NON_CSMS,
           b.RPTOTAL,
           b.RPTAG,
           c.DISCOUNT_WH_AP2T,
           c.REGULAR_WH_AP2T,
           c.TOTAL_WH_AP2T
    FROM sukmapriyo.billing_pascabayar_ev b
    LEFT JOIN (
        SELECT
               IDPEL,
               SUM(DISCOUNT_WH) / 1000 AS DISCOUNT_WH_AP2T,
               SUM(REGULAR_WH) / 1000 AS REGULAR_WH_AP2T,
               SUM(TOTAL_WH) / 1000 AS TOTAL_WH_AP2T
        FROM mdarajatunmudzakir.pemakaian_csms
        GROUP BY IDPEL
    ) c
      ON b.IDPEL = c.IDPEL
    WHERE b.thbl = :thbl
    ORDER BY b.unitup ASC
) a
"""


def _fetch_postgres_ev_pasca(thbl):
    conn_pg = get_pg_conn()
    cur_pg = conn_pg.cursor()
    try:
        cur_pg.execute(PG_EV_PASCA_SQL, (thbl,))
        rows = cur_pg.fetchall()
        columns = [d[0].upper() for d in cur_pg.description]
        return columns, rows
    finally:
        cur_pg.close()
        conn_pg.close()


def _insert_to_oracle_staging(thbl, columns, rows):
    if not rows:
        return 0

    conn_oracle = get_connection()
    cur_oracle = conn_oracle.cursor()
    try:
        cur_oracle.execute(
            """
            SELECT column_name
            FROM all_tab_columns
            WHERE owner = 'MDARAJATUNMUDZAKIR'
              AND table_name = 'DATA_PASCA_POSTGRE'
            ORDER BY column_id
            """
        )
        oracle_cols = {r[0] for r in cur_oracle.fetchall()}
        insert_cols = [c for c in columns if c in oracle_cols]

        if not insert_cols:
            raise ValueError("Kolom insert tidak ditemukan di table DATA_PASCA_POSTGRE")

        col_index = {c: i for i, c in enumerate(columns)}
        payload = [
            tuple(row[col_index[c]] for c in insert_cols)
            for row in rows
        ]

        cur_oracle.execute(
            "DELETE FROM mdarajatunmudzakir.data_pasca_postgre WHERE thbl = :thbl",
            thbl=thbl
        )

        placeholders = ", ".join(f":{i + 1}" for i in range(len(insert_cols)))
        insert_sql = f"""
        INSERT INTO mdarajatunmudzakir.data_pasca_postgre ({", ".join(insert_cols)})
        VALUES ({placeholders})
        """
        cur_oracle.executemany(insert_sql, payload)
        conn_oracle.commit()
        return len(payload)
    except Exception:
        conn_oracle.rollback()
        raise
    finally:
        cur_oracle.close()
        conn_oracle.close()


def _fetch_oracle_ev_join(thbl):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(ORACLE_EV_JOIN_SQL, thbl=thbl)
        rows = cur.fetchall()
        cols = [d[0] for d in cur.description]
        return cols, rows
    finally:
        cur.close()
        conn.close()


# =========================
# ROUTE: CAPTIVE ACQUISITION
# =========================
@captive_bp.route("/captive_acquisition", methods=["GET", "POST"])
def captive_acquisition():
    results = []

    if request.method == "POST":
        blth = request.form.get("blth")
        idpels = [
            i.strip()
            for i in request.form.get("idpel", "").splitlines()
            if i.strip()
        ]

        if blth and idpels:
            union_sql = build_union_query(blth, idpels)

            sql = f"""
            SELECT
                substr(sukmapriyo.f_ambilkodeup(a.IDPEL), 1, 2) KDUPI,
                sukmapriyo.f_ambilnamaupi_lap(a.UNITUP) NAMA_UPI,
                sukmapriyo.f_ambilkodeap(a.UNITUP) KDAP,
                sukmapriyo.f_ambilnamaap(a.UNITUP) NAMA_AP,
                a.UNITUP KDUP,
                sukmapriyo.f_ambilnamaup(a.UNITUP) NAMAUP,
                sukmapriyo.F_ALAMAT(a.IDPEL) ALAMAT,
                a.IDPEL,
                a.BLTH,
                a.NAMA,
                a.TARIP,
                a.DAYA,
                a.KOGOL,
                a.TGLBACA,
                (a.SLALWBP/1000000) SLALWBP,
                (a.SAHLWBP/1000000) SAHLWBP,
                (a.SLAWBP/1000000) SLAWBP,
                (a.SAHWBP/1000000) SAHWBP,
                (a.SLAKVARH/1000000) SLAKVARH,
                (a.SAHKVARH/1000000) SAHKVARH,
                a.FAKM,
                a.FAKMKVARH,
                a.FAKMKVAMAX,
                a.KWHLWBP,
                a.KWHWBP,
                a.BLOK3,
                a.PEMKWH,
                a.KWHKVARH,
                a.KELBKVARH,
                a.RPLWBP,
                a.RPWBP,
                a.RPBLOK3,
                a.RPKVARH,
                a.RPBEBAN,
                a.RPTTLB,
                a.RPPTL,
                a.RPTB,
                a.RPPPN,
                a.RPBPJU,
                a.RPTRAFO,
                sukmapriyo.F$DIL_SEWATRAFO(a.unitup, a.idpel, a.BLTH) RPSEWATRAFO,
                a.RPSEWAKAP,
                sukmapriyo.F_UAP(a.idpel, a.BLTH) RPUAP,
                sukmapriyo.f_rec(a.unitup, a.idpel, a.BLTH) RPREC,
                a.KDANGSA,
                a.RPANGSA,
                a.KDANGSB,
                a.RPANGSB,
                a.KDANGSC,
                a.RPANGSC,
                a.RPMAT,
                a.RPPLN,
                a.RPTAG,
                a.RPPRODUKSI,
                a.RPSUBSIDI,
                a.RPREDUKSI,
                a.RPINSENTIF,
                a.RPDISINSENTIF,
                a.RPPPN_BPTRAFO,
                a.RPPPN_SEWATRAFO,
                a.RPPPN_OPSPARAREL,
                a.RPPPN_SEWAKAP,
                a.RPPPN_REC,
                a.RPPPN_LAIN
            FROM (
                {union_sql}
            ) a
            ORDER BY a.IDPEL, a.BLTH DESC
            """

            conn = get_connection()
            cur = conn.cursor()
            cur.execute(sql)

            cols = [c[0] for c in cur.description]
            results = [dict(zip(cols, row)) for row in cur.fetchall()]

            cur.close()
            conn.close()

    return render_template("captive_acquisition.html", results=results)


# =========================
# ROUTE: EV PASCA BAYAR
# =========================
@captive_bp.route("/evpasca", methods=["GET", "POST"])
def evpasca():
    pg_data = []
    final_data = []
    thbl = None
    total_pg = 0
    total_final = 0
    error = None
    success = None
    stage = None

    if request.method == "POST":
        thbl = (request.form.get("thbl") or "").strip()
        action = (request.form.get("action") or "check").strip().lower()

        if thbl:
            try:
                pg_columns, pg_rows = _fetch_postgres_ev_pasca(thbl)
                total_pg = len(pg_rows)
                pg_data = pg_rows[:1000]
                stage = "checked"

                if action == "insert":
                    inserted = _insert_to_oracle_staging(thbl, pg_columns, pg_rows)
                    _, final_rows = _fetch_oracle_ev_join(thbl)
                    final_data = final_rows
                    total_final = len(final_rows)
                    stage = "inserted"
                    success = f"Insert ke Oracle sukses: {inserted} baris ke MDARAJATUNMUDZAKIR.DATA_PASCA_POSTGRE."
            except Exception as e:
                error = str(e)
        else:
            error = "THBL wajib diisi."

    return render_template(
        "ev/evpasca.html",
        pg_data=pg_data,
        final_data=final_data,
        thbl=thbl,
        total_pg=total_pg,
        total_final=total_final,
        error=error,
        success=success,
        stage=stage
    )
# =========================
# ROUTE: EXPORT EV PASCA
# =========================
@captive_bp.route("/evpasca/export")
def evpasca_export():

    thbl = request.args.get("thbl")
    if not thbl:
        return "THBL tidak ditemukan", 400

    _, rows = _fetch_oracle_ev_join(thbl)

    # ===== BUAT EXCEL =====
    wb = Workbook()
    ws = wb.active
    ws.title = "EV Pascabayar"

    headers = [
        "NO", "THBL", "UNITUPI", "NAMAUPI", "UNITAP", "NAMAAP",
        "UNITUP", "NAMAUP", "IDPEL", "NAMA", "TARIF", "DAYA",
        "TARIF_KWH", "KWH_TOTAL", "KWH_CSMS", "RP_CMSS",
        "RUPIAH_DISKON_EV", "RP_NON_CSMS", "RPTOTAL", "RPTAG",
        "DISCOUNT_WH_AP2T", "REGULAR_WH_AP2T", "TOTAL_WH_AP2T"
    ]
    ws.append(headers)

    for row in rows:
        ws.append(list(row))

    output = BytesIO()
    wb.save(output)
    output.seek(0)

    return send_file(
        output,
        as_attachment=True,
        download_name=f"Data_Billing_EV_PASCABAYAR_{thbl}.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
# =========================
# ROUTE: EV PRABAYAR
# =========================
@captive_bp.route("/evprabayar", methods=["GET", "POST"])
def evprabayar():

    data = []
    thbl = None
    total = 0

    if request.method == "POST":
        thbl = request.form.get("thbl")

        if thbl:
            conn = get_connection()
            cur = conn.cursor()

            # 🔹 hitung total (cepat)
            cur.execute(
                "SELECT COUNT(*) FROM sukmapriyo.billing_prabayar_ev WHERE thbl = :thbl",
                thbl=thbl
            )
            total = cur.fetchone()[0]

            # 🔹 ambil sample data (tanpa limit SQL)
            sql = """
            SELECT
                UNITUPI, NAMAUPI, UNITAP, NAMAAP,
                UNITUP, NAMAUP, IDPEL, NOAGENDA, NAMA,
                SUBSTR(tarifdaya, 1, INSTR(tarifdaya, '/') - 1) AS TARIF,
                TO_NUMBER(REPLACE(SUBSTR(tarifdaya, INSTR(tarifdaya, '/') + 1),'VA','')) AS DAYA,
                TARIF_KWH, KWH_CSMS, RPTOKEN, KWH_TOKEN,
                TOKEN
            FROM sukmapriyo.billing_prabayar_ev
            WHERE thbl = :thbl
            ORDER BY unitup
            """

            cur.arraysize = 1000
            cur.execute(sql, thbl=thbl)
            data = cur.fetchmany(1000)   # 👈 hanya preview

            cur.close()
            conn.close()

    return render_template(
        "ev/evprabayar.html",
        data=data,
        total=total,
        thbl=thbl
    )

# =========================
# ROUTE: EXPORT EV PRABAYAR
# =========================
@captive_bp.route("/evprabayar/export")
def evprabayar_export():

    thbl = request.args.get("thbl")
    if not thbl:
        return "THBL tidak ditemukan", 400

    sql = """
    SELECT
    UNITUPI,
    NAMAUPI,
    UNITAP,
    NAMAAP,
    UNITUP,
    NAMAUP,
    IDPEL,
    NOAGENDA,
    NAMA,
    SUBSTR(tarifdaya, 1, INSTR(tarifdaya, '/') - 1) AS TARIF,
    TO_NUMBER(REPLACE(SUBSTR(tarifdaya, INSTR(tarifdaya, '/') + 1), 'VA', '')) AS DAYA,
    TARIF_KWH,
    KWH_CSMS,
    RPTOKEN,
    KWH_TOKEN,
    TOKEN
    FROM sukmapriyo.billing_prabayar_ev
    WHERE thbl = :thbl
    """

    conn = get_connection()
    cur = conn.cursor()
    cur.arraysize = 10000   # 🚀 lebih besar = lebih cepat
    cur.execute(sql, thbl=thbl)

    columns = [c[0] for c in cur.description]

    import pandas as pd
    from io import BytesIO

    output = BytesIO()

    with pd.ExcelWriter(
    output,
    engine="xlsxwriter"
    ) as writer:


        start_row = 0
        first = True

        while True:
            rows = cur.fetchmany(10000)
            if not rows:
                break

            df = pd.DataFrame.from_records(rows, columns=columns)

            df.to_excel(
                writer,
                sheet_name="EV Prabayar",
                startrow=start_row,
                index=False,
                header=first
            )

            start_row += len(df) + (1 if first else 0)
            first = False

    cur.close()
    conn.close()

    output.seek(0)

    return send_file(
        output,
        as_attachment=True,
        download_name=f"Data_Billing_EV_PRABAYAR_{thbl}.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

# =========================
# ROUTE: EV DATA (PREVIEW)
# =========================
@captive_bp.route("/evdata", methods=["GET", "POST"])
def evdata():

    data = []
    thbl = None
    total = 0

    if request.method == "POST":
        thbl = request.form.get("thbl")

        if thbl:
            conn = get_connection()
            cur = conn.cursor()

            # 🔹 TOTAL DATA (FULL COUNT – CEPAT)
            cur.execute(
                "SELECT COUNT(*) FROM sukmapriyo.pelanggan_ev WHERE thbl = :thbl",
                thbl=thbl
            )
            total = cur.fetchone()[0]

            # 🔹 PREVIEW DATA (AMBIL AWAL SAJA, TANPA ORDER)
            sql = """
            SELECT
                IDPEL, UNITUPI, UNITAP, UNITUP, TARIF, DAYA, KDPT,
                NAMA_PELANGGAN, ALAMAT_PELANGGAN,
                NAMA_PEMOHON, ALAMAT_PEMOHON,
                NAMA_ORGANISASI, JABATAN_PEMOHON,
                NOHP_PEMOHON, EMAIL_PEMOHON,
                TGLENTRI, PTGENTRI, TGLEDIT, PTGEDIT,
                PTGBATAL, STATUS_PROGRAM,
                LAYANAN,
                NULL AS KETERANGAN
            FROM sukmapriyo.pelanggan_ev
            WHERE thbl = :thbl
            """

            cur.arraysize = 1000
            cur.execute(sql, thbl=thbl)

            data = cur.fetchmany(1000)  # 👈 sama persis evprabayar

            cur.close()
            conn.close()

    return render_template(
        "ev/evdata.html",
        data=data,
        total=total,
        thbl=thbl
    )


# =========================
# ROUTE: EXPORT EV DATA
# =========================
@captive_bp.route("/evdata/export")
def evdata_export():

    thbl = request.args.get("thbl")
    if not thbl:
        return "THBL tidak ditemukan", 400

    sql = """
    SELECT
        IDPEL, UNITUPI, UNITAP, UNITUP, TARIF, DAYA, KDPT,
        NAMA_PELANGGAN, ALAMAT_PELANGGAN,
        NAMA_PEMOHON, ALAMAT_PEMOHON,
        NAMA_ORGANISASI, JABATAN_PEMOHON,
        NOHP_PEMOHON, EMAIL_PEMOHON,
        TGLENTRI, PTGENTRI, TGLEDIT, PTGEDIT,
        PTGBATAL, STATUS_PROGRAM,
        LAYANAN,
        NULL AS KETERANGAN
    FROM sukmapriyo.pelanggan_ev
    WHERE thbl = :thbl
    ORDER BY tglentri ASC
    """

    conn = get_connection()
    cur = conn.cursor()
    cur.arraysize = 10000
    cur.execute(sql, thbl=thbl)

    columns = [c[0] for c in cur.description]

    import pandas as pd
    from io import BytesIO

    output = BytesIO()

    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        start_row = 0
        first = True

        while True:
            rows = cur.fetchmany(10000)
            if not rows:
                break

            df = pd.DataFrame.from_records(rows, columns=columns)

            df.to_excel(
                writer,
                sheet_name="EV Data",
                startrow=start_row,
                index=False,
                header=first
            )

            start_row += len(df)
            first = False

    cur.close()
    conn.close()
    output.seek(0)

    return send_file(
        output,
        as_attachment=True,
        download_name=f"Data_Pelanggan_EV_SD_{thbl}.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )





