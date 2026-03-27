from flask import Blueprint, render_template, request, send_from_directory
import os

from openpyxl import load_workbook

from db.postgres import get_pg_conn


simulasi_postgre_csms_bp = Blueprint(
    "simulasi_postgre_csms",
    __name__,
    url_prefix="/simulasi_postgre_csms"
)

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TEMPLATE_PATH = os.path.join(BASE_DIR, "excel_template", "CSMS_POSTGRE.xlsx")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")


HEADER_ROW_MAIN = 1
HEADER_ROW_ENERGI = 4
HEADER_ROW_TARIF = 7
HEADER_ROW_DISKON = 23
HEADER_ROW_DPP = 28

WRITE_ROW_MAIN = 2
WRITE_ROW_ENERGI_START = 5
WRITE_ROW_TARIF = 8
WRITE_ROW_DISKON = 24
WRITE_ROW_DPP = 29


def normalize_key(value):
    if value is None:
        return ""
    return str(value).strip().lower().replace(" ", "")


def get_headers(ws, header_row):
    return [ws.cell(row=header_row, column=col).value for col in range(1, ws.max_column + 1)]


def write_by_headers(ws, target_row, headers, row_dict):
    if not row_dict:
        return

    norm_map = {normalize_key(k): v for k, v in row_dict.items()}

    for col, header in enumerate(headers, start=1):
        key = normalize_key(header)
        if key and key in norm_map:
            ws.cell(row=target_row, column=col, value=norm_map[key])


def fetchone_dict(cur):
    row = cur.fetchone()
    if not row:
        return None
    columns = [d[0] for d in cur.description]
    return dict(zip(columns, row))


def fetchall_dict(cur):
    rows = cur.fetchall()
    if not rows:
        return []
    columns = [d[0] for d in cur.description]
    return [dict(zip(columns, r)) for r in rows]


def column_exists(cur, schema, table, column):
    cur.execute(
        """
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = %s
          AND table_name = %s
          AND column_name = %s
        LIMIT 1
        """,
        (schema, table, column),
    )
    return cur.fetchone() is not None


@simulasi_postgre_csms_bp.route("/", methods=["GET", "POST"])
def simulasi_postgre_csms():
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
            selected_jenis="postgre_csms",
            download_endpoint="simulasi_postgre_csms.download_file",
        )

    if request.method == "POST":
        bulan = (request.form.get("bulan") or "").strip()
        idpel_text = request.form.get("idpel") or ""

        if not bulan or len(bulan) != 6 or not bulan.isdigit():
            error = "Periode tidak valid (YYYYMM)"
            return render_simulasi_page(error)

        thblrek = bulan
        idpel_list = [x.strip() for x in idpel_text.splitlines() if x.strip()]

        if not idpel_list:
            error = "IDPEL kosong"
            return render_simulasi_page(error)

        os.makedirs(OUTPUT_DIR, exist_ok=True)

        conn = get_pg_conn()
        cur = conn.cursor()

        try:
            for idpel in idpel_list:
                # SOURCE 1: otc.data_bill
                cur.execute(
                    """
                    SELECT *
                    FROM otc.data_bill
                    WHERE idpel = %s
                      AND thblrek = %s
                    LIMIT 1
                    """,
                    (idpel, thblrek),
                )
                row_main = fetchone_dict(cur)

                if not row_main:
                    not_found.append(idpel)
                    continue

                tarif = row_main.get("tarif")
                filename = (
                    f"CSMS_{tarif}_{idpel}_{thblrek}.xlsx"
                    if tarif
                    else f"CSMS_{idpel}_{thblrek}.xlsx"
                )
                output_path = os.path.join(OUTPUT_DIR, filename)

                wb = load_workbook(TEMPLATE_PATH)
                ws = wb["Sheet1"]

                headers_main = get_headers(ws, HEADER_ROW_MAIN)
                headers_energi = get_headers(ws, HEADER_ROW_ENERGI)
                headers_tarif = get_headers(ws, HEADER_ROW_TARIF)
                headers_diskon = get_headers(ws, HEADER_ROW_DISKON)
                headers_dpp = get_headers(ws, HEADER_ROW_DPP)

                # Row 2 dari data_bill
                write_by_headers(ws, WRITE_ROW_MAIN, headers_main, row_main)

                # SOURCE 2: otc.data_bill_energi
                if column_exists(cur, "otc", "data_bill_energi", "id"):
                    cur.execute(
                        """
                        SELECT *
                        FROM otc.data_bill_energi
                        WHERE idpel = %s
                          AND thblrek = %s
                        ORDER BY id
                        """,
                        (idpel, thblrek),
                    )
                else:
                    cur.execute(
                        """
                        SELECT *
                        FROM otc.data_bill_energi
                        WHERE idpel = %s
                          AND thblrek = %s
                        """,
                        (idpel, thblrek),
                    )
                rows_energi = fetchall_dict(cur)

                write_row = WRITE_ROW_ENERGI_START
                for row_energi in rows_energi:
                    write_by_headers(ws, write_row, headers_energi, row_energi)
                    write_row += 1

                # Row 8 section tarif tetap dipertahankan formatnya,
                # diisi hanya dari kolom yang ada di data_bill (tanpa tabel TDL)
                write_by_headers(ws, WRITE_ROW_TARIF, headers_tarif, row_main)

                # SOURCE 3: otc.master_diskon_ev
                cur.execute(
                    """
                    SELECT *
                    FROM otc.master_diskon_ev
                    WHERE thbl = %s
                      AND idpel = %s
                    LIMIT 1
                    """,
                    (thblrek, idpel),
                )
                row_diskon = fetchone_dict(cur)
                if row_diskon:
                    write_by_headers(ws, WRITE_ROW_DISKON, headers_diskon, row_diskon)

                # Section DPP (row 29) pakai kolom yang tersedia dari data_bill
                write_by_headers(ws, WRITE_ROW_DPP, headers_dpp, row_main)

                wb.save(output_path)
                results.append(filename)

        except Exception as e:
            conn.rollback()
            error = str(e)
        finally:
            cur.close()
            conn.close()

    return render_simulasi_page()


@simulasi_postgre_csms_bp.route("/download/<filename>")
def download_file(filename):
    return send_from_directory(OUTPUT_DIR, filename, as_attachment=True)

