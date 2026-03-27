from flask import Blueprint, render_template, request
from db.oracle import get_connection

pnj_bp = Blueprint("pnj", __name__)

@pnj_bp.route("/pnj", methods=["GET", "POST"])
def pnj():
    data = []
    noagenda = None

    if request.method == "POST":
        noagenda = request.form.get("noagenda")

        conn = get_connection()
        cur = conn.cursor()

        sql = """
        SELECT 'TRANS_101' AS tabell, noagenda, pnj, namapnj, LENGTH(namapnj) AS panjang
        FROM bill52.trans_101 WHERE noagenda = :noagenda
        UNION ALL
        SELECT 'TRANS_101_PEMOHON', noagenda, pnj_pemohon, namapnj_pemohon, LENGTH(namapnj_pemohon)
        FROM bill52.trans_101_pemohon WHERE noagenda = :noagenda
        UNION ALL
        SELECT 'TRANS_106', noagenda, pnj, namapnj, LENGTH(namapnj)
        FROM bill52.trans_106 WHERE noagenda = :noagenda
        UNION ALL
        SELECT 'TRANS_PDL', noagenda, pnj, namapnj, LENGTH(namapnj)
        FROM bill52.trans_pdl WHERE noagenda = :noagenda
        """

        cur.execute(sql, noagenda=noagenda)
        data = cur.fetchall()

        cur.close()
        conn.close()

    return render_template("pnj.html", data=data, noagenda=noagenda)
