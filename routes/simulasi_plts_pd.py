from flask import Blueprint, render_template, request
import os
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from db.oracle import get_connection
from flask import current_app
from shutil import copyfile

simulasi_plts_pd_bp = Blueprint(
    "simulasi_plts_pd",
    __name__,
    url_prefix="/simulasi_plts_pd"
)

# ======================================================
# FUNGSI TULIS EXCEL (FINAL - ANTI DUPLIKAT)
# ======================================================
def isi_data(output_path, data_row, target_row):
    """
    Menulis 1 baris data ke sheet 'data'
    mulai dari kolom B
    """
    wb = load_workbook(output_path)
    ws = wb["data"]
    start_col = 2  # kolom B

    for i, val in enumerate(data_row):
        ws[f"{get_column_letter(start_col + i)}{target_row}"] = val

    wb.save(output_path)

# ======================================================
# PENAMAAN SHEET
# ======================================================
def set_sheet_periode(file_path, thblrek):

    wb = load_workbook(file_path)

    for sheet in wb.sheetnames:
        if sheet.lower() != "data":
            wb[sheet].title = thblrek
            break

    wb.save(file_path)

# ======================================================
# ROUTE
# ======================================================
@simulasi_plts_pd_bp.route("/", methods=["GET", "POST"])
def simulasi_plts_pd():

    BILL_TABLES = [
        "EMULSION.BILL51",
        "EMULSION.BILL52",
        "EMULSION.BILL53",
        "EMULSION.BILL54",
        "EMULSION.BILLAP2T"
    ]

    TARIF_TABLE_MAP = {
        "EMULSION.BILL51":   "EMULSION.BILL51_TARIF_TDL2010",
        "EMULSION.BILL52":   "EMULSION.BILL52_TARIF_TDL2010",
        "EMULSION.BILL53":   "EMULSION.BILL53_TARIF_TDL2010",
        "EMULSION.BILL54":   "EMULSION.BILL54_TARIF_TDL2010",
        "EMULSION.BILLAP2T": "EMULSION.BILLAP2T_TARIF_TDL2010",
    }

    results = []
    not_found = []
    error = None
    show_popup = request.method == "POST"

    def render_simulasi_page(err=None):
        return render_template(
            "simulasi.html",
            results=results,
            not_found=not_found,
            error=err if err is not None else error,
            show_popup=show_popup,
            selected_jenis="plts_pd",
            download_endpoint="simulasi_plts_pd.download_file",
        )

    if request.method == "POST":

        bulan = request.form.get("bulan")
        idpel_text = request.form.get("idpel")

        if not bulan or len(bulan) != 6:
            error = "Periode harus format YYYYMM"
            return render_simulasi_page(error)

        thblrek = bulan
        idpel_list = [x.strip() for x in idpel_text.splitlines() if x.strip()]

        os.makedirs("output", exist_ok=True)

        template_path = os.path.join(
            current_app.root_path,
            "excel_template",
            "PLTS_MUTASI_PD.xlsx"
        )

        conn = get_connection()
        cur = conn.cursor()

        try:
            for idpel in idpel_list:

                table_used = None
                tarif_value = None

                # ======================================================
                # CARI TABLE BILL
                # ======================================================
                for table in BILL_TABLES:
                    cur.execute(f"""
                        SELECT tarif
                        FROM {table}
                        WHERE IDPEL = :idpel
                        AND THBLREK = :thblrek
                    """, idpel=idpel, thblrek=thblrek)

                    row = cur.fetchone()
                    if row:
                        table_used = table
                        tarif_value = row[0]
                        break

                if not table_used:
                    not_found.append(idpel)
                    continue

                filename = f"PLTS_MUTASI_PD_{tarif_value}_{idpel}.xlsx"
                output_path = os.path.join("output", filename)
                # ======================================================
                # SELALU MULAI DARI TEMPLATE FRESH (ANTI DUPLIKAT)
                # ======================================================
                if os.path.exists(output_path):
                    os.remove(output_path)

                copyfile(template_path, output_path)
                # rename sheet pertama menjadi THBLREK
                set_sheet_periode(output_path, thblrek)

                # ======================================================
                # QUERY UTAMA BILL
                # ======================================================
                sql_main_bill = f"""
                    select /*+ index (a PK_bill513 )*/ IDPEL,THBLREK,UNITUPI,UNITAP,UNITUP,TARIF,KDPT,KDPT_2,DAYA,FAKNPREMIUM,DAYAR312,KOGOL,SUBKOGOL,PEMDA,KDPPJ,
                    KDINKASO,KDKLP,KDIND,KDAM,KDKVAMAKS,MAX_DEMAND,FRT,FJN,KDBPT,DAYABPT,KDDAYABPT,JNSMUT,THBLMUT,KDMUT,TGLNYALA,TGLRUBAH,
                    KDPEMBMETER,FAKM,FAKMKVARH,FAKMKVAM,FILLER_STAND,TGLBACALALU,TGLBACAAKHIR,SLALWBP,SAHLWBP,SLAWBP,SAHWBP,SLAKVARH,SAHKVARH,SAHKVAMAKS,DAYAMAKS,SAHKVAMAX_WBP,DAYAMAX_WBP,'' RATA2LWBP,'' RATA2WBP,'' RASIO_DAYA,FILLER_KWH,KWHLWBP,KWHWBP,BLOK3,PEMKWH,PEMKVARH,KELBKVARH,JAMNYALA,FILLER_RP,RPLWBP,RPWBP,RPBLOK3,RPKVARH,RPBEBAN,RPPTL,RPTB,RPPPN,RPBPJU,RPBPTRAFO,RPSEWATRAFO,RPSEWAKAP,KDANGSA,RPANGSA,LAMAANGSA,THBLANGS1A,ANGSKEA,KDANGSB,RPANGSB,LAMAANGSB,THBLANGS1B,ANGSKEB,KDANGSC,RPANGSC,LAMAANGSC,THBLANGS1C,ANGSKEC,RPMAT,RPPLN,RPTAG,RPPRODUKSI,RPSUBSIDI,RPTDLLAMA,RPTDLBARU,RPSELISIH,RPREDUKSI,RPBK1,RPBK2,RPBK3,NOREK,RPREK_BRUTO,RPREK_NETTO,RPTAG_BRUTO,RPTAG_NETTO,RPJBST,RPKOMPENSASI,RPDISKON_PREMIUM,RPDISKON,FLAGDISKON,PROSENDISKON,KDDISKON,JNSDISKON,RPINVOICE,KDINVOICE,STATUSEMIN,FRAKSIBPTRAFO,TRFBPTRAFO,TRFSEWAKAP,FILLER_ADD,FILLER_ADD1,FILLER_ADD2,FILLER_ADD3,FILLER_ADD4,FILLER_ADD5,FILLER_ADD6,FILLER_ADD7,FILLER_ADD8,FILLER_ADD9,SLALWBP_PASANG,SAHLWBP_CABUT,SLAWBP_PASANG,SAHWBP_CABUT,SLAKVARH_PASANG,SAHKVARH_CABUT,SAHKVAMAKS_CABUT,DAYAMAKS_CABUT,DAYAJBST,KDBEDAJBST,JUMLAH_PADAM,FILLER_USER,TGLINISIALISASI,TGLCATAT,TGLHITUNG,TGLSAH,INITBY,CATATBY,HITUNGBY,SAHBY,FILLER_PROSES,PECAHAN,MSG,BATCH,POSTINGBILLING,KDPROSES,KDPROSESKLP,TGLJTTEMPO,TGLBAYAR_AWAL,TGLBAYAR_AKHIR,DLPD,'' TGL_DPP,RPPTLPLUS,RPPTLMINUS,PROSENPPJ,TGL_KARGO,SLALWBP1,SAHLWBP1,SLALWBP2,SAHLWBP2,WBPRATA_INS,LWBP1RATA_INS,TIPESKEMA,SKEMA_4,SAHLWBP1_CABUT,SLALWBP1_PASANG,SAHLWBP2_CABUT,SLALWBP2_PASANG,JMLPADAM,JMLPADAM_LM,KWH_WBP_PADAM_HARI,KWH_WBP_PADAM_HARI_LM,KDGERAK,RPPPJPTL,RPPPJANGSA,RPPPJANGSB,RPPPJANGSC,
                    TARIF_LM_PINDAH_TRF,DAYA_LM_PINDAH_TRF,KDPT_LAMA_PINDAH_TRF,null RPPPJANGSATS1,null RPPPJANGSATS2,null RPPPJANGSBTS1,null RPPPJANGSBTS2,null RPPPJANGSCTS1,null RPPPJANGSCTS2,DLPD_LM,DLPD_FKM,DLPD_KVARH,DLPD_3BLN,DLPD_JNSMUTASI,DLPD_TGLBACA,ALASAN_KOREKSI,PEMKWH_LWBP1,PEMKWH_LWBP2,RPPPN_R3,RPPPN_BPTRAFO,RPPPN_SEWATRAFO,RPPPN_OPSPARAREL,RPPPN_SEWAKAP,RPPPN_LAIN,RPTAG_MAT
                    FROM {table_used}
                    WHERE IDPEL = :idpel
                    AND THBLREK = :thblrek
                """

                cur.execute(sql_main_bill, idpel=idpel, thblrek=thblrek)
                row_main = cur.fetchone()

                if row_main:
                    isi_data(output_path, row_main, 3)
                else:
                    not_found.append(idpel)
                    continue

                # ======================================================
                # BILL PLTS ATAP
                # ======================================================
                cur.execute(f"""
                    SELECT *
                    FROM emulsion.BILL_PLTS_ATAP
                    WHERE IDPEL = :idpel
                    AND THBLREK = :thblrek
                """, idpel=idpel, thblrek=thblrek)

                row_plts = cur.fetchone()
                if row_plts:
                    isi_data(output_path, row_plts, 6)

                # ======================================================
                # BILL DIL
                # ======================================================
                cur.execute(f"""
                    SELECT *
                    FROM {table_used}_dil
                    WHERE IDPEL = :idpel
                    AND THBLREK = :thblrek
                """, idpel=idpel, thblrek=thblrek)

                row_dil = cur.fetchone()
                if row_dil:
                    isi_data(output_path, row_dil, 9)

                # ======================================================
                # HARGA LAMA
                # ======================================================
                tarif_table = TARIF_TABLE_MAP.get(table_used)

                if tarif_table:
                    cur.execute(f"""
                        SELECT PEMBTRF, DAYA_MIN, DAYA_MAX, BBEBAN,
                        BPAKAI1, BPAKAI2, BPAKAI3, BKVAR,
                        JNSBATAS, BTSBLOK1, BTSBLOK2, KETERANGAN,
                        FAKTORK_VALUE, FAKTORP_VALUE,
                        STATUSEMIN, STATUSSUBSIDI, STATUSDMP,
                        THBL_AWAL, TARIF, KDPT, THBL_AKHIR,
                        BLOK, EMIN, JNSBATASEMIN,
                        TRFLWBP_DASAR, TRFWBP_DASAR,
                        TRFKVARH_DASAR, FAKTORN_VALUE, FAKTORQ_VALUE
                    FROM {tarif_table}
                    WHERE :thblrek BETWEEN thbl_awal AND thbl_akhir
                    AND tarif = (
                            SELECT tarif
                            FROM {table_used}
                            WHERE thblrek = :thblrek
                            AND idpel = :idpel
                    )
                    AND (
                            SELECT daya
                            FROM {table_used}
                            WHERE thblrek = :thblrek
                            AND idpel = :idpel
                    ) BETWEEN daya_min AND daya_max
                    """, thblrek=thblrek, idpel=idpel)

                    row_tarif = cur.fetchone()
                    if row_tarif:
                        isi_data(output_path, row_tarif, 12)

                # ======================================================
                # HARGA BARU
                # ======================================================
                tarif_table = TARIF_TABLE_MAP.get(table_used)

                if tarif_table:
                    cur.execute(f"""
                        SELECT PEMBTRF, DAYA_MIN, DAYA_MAX, BBEBAN,
                        BPAKAI1, BPAKAI2, BPAKAI3, BKVAR,
                        JNSBATAS, BTSBLOK1, BTSBLOK2, KETERANGAN,
                        FAKTORK_VALUE, FAKTORP_VALUE,
                        STATUSEMIN, STATUSSUBSIDI, STATUSDMP,
                        THBL_AWAL, TARIF, KDPT, THBL_AKHIR,
                        BLOK, EMIN, JNSBATASEMIN,
                        TRFLWBP_DASAR, TRFWBP_DASAR,
                        TRFKVARH_DASAR, FAKTORN_VALUE, FAKTORQ_VALUE
                    FROM {tarif_table}
                    WHERE :thblrek BETWEEN thbl_awal AND thbl_akhir
                    AND tarif = (
                            SELECT tarif
                            FROM {table_used}
                            WHERE thblrek = :thblrek
                            AND idpel = :idpel
                    )
                    AND (
                            SELECT daya
                            FROM {table_used}
                            WHERE thblrek = :thblrek
                            AND idpel = :idpel
                    ) BETWEEN daya_min AND daya_max
                    """, thblrek=thblrek, idpel=idpel)

                    row_tarif = cur.fetchone()
                    if row_tarif:
                        isi_data(output_path, row_tarif, 15)

                # ======================================================
                # HARGA EMERGENCY
                # ======================================================
                tarif_table = TARIF_TABLE_MAP.get(table_used)

                if tarif_table:
                    cur.execute(f"""
                        SELECT PEMBTRF, DAYA_MIN, DAYA_MAX, BBEBAN,
                        BPAKAI1, BPAKAI2, BPAKAI3, BKVAR,
                        JNSBATAS, BTSBLOK1, BTSBLOK2, KETERANGAN,
                        FAKTORK_VALUE, FAKTORP_VALUE,
                        STATUSEMIN, STATUSSUBSIDI, STATUSDMP,
                        THBL_AWAL, TARIF, KDPT, THBL_AKHIR,
                        BLOK, EMIN, JNSBATASEMIN,
                        TRFLWBP_DASAR, TRFWBP_DASAR,
                        TRFKVARH_DASAR, FAKTORN_VALUE, FAKTORQ_VALUE
                    FROM {tarif_table}
                    WHERE :thblrek BETWEEN thbl_awal AND thbl_akhir
                    AND tarif = (
                            SELECT tarif
                            FROM {table_used}
                            WHERE thblrek = :thblrek
                            AND idpel = :idpel
                    )
                    AND (
                            SELECT daya
                            FROM {table_used}
                            WHERE thblrek = :thblrek
                            AND idpel = :idpel
                    ) BETWEEN daya_min AND daya_max
                    """, thblrek=thblrek, idpel=idpel)

                    row_tarif = cur.fetchone()
                    if row_tarif:
                        isi_data(output_path, row_tarif, 18)
                # ======================================================
                # DIL PLTS ATAP
                # ======================================================
                cur.execute("""
                select IDPEL,KAPASITAS_PLTS_ATAP,COSQ_PLTS_ATAP,RPKWHMETER_PLTS_ATAP,EMAIL_PEMOHON,
                BADAN_USAHA,MERK_SURYA,TYPE_SURYA,NEGARAASAL_SURYA,TAHUN_SURYA,KAPASITAS_SATUAN_SURYA,
                JUMLAH_UNIT_SURYA,MERK_INVERTER,TYPE_INVERTER,NEGARAASAL_INVERTER,TAHUN_INVERTER,
                KAPASITAS_SATUAN_INVERTER,JUMLAH_UNIT_INVERTER,NOIJINOPERASI,RPBANGUN_PLTS_ATAP,
                TGLCATAT,PETUGASCATAT,BATCH_PDL,TGLBATAL 
                from BILL52.DIL_PLTS_ATAP
                where idpel = :idpel
                """, idpel=idpel)

                row_dil_plts_atap = cur.fetchone()
                if row_dil_plts_atap:
                    isi_data(output_path, row_dil_plts_atap, 21)
                    
                # ======================================================
                # MASTER PLG PLTS ATAP
                # ======================================================
                cur.execute("""
                    SELECT *
                    FROM EMULSION.master_plg_plts_atap
                    WHERE idpel = :idpel
                """, idpel=idpel)

                row_master = cur.fetchone()
                if row_master:
                    isi_data(output_path, row_master, 24)

                results.append(filename)

        except Exception as e:
            error = str(e)

        finally:
            cur.close()
            conn.close()

    return render_simulasi_page()

# ===============================
# TAMBAHKAN DI SINI (PALING BAWAH)
# ===============================
from flask import send_from_directory

@simulasi_plts_pd_bp.route("/download/<filename>")
def download_file(filename):
    return send_from_directory("output", filename, as_attachment=True)
