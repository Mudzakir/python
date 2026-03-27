from flask import Blueprint, render_template, request, send_file, abort
import os
import re

from openpyxl import load_workbook

from db.oracle import get_connection


simulasi_mutasi_bp = Blueprint(
    "simulasi_mutasi",
    __name__,
    url_prefix="/simulasi_mutasi",
)

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUTPUT_FOLDER = os.path.join(BASE_DIR, "output")
TEMPLATE_FILE = os.path.join(BASE_DIR, "excel_template", "MUTASI_PD.xlsx")


BILL_TABLES = [
    "EMULSION.BILL51",
    "EMULSION.BILL52",
    "EMULSION.BILL53",
    "EMULSION.BILL54",
    "EMULSION.BILLAP2T",
]

TARIF_TABLE_MAP = {
    "EMULSION.BILL51": "EMULSION.BILL51_TARIF_TDL2010",
    "EMULSION.BILL52": "EMULSION.BILL52_TARIF_TDL2010",
    "EMULSION.BILL53": "EMULSION.BILL53_TARIF_TDL2010",
    "EMULSION.BILL54": "EMULSION.BILL54_TARIF_TDL2010",
    "EMULSION.BILLAP2T": "EMULSION.BILLAP2T_TARIF_TDL2010",
}

MAIN_COLUMNS = """
idpel,thblrek,unitupi,unitap,unitup,tarif,kdpt,kdpt_2,daya,faknpremium,dayar312,kogol,subkogol,pemda,kdppj,kdinkaso,kdklp,kdind,kdam,kdkvamaks,max_demand,frt,fjn,kdbpt,dayabpt,kddayabpt,jnsmut,thblmut,kdmut,tglnyala,tglrubah,kdpembmeter,fakm,fakmkvarh,fakmkvam,filler_stand,tglbacalalu,tglbacaakhir,slalwbp,sahlwbp,slawbp,sahwbp,slakvarh,sahkvarh,sahkvamaks,dayamaks,sahkvamax_wbp,dayamax_wbp,filler_kwh,kwhlwbp,kwhwbp,blok3,pemkwh,pemkvarh,kelbkvarh,jamnyala,filler_rp,rplwbp,rpwbp,rpblok3,rpkvarh,rpbeban,rpptl,rptb,rpppn,rpbpju,rpbptrafo,rpsewatrafo,rpsewakap,kdangsa,rpangsa,lamaangsa,thblangs1a,angskea,kdangsb,rpangsb,lamaangsb,thblangs1b,angskeb,kdangsc,rpangsc,lamaangsc,thblangs1c,angskec,rpmat,rppln,rptag,rpproduksi,rpsubsidi,rptdllama,rptdlbaru,rpselisih,rpreduksi,rpbk1,rpbk2,rpbk3,norek,rprek_bruto,rprek_netto,rptag_bruto,rptag_netto,rpjbst,rpkompensasi,rpdiskon_premium,rpdiskon,flagdiskon,prosendiskon,kddiskon,jnsdiskon,rpinvoice,kdinvoice,statusemin,fraksibptrafo,trfbptrafo,trfsewakap,filler_add,filler_add1,filler_add2,filler_add3,filler_add4,filler_add5,filler_add6,filler_add7,filler_add8,filler_add9,slalwbp_pasang,sahlwbp_cabut,slawbp_pasang,sahwbp_cabut,slakvarh_pasang,sahkvarh_cabut,sahkvamaks_cabut,dayamaks_cabut,dayajbst,kdbedajbst,jumlah_padam,filler_user,tglinisialisasi,tglcatat,tglhitung,tglsah,initby,catatby,hitungby,sahby,filler_proses,pecahan,msg,batch,postingbilling,kdproses,kdprosesklp,tgljttempo,tglbayar_awal,tglbayar_akhir,dlpd,rpptlplus,rpptlminus,prosenppj,tgl_kargo,slalwbp1,sahlwbp1,slalwbp2,sahlwbp2,wbprata_ins,lwbp1rata_ins,tipeskema,skema_4,sahlwbp1_cabut,slalwbp1_pasang,sahlwbp2_cabut,slalwbp2_pasang,jmlpadam,jmlpadam_lm,kwh_wbp_padam_hari,kwh_wbp_padam_hari_lm,rpppjptl,rpppjangsa,rpppjangsb,rpppjangsc,tarif_lm_pindah_trf,daya_lm_pindah_trf,kdpt_lama_pindah_trf,dlpd_lm,dlpd_fkm,dlpd_kvarh,dlpd_3bln,dlpd_jnsmutasi,dlpd_tglbaca,alasan_koreksi,rpppn_sewatrafo,rpppn_bptrafo,rpppn_opspararel,rpppn_sewakap,rpppn_lain,pemkwh_lwbp1,pemkwh_lwbp2,rptag_mat
""".strip()

DIL_COLUMNS = """
idpel,thblrek,filler_dil,rpsewatrafo,kdsewakap,flagsewakap,faradkap,rpsewakap,kdangsa,rpangsa,lamaangsa,thblangs1a,angskea,kdangsb,rpangsb,lamaangsb,thblangs1b,angskeb,kdangsc,rpangsc,lamaangsc,thblangs1c,angskec,filler_lm,tarif_lm,kdpt_lm,kdpt_2_lm,daya_lm,dayar312_lm,kogol_lm,subkogol_lm,faknpremium_lm,kdam_lm,frt_lm,fjn_lm,kdind_lm,max_demand_lm,kdkvamaks_lm,sahkvamax_wbp_lm,dayamax_wbp_lm,fakm_lm,fakmkvarh_lm,fakmkvam_lm,kdpembmeter_lm,dayajbst_lm,kdbedajbst_lm,nama,nopel,kddk,kdbacameter,kdrekg,copyrek,kdmeterai
""".strip()


def sanitize_filename(value):
    cleaned = re.sub(r'[<>:"/\\|?*]+', "_", str(value))
    cleaned = re.sub(r"\s+", "_", cleaned).strip("._")
    return cleaned or "output"


def normalize_key(value):
    if value is None:
        return ""
    return str(value).strip().lower().replace(" ", "")


def get_headers(ws, header_row):
    return [ws.cell(row=header_row, column=col).value for col in range(1, ws.max_column + 1)]


def write_by_headers(ws, target_row, headers, row_dict, extra_values=None):
    if not row_dict and not extra_values:
        return

    norm_data = {normalize_key(k): v for k, v in (row_dict or {}).items()}
    norm_extra = {normalize_key(k): v for k, v in (extra_values or {}).items()}

    for col, header in enumerate(headers, start=1):
        key = normalize_key(header)
        if not key:
            continue
        if key in norm_data:
            ws.cell(row=target_row, column=col, value=norm_data[key])
        elif key in norm_extra:
            ws.cell(row=target_row, column=col, value=norm_extra[key])


def fetchone_dict(cur):
    row = cur.fetchone()
    if not row:
        return None
    cols = [d[0] for d in cur.description]
    return dict(zip(cols, row))


def query_one_dict(cur, sql, params):
    cur.execute(sql, params)
    return fetchone_dict(cur)


def get_bill_row(cur, table_name, partition, idpel, thblrek, columns="*"):
    sql_partition = f"""
        SELECT {columns}
        FROM {table_name} PARTITION ({partition})
        WHERE idpel = :idpel
          AND thblrek = :thblrek
    """
    try:
        return query_one_dict(cur, sql_partition, {"idpel": idpel, "thblrek": thblrek})
    except Exception:
        sql_no_partition = f"""
            SELECT {columns}
            FROM {table_name}
            WHERE idpel = :idpel
              AND thblrek = :thblrek
        """
        return query_one_dict(cur, sql_no_partition, {"idpel": idpel, "thblrek": thblrek})


def get_tarif_row(cur, tarif_table, thblrek, tarif, daya, kdpt):
    if not tarif or daya is None:
        return None

    sql = f"""
        SELECT
            PEMBTRF, DAYA_MIN, DAYA_MAX, BBEBAN, BPAKAI1, BPAKAI2, BPAKAI3, BKVAR,
            JNSBATAS, BTSBLOK1, BTSBLOK2, KETERANGAN, FAKTORK_VALUE, FAKTORP_VALUE,
            STATUSEMIN, STATUSSUBSIDI, STATUSDMP, THBL_AWAL, TARIF, KDPT, THBL_AKHIR,
            BLOK, EMIN, JNSBATASEMIN, TRFLWBP_DASAR, TRFWBP_DASAR, TRFKVARH_DASAR,
            FAKTORN_VALUE, FAKTORQ_VALUE
        FROM {tarif_table}
        WHERE :thblrek BETWEEN THBL_AWAL AND THBL_AKHIR
          AND TARIF = :tarif
          AND :daya BETWEEN DAYA_MIN AND DAYA_MAX
          AND NVL(TRIM(KDPT), '0') = NVL(TRIM(:kdpt), '0')
          AND ROWNUM = 1
    """
    row = None
    try:
        row = query_one_dict(
            cur,
            sql,
            {
                "thblrek": thblrek,
                "tarif": tarif,
                "daya": daya,
                "kdpt": kdpt,
            },
        )
    except Exception:
        row = None

    if row:
        return row

    sql_no_kdpt = f"""
        SELECT
            PEMBTRF, DAYA_MIN, DAYA_MAX, BBEBAN, BPAKAI1, BPAKAI2, BPAKAI3, BKVAR,
            JNSBATAS, BTSBLOK1, BTSBLOK2, KETERANGAN, FAKTORK_VALUE, FAKTORP_VALUE,
            STATUSEMIN, STATUSSUBSIDI, STATUSDMP, THBL_AWAL, TARIF, KDPT, THBL_AKHIR,
            BLOK, EMIN, JNSBATASEMIN, TRFLWBP_DASAR, TRFWBP_DASAR, TRFKVARH_DASAR,
            FAKTORN_VALUE, FAKTORQ_VALUE
        FROM {tarif_table}
        WHERE :thblrek BETWEEN THBL_AWAL AND THBL_AKHIR
          AND TARIF = :tarif
          AND :daya BETWEEN DAYA_MIN AND DAYA_MAX
          AND ROWNUM = 1
    """
    try:
        return query_one_dict(
            cur,
            sql_no_kdpt,
            {
                "thblrek": thblrek,
                "tarif": tarif,
                "daya": daya,
            },
        )
    except Exception:
        return None


@simulasi_mutasi_bp.route("/", methods=["GET", "POST"])
def simulasi_mutasi():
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
            selected_jenis="mutasi",
            download_endpoint="simulasi_mutasi.download_mutasi",
        )

    if request.method == "POST":
        bulan = (request.form.get("bulan") or "").strip()
        idpel_text = request.form.get("idpel", "")

        if not bulan or len(bulan) != 6 or not bulan.isdigit():
            return render_simulasi_page("Periode harus format YYYYMM")

        thblrek = bulan
        partition = f"THBL_{bulan[:4]}_{bulan[4:]}"

        idpel_list = [x.strip() for x in idpel_text.splitlines() if x.strip()]
        if not idpel_list:
            return render_simulasi_page("IDPEL tidak boleh kosong")

        invalid_idpel = [x for x in idpel_list if not re.fullmatch(r"\d{12}", x)]
        if invalid_idpel:
            return render_simulasi_page(
                f"{len(invalid_idpel)} IDPEL tidak valid. Format harus 12 digit angka."
            )

        os.makedirs(OUTPUT_FOLDER, exist_ok=True)

        conn = None
        cur = None
        try:
            conn = get_connection()
            cur = conn.cursor()

            for idpel in idpel_list:
                table_used = None
                file_name = None

                for table in BILL_TABLES:
                    sql_meta = f"""
                        SELECT tarif, daya, idpel, thblrek
                        FROM {table} PARTITION ({partition})
                        WHERE idpel = :idpel
                    """
                    try:
                        cur.execute(sql_meta, {"idpel": idpel})
                        row_meta = cur.fetchone()
                    except Exception:
                        continue

                    if row_meta:
                        table_used = table
                        raw_name = f"MUTASI_{row_meta[0]}_{row_meta[1]}_{row_meta[2]}_{row_meta[3]}"
                        file_name = f"{sanitize_filename(raw_name)}.xlsx"
                        break

                if not table_used:
                    not_found.append(idpel)
                    continue

                tarif_table = TARIF_TABLE_MAP[table_used]
                table_short = table_used.split(".")[-1]
                output_path = os.path.join(OUTPUT_FOLDER, file_name)

                wb = load_workbook(TEMPLATE_FILE)
                ws_sheet1 = wb["Sheet1"]
                ws_mutasi = wb["MUTASI"]

                headers_sheet1_main = get_headers(ws_sheet1, 1)
                headers_sheet1_dil = get_headers(ws_sheet1, 4)
                headers_sheet1_tarif = get_headers(ws_sheet1, 16)
                headers_sheet1_dpp = get_headers(ws_sheet1, 22)

                headers_mutasi_main = get_headers(ws_mutasi, 1)
                headers_mutasi_dil = get_headers(ws_mutasi, 4)
                headers_mutasi_tarif_lama = get_headers(ws_mutasi, 7)
                headers_mutasi_tarif_baru = get_headers(ws_mutasi, 10)
                
                # =====================================================
                # SHEET1 & MUTASI (BILLXX + BILLXX_DIL)
                # =====================================================
                row_dil = None
                try:
                    row_main = get_bill_row(cur, table_used, partition, idpel, thblrek, MAIN_COLUMNS)
                    row_dil = get_bill_row(cur, f"{table_used}_DIL", partition, idpel, thblrek, DIL_COLUMNS)
                except Exception:
                    row_dil = None

                if row_main:
                    write_by_headers(ws_sheet1, 2, headers_sheet1_main, row_main, {"no": 1})
                    write_by_headers(
                        ws_mutasi,
                        2,
                        headers_mutasi_main,
                        row_main,
                        {"no": 1},
                    )

                if row_dil:
                    write_by_headers(ws_sheet1, 5, headers_sheet1_dil, row_dil, {"no": 1})
                    write_by_headers(
                        ws_mutasi,
                        5,
                        headers_mutasi_dil,
                        row_dil,
                        {"no": 1},
                    )

                row_tarif_baru = None
                row_tarif_lama = None

                # Harga baru: ambil dari EMULSION.BILLXX
                tarif_baru = row_main.get("TARIF") if row_main else None
                daya_baru = row_main.get("DAYA") if row_main else None
                kdpt_baru = row_main.get("KDPT") if row_main else None

                # Harga lama: ambil dari EMULSION.BILLXX_DIL
                tarif_lama = row_dil.get("TARIF_LM") if row_dil else None
                daya_lama = row_dil.get("DAYA_LM") if row_dil else None
                kdpt_lama = row_dil.get("KDPT_LM") if row_dil else None

                if tarif_baru and daya_baru is not None:
                    row_tarif_baru = get_tarif_row(
                        cur,
                        tarif_table,
                        thblrek,
                        tarif_baru,
                        daya_baru,
                        kdpt_baru,
                    )

                if row_tarif_baru:
                    write_by_headers(ws_sheet1, 17, headers_sheet1_tarif, row_tarif_baru, {"no": 1})
                    write_by_headers(
                        ws_mutasi,
                        11,
                        headers_mutasi_tarif_baru,
                        row_tarif_baru,
                        {"no": 1},
                    )

                if tarif_lama and daya_lama is not None:
                    row_tarif_lama = get_tarif_row(
                        cur,
                        tarif_table,
                        thblrek,
                        tarif_lama,
                        daya_lama,
                        kdpt_lama,
                    )

                if row_tarif_lama:
                    write_by_headers(
                        ws_mutasi,
                        8,
                        headers_mutasi_tarif_lama,
                        row_tarif_lama,
                        {"no": 1},
                    )

                # Energi baru untuk Sheet1 di kolom AY-BB (row 2).
                try:
                    row_energi_baru = get_bill_row(
                        cur,
                        f"{table_used}_ENERGI",
                        partition,
                        idpel,
                        thblrek,
                        "IDPEL, KWHLWBP_REG, KWHWBP_REG, KWHBLOK3_REG, PEMKWH_REG, KWHMIN_EMIN_REG",
                    )
                except Exception:
                    row_energi_baru = None
                if row_energi_baru:
                    ws_sheet1["AY2"] = row_energi_baru.get("KWHLWBP_REG")
                    ws_sheet1["AZ2"] = row_energi_baru.get("KWHWBP_REG")
                    ws_sheet1["BA2"] = row_energi_baru.get("KWHBLOK3_REG")
                    ws_sheet1["BB2"] = row_energi_baru.get("PEMKWH_REG")

                # Energi lama untuk MUTASI di kolom AZ-BC (row 2).
                try:
                    row_energi_lama = get_bill_row(
                        cur,
                        f"{table_used}_ENERGI_LM",
                        partition,
                        idpel,
                        thblrek,
                        "IDPEL, KWHLWBP_REG, KWHWBP_REG, KWHBLOK3_REG, PEMKWH_REG, KWHMIN_EMIN_REG",
                    )
                except Exception:
                    row_energi_lama = None
                if row_energi_lama:
                    ws_mutasi["AZ2"] = row_energi_lama.get("KWHLWBP_REG")
                    ws_mutasi["BA2"] = row_energi_lama.get("KWHWBP_REG")
                    ws_mutasi["BB2"] = row_energi_lama.get("KWHBLOK3_REG")
                    ws_mutasi["BC2"] = row_energi_lama.get("PEMKWH_REG")

                # Row 20 sengaja dikosongkan (tidak diisi data energi).
                try:
                    row_dpp = get_bill_row(cur, "EMULSION.BILL_DPP_PPN", partition, idpel, thblrek)
                except Exception:
                    row_dpp = None
                if row_dpp:
                    write_by_headers(ws_sheet1, 23, headers_sheet1_dpp, row_dpp)

                wb.save(output_path)
                results.append(file_name)

        except Exception as e:
            error = str(e)
        finally:
            if cur:
                cur.close()
            if conn:
                conn.close()

    return render_simulasi_page()


@simulasi_mutasi_bp.route("/download/<filename>")
def download_mutasi(filename):
    safe_filename = os.path.basename(filename)
    path = os.path.join(OUTPUT_FOLDER, safe_filename)

    if not os.path.exists(path):
        abort(404)

    return send_file(path, as_attachment=True, download_name=safe_filename)
