from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask import send_file, current_app
from db.oracle import get_connection
from openpyxl import Workbook
from openpyxl import load_workbook
import io
import os


rekap = Blueprint('rekap', __name__, url_prefix='/rekap')

SIMREK_OWNER = "MDARAJATUNMUDZAKIR"
SIMREK_PREFIX = "SIMREK_CSMSPLTS_"
BILL_TABLES = (
    "EMULSION.BILL51",
    "EMULSION.BILL52",
    "EMULSION.BILL53",
    "EMULSION.BILL54",
    "EMULSION.BILLAP2T",
)

# Variasi skenario antara REKAP_PLTS vs SIMREK table
SKENARIO_ALIASES = {
    "CSMS": ["CSMS"],
    "RM": ["RM"],
    "REGULER": ["REGULER"],
    "EV": ["EV"],
    "RUSUNAWA": ["RUSUNAWA"],
    ">RM": ["DIATAS RM", ">RM"],
    "<RM": ["DIBAWAH RM", "<RM"],
    ">EMIN": ["DIATAS EMIN", ">EMIN"],
    "NEWPLTS": ["NEW PLTS", "NEWPLTS"],
    "REC NEWPLTS": ["REC PLTS NEW", "REC NEWPLTS"],
    "REC < RM": ["REC DIBAWAH RM", "REC < RM"],
    "REC PARAREL PLTS LAMA": ["REC PARAREL PLTS LAMA"],
    "PERUBAHAN DAYA": ["PERUBAHAN DAYA"],
    "PERUBAHAN DAYA NEW": ["PERUBAHAN DAYA NEW"],
    "GANTI METER": ["GANTI METER"],
    "GANTI METER NEWPLTS": ["NEW PLTS PD", "GANTI METER NEWPLTS"],
}


def _canon_skenario(value):
    return " ".join((value or "").upper().split())


def _get_skenario_candidates(value):
    canonical = _canon_skenario(value)
    aliases = SKENARIO_ALIASES.get(canonical, [canonical])
    normalized = []
    for alias in aliases:
        clean = " ".join(alias.split())
        if clean and clean not in normalized:
            normalized.append(clean)
    return normalized


def _simrek_table_exists(cursor, thblrek):
    table_name = f"{SIMREK_PREFIX}{thblrek}"
    cursor.execute(
        """
        SELECT 1
        FROM all_tables
        WHERE owner = :owner
          AND table_name = :table_name
        """,
        {"owner": SIMREK_OWNER, "table_name": table_name},
    )
    return table_name if cursor.fetchone() else None


def _fetch_from_simrek(cursor, idpel, thblrek, skenario):
    table_name = _simrek_table_exists(cursor, thblrek)
    if not table_name:
        return None

    skenario_candidates = _get_skenario_candidates(skenario)
    bind_map = {
        "idpel": idpel,
        "thblrek": thblrek,
    }
    skenario_bind_names = []
    for idx, candidate in enumerate(skenario_candidates):
        key = f"s{idx}"
        skenario_bind_names.append(f":{key}")
        bind_map[key] = _canon_skenario(candidate).replace(" ", "")

    sql = f"""
        SELECT tarif,
               daya,
               rptag_invoice,
               rptag_simulasi,
               rpmat,
               keterangan
        FROM {SIMREK_OWNER}.{table_name}
        WHERE idpel = :idpel
          AND thblrek = :thblrek
          AND UPPER(REPLACE(skenario, ' ', '')) IN ({", ".join(skenario_bind_names)})
    """
    cursor.execute(sql, bind_map)
    row = cursor.fetchone()
    if not row:
        return None

    return {
        "tarif": row[0],
        "daya": row[1],
        "invoice": row[2] or 0,
        "simulasi": row[3] or 0,
        "rpmat": row[4] or 0,
        "keterangan": row[5] or "AUTO",
    }


def _fetch_from_bill(cursor, idpel, thblrek):
    for table_name in BILL_TABLES:
        cursor.execute(
            f"""
            SELECT tarif, daya, rpinvoice, rpmat, rptag
            FROM {table_name}
            WHERE idpel = :idpel
              AND thblrek = :thblrek
            """,
            {"idpel": idpel, "thblrek": thblrek},
        )
        row = cursor.fetchone()
        if row:
            return {
                "tarif": row[0],
                "daya": row[1],
                "invoice": row[2] or 0,
                "rpmat": row[3] or 0,
                "rptag": row[4] or 0,
            }
    return None


def _fetch_from_output_file(idpel, thblrek):
    output_dir = os.path.join(os.getcwd(), "output")
    if not os.path.isdir(output_dir):
        return None

    suffix = f"_{idpel}_{thblrek}.xlsx"
    candidates = []
    for name in os.listdir(output_dir):
        upper_name = name.upper()
        if upper_name.endswith(".XLSX") and upper_name.endswith(suffix.upper()):
            candidates.append(os.path.join(output_dir, name))

    if not candidates:
        return None

    # Ambil file terbaru
    candidates.sort(key=os.path.getmtime, reverse=True)
    file_path = candidates[0]

    try:
        wb = load_workbook(file_path, data_only=True, read_only=True)
        ws = wb["Sheet1"] if "Sheet1" in wb.sheetnames else wb[wb.sheetnames[0]]

        headers = []
        values = []
        # Data template dimulai dari kolom B
        for col in range(2, 400):
            header = ws.cell(row=1, column=col).value
            value = ws.cell(row=2, column=col).value
            headers.append((str(header).strip().lower() if header else ""))
            values.append(value)

        data_map = {
            h: v for h, v in zip(headers, values) if h
        }

        invoice = (
            data_map.get("rpinvoice")
            or data_map.get("rptag_invoice")
            or data_map.get("invoice")
            or 0
        )
        simulasi = (
            data_map.get("rptag_simulasi")
            or data_map.get("simulasi")
            or data_map.get("rptag")
            or 0
        )
        rpmat = data_map.get("rpmat") or 0

        return {
            "tarif": data_map.get("tarif"),
            "daya": data_map.get("daya"),
            "invoice": invoice,
            "simulasi": simulasi,
            "rpmat": rpmat,
            "keterangan": "AUTO FILE",
        }
    except Exception:
        return None


# ===============================
# READ DATA
# ===============================
@rekap.route('/')
def rekap_index():
    conn = get_connection()
    cursor = conn.cursor()

    query = "SELECT ROWID as rid, t.* FROM mdarajatunmudzakir.rekap_plts t"
    cursor.execute(query)

    columns = [col[0].lower() for col in cursor.description]
    data = [dict(zip(columns, row)) for row in cursor.fetchall()]

    cursor.close()
    conn.close()

    return render_template('rekap/index.html', data=data, columns=columns)


# ===============================
# EDIT DATA
# ===============================
@rekap.route('/edit/<rid>', methods=['GET', 'POST'])
def edit(rid):
    conn = get_connection()
    cursor = conn.cursor()

    try:
        # ===============================
        # PROSES UPDATE
        # ===============================
        if request.method == 'POST':
            idpel = (request.form.get('idpel') or '').strip()
            skenario = (request.form.get('skenario') or '').strip()
            thblrek = (request.form.get('thblrek') or '').strip()

            if not idpel or not skenario or not thblrek:
                flash("Semua input wajib diisi: idpel, skenario, thblrek.", "warning")
                return redirect(url_for('rekap.edit', rid=rid))

            if len(thblrek) != 6 or not thblrek.isdigit():
                flash("Format THBLREK harus YYYYMM.", "warning")
                return redirect(url_for('rekap.edit', rid=rid))

            simrek_data = _fetch_from_simrek(cursor, idpel, thblrek, skenario)
            bill_data = _fetch_from_bill(cursor, idpel, thblrek)
            file_data = _fetch_from_output_file(idpel, thblrek)

            tarif = None
            daya = None
            invoice = 0
            simulasi = 0
            rpmat = 0
            keterangan = "AUTO"

            if simrek_data:
                tarif = simrek_data["tarif"]
                daya = simrek_data["daya"]
                invoice = simrek_data["invoice"]
                simulasi = simrek_data["simulasi"]
                rpmat = simrek_data["rpmat"]
                keterangan = simrek_data["keterangan"]
            elif bill_data:
                tarif = bill_data["tarif"]
                daya = bill_data["daya"]
                invoice = bill_data["invoice"] if bill_data["invoice"] else bill_data["rptag"]
                simulasi = bill_data["rptag"] if bill_data["rptag"] else invoice
                rpmat = bill_data["rpmat"]
                keterangan = "AUTO BILL"
            elif file_data:
                tarif = file_data["tarif"]
                daya = file_data["daya"]
                invoice = file_data["invoice"]
                simulasi = file_data["simulasi"]
                rpmat = file_data["rpmat"]
                keterangan = file_data["keterangan"]

            selisih = simulasi - invoice
            tertagih = simulasi + rpmat

            query = """
                UPDATE mdarajatunmudzakir.rekap_plts
                SET idpel = :idpel,
                    skenario = :skenario,
                    thblrek = :thblrek,
                    tarif = :tarif,
                    daya = :daya,
                    invoice = :invoice,
                    simulasi = :simulasi,
                    selisih = :selisih,
                    keterangan = :keterangan,
                    rpmat = :rpmat,
                    tertagih = :tertagih
                WHERE ROWID = :rid
            """

            cursor.execute(
                query,
                {
                    "idpel": idpel,
                    "skenario": skenario,
                    "thblrek": thblrek,
                    "tarif": tarif,
                    "daya": daya,
                    "invoice": invoice,
                    "simulasi": simulasi,
                    "selisih": selisih,
                    "keterangan": keterangan,
                    "rpmat": rpmat,
                    "tertagih": tertagih,
                    "rid": rid,
                },
            )
            conn.commit()

            flash("Data berhasil diupdate otomatis.", "success")
            return redirect(url_for('rekap.rekap_index'))

        # ===============================
        # AMBIL DATA UNTUK FORM EDIT
        # ===============================
        cursor.execute(
            """
            SELECT ROWID as rid, t.*
            FROM mdarajatunmudzakir.rekap_plts t
            WHERE ROWID = :rid
            """,
            {'rid': rid}
        )

        columns = [col[0].lower() for col in cursor.description]
        row = cursor.fetchone()

        if not row:
            flash("Data tidak ditemukan.", "danger")
            return redirect(url_for('rekap.rekap_index'))

        data = dict(zip(columns, row))

        return render_template('rekap/edit.html', data=data)

    except Exception as e:
        conn.rollback()
        flash(f"Gagal update data: {str(e)}", "danger")
        return redirect(url_for('rekap.rekap_index'))

    finally:
        cursor.close()
        conn.close()


# ===============================
# DOWNLOAD TEMPLATE
# ===============================
@rekap.route('/download-template')
def download_template():
    file_path = os.path.join(
        current_app.root_path,
        'excel_template',
        'rekap.xlsx'
    )

    if not os.path.exists(file_path):
        flash("❌ File template tidak ditemukan.", "danger")
        return redirect(url_for('rekap.rekap_index'))

    return send_file(
        file_path,
        as_attachment=True,
        download_name='rekap.xlsx'
    )

# ===============================
# DOWNLOAD HASIL (DATA TERBARU)
# ===============================
@rekap.route('/download-excel')
def download_excel():
    conn = get_connection()
    cursor = conn.cursor()

    try:
        # Ambil data terbaru dari tabel
        query = """
            SELECT t.*
            FROM mdarajatunmudzakir.rekap_plts t
            ORDER BY 1
        """
        cursor.execute(query)

        columns = [col[0] for col in cursor.description]
        rows = cursor.fetchall()

        # Buat workbook baru (in memory)
        wb = Workbook()
        ws = wb.active
        ws.title = "Rekap PLTS"

        # ===============================
        # HEADER
        # ===============================
        for col_num, col_name in enumerate(columns, 1):
            cell = ws.cell(row=1, column=col_num, value=col_name.upper())
            cell.font = cell.font.copy(bold=True)

        # ===============================
        # DATA
        # ===============================
        for row_num, row in enumerate(rows, 2):
            for col_num, value in enumerate(row, 1):
                ws.cell(row=row_num, column=col_num, value=value)

        # ===============================
        # AUTO WIDTH
        # ===============================
        for column_cells in ws.columns:
            length = max(len(str(cell.value)) if cell.value else 0 for cell in column_cells)
            ws.column_dimensions[column_cells[0].column_letter].width = length + 3

        # Simpan ke memory buffer
        output = io.BytesIO()
        wb.save(output)
        output.seek(0)

        return send_file(
            output,
            as_attachment=True,
            download_name="Rekap_PLTS_Hasil.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    except Exception as e:
        flash(f"❌ Gagal download data: {str(e)}", "danger")
        return redirect(url_for('rekap.rekap_index'))

    finally:
        cursor.close()
        conn.close()
