from flask import Blueprint, render_template, flash, send_file, redirect, url_for
import pandas as pd
import io
from datetime import datetime

from db.oracle import get_oracle_prod_conn

monitoring_penjualan_bp = Blueprint(
    "monitoring_penjualan",
    __name__,
    url_prefix="/monitoring-penjualan"
)


@monitoring_penjualan_bp.route("/")
def index():

    try:
        conn = get_oracle_prod_conn()

        # ================= COUNT DATA =================

        count_permohonan = pd.read_sql(
            "SELECT COUNT(*) TOTAL FROM DTKS.MONITORING_PERMOHONAN",
            conn
        ).iloc[0]["TOTAL"]

        count_voucher = pd.read_sql(
            "SELECT COUNT(*) TOTAL FROM DTKS.MONITORING_VOUCHER",
            conn
        ).iloc[0]["TOTAL"]

        count_program = pd.read_sql(
            """
            SELECT COUNT(*) TOTAL
            FROM DTKS.MONITORING_PROGRAM
            WHERE JENIS_PROGRAM='PLN MOBILE RAMADHAN'
            """,
            conn
        ).iloc[0]["TOTAL"]

        # ================= SAMPLE DATA =================
        # menggunakan ROWNUM agar kompatibel semua Oracle

        df_permohonan = pd.read_sql(
            """
            SELECT *
            FROM DTKS.MONITORING_PERMOHONAN
            WHERE ROWNUM <= 20
            """,
            conn
        )

        df_voucher = pd.read_sql(
            """
            SELECT *
            FROM DTKS.MONITORING_VOUCHER
            WHERE ROWNUM <= 20
            """,
            conn
        )

        df_program = pd.read_sql(
            """
            SELECT *
            FROM DTKS.MONITORING_PROGRAM
            WHERE JENIS_PROGRAM='PLN MOBILE RAMADHAN'
            AND ROWNUM <= 20
            """,
            conn
        )

        conn.close()

        return render_template(
            "monitoring_penjualan.html",

            count_permohonan=count_permohonan,
            count_voucher=count_voucher,
            count_program=count_program,

            permohonan=df_permohonan.to_dict(orient="records"),
            voucher=df_voucher.to_dict(orient="records"),
            program=df_program.to_dict(orient="records"),

            columns_permohonan=df_permohonan.columns,
            columns_voucher=df_voucher.columns,
            columns_program=df_program.columns
        )

    except Exception as e:

        flash(f"Gagal mengambil data: {str(e)}", "danger")

        return render_template(
            "monitoring_penjualan.html",
            count_permohonan=0,
            count_voucher=0,
            count_program=0,
            permohonan=[],
            voucher=[],
            program=[],
            columns_permohonan=[],
            columns_voucher=[],
            columns_program=[]
        )
    
@monitoring_penjualan_bp.route("/export")
def export_excel():

    try:

        conn = get_oracle_prod_conn()

        query1 = "SELECT * FROM DTKS.MONITORING_PERMOHONAN"

        query2 = "SELECT * FROM DTKS.MONITORING_VOUCHER"

        query3 = """
        SELECT *
        FROM DTKS.MONITORING_PROGRAM
        WHERE JENIS_PROGRAM='PLN MOBILE RAMADHAN'
        """

        df1 = pd.read_sql(query1, conn)
        df2 = pd.read_sql(query2, conn)
        df3 = pd.read_sql(query3, conn)

        conn.close()

        output = io.BytesIO()

        with pd.ExcelWriter(output, engine="xlsxwriter") as writer:

            df1.to_excel(writer, sheet_name="Monitoring Permohonan", index=False)
            df2.to_excel(writer, sheet_name="Monitoring Voucher", index=False)
            df3.to_excel(writer, sheet_name="Monitoring Program", index=False)

        output.seek(0)

        today = datetime.now().strftime("%Y%m%d")

        filename = f"Monitoring Data Penjualan - {today}.xlsx"

        return send_file(
            output,
            download_name=filename,
            as_attachment=True,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    except Exception as e:

        flash(f"Gagal export data: {str(e)}", "danger")

        return redirect(url_for("monitoring_penjualan.index"))