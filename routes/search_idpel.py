from flask import Blueprint, render_template, request
from db.oracle import get_connection

simulasi = Blueprint(
    "simulasi",
    __name__,
    url_prefix="/simulasi",
)


def _normalize_thblrek(raw_value):
    value = (raw_value or "").strip()
    if len(value) == 6 and value.isdigit():
        return value
    if len(value) == 7 and value[4] == "-":
        yyyymm = value.replace("-", "")
        if yyyymm.isdigit():
            return yyyymm
    return ""


def _build_search_query(kategori, thblrek):
    kategori_map = {
        "PLTS_GAMET_NEW": {
            "table": "EMULSION.BILL52",
            "dil_table": "BILL52.DIL_PLTS_ATAP_NEW",
            "unitupi": "52",
            "jnsmut": "J%",
            "match_mutasi": True,
        },
        "PLTS_PD": {
            "table": "EMULSION.BILL53",
            "dil_table": "BILL52.DIL_PLTS_ATAP",
            "unitupi": "53",
            "jnsmut": "%E%",
            "match_mutasi": True,
        },
        "PLTS_NEW_PD": {
            "table": "EMULSION.BILL54",
            "dil_table": "BILL52.DIL_PLTS_ATAP_NEW",
            "unitupi": None,
            "jnsmut": "%E%",
            "match_mutasi": True,
        },
        "PLTS_REGULER": {
            "table": "EMULSION.BILL52",
            "dil_table": "BILL52.DIL_PLTS_ATAP",
            "unitupi": "52",
            "jnsmut": None,
            "match_mutasi": False,
        },
    }

    config = kategori_map.get(kategori)
    if not config:
        return None, None

    where_clauses = [
        "a.thblrek = :thblrek",
        "EXISTS (SELECT 1 FROM emulsion.bill_plts_atap p WHERE p.thblrek = :thblrek AND p.idpel = a.idpel)",
        f"EXISTS (SELECT 1 FROM {config['dil_table']} d WHERE d.idpel = a.idpel)",
    ]

    params = {
        "thblrek": thblrek,
    }

    if config["jnsmut"]:
        where_clauses.append("a.jnsmut LIKE :jnsmut")
        params["jnsmut"] = config["jnsmut"]

    if config["unitupi"]:
        where_clauses.append("a.unitupi = :unitupi")
        params["unitupi"] = config["unitupi"]

    if config["match_mutasi"]:
        where_clauses.append("a.thblrek = a.thblmut")

    query = f"""
        SELECT
            a.tarif,
            a.daya,
            a.idpel,
            a.thblrek,
            a.unitupi,
            a.unitap,
            a.unitup,
            a.kdpt,
            a.kdpt_2,
            a.rpptl,
            a.tglbacaakhir,
            a.postingbilling,
            a.thblmut,
            a.rptag,
            a.rpmat
        FROM {config['table']} a
        WHERE {' AND '.join(where_clauses)}
        ORDER BY a.idpel
    """

    return query, params


@simulasi.route("/search-idpel", methods=["GET", "POST"])
def search_idpel():
    results = []
    error = None
    searched = False

    form_data = {
        "kategori": (request.form.get("kategori") or "").strip().upper(),
        "thblrek": _normalize_thblrek(request.form.get("thblrek")),
    }

    if request.method == "POST":
        searched = True

        if not form_data["thblrek"]:
            error = "THBLREK wajib format YYYYMM."
        else:
            query, params = _build_search_query(
                form_data["kategori"],
                form_data["thblrek"],
            )

            if not query:
                error = "Parameter pencarian belum lengkap atau tidak valid."
            else:
                conn = get_connection()
                cur = conn.cursor()
                cur.arraysize = 1000
                try:
                    cur.execute(query, params)
                    columns = [c[0].lower() for c in cur.description]
                    results = [dict(zip(columns, row)) for row in cur.fetchall()]
                except Exception as exc:
                    error = str(exc)
                finally:
                    cur.close()
                    conn.close()

    return render_template(
        "search_idpel.html",
        results=results,
        error=error,
        searched=searched,
        form_data=form_data,
    )
