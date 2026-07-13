"""
Script inisialisasi database SQLite untuk CloudLab Manager.
Jalankan sekali sebelum menjalankan app.py:

    python database_setup.py

Perbaikan dari versi awal:
- Password TIDAK disimpan sebagai plaintext, melainkan di-hash
  menggunakan werkzeug.security (scrypt/pbkdf2), sesuai praktik
  keamanan minimum untuk aplikasi yang punya sistem login.
- Kolom "email" ditambahkan untuk mendukung fitur registrasi mandiri.
- Tabel "activity_log" ditambahkan untuk mencatat riwayat aktivitas
  tiap user (login, logout, register, deploy/start/stop/terminate
  instance, upload/download/hapus file) -- ditampilkan di dashboard.
"""

import os
import sqlite3
from werkzeug.security import generate_password_hash

# Kalau dijalankan di Docker, DATA_DIR diarahkan ke volume /app/data supaya
# database tetap ada walau container dibuat ulang. Di luar Docker (lokal),
# default-nya folder saat ini.
DATA_DIR = os.getenv("DATA_DIR", ".")
os.makedirs(DATA_DIR, exist_ok=True)
DB_NAME = os.path.join(DATA_DIR, "cloudlab.db")


def main():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('admin', 'user')),
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
        """
    )

    # Migrasi ringan: kalau database lama belum punya kolom "email"
    # (dibuat sebelum fitur registrasi ada), tambahkan tanpa menghapus data.
    existing_cols = [row[1] for row in cursor.execute("PRAGMA table_info(users)").fetchall()]
    if "email" not in existing_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN email TEXT")
    if "created_at" not in existing_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN created_at TEXT")

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS activity_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            role TEXT NOT NULL,
            action TEXT NOT NULL,
            detail TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
        """
    )

    dummy_users = [
        ("admin", "admin@cloudlab.local", "admin123", "admin"),
        ("praktikan", "praktikan@cloudlab.local", "mhs123", "user"),
    ]

    for username, email, plain_password, role in dummy_users:
        cursor.execute(
            """
            INSERT OR IGNORE INTO users (username, email, password_hash, role)
            VALUES (?, ?, ?, ?)
            """,
            (username, email, generate_password_hash(plain_password), role),
        )

    conn.commit()
    conn.close()
    print(f"Database '{DB_NAME}' berhasil dibuat/diperbarui.")
    print("Akun dummy:")
    print("  - admin      / admin123  (role: admin)")
    print("  - praktikan  / mhs123    (role: user)")


if __name__ == "__main__":
    main()
