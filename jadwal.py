from flask import Blueprint, render_template
import pandas as pd
import os

jadwal = Blueprint("jadwal", __name__, url_prefix="/jadwal")

@jadwal.route("/")
def index():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    file_path = os.path.join(base_dir, "data", "jadwal.xlsx")

    # Baca tanpa header
    df = pd.read_excel(file_path, header=None).fillna("")

    # ===============================
    # STRUKTUR EXCEL (WAJIB KONSISTEN)
    # ===============================
    title_row   = df.iloc[0, 0]      # Judul kiri
    month_row   = df.iloc[1, 0]      # JANUARI 2026
    number_row  = df.iloc[2].tolist()  # NO | NAMA | 1..31
    day_row     = df.iloc[3].tolist()  # Kamis | Jumat | ...
    data_rows   = df.iloc[4:].values.tolist()

    return render_template(
        "jadwal/index.html",
        title=title_row,
        month=month_row,
        number_row=number_row,
        day_row=day_row,
        data=data_rows
    )
