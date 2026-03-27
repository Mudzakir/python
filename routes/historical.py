from flask import Blueprint, render_template, request, send_file
import pandas as pd
from io import BytesIO
import oracledb

from db.oracle import get_connection

historical = Blueprint('historical', __name__, url_prefix='/historical')


# ======================================================
# VIEW HISTORICAL PREPAID
# ======================================================
@historical.route('/prepaid', methods=['GET', 'POST'])
def prepaid():
    data = None

    if request.method == 'POST':
        idpel = request.form.get('idpel')

        sql = """
            SELECT BULANBUKU AS BLTH, IDPEL, KDPEMDA, KDPP, NOMOR_METER_KWH, TARIP, KDTARIF,
                   DAYA, KDAYA, PEMKWH, RPPTL, RPPPN, RPBPJU, RPMAT,
                   RP_ANGSURAN, RPTAG, TGLBAYAR, JAMBAYAR, TOKEN,
                   KDBANK, BULANBUKU
            FROM OPHARAPP.VW_HISTO_PREPAID
            WHERE IDPEL = :IDPEL
            ORDER BY BULANBUKU DESC
        """

        connection = get_connection()
        try:
            with connection.cursor() as cur:
                cur.execute(sql, {"IDPEL": idpel})
                columns = [c[0] for c in cur.description]
                data = [dict(zip(columns, row)) for row in cur.fetchall()]
        finally:
            connection.close()

    return render_template('historical/prepaid.html', data=data)


# ======================================================
# EXPORT EXCEL PREPAID
# ======================================================
@historical.route('/prepaid/export', methods=['POST'])
def export_prepaid():
    idpel = request.form.get('idpel')

    sql = """
        SELECT BULANBUKU AS BLTH, IDPEL, KDPEMDA, KDPP, NOMOR_METER_KWH, TARIP, KDTARIF,
               DAYA, KDAYA, PEMKWH, RPPTL, RPPPN, RPBPJU, RPMAT,
               RP_ANGSURAN, RPTAG, TGLBAYAR, JAMBAYAR, TOKEN,
               KDBANK, BULANBUKU
        FROM OPHARAPP.VW_HISTO_PREPAID
        WHERE IDPEL = :IDPEL
        ORDER BY BULANBUKU DESC
    """

    connection = get_connection()
    try:
        df = pd.read_sql(sql, con=connection, params={"IDPEL": idpel})
    finally:
        connection.close()

    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="PREPAID")

    output.seek(0)
    return send_file(
        output,
        download_name=f"Info_Prepaid_{idpel}.xlsx",
        as_attachment=True
    )


# ======================================================
# VIEW HISTORICAL PASCABAYAR
# ======================================================
@historical.route('/pascabayar', methods=['GET', 'POST'])
def pascabayar():
    data = None

    if request.method == 'POST':
        idpel = request.form.get('idpel')

        sql = """
        BEGIN
          :ret := OPHARAPP.PKG_OPHAR_DATA_HISTO.get_data_histo(
            p_unitup      => NULL,
            p_idpel       => :p_idpel,
            p_notiket     => NULL,
            p_index       => 3,
            out_rowcount  => :out_rowcount,
            out_data      => :out_data,
            out_message   => :out_message
          );
        END;
        """

        connection = get_connection()
        try:
            with connection.cursor() as cur:
                out_data = cur.var(oracledb.CURSOR)
                out_rowcount = cur.var(oracledb.NUMBER)
                out_message = cur.var(oracledb.STRING)
                ret = cur.var(oracledb.NUMBER)

                cur.execute(sql, {
                    "p_idpel": idpel,
                    "out_rowcount": out_rowcount,
                    "out_data": out_data,
                    "out_message": out_message,
                    "ret": ret
                })

                cursor = out_data.getvalue()
                columns = [c[0] for c in cursor.description]
                data = [dict(zip(columns, row)) for row in cursor.fetchall()]
                cursor.close()

        finally:
            connection.close()

    return render_template('historical/pascabayar.html', data=data)


# ======================================================
# EXPORT EXCEL PASCABAYAR
# ======================================================
@historical.route('/pascabayar/export', methods=['POST'])
def export_pascabayar():
    idpel = request.form.get('idpel')

    sql = """
    BEGIN
      :ret := OPHARAPP.PKG_OPHAR_DATA_HISTO.get_data_histo(
        p_unitup      => NULL,
        p_idpel       => :p_idpel,
        p_notiket     => NULL,
        p_index       => 3,
        out_rowcount  => :out_rowcount,
        out_data      => :out_data,
        out_message   => :out_message
      );
    END;
    """

    connection = get_connection()
    try:
        with connection.cursor() as cur:
            out_data = cur.var(oracledb.CURSOR)
            out_rowcount = cur.var(oracledb.NUMBER)
            out_message = cur.var(oracledb.STRING)
            ret = cur.var(oracledb.NUMBER)

            cur.execute(sql, {
                "p_idpel": idpel,
                "out_rowcount": out_rowcount,
                "out_data": out_data,
                "out_message": out_message,
                "ret": ret
            })

            cursor = out_data.getvalue()
            columns = [c[0] for c in cursor.description]
            rows = cursor.fetchall()
            cursor.close()

    finally:
        connection.close()

    df = pd.DataFrame(rows, columns=columns)

    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="DPP")

    output.seek(0)
    return send_file(
        output,
        download_name=f"dpp_{idpel}.xlsx",
        as_attachment=True
    )
