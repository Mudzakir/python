from flask import Blueprint, render_template, request
import os

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from db.oracle import get_connection

simulasi_csms_bp = Blueprint(
    "simulasi_csms",
    __name__,
    url_prefix="/simulasi_csms"
)

# ======================================================
# EXCEL WRITER – KHUSUS CSMS
# ======================================================
def isi_sheet1(template_path, output_path, data_row, target_row):
    wb = (
        load_workbook(output_path)
        if os.path.exists(output_path)
        else load_workbook(template_path)
    )

    ws = wb["Sheet1"]
    start_col = 2  # kolom B

    for i, val in enumerate(data_row):
        ws[f"{get_column_letter(start_col + i)}{target_row}"] = val

    wb.save(output_path)


# ======================================================
# ROUTE SIMULASI CSMS
# ======================================================
@simulasi_csms_bp.route("/", methods=["GET", "POST"])
def simulasi_csms():

    # ================= BILL SOURCE =================
    BILL_TABLES = [
        "EMULSION.BILL51",
        "EMULSION.BILL52",
        "EMULSION.BILL53",
        "EMULSION.BILL54",
        "EMULSION.BILLAP2T"
    ]

    # ================= TARIF MAPPING =================
    TARIF_TABLE_MAP = {
        "EMULSION.BILL51":   "EMULSION.BILL51_TARIF_TDL2010",
        "EMULSION.BILL52":   "EMULSION.BILL52_TARIF_TDL2010",
        "EMULSION.BILL53":   "EMULSION.BILL53_TARIF_TDL2010",
        "EMULSION.BILL54":   "EMULSION.BILL54_TARIF_TDL2010",
        "EMULSION.BILLAP2T": "EMULSION.BILLAP2T_TARIF_TDL2010",
    }

    results, not_found, error = [], [], None
    show_popup = request.method == "POST"

    def render_simulasi_page(err=None):
        return render_template(
            "simulasi.html",
            results=results,
            not_found=not_found,
            error=err if err is not None else error,
            show_popup=show_popup,
            selected_jenis="csms",
            download_endpoint="download",
        )

    if request.method == "POST":
        bulan = request.form.get("bulan")
        idpel_text = request.form.get("idpel")

        if not bulan or len(bulan) != 6:
            error = "Periode tidak valid (YYYYMM)"
            return render_simulasi_page(error)

        tahun, bln = bulan[:4], bulan[4:]
        partition = f"THBL_{tahun}_{bln}"
        thblrek = f"{tahun}{bln}"

        idpel_list = [x.strip() for x in idpel_text.splitlines() if x.strip()]

        conn = get_connection()
        cur = conn.cursor()

        os.makedirs("output", exist_ok=True)
        template = "CSMS.xlsx"

        for idpel in idpel_list:
        
            table_used = None
            row_nf = None

            # === CARI TABLE BILL ===
            for table in BILL_TABLES:
                cur.execute(f"""
                    SELECT 'CSMS_'||tarif||'_'||idpel||'_'||thblrek
                    FROM {table} PARTITION ({partition})
                    WHERE idpel = :idpel
                """, idpel=idpel)

                row_nf = cur.fetchone()
                if row_nf:
                    table_used = table
                    break
        #==================================
        #JIKA IDPEL TIDAK ADA DI SEMUA BILL
        #==================================
            if not table_used:
                not_found.append(idpel)
                continue

        # ======================================
        # TENTUKAN TABEL TARIF (INI YANG KAMU TANYA)
        # ======================================
            tarif_table = TARIF_TABLE_MAP.get(table_used)

            if not tarif_table:
                error = f"Tabel tarif tidak terdefinisi untuk {table_used}"
                continue

            filename = row_nf[0] + ".xlsx" 
            output_path = os.path.join("output", filename)

            # ===============================
            # QUERY UTAMA → ROW 2
            # ===============================
            sql_main_bill = f"""
            SELECT IDPEL,
                THBLREK, UNITUPI, UNITAP,
                UNITUP, TARIF, KDPT,
                KDPT_2, DAYA, FAKNPREMIUM,
                DAYAR312, KOGOL, SUBKOGOL,
                PEMDA, KDPPJ, KDINKASO,
                KDKLP, KDIND, KDAM,
                KDKVAMAKS, MAX_DEMAND,
                FRT, FJN, KDBPT,
                DAYABPT, KDDAYABPT, JNSMUT,
                THBLMUT, KDMUT, TGLNYALA,
                TGLRUBAH, KDPEMBMETER, FAKM,
                FAKMKVARH, FAKMKVAM, FILLER_STAND,
                TGLBACALALU, TGLBACAAKHIR,
                SLALWBP, SAHLWBP, SLAWBP,
                SAHWBP, SLAKVARH, SAHKVARH,
                SAHKVAMAKS, DAYAMAKS,
                SAHKVAMAX_WBP, DAYAMAX_WBP,
                FILLER_KWH, KWHLWBP, KWHWBP,
                BLOK3, PEMKWH, PEMKVARH,
                KELBKVARH, JAMNYALA, FILLER_RP,
                RPLWBP, RPWBP, RPBLOK3,
                RPKVARH, RPBEBAN, RPPTL,
                RPTB, RPPPN, RPBPJU, RPBPTRAFO,
                RPSEWATRAFO, RPSEWAKAP, KDANGSA,
                RPANGSA, LAMAANGSA, THBLANGS1A,
                ANGSKEA, KDANGSB, RPANGSB,
                LAMAANGSB, THBLANGS1B, ANGSKEB,
                KDANGSC, RPANGSC, LAMAANGSC,
                THBLANGS1C, ANGSKEC, RPMAT,
                RPPLN, RPTAG, RPPRODUKSI, RPSUBSIDI,
                RPTDLLAMA, RPTDLBARU, RPSELISIH,
                RPREDUKSI, RPBK1, RPBK2, RPBK3,
                NOREK, RPREK_BRUTO, RPREK_NETTO,
                RPTAG_BRUTO, RPTAG_NETTO,
                RPJBST, RPKOMPENSASI, RPDISKON_PREMIUM,
                RPDISKON, FLAGDISKON, PROSENDISKON,
                KDDISKON, JNSDISKON, RPINVOICE,
                KDINVOICE, STATUSEMIN, FRAKSIBPTRAFO,
                TRFBPTRAFO, TRFSEWAKAP, FILLER_ADD,
                FILLER_ADD1, FILLER_ADD2, FILLER_ADD3,
                FILLER_ADD4, FILLER_ADD5, FILLER_ADD6,
                FILLER_ADD7, FILLER_ADD8, FILLER_ADD9,
                SLALWBP_PASANG, SAHLWBP_CABUT, SLAWBP_PASANG,
                SAHWBP_CABUT, SLAKVARH_PASANG, SAHKVARH_CABUT,
                SAHKVAMAKS_CABUT, DAYAMAKS_CABUT, DAYAJBST,
                KDBEDAJBST, JUMLAH_PADAM, FILLER_USER,
                TGLINISIALISASI, TGLCATAT, TGLHITUNG,
                TGLSAH, INITBY, CATATBY, HITUNGBY,
                SAHBY, FILLER_PROSES, PECAHAN, MSG,
                BATCH, POSTINGBILLING, KDPROSES, KDPROSESKLP,
                TGLJTTEMPO, TGLBAYAR_AWAL, TGLBAYAR_AKHIR,
                DLPD, RPPTLPLUS, RPPTLMINUS, PROSENPPJ,
                TGL_KARGO, SLALWBP1, SAHLWBP1, SLALWBP2,
                SAHLWBP2, WBPRATA_INS, LWBP1RATA_INS,
                TIPESKEMA, SKEMA_4, SAHLWBP1_CABUT,
                SLALWBP1_PASANG, SAHLWBP2_CABUT,
                SLALWBP2_PASANG, JMLPADAM, JMLPADAM_LM,
                KWH_WBP_PADAM_HARI, KWH_WBP_PADAM_HARI_LM,
                RPPPJPTL, RPPPJANGSA, RPPPJANGSB,
                RPPPJANGSC, TARIF_LM_PINDAH_TRF,
                DAYA_LM_PINDAH_TRF, KDPT_LAMA_PINDAH_TRF,
                DLPD_LM, DLPD_FKM, DLPD_KVARH, DLPD_3BLN,
                DLPD_JNSMUTASI, DLPD_TGLBACA, ALASAN_KOREKSI,
                RPPPN_SEWATRAFO, RPPPN_BPTRAFO, RPPPN_OPSPARAREL,
                RPPPN_SEWAKAP, RPPPN_LAIN, PEMKWH_LWBP1,
                PEMKWH_LWBP2, RPTAG_MAT
            FROM {table_used} PARTITION ({partition})
            WHERE IDPEL = :idpel
            """
            cur.execute(sql_main_bill, idpel=idpel)
            if row_main := cur.fetchone():
                isi_sheet1(template, output_path, row_main, 2)


            # === DIL ===
            cur.execute(f"""
            SELECT IDPEL, THBLREK, FILLER_DIL,
                RPSEWATRAFO, KDSEWAKAP,
                FLAGSEWAKAP, FARADKAP,
                RPSEWAKAP, KDANGSA, RPANGSA,
                LAMAANGSA, THBLANGS1A, ANGSKEA,
                KDANGSB, RPANGSB, LAMAANGSB,
                THBLANGS1B, ANGSKEB, KDANGSC,
                RPANGSC, LAMAANGSC, THBLANGS1C,
                ANGSKEC, FILLER_LM, TARIF_LM,
                KDPT_LM, KDPT_2_LM, DAYA_LM,
                DAYAR312_LM, KOGOL_LM, SUBKOGOL_LM,
                FAKNPREMIUM_LM, KDAM_LM,
                FRT_LM, FJN_LM, KDIND_LM,
                MAX_DEMAND_LM, KDKVAMAKS_LM,
                SAHKVAMAX_WBP_LM, DAYAMAX_WBP_LM,
                FAKM_LM, FAKMKVARH_LM,
                FAKMKVAM_LM, KDPEMBMETER_LM,
                DAYAJBST_LM, KDBEDAJBST_LM,
                NAMA, NOPEL, KDDK, KDBACAMETER,
                KDREKG, COPYREK, KDMETERAI
            FROM {table_used}_DIL PARTITION ({partition})
            WHERE IDPEL = :idpel
            """, idpel=idpel)

            if row_dil := cur.fetchone():
                isi_sheet1(template, output_path, row_dil, 5)

            #====TARIF====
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

            if row_tarif := cur.fetchone():
                isi_sheet1(template, output_path, row_tarif, 17)

            # === DISKON ===
            cur.execute("""
            select * from emulsion.master_diskon_ev
            where thbl = :thbl and idpel = :idpel
            """, thbl=thblrek, idpel=idpel)

            if row_diskon := cur.fetchone():
                isi_sheet1(template, output_path, row_diskon, 24)

            results.append(filename)

        cur.close()
        conn.close()

    return render_simulasi_page()
