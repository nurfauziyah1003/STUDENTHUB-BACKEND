
from flask import Flask, jsonify, request, session
from flask_cors import CORS
from datetime import timedelta
import sqlite3
import os
import re
import uuid
from werkzeug.security import generate_password_hash, check_password_hash


app = Flask(__name__)


# ==========================================
# KONFIGURASI APLIKASI
# ==========================================

app.secret_key = os.environ.get("SECRET_KEY")

if not app.secret_key:
    raise RuntimeError(
        "SECRET_KEY belum diatur. Atur environment variable SECRET_KEY terlebih dahulu."
    )

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="None",
    SESSION_COOKIE_SECURE=True,
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=30)
)

CORS(
    app,
    supports_credentials=True,
    origins=[
        "http://127.0.0.1:5500",
        "https://studenthub-frontend-tjfo.netlify.app"
    ]
)


# ==========================================
# KONEKSI DATABASE
# ==========================================

def koneksi_db():
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DATABASE = os.environ.get(
        "DATABASE_PATH",
        os.path.join(BASE_DIR, "studenthub.db")
    )

    conn = sqlite3.connect(DATABASE)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row

    return conn


# ==========================================
# MEMBUAT TABEL DATABASE
# ==========================================

def buat_tabel():
    conn = koneksi_db()

    try:
        # Tabel pengguna
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                nama TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Tabel tugas
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tugas (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                course TEXT NOT NULL,
                deadline TEXT NOT NULL,
                priority TEXT NOT NULL,
                completed INTEGER DEFAULT 0,
                user_id TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        # Tabel jadwal kuliah
        conn.execute("""
            CREATE TABLE IF NOT EXISTS jadwal (
                id TEXT PRIMARY KEY,
                course TEXT NOT NULL,
                day TEXT NOT NULL,
                startTime TEXT NOT NULL,
                endTime TEXT NOT NULL,
                room TEXT NOT NULL,
                lecturer TEXT NOT NULL,
                user_id TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        # Tabel anggaran
        conn.execute("""
            CREATE TABLE IF NOT EXISTS anggaran (
                user_id TEXT PRIMARY KEY,
                amount REAL NOT NULL DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        # Tabel transaksi
        conn.execute("""
            CREATE TABLE IF NOT EXISTS transaksi (
                id TEXT PRIMARY KEY,
                type TEXT NOT NULL,
                category TEXT NOT NULL,
                title TEXT NOT NULL,
                amount REAL NOT NULL,
                date TEXT NOT NULL,
                user_id TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        # Tabel target belajar
        conn.execute("""
            CREATE TABLE IF NOT EXISTS study (
                id TEXT PRIMARY KEY,
                topic TEXT NOT NULL,
                duration INTEGER NOT NULL,
                completed INTEGER DEFAULT 0,
                user_id TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        conn.commit()

    finally:
        conn.close()


# ==========================================
# HALAMAN UTAMA
# ==========================================

@app.route("/")
def home():
    return "Selamat datang di Student Hub!"


# ==========================================
# API AUTHENTICATION
# ==========================================

# Registrasi
@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    nama = data.get("nama", "").strip()
    email = data.get("email", "").strip()
    password = data.get("password", "")

    if not nama or not email or not password:
        return jsonify({
            "pesan": "Semua kolom wajib diisi!"
        }), 400

    if len(password) < 8:
        return jsonify({
            "pesan": "Password minimal 8 karakter!"
        }), 400

    if not re.match(r"^[\w.+-]+@[\w-]+\.[\w.-]+$", email):
        return jsonify({
            "pesan": "Format email tidak valid!"
        }), 400

    password_hash = generate_password_hash(password)
    user_id = str(uuid.uuid4())

    conn = koneksi_db()

    try:
        conn.execute("""
            INSERT INTO users (id, nama, email, password_hash)
            VALUES (?, ?, ?, ?)
        """, (user_id, nama, email, password_hash))

        conn.commit()

        return jsonify({
            "pesan": "Registrasi berhasil!"
        }), 201

    except sqlite3.IntegrityError:
        return jsonify({
            "pesan": "Email sudah terdaftar!"
        }), 409

    finally:
        conn.close()


# Login
@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip()
    password = data.get("password", "")

    if not email or not password:
        return jsonify({
            "pesan": "Email dan password wajib diisi!"
        }), 400

    conn = koneksi_db()

    try:
        user = conn.execute("""
            SELECT * FROM users
            WHERE email = ?
        """, (email,)).fetchone()

    finally:
        conn.close()

    if user is None:
        return jsonify({
            "pesan": "Email atau password salah!"
        }), 401

    if not check_password_hash(user["password_hash"], password):
        return jsonify({
            "pesan": "Email atau password salah!"
        }), 401

    session.clear()
    session.permanent = True

    session["user_id"] = user["id"]
    session["nama"] = user["nama"]
    session["email"] = user["email"]

    return jsonify({
        "pesan": "Login berhasil!",
        "pengguna": {
            "id": user["id"],
            "nama": user["nama"],
            "email": user["email"]
        }
    }), 200


# Mengecek pengguna yang sedang login
@app.route("/api/me", methods=["GET"])
def pengguna_saat_ini():
    if "user_id" not in session:
        return jsonify({
            "pesan": "Kamu belum login!"
        }), 401

    return jsonify({
        "pesan": "Pengguna sedang login!",
        "pengguna": {
            "id": session["user_id"],
            "nama": session["nama"],
            "email": session["email"]
        }
    }), 200


# Logout
@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()

    return jsonify({
        "pesan": "Logout berhasil!"
    }), 200


# Mengecek status backend
@app.route("/api/status", methods=["GET"])
def status():
    return jsonify({
        "status": "berhasil",
        "aplikasi": "Student Hub",
        "pesan": "Backend berhasil terhubung!"
    }), 200


# ==========================================
# API TASK MANAGEMENT
# ==========================================

# Menambahkan tugas
@app.route("/api/tugas", methods=["POST"])
def tambah_tugas():
    if "user_id" not in session:
        return jsonify({
            "pesan": "Silakan login terlebih dahulu!"
        }), 401

    data = request.get_json(silent=True) or {}

    kolom = ["id", "title", "course", "deadline", "priority"]

    if not all(data.get(k) for k in kolom):
        return jsonify({
            "pesan": "Data tugas belum lengkap!"
        }), 400

    conn = koneksi_db()

    try:
        conn.execute("""
            INSERT INTO tugas (
                id, title, course, deadline,
                priority, completed, user_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            data["id"],
            data["title"],
            data["course"],
            data["deadline"],
            data["priority"],
            data.get("completed", 0),
            session["user_id"]
        ))

        conn.commit()

    finally:
        conn.close()

    return jsonify({
        "pesan": "Tugas berhasil diterima!",
        "data_tugas": data
    }), 201


# Mengambil tugas
@app.route("/api/tugas", methods=["GET"])
def ambil_tugas():
    if "user_id" not in session:
        return jsonify({
            "pesan": "Silakan login terlebih dahulu!"
        }), 401

    conn = koneksi_db()

    try:
        tugas = conn.execute("""
            SELECT * FROM tugas
            WHERE user_id = ?
        """, (session["user_id"],)).fetchall()

        return jsonify([dict(item) for item in tugas]), 200

    finally:
        conn.close()


# Mengedit tugas
@app.route("/api/tugas/<id>", methods=["PUT"])
def edit_tugas(id):
    if "user_id" not in session:
        return jsonify({
            "pesan": "Silakan login terlebih dahulu!"
        }), 401

    data = request.get_json(silent=True) or {}

    kolom = ["title", "course", "deadline", "priority", "completed"]

    if not all(k in data for k in kolom):
        return jsonify({
            "pesan": "Data tugas belum lengkap!"
        }), 400

    conn = koneksi_db()

    try:
        hasil = conn.execute("""
            UPDATE tugas
            SET title = ?,
                course = ?,
                deadline = ?,
                priority = ?,
                completed = ?
            WHERE id = ? AND user_id = ?
        """, (
            data["title"],
            data["course"],
            data["deadline"],
            data["priority"],
            data["completed"],
            id,
            session["user_id"]
        ))

        conn.commit()

        if hasil.rowcount == 0:
            return jsonify({
                "pesan": "Tugas tidak ditemukan!"
            }), 404

        return jsonify({
            "pesan": "Tugas berhasil diperbarui!"
        }), 200

    finally:
        conn.close()


# Menghapus tugas
@app.route("/api/tugas/<id>", methods=["DELETE"])
def hapus_tugas(id):
    if "user_id" not in session:
        return jsonify({
            "pesan": "Silakan login terlebih dahulu!"
        }), 401

    conn = koneksi_db()

    try:
        hasil = conn.execute("""
            DELETE FROM tugas
            WHERE id = ? AND user_id = ?
        """, (id, session["user_id"]))

        conn.commit()

        if hasil.rowcount == 0:
            return jsonify({
                "pesan": "Tugas tidak ditemukan!"
            }), 404

        return jsonify({
            "pesan": "Tugas berhasil dihapus!"
        }), 200

    finally:
        conn.close()


# ==========================================
# API CLASS SCHEDULE
# ==========================================

# Menambahkan jadwal
@app.route("/api/jadwal", methods=["POST"])
def tambah_jadwal():
    if "user_id" not in session:
        return jsonify({
            "pesan": "Silakan login terlebih dahulu!"
        }), 401

    data = request.get_json(silent=True) or {}

    kolom = [
        "id", "course", "day", "startTime",
        "endTime", "room", "lecturer"
    ]

    if any(not data.get(k) for k in kolom):
        return jsonify({
            "pesan": "Semua data jadwal wajib diisi!"
        }), 400

    conn = koneksi_db()

    try:
        conn.execute("""
            INSERT INTO jadwal (
                id, course, day, startTime, endTime,
                room, lecturer, user_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data["id"],
            data["course"],
            data["day"],
            data["startTime"],
            data["endTime"],
            data["room"],
            data["lecturer"],
            session["user_id"]
        ))

        conn.commit()

    finally:
        conn.close()

    return jsonify({
        "pesan": "Jadwal berhasil ditambahkan!"
    }), 201


# Mengambil jadwal
@app.route("/api/jadwal", methods=["GET"])
def ambil_jadwal():
    if "user_id" not in session:
        return jsonify({
            "pesan": "Silakan login terlebih dahulu!"
        }), 401

    conn = koneksi_db()

    try:
        jadwal = conn.execute("""
            SELECT * FROM jadwal
            WHERE user_id = ?
        """, (session["user_id"],)).fetchall()

        return jsonify([dict(item) for item in jadwal]), 200

    finally:
        conn.close()


# Mengedit jadwal
@app.route("/api/jadwal/<id>", methods=["PUT"])
def edit_jadwal(id):
    if "user_id" not in session:
        return jsonify({
            "pesan": "Silakan login terlebih dahulu!"
        }), 401

    data = request.get_json(silent=True) or {}

    kolom = [
        "course", "day", "startTime",
        "endTime", "room", "lecturer"
    ]

    if any(not data.get(k) for k in kolom):
        return jsonify({
            "pesan": "Semua data jadwal wajib diisi!"
        }), 400

    conn = koneksi_db()

    try:
        hasil = conn.execute("""
            UPDATE jadwal
            SET course = ?,
                day = ?,
                startTime = ?,
                endTime = ?,
                room = ?,
                lecturer = ?
            WHERE id = ? AND user_id = ?
        """, (
            data["course"],
            data["day"],
            data["startTime"],
            data["endTime"],
            data["room"],
            data["lecturer"],
            id,
            session["user_id"]
        ))

        conn.commit()

        if hasil.rowcount == 0:
            return jsonify({
                "pesan": "Jadwal tidak ditemukan!"
            }), 404

        return jsonify({
            "pesan": "Jadwal berhasil diperbarui!"
        }), 200

    finally:
        conn.close()


# Menghapus jadwal
@app.route("/api/jadwal/<id>", methods=["DELETE"])
def hapus_jadwal(id):
    if "user_id" not in session:
        return jsonify({
            "pesan": "Silakan login terlebih dahulu!"
        }), 401

    conn = koneksi_db()

    try:
        hasil = conn.execute("""
            DELETE FROM jadwal
            WHERE id = ? AND user_id = ?
        """, (id, session["user_id"]))

        conn.commit()

        if hasil.rowcount == 0:
            return jsonify({
                "pesan": "Jadwal tidak ditemukan!"
            }), 404

        return jsonify({
            "pesan": "Jadwal berhasil dihapus!"
        }), 200

    finally:
        conn.close()


# ==========================================
# API FINANCE - ANGGARAN
# ==========================================

# Mengambil anggaran
@app.route("/api/anggaran", methods=["GET"])
def ambil_anggaran():
    if "user_id" not in session:
        return jsonify({
            "pesan": "Silakan login terlebih dahulu!"
        }), 401

    conn = koneksi_db()

    try:
        anggaran = conn.execute("""
            SELECT amount FROM anggaran
            WHERE user_id = ?
        """, (session["user_id"],)).fetchone()

        if anggaran is None:
            return jsonify({
                "amount": 0
            }), 200

        return jsonify(dict(anggaran)), 200

    finally:
        conn.close()


# Menyimpan atau memperbarui anggaran
@app.route("/api/anggaran", methods=["POST"])
def simpan_anggaran():
    if "user_id" not in session:
        return jsonify({
            "pesan": "Silakan login terlebih dahulu!"
        }), 401

    data = request.get_json(silent=True) or {}

    if "amount" not in data:
        return jsonify({
            "pesan": "Jumlah anggaran wajib diisi!"
        }), 400

    try:
        amount = float(data["amount"])

        if amount < 0:
            return jsonify({
                "pesan": "Anggaran tidak boleh negatif!"
            }), 400

    except (ValueError, TypeError):
        return jsonify({
            "pesan": "Jumlah anggaran tidak valid!"
        }), 400

    conn = koneksi_db()

    try:
        conn.execute("""
            INSERT INTO anggaran (user_id, amount)
            VALUES (?, ?)
            ON CONFLICT(user_id)
            DO UPDATE SET amount = excluded.amount
        """, (session["user_id"], amount))

        conn.commit()

    finally:
        conn.close()

    return jsonify({
        "pesan": "Anggaran berhasil disimpan!",
        "amount": amount
    }), 200


# ==========================================
# API FINANCE - TRANSAKSI
# ==========================================

# Menambahkan transaksi
@app.route("/api/transaksi", methods=["POST"])
def tambah_transaksi():
    if "user_id" not in session:
        return jsonify({
            "pesan": "Silakan login terlebih dahulu!"
        }), 401

    data = request.get_json(silent=True) or {}

    kolom = [
        "id", "type", "category",
        "title", "amount", "date"
    ]

    if any(data.get(k) is None or data.get(k) == "" for k in kolom):
        return jsonify({
            "pesan": "Semua data transaksi wajib diisi!"
        }), 400

    try:
        amount = float(data["amount"])

        if amount <= 0:
            return jsonify({
                "pesan": "Nominal harus lebih dari 0!"
            }), 400

    except (ValueError, TypeError):
        return jsonify({
            "pesan": "Nominal transaksi tidak valid!"
        }), 400

    if data["type"] not in ["income", "expense"]:
        return jsonify({
            "pesan": "Jenis transaksi tidak valid!"
        }), 400

    conn = koneksi_db()

    try:
        conn.execute("""
            INSERT INTO transaksi (
                id, type, category, title,
                amount, date, user_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            data["id"],
            data["type"],
            data["category"],
            data["title"],
            amount,
            data["date"],
            session["user_id"]
        ))

        conn.commit()

    except sqlite3.IntegrityError:
        return jsonify({
            "pesan": "ID transaksi sudah digunakan!"
        }), 409

    finally:
        conn.close()

    return jsonify({
        "pesan": "Transaksi berhasil ditambahkan!"
    }), 201


# Mengambil transaksi
@app.route("/api/transaksi", methods=["GET"])
def ambil_transaksi():
    if "user_id" not in session:
        return jsonify({
            "pesan": "Silakan login terlebih dahulu!"
        }), 401

    conn = koneksi_db()

    try:
        transaksi = conn.execute("""
            SELECT * FROM transaksi
            WHERE user_id = ?
            ORDER BY date DESC
        """, (session["user_id"],)).fetchall()

        return jsonify([dict(item) for item in transaksi]), 200

    finally:
        conn.close()


# Mengedit transaksi
@app.route("/api/transaksi/<id>", methods=["PUT"])
def edit_transaksi(id):
    if "user_id" not in session:
        return jsonify({
            "pesan": "Silakan login terlebih dahulu!"
        }), 401

    data = request.get_json(silent=True) or {}

    kolom = [
        "type", "category", "title",
        "amount", "date"
    ]

    if any(data.get(k) is None or data.get(k) == "" for k in kolom):
        return jsonify({
            "pesan": "Semua data transaksi wajib diisi!"
        }), 400

    try:
        amount = float(data["amount"])

        if amount <= 0:
            return jsonify({
                "pesan": "Nominal harus lebih dari 0!"
            }), 400

    except (ValueError, TypeError):
        return jsonify({
            "pesan": "Nominal transaksi tidak valid!"
        }), 400

    if data["type"] not in ["income", "expense"]:
        return jsonify({
            "pesan": "Jenis transaksi tidak valid!"
        }), 400

    conn = koneksi_db()

    try:
        hasil = conn.execute("""
            UPDATE transaksi
            SET type = ?,
                category = ?,
                title = ?,
                amount = ?,
                date = ?
            WHERE id = ? AND user_id = ?
        """, (
            data["type"],
            data["category"],
            data["title"],
            amount,
            data["date"],
            id,
            session["user_id"]
        ))

        conn.commit()

        if hasil.rowcount == 0:
            return jsonify({
                "pesan": "Transaksi tidak ditemukan!"
            }), 404

        return jsonify({
            "pesan": "Transaksi berhasil diperbarui!"
        }), 200

    finally:
        conn.close()


# Menghapus transaksi
@app.route("/api/transaksi/<id>", methods=["DELETE"])
def hapus_transaksi(id):
    if "user_id" not in session:
        return jsonify({
            "pesan": "Silakan login terlebih dahulu!"
        }), 401

    conn = koneksi_db()

    try:
        hasil = conn.execute("""
            DELETE FROM transaksi
            WHERE id = ? AND user_id = ?
        """, (id, session["user_id"]))

        conn.commit()

        if hasil.rowcount == 0:
            return jsonify({
                "pesan": "Transaksi tidak ditemukan!"
            }), 404

        return jsonify({
            "pesan": "Transaksi berhasil dihapus!"
        }), 200

    finally:
        conn.close()


# ==========================================
# RESET DATA KEUANGAN
# ==========================================

@app.route("/api/reset-keuangan", methods=["DELETE"])
def reset_keuangan():
    if "user_id" not in session:
        return jsonify({
            "pesan": "Silakan login terlebih dahulu!"
        }), 401

    conn = koneksi_db()

    try:
        conn.execute("""
            DELETE FROM transaksi
            WHERE user_id = ?
        """, (session["user_id"],))

        conn.execute("""
            DELETE FROM anggaran
            WHERE user_id = ?
        """, (session["user_id"],))

        conn.commit()

    except sqlite3.Error:
        conn.rollback()

        return jsonify({
            "pesan": "Gagal mereset data keuangan!"
        }), 500

    finally:
        conn.close()

    return jsonify({
        "pesan": "Data keuangan berhasil direset!"
    }), 200


# ==========================================
# API STUDY PLANNER
# ==========================================

# Mengambil semua target belajar
@app.route("/api/study", methods=["GET"])
def get_study():
    if "user_id" not in session:
        return jsonify({
            "pesan": "Silakan login terlebih dahulu!"
        }), 401

    conn = koneksi_db()

    try:
        study = conn.execute("""
            SELECT * FROM study
            WHERE user_id = ?
            ORDER BY rowid DESC
        """, (session["user_id"],)).fetchall()

        return jsonify([dict(item) for item in study]), 200

    finally:
        conn.close()


# Menambahkan target belajar
@app.route("/api/study", methods=["POST"])
def tambah_study():
    if "user_id" not in session:
        return jsonify({
            "pesan": "Silakan login terlebih dahulu!"
        }), 401

    data = request.get_json(silent=True) or {}

    topic = data.get("topic")
    duration = data.get("duration")

    if not isinstance(topic, str) or not topic.strip():
        return jsonify({
            "pesan": "Topik wajib diisi!"
        }), 400

    try:
        duration = int(duration)

        if duration <= 0:
            return jsonify({
                "pesan": "Durasi harus lebih dari 0!"
            }), 400

    except (ValueError, TypeError):
        return jsonify({
            "pesan": "Durasi tidak valid!"
        }), 400

    study_id = str(uuid.uuid4())

    conn = koneksi_db()

    try:
        conn.execute("""
            INSERT INTO study (
                id, topic, duration, completed, user_id
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            study_id,
            topic.strip(),
            duration,
            0,
            session["user_id"]
        ))

        conn.commit()

        return jsonify({
            "pesan": "Target belajar berhasil ditambahkan!",
            "id": study_id
        }), 201

    finally:
        conn.close()


# Mengubah status target belajar
@app.route("/api/study/<id>", methods=["PUT"])
def edit_study(id):
    if "user_id" not in session:
        return jsonify({
            "pesan": "Silakan login terlebih dahulu!"
        }), 401

    data = request.get_json(silent=True) or {}

    if "completed" not in data:
        return jsonify({
            "pesan": "Status target belajar wajib dikirim!"
        }), 400

    conn = koneksi_db()

    try:
        hasil = conn.execute("""
            UPDATE study
            SET completed = ?
            WHERE id = ? AND user_id = ?
        """, (
            int(bool(data["completed"])),
            id,
            session["user_id"]
        ))

        conn.commit()

        if hasil.rowcount == 0:
            return jsonify({
                "pesan": "Target belajar tidak ditemukan!"
            }), 404

        return jsonify({
            "pesan": "Status target belajar berhasil diperbarui!"
        }), 200

    finally:
        conn.close()


# Menghapus target belajar
@app.route("/api/study/<id>", methods=["DELETE"])
def hapus_study(id):
    if "user_id" not in session:
        return jsonify({
            "pesan": "Silakan login terlebih dahulu!"
        }), 401

    conn = koneksi_db()

    try:
        hasil = conn.execute("""
            DELETE FROM study
            WHERE id = ? AND user_id = ?
        """, (
            id,
            session["user_id"]
        ))

        conn.commit()

        if hasil.rowcount == 0:
            return jsonify({
                "pesan": "Target belajar tidak ditemukan!"
            }), 404

        return jsonify({
            "pesan": "Target belajar berhasil dihapus!"
        }), 200

    finally:
        conn.close()


# ==========================================
# MENJALANKAN SERVER
# ==========================================

# Membuat tabel database saat aplikasi dimuat
buat_tabel()


if __name__ == "__main__":

    DEBUG_MODE = os.environ.get(
        "FLASK_DEBUG", "False"
    ).lower() == "true"

    app.run(debug=DEBUG_MODE)
