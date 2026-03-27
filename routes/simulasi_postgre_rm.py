from flask import Blueprint, render_template, request, send_from_directory
import os

from openpyxl import load_workbook

from db.postgres import get_pg_conn  # koneksi postgres


simulasi_postgre_rm_bp = Blueprint(
    "simulasi_postgre_rm",
    __name__,
    url_prefix="/simulasi_postgre_rm"
)

# ======================================================
# BASE DIRECTORY (ROOT PROJECT)
# ======================================================
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

# PATH TEMPLATE EXCEL
TEMPLATE_PATH = os.path.join(
    BASE_DIR,
    "excel_template",
    "PLTS_POSTGRES_RM.xlsx"
)

# ======================================================
# EXCEL WRITER – KHUSUS POSTGRE RM (VERSI FINAL)
# ======================================================
def isi_sheet(ws, data_row, target_row, start_col=1):
    """
    ws        : worksheet yang sudah dibuka
    data_row  : tuple hasil query
    target_row: baris Excel tujuan
    start_col : kolom mulai (1=A, 2=B)
    """

    if not data_row:
        return

    for i, val in enumerate(data_row):
        ws.cell(row=target_row, column=start_col + i, value=val)


# ======================================================
# ROUTE SIMULASI POSTGRE RM
# ======================================================
@simulasi_postgre_rm_bp.route("/", methods=["GET", "POST"])
def simulasi_postgre_rm():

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
            selected_jenis="postgre_rm",
            download_endpoint="simulasi_postgre_rm.download_file",
        )

    if request.method == "POST":

        bulan = request.form.get("bulan")
        idpel_text = request.form.get("idpel")

        if not bulan or len(bulan) != 6:
            error = "Periode tidak valid (YYYYMM)"
            return render_simulasi_page(error)

        thblrek = bulan
        idpel_list = [x.strip() for x in idpel_text.splitlines() if x.strip()]

        conn = get_pg_conn()
        cur = conn.cursor()

        # folder output absolute path
        OUTPUT_DIR = os.path.join(BASE_DIR, "output")
        os.makedirs(OUTPUT_DIR, exist_ok=True)

        for idpel in idpel_list:

            # ===============================
            # AMBIL DATA BILL (1 BARIS)
            # ===============================
            cur.execute("""
                SELECT id,idpel,thblrek,unitupi,unitap,unitup,tarif,kdpt,kdpt_2,daya,faknpremium,dayar312,kogol,
                        subkogol,pemda,kdppj,kdinkaso,kdklp,kdind,kdam,kdkvamaks,max_demand,frt,fjn,kdbpt,dayabpt,
                        kddayabpt,jnsmut,thblmut,kdmut,tglnyala,tglrubah,kdpembmeter,fakm,fakmkvarh,fakmkvam,tglbacalalu,
                        tglbacaakhir,slalwbp,sahlwbp,slawbp,sahwbp,slakvarh,sahkvarh,sahkvamaks,dayamaks,sahkvamax_wbp,
                        dayamax_wbp,rasio_daya,kwhlwbp,kwhwbp,blok3,pemkwh,pemkvarh,kelbkvarh,jamnyala,rplwbp,rpwbp,rpblok3,
                        rpkvarh,rpbeban,rpptl,rptb,rpppn,rpbpju,rpbptrafo,rpsewatrafo,rpsewakap,kdangsa,rpangsa,lamaangsa,
                        thblangs1a,angskea,kdangsb,rpangsb,lamaangsb,thblangs1b,angskeb,kdangsc,rpangsc,lamaangsc,thblangs1c,
                        angskec,rpmat,rppln,rptag,rpproduksi,rpsubsidi,rptdllama,rptdlbaru,rpselisih,rpreduksi,rpbk1,rpbk2,
                        rpbk3,norek,rprek_bruto,rprek_netto,rptag_bruto,rptag_netto,rpjbst,rpkompensasi,rpdiskon_premium,
                        rpdiskon,flagdiskon,prosendiskon,kddiskon,jnsdiskon,rpinvoice,kdinvoice,statusemin,fraksibptrafo,
                        trfbptrafo,trfsewakap,slalwbp_pasang,sahlwbp_cabut,slawbp_pasang,sahwbp_cabut,slakvarh_pasang,
                        sahkvarh_cabut,sahkvamaks_cabut,dayamaks_cabut,dayajbst,kdbedajbst,jumlah_padam,tglinisialisasi,
                        tglcatat,tglhitung,tglsah,initby,catatby,hitungby,sahby,pecahan,msg,batch,postingbilling,kdproses,
                        kdprosesklp,tgljttempo,tglbayar_awal,tglbayar_akhir,dlpd,tgl_dpp,rpptlplus,rpptlminus,prosenppj,
                        tgl_kargo,slalwbp1,sahlwbp1,slalwbp2,sahlwbp2,wbprata_ins,lwbp1rata_ins,tipeskema,skema_4,
                        sahlwbp1_cabut,slalwbp1_pasang,sahlwbp2_cabut,slalwbp2_pasang,kwh_wbp_padam_hari,jmlpadam,
                        kdgerak,rpppjptl,rpppjangsa,rpppjangsb,rpppjangsc,tarif_lm_pindah_trf,daya_lm_pindah_trf,
                        kdpt_lama_pindah_trf,dlpd_lm,dlpd_fkm,dlpd_kvarh,dlpd_3bln,dlpd_jnsmutasi,dlpd_tglbaca,
                        alasan_koreksi,pemkwh_lwbp1,pemkwh_lwbp2,rpppn_r3,rpppn_bptrafo,rpppn_sewatrafo,rpppn_opspararel,
                        rpppn_sewakap,rpppn_lain,rptag_mat,rpppn_rec,rprec,rpppn_uap,kwh_kompor,rp_kompor,blok4,
                        rpblok4,rpopsel,sahlwbp_export,sahwbp_export,sahkvarh_export,slalwbp_pasang_exp,sahlwbp_cabut_exp,
                        slawbp_pasang_exp,sahwbp_cabut_exp,slakvarh_pasang_exp,sahkvarh_cabut_exp,emin_rm_plts_baru,
                        emin_rm_plts_lama,rpsewatrafo_dil,flagsewakap,faradkap,nama,nopel,kddk,kdbacameter,kdrekg,copyrek,
                        kdmeterai,lokettgk,tahun_ke,jnsmut_ade,flagppjangsa,flagppjangsb,flagppjangsc,alamat,
                        alasan_verifikasi_dlpd,flag_verifikasi_dlpd,ptg_verifikasi_dpld,tgl_verifikasi_dlpd,tglrequesthitung,
                        tglmulaihitung,tglselesaihitung,idbatch_hitung,slalwbp_export,slawbp_export,slakvarh_export,npwp,
                        nama_npwp,alamat_npwp,nik,prosenppn,jmlunitrec,
                        hargarec,rpcapacity_plts,rpppn_capacity_plts,rpuap,ptg_koreksi,tgl_koreksi,ptg_baca_ulang,
                        tgl_baca_ulang,dlpd_plts
                FROM otc.data_bill
                WHERE idpel = %s
                AND thblrek = %s
            """, (idpel, thblrek))

            row_main = cur.fetchone()

            if not row_main:
                not_found.append(idpel)
                continue

            filename = f"POSTGRE_RM_{idpel}_{thblrek}.xlsx"
            output_path = os.path.join(OUTPUT_DIR, filename)

            # BUKA TEMPLATE SEKALI SAJA
            wb = load_workbook(TEMPLATE_PATH)
            ws = wb["data"]

            # ===============================
            # TULIS DATA BILL → ROW 3
            # ===============================
            isi_sheet(ws, row_main, 3, start_col=1)

            # ===============================
            # DATA BILL ENERGI → MULTI ROW
            # ===============================
            cur.execute("""
                SELECT id,idpel,thblrek,jenis_energi,pecah_ke,jnsmut,thblmut,kdmut,tglrubah,tarif,kdpt,kdpt_2,daya,
                        dayar312,kogol,subkogol,faknpremium,kdam,frt,fjn,kdind,max_demand,kdkvamaks,sahkvamax_wbp,
                        dayamaks,dayamax_wbp,fakm,fakmkvarh,fakmkvam,kdpembmeter,dayajbst,kdbedajbst,tglinisialisasi,
                        tglbacalalu,tglbacaakhir,slalwbp,sahlwbp,slawbp,sahwbp,slakvarh,sahkvarh,sahkvamaks,batch,
                        msg,tglhitung,filler_fraksi,fraksibeban,haribeban,haribeban_bulan,fraksikwh,fraksiemin,
                        fraksihemat,fraksidmp,haripakai,haripakai_bulan,jamnyala_350_batas,filler_real,kwhlwbp_real,
                        kwhwbp_real,kwhblok3_real,pemkwh_real,kvarhpakai_real,kvarhlebih,cosphi_real,jamnyala_real,
                        filler_divide_real,kwhlwbp_reg_real,kwhwbp_reg_real,pemkwh_reg_real,jamnyala_reg_real,
                        kwhlwbp_premium_real,kwhwbp_premium_real,pemkwh_premium_real,kwhlwbp_btob_real,kwhwbp_btob_real,
                        pemkwh_btob_real,filler_after_emin,kwhlwbp_reg,kwhwbp_reg,kwhblok3_reg,pemkwh_reg,kwhmin_emin_reg,
                        emin_reg,rprekmin,jnsbatas_emin_reg,kwhlwbp_premium,kwhwbp_premium,pemkwh_premium,
                        kwhmin_emin_premium,emin_premium,jnsbatas_emin_premium,kwhlwbp_btob,kwhwbp_btob,pemkwh_btob,
                        kwhmin_emin_btob,emin_btob,jnsbatas_emin_btob,filler_101a,statussubsidi,rpsub,rpnonsub,kwhsub,
                        kwhnonsub,btskwhsubsidi,rpblok1_sub,rpblok2_sub,rpblok3_sub,rpblok1_nonsub,rpblok2_nonsub,
                        rpblok3_nonsub,kwhblok1_sub,kwhblok2_sub,kwhblok3_sub,kwhblok1_nonsub,kwhblok2_nonsub,kwhblok3_nonsub,
                        jnsbatas_101a,btsblok_101a,bpakai_101a,filler_dmp,kwhwbp_batas,dayamaxwbp_batas,dayamax_suplai,
                        dayamaxwbp_suplai,kdjnsmeter,filler_0,suplai_dayamax,suplai_dayamaxwbp,dayamax_real,dayamaxwbp_real,
                        cosphi_dmp,kwhpakaimaks,kwhpakainormal,syaratpakai1,syaratpakai2,statuspakai,statusdmp,kwhwbp1_reg,
                        kwhwbp2_reg,dayawbp_dis,kwhwbp_dasar_ins,kwhwbp_tambah_ins,trfwbp1_reg,trfwbp2_reg,trfdayawbp_dis,
                        trfwbp_ins,rpwbp1_reg,rpwbp2_reg,rpdayawbp_dis,rpins_dasar,rpins_tambah,rpins_dmp,rpins_max,filler_rp,
                        rplwbp_reg,rpwbp_reg,rpblok3_reg,rpkwh_reg,rplwbp_premium,rpwbp_premium,rpkwh_premium,rplwbp_btob,
                        rpwbp_btob,rpkwh_btob,rpkvarh,rpbeban,filler_trf,trfbeban,trfkvarh,trflwbp_reg,trfwbp_reg,trfblok3,
                        trflwbp_premium,trfwbp_premium,trflwbp_btob,trfwbp_btob,filler_tdl,faktork_tdl,faktorp_tdl,trflwbp_tdl,
                        trfwbp_tdl,lwbp_3,wbp_3,blok3_3,kwhpakai_3,bel,rplwbp_3,rpwbp_3,rpblok3_3,rpkwh_3,rpharga_jual,
                        rpkvarh_jual,kwhlwbp1_ins,kwhlwbp2_ins,kwhwbp_ins,pemkwh_ins,rplwbp1_ins,rplwbp2_ins,rpwbp_ins,
                        rpkwh_ins,jmlpadam,kwhwbp_padam,sfc,hsd,rp_bh_bakar,rp_tambah_biaya,pemkwh_lwbp1_ins,
                        pemkwh_lwbp1_normal,fkmkwh_lwbp1,rpinsentif_lwbp1,tipeskema,skema_4,prosen_wbp_ins,prosen_lwbp1_ins,
                        kwh_wbppadam_ins,kwhlwbp1_insentif,fkwbp_ins,genset_wbp,trflwbp1_ins,rpgenset_ke_lwbp1,rplwbp1_ins_wbp,
                        kwh_wbp_padam_hari,kwh_wbp_padam_bulan,trflwbp1_normal,wbprata_ins,lbwp1rata_ins,
                        kwhlwbp1_insentif_premium,rasio_reguler,rasio_premium,pemkwh_lwbp1_ins_premium,
                        pemkwh_lwbp1_normal_premium,trflwbp1_normal_premium,trflwbp1_ins_premium,rplwbp1_ins_premium,
                        rplwbp1_ins_wbp_premium,rplwbp2_ins_premium,rpwbp_ins_premium,rpinsentif_lwbp1_premium,
                        rpkwh_ins_premium,trflwbp_dasar,trfwbp_dasar,trfkvarh_dasar,bill_id,kwhlwbp_import,
                        kwhwbp_import,blok3_import,pemkwh_import,pemkvarh_import,kapasitas_plts_atap,emin_rm_plts,
                        slalwbp_export,slawbp_export,slakvarh_export,sahlwbp_export,sahwbp_export,sahkvarh_export,
                        kwhlwbp_export,kwhwbp_export,blok3_export,pemkwh_export,pemkvarh_export,kwhlwbp_offset,
                        kwhlwbp_pot_offset,kwhlwbp_net,kwh_saldoawal_plts,kwh_tambah_plts,kwh_kurang_plts,
                        kwh_saldoakhir_plts,kwhlwbp,slalwbp_pasang,sahlwbp_cabut,slawbp_pasang,sahwbp_cabut,
                        slakvarh_pasang,sahkvarh_cabut,fakm_lm,fakmkvarh_lm,frt_lm
                FROM otc.data_bill_energi
                WHERE idpel = %s
                AND thblrek = %s
            """, (idpel, thblrek))

            rows_energi = cur.fetchall()

            start_row = 6

            for r in rows_energi:
                isi_sheet(ws, r, start_row, start_col=1)
                start_row += 1

            # SAVE SEKALI SAJA
            wb.save(output_path)

            results.append(filename)

        cur.close()
        conn.close()

    return render_simulasi_page()

@simulasi_postgre_rm_bp.route("/download/<filename>")
def download_file(filename):

    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    OUTPUT_DIR = os.path.join(BASE_DIR, "output")

    return send_from_directory(
        OUTPUT_DIR,
        filename,
        as_attachment=True
    )
