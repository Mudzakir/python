# ================= MAIN APP =================
from flask import Flask, render_template, request, send_file, after_this_request
from openpyxl.drawing.image import Image
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
import io
import os
import zipfile

from db.oracle import get_connection
from db.oracle import close_all_oracle_connections
from db.postgres import close_all_pg_connections
from routes.captive import captive_bp
from routes.cek_nik import cek_nik_bp
from routes.fso import fso
from routes.historical import historical
from routes.pnj import pnj_bp
from routes.ceknomet import ceknomet
from routes.search_idpel import simulasi
from jadwal import jadwal
from routes.cek_tglbaca import kompen_sblm_pdl
from routes.cek_idpel_bermohon import idpel_bermohon
from routes.compare_kolom import compare_bp
from routes.insert_stagging_postgre import insert_stagging_postgre_bp
from routes.insert_stagging_oracle import insert_stagging_oracle_bp
from routes.simulasi_csms import simulasi_csms_bp, simulasi_csms as run_simulasi_csms
from routes.monitoring_pg import monitoring_pg
from routes.simulasi_mutasi import simulasi_mutasi_bp, simulasi_mutasi as run_simulasi_mutasi
from routes.cek_blocking_token import cek_blocking_token_bp
from routes.cek_user import cek_user_bp
from routes.cek_pengembalian_kwh import cek_pengembalian_kwh_bp
from routes.plts_atap import plts_atap_bp
from routes.simulasi_plts_rm import simulasi_plts_rm_bp, simulasi_plts_rm as run_simulasi_plts_rm
from routes.simulasi_plts_gamet import simulasi_plts_gamet_bp, simulasi_plts_gamet as run_simulasi_plts_gamet
from routes.simulasi_plts_reg import simulasi_plts_reg_bp, simulasi_plts_reg as run_simulasi_plts_reg
from routes.simulasi_plts_pd import simulasi_plts_pd_bp, simulasi_plts_pd as run_simulasi_plts_pd
from routes.simulasi_plts_ev import simulasi_plts_ev_bp, simulasi_plts_ev as run_simulasi_plts_ev
from routes.simulasi_postgre_rm import simulasi_postgre_rm_bp, simulasi_postgre_rm as run_simulasi_postgre_rm
from routes.postgre_csms import simulasi_postgre_csms_bp, simulasi_postgre_csms as run_simulasi_postgre_csms
from routes.rekap import rekap
from routes.auth import auth
from routes.monitoring_taglis import monitoring_taglis_bp
from routes.gagal_pdl import gagal_pdl
from routes.monitoring_penjualan import monitoring_penjualan_bp

# ================= INIT APP =================
app = Flask(__name__)
app.config['SECRET_KEY'] = "mdm_super_secret_2026"

# ================= REGISTER BLUEPRINT =================
app.register_blueprint(captive_bp)
app.register_blueprint(cek_nik_bp)
app.register_blueprint(fso)
app.register_blueprint(historical)
app.register_blueprint(pnj_bp)
app.register_blueprint(ceknomet)
app.register_blueprint(simulasi)
app.register_blueprint(jadwal)
app.register_blueprint(kompen_sblm_pdl)
app.register_blueprint(idpel_bermohon)
app.register_blueprint(compare_bp)
app.register_blueprint(insert_stagging_postgre_bp)
app.register_blueprint(insert_stagging_oracle_bp)
app.register_blueprint(simulasi_csms_bp)
app.register_blueprint(monitoring_pg)
app.register_blueprint(simulasi_mutasi_bp)
app.register_blueprint(cek_blocking_token_bp)
app.register_blueprint(cek_user_bp)
app.register_blueprint(cek_pengembalian_kwh_bp)
app.register_blueprint(plts_atap_bp)
app.register_blueprint(simulasi_plts_rm_bp)
app.register_blueprint(simulasi_plts_gamet_bp)
app.register_blueprint(simulasi_plts_reg_bp)
app.register_blueprint(simulasi_plts_pd_bp)
app.register_blueprint(simulasi_plts_ev_bp)
app.register_blueprint(simulasi_postgre_rm_bp)
app.register_blueprint(simulasi_postgre_csms_bp)
app.register_blueprint(rekap)
app.register_blueprint(auth)
app.register_blueprint(monitoring_taglis_bp)
app.register_blueprint(gagal_pdl)
app.register_blueprint(monitoring_penjualan_bp)



# ================= EXCEL WRITER =================
def isi_sheet1(template_path, output_path, data_row, target_row):
    # JIKA FILE SUDAH ADA → LANJUTKAN
    if os.path.exists(output_path):
        wb = load_workbook(output_path)
    else:
        wb = load_workbook(template_path)

    ws = wb["Sheet1"]
    start_col = 2  # kolom B

    for i, val in enumerate(data_row):
        ws[f"{get_column_letter(start_col + i)}{target_row}"] = val

    wb.save(output_path)

# =====================================================
# HOME / DASHBOARD
# =====================================================
@app.route("/", methods=["GET"])
def home():
    return render_template("home.html")


@app.route("/__mdm_ping", methods=["GET"])
def mdm_ping():
    return "MDM_APP_OK", 200


@app.route("/insert-stagging-oracle", methods=["GET"])
@app.route("/insert-stagging-oracle/", methods=["GET"])
@app.route("/insert-staging-oracle", methods=["GET"])
@app.route("/insert-staging-oracle/", methods=["GET"])
@app.route("/insert-stagging-postgre/oracle", methods=["GET"])
@app.route("/insert-stagging-postgre/oracle/", methods=["GET"])
def insert_stagging_oracle_compat():
    # Fallback route agar menu tetap berfungsi meski blueprint belum termuat di proses lama.
    from routes.insert_stagging_oracle import index as oracle_insert_index
    return oracle_insert_index()


@app.route("/insert-stagging-oracle/process-stream", methods=["POST"])
@app.route("/insert-staging-oracle/process-stream", methods=["POST"])
@app.route("/insert-stagging-postgre/oracle/process-stream", methods=["POST"])
def insert_stagging_oracle_process_stream_compat():
    # Fallback route untuk stream proses insert Oracle.
    from routes.insert_stagging_oracle import process_stream as oracle_insert_process_stream
    return oracle_insert_process_stream()

#=======================================================
# LOGIN SESSION & IDLE TIMEOUT
#=======================================================
from flask import session, redirect, url_for, request
from datetime import datetime, timedelta, timezone

IDLE_TIMEOUT = timedelta(minutes=30)

@app.before_request
def check_login():

    allowed_routes = ['auth.login', 'auth.logout', 'static']

    if request.endpoint is None:
        return

    if request.endpoint.startswith('static'):
        return

    if request.endpoint in allowed_routes:
        return

    # ================= BELUM LOGIN =================
    if 'user' not in session:
        return redirect(url_for('auth.login'))

    # ================= IDLE TIMEOUT =================
    last_activity = session.get('last_activity')
    remember = session.get('remember', False)

    if last_activity:
        last_activity = datetime.fromisoformat(last_activity)

        # ⛔ Auto logout HANYA jika TIDAK remember
        if not remember:
            if datetime.now(timezone.utc) - last_activity > IDLE_TIMEOUT:
                session.clear()
                return redirect(url_for('auth.login'))

    # ================= UPDATE ACTIVITY =================
    session['last_activity'] = datetime.now(timezone.utc).isoformat()
# ================= GLOBAL USER SESSION =================
from flask import session

@app.context_processor
def inject_user():
    return dict(
        current_user=session.get('user'),
        current_nama=session.get('nama'),
    )

@app.after_request
def add_header(response):
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


@app.teardown_request
def close_db_sessions(_exc):
    # Pastikan semua koneksi DB ditutup walau request error.
    close_all_oracle_connections()
    close_all_pg_connections()

# ================= ROUTE UTAMA =================
@app.route("/simulasi", methods=["GET", "POST"])
def simulasi():
    BILL_TABLES = [
        "EMULSION.BILL51",
        "EMULSION.BILL52",
        "EMULSION.BILL53",
        "EMULSION.BILL54",
        "EMULSION.BILLAP2T"
    ]

    results = []
    not_found = []
    error = None

    if request.method == "POST":
        jenis_simulasi = (request.form.get("jenis") or "reguler").strip().lower()
        if jenis_simulasi == "mutasi":
            return run_simulasi_mutasi()
        if jenis_simulasi == "csms":
            return run_simulasi_csms()
        if jenis_simulasi == "plts_rm":
            return run_simulasi_plts_rm()
        if jenis_simulasi == "plts_gamet":
            return run_simulasi_plts_gamet()
        if jenis_simulasi == "plts_reg":
            return run_simulasi_plts_reg()
        if jenis_simulasi == "plts_pd":
            return run_simulasi_plts_pd()
        if jenis_simulasi == "plts_ev":
            return run_simulasi_plts_ev()
        if jenis_simulasi == "postgre_rm":
            return run_simulasi_postgre_rm()
        if jenis_simulasi == "postgre_csms":
            return run_simulasi_postgre_csms()

        bulan = request.form.get("bulan")   # YYYYMM
        idpel_text = request.form.get("idpel")

        if not bulan or not bulan.isdigit() or len(bulan) != 6:
            error = "Periode tidak valid (format YYYYMM)"
            return render_template(
                "simulasi.html",
                results=results,
                not_found=not_found,
                error=error,
                show_popup=False,
                selected_jenis="reguler",
                download_endpoint="download",
            )

        tahun = bulan[:4]
        bln = bulan[4:]
        partition = f"THBL_{tahun}_{bln}"
        thblrek = f"{tahun}{bln}"

        idpel_list = [x.strip() for x in idpel_text.splitlines() if x.strip()]

        conn = get_connection()
        cur = conn.cursor()

        os.makedirs("output", exist_ok=True)
        template = "REGULER_TEMPLATE_FILE.xlsx"

        for idpel in idpel_list:
            row_nf = None
            table_used = None

            # ===== 1. CARI NAMA FILE (ALL SKEMA) =====
            for table in BILL_TABLES:
                sql_nama_file = f"""
                SELECT 'REGULER_'
                       || a.tarif
                       || '_'
                       || a.daya
                       || '_'
                       || a.idpel
                       || '_'
                       || a.thblrek
                FROM {table} PARTITION ({partition}) a
                WHERE a.idpel = :idpel
                """
                cur.execute(sql_nama_file, idpel=idpel)
                row_nf = cur.fetchone()
                if row_nf:
                    table_used = table
                    break

            if not row_nf:
                not_found.append(idpel)
                continue

            nama_file = row_nf[0] + ".xlsx"
            output_path = os.path.join("output", nama_file)

            # ===== 2. QUERY UTAMA → ROW 2 =====
            sql_main_bill = f"""
            SELECT IDPEL,
            THBLREK,UNITUPI,UNITAP,
            UNITUP,TARIF,KDPT,
            KDPT_2,DAYA,FAKNPREMIUM,
            DAYAR312,KOGOL,SUBKOGOL,
            PEMDA,KDPPJ,KDINKASO,
            KDKLP,KDIND,KDAM,
            KDKVAMAKS,MAX_DEMAND,
            FRT,FJN,KDBPT,
            DAYABPT,KDDAYABPT,JNSMUT,
            THBLMUT,KDMUT,TGLNYALA,
            TGLRUBAH,KDPEMBMETER,FAKM,
            FAKMKVARH,FAKMKVAM,FILLER_STAND,
            TGLBACALALU,TGLBACAAKHIR,
            SLALWBP,SAHLWBP,SLAWBP,
            SAHWBP,SLAKVARH,SAHKVARH,
            SAHKVAMAKS,DAYAMAKS,
            SAHKVAMAX_WBP,DAYAMAX_WBP,
            FILLER_KWH,KWHLWBP,KWHWBP,
            BLOK3,PEMKWH,PEMKVARH,
            KELBKVARH,JAMNYALA,FILLER_RP,
            RPLWBP,RPWBP,RPBLOK3,
            RPKVARH,RPBEBAN,RPPTL,
            RPTB,RPPPN,RPBPJU,RPBPTRAFO,
            RPSEWATRAFO,RPSEWAKAP,KDANGSA,
            RPANGSA,LAMAANGSA,THBLANGS1A,
            ANGSKEA,KDANGSB,RPANGSB,
            LAMAANGSB,THBLANGS1B,ANGSKEB,
            KDANGSC,RPANGSC,LAMAANGSC,
            THBLANGS1C,ANGSKEC,RPMAT,
            RPPLN,RPTAG,RPPRODUKSI,RPSUBSIDI,
            RPTDLLAMA,RPTDLBARU,RPSELISIH,
            RPREDUKSI,RPBK1,RPBK2,RPBK3,
            NOREK,RPREK_BRUTO,RPREK_NETTO,
            RPTAG_BRUTO,RPTAG_NETTO,
            RPJBST,RPKOMPENSASI,RPDISKON_PREMIUM,
            RPDISKON,FLAGDISKON,PROSENDISKON,
            KDDISKON,JNSDISKON,RPINVOICE,
            KDINVOICE,STATUSEMIN,FRAKSIBPTRAFO,
            TRFBPTRAFO,TRFSEWAKAP,FILLER_ADD,
            FILLER_ADD1,FILLER_ADD2,FILLER_ADD3,
            FILLER_ADD4,FILLER_ADD5,FILLER_ADD6,
            FILLER_ADD7,FILLER_ADD8,FILLER_ADD9,
            SLALWBP_PASANG,SAHLWBP_CABUT,SLAWBP_PASANG,
            SAHWBP_CABUT,SLAKVARH_PASANG,SAHKVARH_CABUT,
            SAHKVAMAKS_CABUT,DAYAMAKS_CABUT,DAYAJBST,
            KDBEDAJBST,JUMLAH_PADAM,FILLER_USER,
            TGLINISIALISASI,TGLCATAT,TGLHITUNG,
            TGLSAH,INITBY,CATATBY,HITUNGBY,
            SAHBY,FILLER_PROSES,PECAHAN,MSG,
            BATCH,POSTINGBILLING,KDPROSES,KDPROSESKLP,
            TGLJTTEMPO,TGLBAYAR_AWAL,TGLBAYAR_AKHIR,
            DLPD,RPPTLPLUS,RPPTLMINUS,PROSENPPJ,
            TGL_KARGO,SLALWBP1,SAHLWBP1,SLALWBP2,
            SAHLWBP2,WBPRATA_INS,LWBP1RATA_INS,
            TIPESKEMA,SKEMA_4,SAHLWBP1_CABUT,
            SLALWBP1_PASANG,SAHLWBP2_CABUT,
            SLALWBP2_PASANG,JMLPADAM,JMLPADAM_LM,
            KWH_WBP_PADAM_HARI,KWH_WBP_PADAM_HARI_LM,
            RPPPJPTL,RPPPJANGSA,RPPPJANGSB,
            RPPPJANGSC,TARIF_LM_PINDAH_TRF,
            DAYA_LM_PINDAH_TRF,KDPT_LAMA_PINDAH_TRF,
            DLPD_LM,DLPD_FKM,DLPD_KVARH,DLPD_3BLN,
            DLPD_JNSMUTASI,DLPD_TGLBACA,ALASAN_KOREKSI,
            RPPPN_SEWATRAFO,RPPPN_BPTRAFO,RPPPN_OPSPARAREL,
            RPPPN_SEWAKAP,RPPPN_LAIN,PEMKWH_LWBP1,
            PEMKWH_LWBP2,RPTAG_MAT
            FROM {table_used} PARTITION ({partition})
            WHERE IDPEL = :idpel
            """
            cur.execute(sql_main_bill, idpel=idpel)
            row_main = cur.fetchone()
            if row_main:
                isi_sheet1(template, output_path, row_main, target_row=2)

            # ===== 3. QUERY DIL → ROW 5 =====
            sql_dil = f"""
            SELECT IDPEL,THBLREK,FILLER_DIL,
                   RPSEWATRAFO,KDSEWAKAP,
                   FLAGSEWAKAP,FARADKAP,
                   RPSEWAKAP,KDANGSA,RPANGSA,
                   LAMAANGSA,THBLANGS1A,ANGSKEA,
                   KDANGSB,RPANGSB,LAMAANGSB,
                   THBLANGS1B,ANGSKEB,KDANGSC,
                   RPANGSC,LAMAANGSC,THBLANGS1C,
                   ANGSKEC,FILLER_LM,TARIF_LM,
                   KDPT_LM,KDPT_2_LM,DAYA_LM,
                   DAYAR312_LM,KOGOL_LM,SUBKOGOL_LM,
                   FAKNPREMIUM_LM,KDAM_LM,
                   FRT_LM,FJN_LM,KDIND_LM,
                   MAX_DEMAND_LM,KDKVAMAKS_LM,
                   SAHKVAMAX_WBP_LM,DAYAMAX_WBP_LM,
                   FAKM_LM,FAKMKVARH_LM,
                   FAKMKVAM_LM,KDPEMBMETER_LM,
                   DAYAJBST_LM,KDBEDAJBST_LM,
                   NAMA,NOPEL,KDDK,KDBACAMETER,
                   KDREKG,COPYREK,KDMETERAI
            FROM {table_used}_DIL PARTITION ({partition})
            WHERE IDPEL = :idpel
            """
            cur.execute(sql_dil, idpel=idpel)
            row_dil = cur.fetchone()
            if row_dil:
                isi_sheet1(template, output_path, row_dil, target_row=5)

            # ===== 4. QUERY TARIF → ROW 17 =====
            sql_tarif = f"""
            WITH
    DIL
    AS
        (SELECT IDPEL,
                TARIF,
                DAYA,
                KDPT,
                CASE
                    WHEN SUBSTR (TGLBACAAKHIR, 7, 2) = '01'
                    THEN
                        TO_CHAR (
                            ADD_MONTHS (
                                TO_DATE (SUBSTR (TGLBACAAKHIR, 1, 6),
                                         'YYYYMM'),
                                -1),
                            'YYYYMM')
                    ELSE
                        SUBSTR (TGLBACAAKHIR, 1, 6)
                END    AS BACA_AKHIR
           FROM (SELECT A.IDPEL,
                        A.THBLREK,
                        A.TARIF,
                        A.DAYA,
                        A.KDPT,
                        A.KDPT_2,
                        CASE
                            WHEN     A.THBLMUT = A.THBLREK
                                 AND (   LOWER (TRIM (A.JNSMUT)) LIKE '%d%'
                                      OR LOWER (TRIM (A.JNSMUT)) LIKE '%e%'
                                      OR LOWER (TRIM (A.JNSMUT)) LIKE '%j%')
                            THEN
                                2
                            ELSE
                                0
                        END    AS PECAHAN,
                        A.TGLBACALALU,
                        A.TGLBACAAKHIR,
                        A.TGLRUBAH
                   FROM {table_used} PARTITION ({partition}) A
                  WHERE     A.THBLREK = :thblrek
                        AND A.POSTINGBILLING IN ('2', '3')
                        AND A.IDPEL = :idpel))
-- Main query combining data from DIL and other tables
SELECT *
  FROM (SELECT TARIF.PEMBTRF,
               TARIF.DAYA_MIN,
               TARIF.DAYA_MAX,
               TARIF.BBEBAN,
               TARIF.BPAKAI1,
               TARIF.BPAKAI2,
               TARIF.BPAKAI3,
               TARIF.BKVAR,
               TARIF.JNSBATAS,
               TARIF.BTSBLOK1,
               TARIF.BTSBLOK2,
               TARIF.KETERANGAN,
               TARIF.FAKTORK_VALUE,
               TARIF.FAKTORP_VALUE,
               TARIF.STATUSEMIN,
               TARIF.STATUSSUBSIDI,
               TARIF.STATUSDMP,
               TARIF.THBL_AWAL,
               TARIF.TARIF,
               TARIF.KDPT,
               TARIF.THBL_AKHIR,
               TARIF.BLOK,
               TARIF.EMIN,
               TARIF.JNSBATASEMIN
          FROM EMULSION.BILL54_TARIF_TDL2010  TARIF
               INNER JOIN DIL ON TARIF.TARIF = DIL.TARIF
         WHERE     NVL (TRIM (DIL.KDPT), 0) = NVL (TRIM (TARIF.KDPT), 0)
               AND DIL.DAYA BETWEEN TARIF.DAYA_MIN AND TARIF.DAYA_MAX
               AND TO_CHAR (
                       ADD_MONTHS (TO_DATE (DIL.BACA_AKHIR, 'YYYYMM'), 1),
                       'YYYYMM') BETWEEN TARIF.THBL_AWAL
                                     AND TARIF.THBL_AKHIR
        UNION ALL
        SELECT TARIF.PEMBTRF,
               TARIF.DAYA_MIN,
               TARIF.DAYA_MAX,
               TARIF.TRFBEBAN                                   AS BBEBAN,
               TARIF.TRFLWBP                                    AS BPAKAI1,
               TARIF.TRFWBP                                     AS BPAKAI2,
               0                                                AS BPAKAI3,
               (SELECT BKVAR
                  FROM EMULSION.BILL54_TARIF_TDL2010
                 WHERE     TARIF = SUBSTR (DIL.TARIF, 2, 2)
                       AND DIL.DAYA BETWEEN DAYA_MIN AND DAYA_MAX
                       AND TO_CHAR (
                               ADD_MONTHS (
                                   TO_DATE (DIL.BACA_AKHIR, 'YYYYMM'),
                                   1),
                               'YYYYMM') BETWEEN THBL_AWAL
                                             AND THBL_AKHIR)    AS BKVAR,
               TARIF.JNSBATAS,
               0                                                AS BTSBLOK1,
               0                                                AS BTSBLOK2,
               TARIF.KETERANGAN,
               TARIF.FAKTORK_VALUE,
               TARIF.FAKTORP_VALUE,
               TARIF.STATUSEMIN,
               TARIF.STATUSSUBSIDI,
               TARIF.STATUSDMP,
               TARIF.THBL_AWAL,
               TARIF.TARIF,
               TARIF.KDPT,
               TARIF.THBL_AKHIR,
               0                                                AS BLOK,
               TARIF.EMIN,
               TARIF.JNSBATAS                                   AS JNSBATASEMIN
          FROM EMULSION.BILL54_TARIF_LAYANAN_2010  TARIF
               INNER JOIN DIL ON TARIF.TARIF = DIL.TARIF
         WHERE     NVL (TRIM (DIL.KDPT), 0) = NVL (TRIM (TARIF.KDPT), 0)
               AND DIL.DAYA BETWEEN TARIF.DAYA_MIN AND TARIF.DAYA_MAX
               AND TO_CHAR (
                       ADD_MONTHS (TO_DATE (DIL.BACA_AKHIR, 'YYYYMM'), 1),
                       'YYYYMM') BETWEEN TARIF.THBL_AWAL
                                     AND TARIF.THBL_AKHIR
        UNION ALL
        SELECT TARIF.NO_PKS      AS PEMBTRF,
               TARIF.DAYA        AS DAYA_MIN,
               TARIF.DAYA        AS DAYA_MAX,
               TARIF.TRFBEBAN    AS BBEBAN,
               TARIF.TRFLWBP     AS BPAKAI1,
               TARIF.TRFWBP      AS BPAKAI2,
               NULL              AS BPAKAI3,
               CASE
                   WHEN TARIF.TRFKVARH = 0
                   THEN
                       (SELECT BKVAR
                          FROM EMULSION.BILL54_TARIF_TDL2010
                         WHERE     TARIF = SUBSTR (DIL.TARIF, 2, 2)
                               AND DIL.DAYA BETWEEN DAYA_MIN AND DAYA_MAX
                               AND TO_CHAR (
                                       ADD_MONTHS (
                                           TO_DATE (DIL.BACA_AKHIR, 'YYYYMM'),
                                           1),
                                       'YYYYMM') BETWEEN THBL_AWAL
                                                     AND THBL_AKHIR)
                   ELSE
                       TARIF.TRFKVARH
               END               AS BKVAR,
               TARIF.JNSBATAS,
               NULL              AS BTSBLOK1,
               NULL              AS BTSBLOK2,
               NULL              AS KETERANGAN,
               TARIF.FAKTORK_VALUE,
               TARIF.FAKTORP_VALUE,
               TARIF.STATUSEMIN,
               NULL              AS STATUSSUBSIDI,
               NULL              AS STATUSDMP,
               TARIF.THBL_AWAL,
               TARIF.TARIF,
               TARIF.KDPT,
               TARIF.THBL_AKHIR,
               NULL              AS BLOK,
               TARIF.EMIN,
               TARIF.JNSBATAS    AS JNSBATASEMIN
          FROM EMULSION.MASTER_PLG_PKS  TARIF
               INNER JOIN DIL ON TARIF.TARIF = DIL.TARIF
         WHERE     NVL (TRIM (DIL.KDPT), 0) = NVL (TRIM (TARIF.KDPT), 0)
               AND DIL.IDPEL = TARIF.IDPEL
               AND TO_CHAR (
                       ADD_MONTHS (TO_DATE (DIL.BACA_AKHIR, 'YYYYMM'), 1),
                       'YYYYMM') BETWEEN TARIF.THBL_AWAL
                                     AND TARIF.THBL_AKHIR)
            WHERE ROWNUM = 1
            """
            cur.execute(sql_tarif, idpel=idpel, thblrek=thblrek)
            row_tarif = cur.fetchone()
            if row_tarif:
                isi_sheet1(template, output_path, row_tarif, target_row=17)

            results.append(nama_file)

        cur.close()
        conn.close()

    return render_template(
    "simulasi.html",
    results=results,
    not_found=not_found,
    error=error,
    show_popup=True if request.method == "POST" else False,
    selected_jenis="reguler",
    download_endpoint="download",
)


# ================= DEBUG ROUTE MAP =================
print(app.url_map)

# ================= DOWNLOAD ALL ZIP =================
@app.route("/simulasi/download-all", methods=["POST"])
def download_all_simulasi():
    filenames = request.form.getlist("files")
    filenames = [os.path.basename(f).strip() for f in filenames if f and f.strip()]
    filenames = list(dict.fromkeys(filenames))  # unique, keep order

    if not filenames:
        return "Tidak ada file untuk di-zip", 400

    output_dir = os.path.join(os.path.dirname(__file__), "output")
    zip_buffer = io.BytesIO()
    added = 0

    with zipfile.ZipFile(zip_buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name in filenames:
            full_path = os.path.join(output_dir, name)
            if os.path.isfile(full_path):
                zf.write(full_path, arcname=name)
                added += 1

    if added == 0:
        return "File hasil tidak ditemukan di folder output", 404

    zip_buffer.seek(0)
    zip_name = f"SIMULASI_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
    return send_file(
        zip_buffer,
        as_attachment=True,
        download_name=zip_name,
        mimetype="application/zip",
    )

# ================= DOWNLOAD + AUTO DELETE =================
from flask import send_file, after_this_request

@app.route("/download/<filename>")
def download(filename):
    path = os.path.join("output", filename)

    if not os.path.exists(path):
        return "File tidak ditemukan", 404

    @after_this_request
    def hapus_file(response):
        try:
            if os.path.exists(path):
                os.remove(path)
        except Exception as e:
            print("Gagal hapus file:", e)
        return response

    return send_file(path, as_attachment=True)

if __name__ == "__main__":
    # On Windows, Werkzeug auto-reloader can intermittently raise WinError 10038.
    # Keep debug mode, but disable the reloader for stable local development.
    app.run(debug=True, use_reloader=False)

