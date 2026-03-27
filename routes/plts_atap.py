from flask import Blueprint, render_template, request, send_file
import os
from datetime import datetime
from dateutil.relativedelta import relativedelta

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from db.oracle import get_connection

plts_atap_bp = Blueprint(
    "plts_atap",
    __name__,
    url_prefix="/data-rutin/plts-atap-net-kwh"
)


# ======================================================
# FUNCTION HITUNG BULAN
# ======================================================
def get_thblrek():
    today = datetime.today()
    thblrek_n = today.strftime("%Y%m")

    prev_month = today - relativedelta(months=1)
    thblrek_n1 = prev_month.strftime("%Y%m")

    return thblrek_n, thblrek_n1


# ======================================================
# HALAMAN VIEW
# ======================================================
@plts_atap_bp.route("/", methods=["GET"])
def index():
    thblrek_n, thblrek_n1 = get_thblrek()

    return render_template(
        "plts_atap/index.html",
        bulan_n=thblrek_n[4:6],
        tahun_n=thblrek_n[0:4],
        bulan_n1=thblrek_n1[4:6],
        tahun_n1=thblrek_n1[0:4],
    )

# ======================================================
# FUNCTION AMBIL SEMUA DATA
# ======================================================
def get_all_data(thblrek_n, thblrek_n1):

    conn = get_connection()
    cursor = conn.cursor()

    # ================= SHEET 1 =================
    cursor.execute(f"""
        SELECT * 
        FROM MDARAJATUNMUDZAKIR.PLTS_MASTER_{thblrek_n1}
    """)
    sheet1_data = cursor.fetchall()
    sheet1_columns = [col[0] for col in cursor.description]

    # ================= SHEET 2 =================
    cursor.execute("""
    SELECT a.NO,
       a.KETERANGAN,
       a.GOL_TARIF,
       a.UNITUPI,
       a.NAMAUPI,
       a.UNITAP,
       a.NAMAAP,
       a.UNITUP,
       a.NAMAUP,
       a.THBLREK,
       a.THBLMUT,
       a.JAMNYALA,
       a.IDPEL,
       a.NAMA,
       a.TARIF,
       a.DAYA,
       a.KOGOL,
       a.KDPT,
       a.KAPASITAS_PLTS_ATAP,
       a.ALAMAT,
       a.NOSLO_LITTR,
       a.NOREGSLO,
       a.MERK_SURYA,
       a.TYPE_SURYA,
       a.BADANUSAHA,
       a.RP_TARIF,
       a.RP_RM,
       a.SLALWBP_IMP,
       a.SAHLWBP_IMP,
       a.SLAWBP_IMP,
       a.SAHWBP_IMP,
       a.SLAKVARH_IMP,
       a.SAHKVARH_IMP,
       a.SLALWBP_EXP,
       a.SAHLWBP_EXP,
       a.SLAWBP_EXP,
       a.SAHWBP_EXP,
       a.SLAKVARH_EXP,
       a.SAHKVARH_EXP,
       a.PEMKWH_REAL_KWH_IMP,
       a.PEMKWH_REAL_KWH_EXP,
       a.PEMKWH_NET_TGH_REKENING,
       a.KELKVARH_NET,
       a.RPPTL_NET_TGH_REKENING,
       a.RP_PPJ,
       a.RP_PPN,
       a.RPANGS,
       a.RPBPTRAFO,
       a.RPSEWATRAFO,
       a.RPSEWAKAP,
       a.RP_MATERAI,
       a.RP_TOTAL,
       a.KWH_SALDO_AWAL,
       a.KWH_EXPORT_BULAN_BERJALAN,
       a.OFFSET_KWH_EXP_BULAN_BERJALAN,
       a.KWH_SALDO_AKHIR,
       a.LWPB_65_PERSEN,
       a.MAX_OFFSET,
       a.KETERANGAN_2,
       a.PEMKWH_REAL_KWH_EXP2 AS PEMKWH_REAL_KWH_EXPORT_BILLING,
       SUKMAPRIYO.cek_pengukuran(a.TARIF, a.DAYA) AS SEGMEN_TEGANGAN,
       p.KAPASITAS_MODUL_PLTS_ATAP,
       a.STATUS_PLG_PLTS,
       k.KOORDINAT_X,
       k.KOORDINAT_Y
FROM sukmapriyo.PLTS_ATAP_TEMP a
LEFT JOIN bill52.dil_plts_atap_new p
       ON p.IDPEL = a.IDPEL
LEFT JOIN bill52.dil_koordinat k
       ON k.IDPEL = a.IDPEL
WHERE a.THBLREK = :thblrek_n
ORDER BY a.IDPEL ASC
    """, {"thblrek_n": thblrek_n})

    sheet2_data = cursor.fetchall()
    sheet2_columns = [col[0] for col in cursor.description]

    # ================= SHEET 3 =================
    cursor.execute("""
    select * from (
select NO,
       KETERANGAN,
       GOL_TARIF,
       UNITUPI,
       NAMAUPI,
       UNITAP,
       NAMAAP,
       UNITUP,
       NAMAUP,
       THBLREK,
       THBLMUT,
       JAMNYALA,
       Idpel,
       nama,
       TARIF,
       DAYA,
       KOGOL,
       KDPT,
       KAPASITAS_PLTS_ATAP,
       ALAMAT,
       RP_TARIF,
       RP_RM,
       SLALWBP_IMP,
       SAHLWBP_IMP,
       SLAWBP_IMP,
       SAHWBP_IMP,
       SLAKVARH_IMP,
       SAHKVARH_IMP,
       SLALWBP_EXP,
       SAHLWBP_EXP,
       SLAWBP_EXP,
       SAHWBP_EXP,
       SLAKVARH_EXP,
       SAHKVARH_EXP,
       PEMKWH_REAL_KWH_IMP,
       PEMKWH_REAL_KWH_EXP,
       PEMKWH_NET_TGH_REKENING,
       KELKVARH_NET,
       RPPTL_NET_TGH_REKENING,
       RP_PPJ,
       RP_PPN,
       RPANGS,
       RPBPTRAFO,
       RPSEWATRAFO,
       RPSEWAKAP,
       RP_MATERAI,
       RP_TOTAL,
       KWH_SALDO_AWAL,
       KWH_EXPORT_BULAN_BERJALAN,
       OFFSET_KWH_EXP_BULAN_BERJALAN,
       KWH_SALDO_AKHIR,
       LWPB_65_PERSEN,
       MAX_OFFSET,
       KETERANGAN_2,
       --PEMKWH_REAL_KWH_EXP2 as PEMKWH_REAL_KWH_EXPORT_BILLING,
       SUKMAPRIYO.cek_pengukuran(TARIF,DAYA)SEGMEN_TEGANGAN,
       (select kwh_saldo_akhir
          from sukmapriyo.plts_atap_rev
         where idpel = a.idpel
           and thblrek = :thblrek_n1)saldobulanlalu 
  from sukmapriyo.plts_atap_rev a
 where thblrek = :thblrek_n                
and kwh_saldo_awal>'0')
 where saldobulanlalu is null
    """, {
    "thblrek_n": thblrek_n,
    "thblrek_n1": thblrek_n1
})

    sheet3_data = cursor.fetchall()
    sheet3_columns = [col[0] for col in cursor.description]

    # ================= SHEET 4 =================
    cursor.execute("""
    select * from (
select NO,
       KETERANGAN,
       GOL_TARIF,
       UNITUPI,
       NAMAUPI,
       UNITAP,
       NAMAAP,
       UNITUP,
       NAMAUP,
       THBLREK,
       THBLMUT,
       JAMNYALA,
       Idpel,
       nama,
       TARIF,
       DAYA,
       KOGOL,
       KDPT,
       KAPASITAS_PLTS_ATAP,
       ALAMAT,
       RP_TARIF,
       RP_RM,
       SLALWBP_IMP,
       SAHLWBP_IMP,
       SLAWBP_IMP,
       SAHWBP_IMP,
       SLAKVARH_IMP,
       SAHKVARH_IMP,
       SLALWBP_EXP,
       SAHLWBP_EXP,
       SLAWBP_EXP,
       SAHWBP_EXP,
       SLAKVARH_EXP,
       SAHKVARH_EXP,
       PEMKWH_REAL_KWH_IMP,
       PEMKWH_REAL_KWH_EXP,
       PEMKWH_NET_TGH_REKENING,
       KELKVARH_NET,
       RPPTL_NET_TGH_REKENING,
       RP_PPJ,
       RP_PPN,
       RPANGS,
       RPBPTRAFO,
       RPSEWATRAFO,
       RPSEWAKAP,
       RP_MATERAI,
       RP_TOTAL,
       KWH_SALDO_AWAL,
       KWH_EXPORT_BULAN_BERJALAN,
       OFFSET_KWH_EXP_BULAN_BERJALAN,
       KWH_SALDO_AKHIR,
       LWPB_65_PERSEN,
       MAX_OFFSET,
       KETERANGAN_2,
       --PEMKWH_REAL_KWH_EXP2 as PEMKWH_REAL_KWH_EXPORT_BILLING,
       SUKMAPRIYO.cek_pengukuran(TARIF,DAYA)SEGMEN_TEGANGAN,
       (select kwh_saldo_akhir
          from sukmapriyo.plts_atap_rev
         where idpel = a.idpel
           and thblrek = :thblrek_n)saldobulanlalu 
  from sukmapriyo.plts_atap_rev a
 where thblrek = :thblrek_n1                       
 and kwh_saldo_aKHIR>'0')
 where saldobulanlalu is null
    """, {
    "thblrek_n": thblrek_n,
    "thblrek_n1": thblrek_n1
})

    sheet4_data = cursor.fetchall()
    sheet4_columns = [col[0] for col in cursor.description]

    # ================= SHEET 5 =================
    cursor.execute("""
    select unitupi,
       sukmapriyo.f_ambilnamaupi(unitup)nama_upi,
       unitap,
       sukmapriyo.f_ambilnamaap(unitup)nama_ap,
       unitup,
       sukmapriyo.f_ambilnamaup(unitup)nama_up,
       IDPEL,
       TARIF,
       DAYA,
       JENIS_MUTASI,
       THBLMUT,
       nvl(TGLBATAL,TGLBATAL_new) tglbatal,
       case
         when (TGLBATAL is not null) then
          BATALBY
         when  TGLBATAL_NEW is not null then
          batalby_new
         else
          null
       end BATALBY,
       CASE
         WHEN JENIS_MUTASI LIKE '%N%' THEN
          '(-) BONGKAR'
         WHEN TARIF LIKE '%T%' THEN
          '(-) MIGRASI KE PREPAID'
         WHEN (TGLBATAL is not null  or TGLBATAL_new is not null )THEN
          '(-) MASTER PLTS ATAP NONAKTIF'
         WHEN JENIS_MUTASI LIKE '%P%' THEN
          '(+) PASKEM'
         ELSE
          ''
       END KETERANGAN
  from (select a.unitupi,
               a.unitap,
               a.unitup,
               a.idpel,
               sukmapriyo.f_tarif(a.idpel) tarif,
               sukmapriyo.f_daya(a.idpel) daya,
               sukmapriyo.f_jenis_mk(a.idpel) Jenis_mutasi,
               (select thblmut from bill52.dil_pdl where idpel = a.idpel) thblmut,
               (select tglbatal
                  from bill52.dil_plts_atap
                 where idpel = a.idpel) tglbatal,
               (select tglbatal
                  from bill52.dil_plts_atap_new
                 where idpel = a.idpel) tglbatal_new,
               (select petugascatat
                  from bill52.dil_plts_atap
                 where idpel = a.idpel) batalby,
                (select petugascatat
                  from bill52.dil_plts_atap_new
                 where idpel = a.idpel) batalby_new
          from emulsion.bill_plts_atap a
         where (a.thblrek, a.idpel) in
               (select thblrek, idpel
                  from emulsion.bill_plts_atap a
                 where thblrek = :thblrek_n1
                   and not exists (select *
                          from emulsion.bill_plts_atap x
                         where x.idpel = a.idpel
                           and thblrek = :thblrek_n))) 
    """, {
    "thblrek_n": thblrek_n,
    "thblrek_n1": thblrek_n1
})

    sheet5_data = cursor.fetchall()
    sheet5_columns = [col[0] for col in cursor.description]

    cursor.close()
    conn.close()

    return {
        "sheet1": (sheet1_columns, sheet1_data),
        "sheet2": (sheet2_columns, sheet2_data),
        "sheet3": (sheet3_columns, sheet3_data),
        "sheet4": (sheet4_columns, sheet4_data),
        "sheet5": (sheet5_columns, sheet5_data),
    }

# ======================================================
# PREVIEW DATA
# ======================================================
@plts_atap_bp.route("/preview", methods=["POST"])
def preview():

    bulan_n = request.form.get("bulan_n")
    tahun_n = request.form.get("tahun_n")
    bulan_n1 = request.form.get("bulan_n1")
    tahun_n1 = request.form.get("tahun_n1")

    thblrek_n = tahun_n + bulan_n
    thblrek_n1 = tahun_n1 + bulan_n1

    # Ambil full data
    data_full = get_all_data(thblrek_n, thblrek_n1)

    # =========================
    # HITUNG TOTAL ASLI
    # =========================
    total_data = {}
    for k, (cols, rows) in data_full.items():
        total_data[k] = len(rows)

    # =========================
    # LIMIT PREVIEW 10 ROW
    # =========================
    data_limited = limit_data(data_full)

    return render_template(
        "plts_atap/preview.html",
        data=data_limited,
        total_data=total_data,   # ← kirim total asli
        thblrek_n=thblrek_n,
        thblrek_n1=thblrek_n1,
        max_preview=MAX_PREVIEW
    )


# ======================================================
# LIMIT FUNCTION
# ======================================================
MAX_PREVIEW = 10

def limit_data(data):
    limited = {}
    for k, (cols, rows) in data.items():
        limited[k] = (cols, rows[:MAX_PREVIEW])
    return limited

# ======================================================
# EXPORT EXCEL
# ======================================================
@plts_atap_bp.route("/export", methods=["POST"])
def export_excel():

    # ================= AMBIL DATA DARI FORM =================
    bulan_n = request.form.get("bulan_n")
    tahun_n = request.form.get("tahun_n")

    bulan_n1 = request.form.get("bulan_n1")
    tahun_n1 = request.form.get("tahun_n1")

    # Jika user tidak isi (fallback ke default)
    if not bulan_n or not tahun_n:
        thblrek_n, _ = get_thblrek()
    else:
        thblrek_n = tahun_n + bulan_n

    if not bulan_n1 or not tahun_n1:
        _, thblrek_n1 = get_thblrek()
    else:
        thblrek_n1 = tahun_n1 + bulan_n1

    # ================= KONEKSI DATABASE =================
    conn = get_connection()
    cursor = conn.cursor()

    # =====================================================
    # SHEET 1 (MASTER N-1)
    # =====================================================
    query_sheet1 = f"""
        SELECT * 
        FROM MDARAJATUNMUDZAKIR.PLTS_MASTER_{thblrek_n1}
    """
    cursor.execute(query_sheet1)
    sheet1_data = cursor.fetchall()
    sheet1_columns = [col[0] for col in cursor.description]

    # =====================================================
    # SHEET 2 (BULAN N)
    # =====================================================
    cursor.execute("""
    SELECT a.NO,
       a.KETERANGAN,
       a.GOL_TARIF,
       a.UNITUPI,
       a.NAMAUPI,
       a.UNITAP,
       a.NAMAAP,
       a.UNITUP,
       a.NAMAUP,
       a.THBLREK,
       a.THBLMUT,
       a.JAMNYALA,
       a.IDPEL,
       a.NAMA,
       a.TARIF,
       a.DAYA,
       a.KOGOL,
       a.KDPT,
       a.KAPASITAS_PLTS_ATAP,
       a.ALAMAT,
       a.NOSLO_LITTR,
       a.NOREGSLO,
       a.MERK_SURYA,
       a.TYPE_SURYA,
       a.BADANUSAHA,
       a.RP_TARIF,
       a.RP_RM,
       a.SLALWBP_IMP,
       a.SAHLWBP_IMP,
       a.SLAWBP_IMP,
       a.SAHWBP_IMP,
       a.SLAKVARH_IMP,
       a.SAHKVARH_IMP,
       a.SLALWBP_EXP,
       a.SAHLWBP_EXP,
       a.SLAWBP_EXP,
       a.SAHWBP_EXP,
       a.SLAKVARH_EXP,
       a.SAHKVARH_EXP,
       a.PEMKWH_REAL_KWH_IMP,
       a.PEMKWH_REAL_KWH_EXP,
       a.PEMKWH_NET_TGH_REKENING,
       a.KELKVARH_NET,
       a.RPPTL_NET_TGH_REKENING,
       a.RP_PPJ,
       a.RP_PPN,
       a.RPANGS,
       a.RPBPTRAFO,
       a.RPSEWATRAFO,
       a.RPSEWAKAP,
       a.RP_MATERAI,
       a.RP_TOTAL,
       a.KWH_SALDO_AWAL,
       a.KWH_EXPORT_BULAN_BERJALAN,
       a.OFFSET_KWH_EXP_BULAN_BERJALAN,
       a.KWH_SALDO_AKHIR,
       a.LWPB_65_PERSEN,
       a.MAX_OFFSET,
       a.KETERANGAN_2,
       a.PEMKWH_REAL_KWH_EXP2 AS PEMKWH_REAL_KWH_EXPORT_BILLING,
       SUKMAPRIYO.cek_pengukuran(a.TARIF, a.DAYA) AS SEGMEN_TEGANGAN,
       p.KAPASITAS_MODUL_PLTS_ATAP,
       a.STATUS_PLG_PLTS,
       k.KOORDINAT_X,
       k.KOORDINAT_Y,
        SUKMAPRIYO.F$FKM_IDPEL_thblrek(a.UNITUPI, a.IDPEL, a.THBLREK) as FAKM,
       SUKMAPRIYO.F$FRT_IDPEL_thblrek(a.UNITUPI, a.idpel, a.thblrek) as FRT,
       sukmapriyo.f$ket_subsidi(a.tarif, a.daya) as keterangan_subsidi,
       SUKMAPRIYO.f_nama_pemda (a.idpel) as nama_pemda 
FROM sukmapriyo.PLTS_ATAP_TEMP a
LEFT JOIN bill52.dil_plts_atap_new p
       ON p.IDPEL = a.IDPEL
LEFT JOIN bill52.dil_koordinat k
       ON k.IDPEL = a.IDPEL
WHERE a.THBLREK = :thblrek_n
ORDER BY a.IDPEL ASC
    """, {"thblrek_n": thblrek_n})

    sheet2_data = cursor.fetchall()
    sheet2_columns = [col[0] for col in cursor.description]

    # =====================================================
    # SHEET 3 (PLUS)
    # =====================================================
    cursor.execute("""
    select * from (
select NO,
       KETERANGAN,
       GOL_TARIF,
       UNITUPI,
       NAMAUPI,
       UNITAP,
       NAMAAP,
       UNITUP,
       NAMAUP,
       THBLREK,
       THBLMUT,
       JAMNYALA,
       Idpel,
       nama,
       TARIF,
       DAYA,
       KOGOL,
       KDPT,
       KAPASITAS_PLTS_ATAP,
       ALAMAT,
       RP_TARIF,
       RP_RM,
       SLALWBP_IMP,
       SAHLWBP_IMP,
       SLAWBP_IMP,
       SAHWBP_IMP,
       SLAKVARH_IMP,
       SAHKVARH_IMP,
       SLALWBP_EXP,
       SAHLWBP_EXP,
       SLAWBP_EXP,
       SAHWBP_EXP,
       SLAKVARH_EXP,
       SAHKVARH_EXP,
       PEMKWH_REAL_KWH_IMP,
       PEMKWH_REAL_KWH_EXP,
       PEMKWH_NET_TGH_REKENING,
       KELKVARH_NET,
       RPPTL_NET_TGH_REKENING,
       RP_PPJ,
       RP_PPN,
       RPANGS,
       RPBPTRAFO,
       RPSEWATRAFO,
       RPSEWAKAP,
       RP_MATERAI,
       RP_TOTAL,
       KWH_SALDO_AWAL,
       KWH_EXPORT_BULAN_BERJALAN,
       OFFSET_KWH_EXP_BULAN_BERJALAN,
       KWH_SALDO_AKHIR,
       LWPB_65_PERSEN,
       MAX_OFFSET,
       KETERANGAN_2,
       --PEMKWH_REAL_KWH_EXP2 as PEMKWH_REAL_KWH_EXPORT_BILLING,
       SUKMAPRIYO.cek_pengukuran(TARIF,DAYA)SEGMEN_TEGANGAN,
       (select kwh_saldo_akhir
          from sukmapriyo.plts_atap_rev
         where idpel = a.idpel
           and thblrek = :thblrek_n1)saldobulanlalu 
  from sukmapriyo.plts_atap_rev a
 where thblrek = :thblrek_n                
and kwh_saldo_awal>'0')
 where saldobulanlalu is null
    """, {
        "thblrek_n": thblrek_n,
        "thblrek_n1": thblrek_n1
    })

    sheet3_data = cursor.fetchall()
    sheet3_columns = [col[0] for col in cursor.description]

    # =====================================================
    # SHEET 4 (MINUS)
    # =====================================================
    cursor.execute("""
    select * from (
select NO,
       KETERANGAN,
       GOL_TARIF,
       UNITUPI,
       NAMAUPI,
       UNITAP,
       NAMAAP,
       UNITUP,
       NAMAUP,
       THBLREK,
       THBLMUT,
       JAMNYALA,
       Idpel,
       nama,
       TARIF,
       DAYA,
       KOGOL,
       KDPT,
       KAPASITAS_PLTS_ATAP,
       ALAMAT,
       RP_TARIF,
       RP_RM,
       SLALWBP_IMP,
       SAHLWBP_IMP,
       SLAWBP_IMP,
       SAHWBP_IMP,
       SLAKVARH_IMP,
       SAHKVARH_IMP,
       SLALWBP_EXP,
       SAHLWBP_EXP,
       SLAWBP_EXP,
       SAHWBP_EXP,
       SLAKVARH_EXP,
       SAHKVARH_EXP,
       PEMKWH_REAL_KWH_IMP,
       PEMKWH_REAL_KWH_EXP,
       PEMKWH_NET_TGH_REKENING,
       KELKVARH_NET,
       RPPTL_NET_TGH_REKENING,
       RP_PPJ,
       RP_PPN,
       RPANGS,
       RPBPTRAFO,
       RPSEWATRAFO,
       RPSEWAKAP,
       RP_MATERAI,
       RP_TOTAL,
       KWH_SALDO_AWAL,
       KWH_EXPORT_BULAN_BERJALAN,
       OFFSET_KWH_EXP_BULAN_BERJALAN,
       KWH_SALDO_AKHIR,
       LWPB_65_PERSEN,
       MAX_OFFSET,
       KETERANGAN_2,
       --PEMKWH_REAL_KWH_EXP2 as PEMKWH_REAL_KWH_EXPORT_BILLING,
       SUKMAPRIYO.cek_pengukuran(TARIF,DAYA)SEGMEN_TEGANGAN,
       (select kwh_saldo_akhir
          from sukmapriyo.plts_atap_rev
         where idpel = a.idpel
           and thblrek = :thblrek_n)saldobulanlalu 
  from sukmapriyo.plts_atap_rev a
 where thblrek = :thblrek_n1                       
 and kwh_saldo_aKHIR>'0')
 where saldobulanlalu is null 
    """, {
        "thblrek_n": thblrek_n,
        "thblrek_n1": thblrek_n1
    })

    sheet4_data = cursor.fetchall()
    sheet4_columns = [col[0] for col in cursor.description]

    # =====================================================
    # SHEET 5 (PLUS MINUS)
    # =====================================================
    cursor.execute("""
    select unitupi,
       sukmapriyo.f_ambilnamaupi(unitup)nama_upi,
       unitap,
       sukmapriyo.f_ambilnamaap(unitup)nama_ap,
       unitup,
       sukmapriyo.f_ambilnamaup(unitup)nama_up,
       IDPEL,
       TARIF,
       DAYA,
       JENIS_MUTASI,
       THBLMUT,
       nvl(TGLBATAL,TGLBATAL_new) tglbatal,
       case
         when (TGLBATAL is not null) then
          BATALBY
         when  TGLBATAL_NEW is not null then
          batalby_new
         else
          null
       end BATALBY,
       CASE
         WHEN JENIS_MUTASI LIKE '%N%' THEN
          '(-) BONGKAR'
         WHEN TARIF LIKE '%T%' THEN
          '(-) MIGRASI KE PREPAID'
         WHEN (TGLBATAL is not null  or TGLBATAL_new is not null )THEN
          '(-) MASTER PLTS ATAP NONAKTIF'
         WHEN JENIS_MUTASI LIKE '%P%' THEN
          '(+) PASKEM'
         ELSE
          ''
       END KETERANGAN
  from (select a.unitupi,
               a.unitap,
               a.unitup,
               a.idpel,
               sukmapriyo.f_tarif(a.idpel) tarif,
               sukmapriyo.f_daya(a.idpel) daya,
               sukmapriyo.f_jenis_mk(a.idpel) Jenis_mutasi,
               (select thblmut from bill52.dil_pdl where idpel = a.idpel) thblmut,
               (select tglbatal
                  from bill52.dil_plts_atap
                 where idpel = a.idpel) tglbatal,
               (select tglbatal
                  from bill52.dil_plts_atap_new
                 where idpel = a.idpel) tglbatal_new,
               (select petugascatat
                  from bill52.dil_plts_atap
                 where idpel = a.idpel) batalby,
                (select petugascatat
                  from bill52.dil_plts_atap_new
                 where idpel = a.idpel) batalby_new
          from emulsion.bill_plts_atap a
         where (a.thblrek, a.idpel) in
               (select thblrek, idpel
                  from emulsion.bill_plts_atap a
                 where thblrek = :thblrek_n1
                   and not exists (select *
                          from emulsion.bill_plts_atap x
                         where x.idpel = a.idpel
                           and thblrek = :thblrek_n))) 
    """, {
        "thblrek_n": thblrek_n,
        "thblrek_n1": thblrek_n1
    })

    sheet5_data = cursor.fetchall()
    sheet5_columns = [col[0] for col in cursor.description]

    # =====================================================
    # LOAD TEMPLATE
    # =====================================================
    from flask import current_app
    from io import BytesIO

    base_dir = current_app.root_path
    template_path = os.path.join(base_dir, "templates_excel", "PLTS_ATAP.xlsx")

    wb = load_workbook(template_path)

    def fill_sheet(ws, columns, data):
        for col_num, column_title in enumerate(columns, 1):
            ws.cell(row=1, column=col_num, value=column_title)

        for row_num, row_data in enumerate(data, 2):
            for col_num, cell_value in enumerate(row_data, 1):
                ws.cell(row=row_num, column=col_num, value=cell_value)

    # =====================================================
    # ISI SHEET
    # =====================================================
    wb.active.title = thblrek_n1
    fill_sheet(wb[thblrek_n1], sheet1_columns, sheet1_data)

    ws2 = wb.create_sheet(thblrek_n)
    fill_sheet(ws2, sheet2_columns, sheet2_data)

    ws3 = wb.create_sheet("PLUS")
    fill_sheet(ws3, sheet3_columns, sheet3_data)

    ws4 = wb.create_sheet("MINUS")
    fill_sheet(ws4, sheet4_columns, sheet4_data)

    ws5 = wb.create_sheet("PLUS_MINUS")
    fill_sheet(ws5, sheet5_columns, sheet5_data)

    # =====================================================
    # EXPORT TANPA SIMPAN FILE DI DISK
    # =====================================================
    output = BytesIO()
    wb.save(output)
    output.seek(0)

    cursor.close()
    conn.close()

    return send_file(
        output,
        as_attachment=True,
        download_name=f"PLTS_ATAP_NET_KWH_{thblrek_n}.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )