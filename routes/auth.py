from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from db.oracle import get_connection
import hashlib
from datetime import datetime, timezone

auth = Blueprint('auth', __name__)

# ================= LOGIN =================
@auth.route('/login', methods=['GET', 'POST'])
def login():

    # jika sudah login
    if 'user' in session:
        return redirect(url_for('home'))

    if request.method == 'POST':
        id_user = request.form.get('username')
        password = request.form.get('password')
        remember = request.form.get('remember')  # checkbox "Ingat saya"

        conn = None
        cur = None

        try:
            conn = get_connection()
            cur = conn.cursor()

            cur.execute("""
                SELECT ID_USER, NAMA_USER, PASSWD
                FROM SECMAN.USERTAB
                WHERE ID_USER = :id_user
            """, id_user=id_user)

            user = cur.fetchone()

            if user:
                db_user, nama_user, db_password = user
                password_hash = hashlib.md5(password.encode()).hexdigest()

                if password_hash.lower() == db_password.lower():

                    # ================= SESSION LOGIN =================
                    session['user'] = db_user
                    session['nama'] = nama_user
                    session['last_activity'] = datetime.now(timezone.utc).isoformat()

                    # ================= REMEMBER ME =================
                    if remember:
                        session.permanent = True
                        session['remember'] = True
                    else:
                        session.permanent = False
                        session.pop('remember', None)

                    # 🔔 NOTIFIKASI LOGIN BERHASIL
                    flash(f"Selamat datang, {nama_user} 👋", "success")

                    return redirect(url_for('home'))
                else:
                    flash("Password salah", "danger")
            else:
                flash("User tidak ditemukan", "danger")

        except Exception as e:
            print("LOGIN ERROR:", e)
            flash("Terjadi kesalahan sistem", "danger")

        finally:
            if cur:
                cur.close()
            if conn:
                conn.close()

    return render_template('login.html')


# ================= LOGOUT =================
@auth.route('/logout')
def logout():
    session.clear()
    flash("Anda telah logout", "info")
    return redirect(url_for('auth.login'))