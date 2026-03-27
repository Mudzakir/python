from flask import Blueprint, render_template, request, send_file
from db.oracle import get_connection
import pandas as pd
import io

monitoring_taglis_bp = Blueprint(
    "monitoring_taglis",
    __name__,
    url_prefix="/monitoring-taglis"
)


@monitoring_taglis_bp.route("/", methods=["GET", "POST"])
def index():

    data = []
    unitup = None
    thblrek = None

    if request.method == "POST":

        unitup = request.form.get("unitup")
        thblrek = request.form.get("thblrek")

        if unitup and thblrek:

            conn = get_connection()
            cursor = conn.cursor()

            # Limit hanya untuk tampilan agar ringan
            sql = """
            SELECT *
            FROM bill52.VW_DETIL_BILLING
            WHERE UNITUP = :unitup
            AND THBLREK = :thblrek
            AND ROWNUM <= 200
            """

            cursor.execute(sql, {
                "unitup": unitup,
                "thblrek": thblrek
            })

            columns = [col[0] for col in cursor.description]

            rows = cursor.fetchall()

            data = [dict(zip(columns, row)) for row in rows]

            cursor.close()
            conn.close()

    return render_template(
        "monitoring_taglis/index.html",
        data=data,
        unitup=unitup,
        thblrek=thblrek
    )


# ===============================
# EXPORT FULL DATA
# ===============================
@monitoring_taglis_bp.route("/export")
def export():

    unitup = request.args.get("unitup")
    thblrek = request.args.get("thblrek")

    conn = get_connection()
    cursor = conn.cursor()

    sql = """
    SELECT *
    FROM bill52.VW_DETIL_BILLING
    WHERE UNITUP = :unitup
    AND THBLREK = :thblrek
    """

    cursor.execute(sql, {
        "unitup": unitup,
        "thblrek": thblrek
    })

    columns = [col[0] for col in cursor.description]
    rows = cursor.fetchall()

    df = pd.DataFrame(rows, columns=columns)

    cursor.close()
    conn.close()

    output = io.BytesIO()
    df.to_excel(output, index=False)

    output.seek(0)

    return send_file(
        output,
        download_name=f"TAGLIS_{unitup}_{thblrek}.xlsx",
        as_attachment=True
    )