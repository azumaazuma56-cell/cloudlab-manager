"""
CloudLab Manager - Backend API
--------------------------------
Fitur:
1. Password di-hash (werkzeug.security), tidak pernah plaintext.
2. Login menghasilkan token sesi; endpoint sensitif diproteksi
   decorator @login_required (opsional dibatasi per-role).
3. Registrasi mandiri (self-service) untuk role "user" -- role "admin"
   tidak bisa dibuat lewat form publik, hanya lewat seed database.
4. Kredensial & konfigurasi Ministack/LocalStack diambil dari .env.
5. EC2: list, deploy (run_instances), start, stop, reboot, terminate.
6. S3: list, upload (dengan validasi ukuran & ekstensi), download, delete.
7. Statistik ringkas (/api/stats) dan riwayat aktivitas (/api/activity-log)
   untuk melengkapi dashboard admin & user.
8. Struktur respons konsisten: {"status": "success"/"error", ...}
"""

import os
import re
import sqlite3
import secrets
import functools
from datetime import datetime

import boto3
from botocore.exceptions import ClientError
from dotenv import load_dotenv
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

load_dotenv()

app = Flask(__name__)
CORS(app)  # Mengizinkan frontend (port berbeda / file://) mengakses API ini

# --------------------------------------------------------------------------
# Konfigurasi
# --------------------------------------------------------------------------
LOCALSTACK_ENDPOINT = os.getenv("LOCALSTACK_ENDPOINT", "http://localhost:4566")
AWS_CREDENTIALS = {
    "aws_access_key_id": os.getenv("AWS_ACCESS_KEY_ID", "test"),
    "aws_secret_access_key": os.getenv("AWS_SECRET_ACCESS_KEY", "test"),
    "region_name": os.getenv("AWS_REGION", "us-east-1"),
}
BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "ember-data-akademik-lokal")
DATA_DIR = os.getenv("DATA_DIR", ".")
DB_NAME = os.path.join(DATA_DIR, "cloudlab.db")

# Validasi upload: batas ukuran & ekstensi yang diblokir demi keamanan
# lingkungan praktikum bersama (mencegah upload skrip yang bisa dieksekusi).
MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB
BLOCKED_EXTENSIONS = {".exe", ".sh", ".bat", ".cmd", ".msi", ".com", ".jar"}

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

ec2 = boto3.client("ec2", endpoint_url=LOCALSTACK_ENDPOINT, **AWS_CREDENTIALS)
s3 = boto3.client("s3", endpoint_url=LOCALSTACK_ENDPOINT, **AWS_CREDENTIALS)

# Token sesi disimpan di memori: { token: {"username": ..., "role": ...} }
# Catatan: untuk skala produksi sebaiknya pakai Redis / JWT dengan expiry.
# Untuk Tugas Besar, penyimpanan in-memory ini cukup dan mudah dijelaskan.
active_sessions = {}


def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_bucket_exists():
    try:
        s3.head_bucket(Bucket=BUCKET_NAME)
    except ClientError:
        s3.create_bucket(Bucket=BUCKET_NAME)


def log_activity(username, role, action, detail=""):
    """Mencatat satu baris riwayat aktivitas. Dipanggil di setiap aksi
    penting supaya admin & user bisa audit apa yang terjadi di lab."""
    try:
        conn = get_db_connection()
        conn.execute(
            "INSERT INTO activity_log (username, role, action, detail) VALUES (?, ?, ?, ?)",
            (username, role, action, detail),
        )
        conn.commit()
        conn.close()
    except Exception:
        # Logging tidak boleh menggagalkan aksi utama walau tabel belum siap.
        pass


def login_required(role=None):
    """Decorator untuk memproteksi endpoint. Membaca token dari header
    'Authorization: Bearer <token>'. Jika role diisi, endpoint hanya
    bisa diakses oleh role tersebut."""

    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            auth_header = request.headers.get("Authorization", "")
            token = auth_header.replace("Bearer ", "").strip()
            session = active_sessions.get(token)

            if not session:
                return jsonify({"status": "error", "message": "Sesi tidak valid, silakan login kembali."}), 401

            if role and session["role"] != role:
                return jsonify({"status": "error", "message": "Akses ditolak untuk role ini."}), 403

            request.user = session
            return fn(*args, **kwargs)

        return wrapper

    return decorator


# --------------------------------------------------------------------------
# 1. Autentikasi & Registrasi
# --------------------------------------------------------------------------
@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    username = data.get("username", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not USERNAME_RE.match(username):
        return jsonify({"status": "error", "message": "Username 3-32 karakter, hanya huruf/angka/._-"}), 400
    if not EMAIL_RE.match(email):
        return jsonify({"status": "error", "message": "Format email tidak valid."}), 400
    if len(password) < 6:
        return jsonify({"status": "error", "message": "Password minimal 6 karakter."}), 400

    conn = get_db_connection()
    existing = conn.execute(
        "SELECT id FROM users WHERE username = ? OR email = ?", (username, email)
    ).fetchone()
    if existing:
        conn.close()
        return jsonify({"status": "error", "message": "Username atau email sudah terdaftar."}), 409

    # Registrasi publik selalu menghasilkan role "user" (akses S3 saja).
    # Akun admin sengaja tidak bisa dibuat lewat form ini demi keamanan.
    conn.execute(
        "INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, 'user')",
        (username, email, generate_password_hash(password)),
    )
    conn.commit()
    conn.close()

    log_activity(username, "user", "register", "Akun baru terdaftar")
    return jsonify({"status": "success", "message": "Registrasi berhasil. Silakan login."})


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    username = data.get("username", "")
    password = data.get("password", "")

    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()

    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"status": "failed", "message": "Username atau password salah!"}), 401

    token = secrets.token_hex(24)
    active_sessions[token] = {"username": user["username"], "role": user["role"]}
    log_activity(user["username"], user["role"], "login")

    return jsonify({
        "status": "success",
        "token": token,
        "role": user["role"],
        "username": user["username"],
    })


@app.route("/api/logout", methods=["POST"])
@login_required()
def logout():
    auth_header = request.headers.get("Authorization", "")
    token = auth_header.replace("Bearer ", "").strip()
    session = active_sessions.pop(token, None)
    if session:
        log_activity(session["username"], session["role"], "logout")
    return jsonify({"status": "success"})


@app.route("/api/me", methods=["GET"])
@login_required()
def me():
    return jsonify({"status": "success", "user": request.user})


# --------------------------------------------------------------------------
# 2. EC2 (Admin) - Manajemen Virtual Machine
# --------------------------------------------------------------------------
@app.route("/api/ec2/instances", methods=["GET"])
@login_required(role="admin")
def list_instances():
    search = request.args.get("q", "").strip().lower()
    state_filter = request.args.get("state", "").strip().lower()

    try:
        response = ec2.describe_instances()
        instances = []
        for reservation in response.get("Reservations", []):
            for inst in reservation.get("Instances", []):
                name_tag = next((t["Value"] for t in inst.get("Tags", []) if t["Key"] == "Name"), "(tanpa nama)")
                state = inst["State"]["Name"]

                if state_filter and state != state_filter:
                    continue
                if search and search not in name_tag.lower() and search not in inst["InstanceId"].lower():
                    continue

                instances.append({
                    "id": inst["InstanceId"],
                    "name": name_tag,
                    "type": inst.get("InstanceType"),
                    "state": state,
                    "launch_time": str(inst.get("LaunchTime", "")),
                })
        return jsonify({"status": "success", "instances": instances})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/ec2/instances", methods=["POST"])
@login_required(role="admin")
def deploy_instance():
    data = request.get_json(silent=True) or {}
    instance_name = data.get("name", "vm-praktikum")
    instance_type = data.get("instance_type", "t2.micro")
    # AMI dummy karena emulator tidak memvalidasi image asli
    ami_id = data.get("ami_id", "ami-0f1c2d3e4f5061708")

    try:
        response = ec2.run_instances(
            ImageId=ami_id,
            InstanceType=instance_type,
            MinCount=1,
            MaxCount=1,
            TagSpecifications=[{
                "ResourceType": "instance",
                "Tags": [{"Key": "Name", "Value": instance_name}],
            }],
        )
        instance_id = response["Instances"][0]["InstanceId"]
        log_activity(request.user["username"], "admin", "deploy_instance", f"{instance_name} ({instance_id}, {instance_type})")
        return jsonify({"status": "success", "message": "Instance berhasil dibuat.", "instance_id": instance_id})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/ec2/instances/<instance_id>/start", methods=["POST"])
@login_required(role="admin")
def start_instance(instance_id):
    try:
        ec2.start_instances(InstanceIds=[instance_id])
        log_activity(request.user["username"], "admin", "start_instance", instance_id)
        return jsonify({"status": "success", "message": f"Instance {instance_id} dijalankan."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/ec2/instances/<instance_id>/stop", methods=["POST"])
@login_required(role="admin")
def stop_instance(instance_id):
    try:
        ec2.stop_instances(InstanceIds=[instance_id])
        log_activity(request.user["username"], "admin", "stop_instance", instance_id)
        return jsonify({"status": "success", "message": f"Instance {instance_id} dihentikan."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/ec2/instances/<instance_id>/reboot", methods=["POST"])
@login_required(role="admin")
def reboot_instance(instance_id):
    try:
        ec2.reboot_instances(InstanceIds=[instance_id])
        log_activity(request.user["username"], "admin", "reboot_instance", instance_id)
        return jsonify({"status": "success", "message": f"Instance {instance_id} sedang di-reboot."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/ec2/instances/<instance_id>", methods=["DELETE"])
@login_required(role="admin")
def terminate_instance(instance_id):
    try:
        ec2.terminate_instances(InstanceIds=[instance_id])
        log_activity(request.user["username"], "admin", "terminate_instance", instance_id)
        return jsonify({"status": "success", "message": f"Instance {instance_id} diterminasi."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# --------------------------------------------------------------------------
# 3. S3 (User) - Manajemen File Praktikum
# --------------------------------------------------------------------------
@app.route("/api/s3/files", methods=["GET"])
@login_required()
def list_files():
    search = request.args.get("q", "").strip().lower()
    try:
        ensure_bucket_exists()
        response = s3.list_objects_v2(Bucket=BUCKET_NAME)
        files = [
            {
                "name": obj["Key"],
                "size": obj["Size"],
                "last_modified": str(obj["LastModified"]),
            }
            for obj in response.get("Contents", [])
            if not search or search in obj["Key"].lower()
        ]
        return jsonify({"status": "success", "files": files})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/s3/upload", methods=["POST"])
@login_required()
def upload_file():
    if "file" not in request.files:
        return jsonify({"status": "error", "message": "Tidak ada file yang dikirim."}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"status": "error", "message": "Nama file kosong."}), 400

    filename = secure_filename(file.filename)
    ext = os.path.splitext(filename)[1].lower()
    if ext in BLOCKED_EXTENSIONS:
        return jsonify({"status": "error", "message": f"Tipe file '{ext}' tidak diizinkan untuk diunggah."}), 400

    # Cek ukuran file tanpa memuat seluruhnya ke memori.
    file.stream.seek(0, os.SEEK_END)
    size = file.stream.tell()
    file.stream.seek(0)
    if size > MAX_UPLOAD_BYTES:
        return jsonify({"status": "error", "message": f"Ukuran file melebihi batas {MAX_UPLOAD_BYTES // (1024*1024)} MB."}), 400

    try:
        ensure_bucket_exists()
        s3.upload_fileobj(file, BUCKET_NAME, filename)
        log_activity(request.user["username"], request.user["role"], "upload_file", f"{filename} ({size} bytes)")
        return jsonify({"status": "success", "message": f"File '{filename}' berhasil diunggah."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/s3/download/<path:filename>", methods=["GET"])
@login_required()
def download_file(filename):
    try:
        local_path = f"/tmp/{secure_filename(filename)}"
        s3.download_file(BUCKET_NAME, filename, local_path)
        log_activity(request.user["username"], request.user["role"], "download_file", filename)
        return send_file(local_path, as_attachment=True, download_name=filename)
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/s3/files/<path:filename>", methods=["DELETE"])
@login_required()
def delete_file(filename):
    try:
        s3.delete_object(Bucket=BUCKET_NAME, Key=filename)
        log_activity(request.user["username"], request.user["role"], "delete_file", filename)
        return jsonify({"status": "success", "message": f"File '{filename}' berhasil dihapus."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# --------------------------------------------------------------------------
# 4. Statistik ringkas & Riwayat aktivitas (dipakai di dashboard)
# --------------------------------------------------------------------------
@app.route("/api/stats", methods=["GET"])
@login_required()
def stats():
    role = request.user["role"]
    try:
        if role == "admin":
            response = ec2.describe_instances()
            total, running, stopped = 0, 0, 0
            for reservation in response.get("Reservations", []):
                for inst in reservation.get("Instances", []):
                    if inst["State"]["Name"] == "terminated":
                        continue
                    total += 1
                    if inst["State"]["Name"] == "running":
                        running += 1
                    elif inst["State"]["Name"] == "stopped":
                        stopped += 1
            return jsonify({"status": "success", "role": role, "stats": {
                "total_instances": total, "running": running, "stopped": stopped,
            }})
        else:
            ensure_bucket_exists()
            response = s3.list_objects_v2(Bucket=BUCKET_NAME)
            contents = response.get("Contents", [])
            total_size = sum(obj["Size"] for obj in contents)
            return jsonify({"status": "success", "role": role, "stats": {
                "total_files": len(contents), "total_size": total_size,
            }})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/activity-log", methods=["GET"])
@login_required()
def activity_log():
    limit = min(int(request.args.get("limit", 50)), 200)
    conn = get_db_connection()
    if request.user["role"] == "admin":
        # Admin bisa melihat aktivitas seluruh user (untuk pengawasan lab).
        rows = conn.execute(
            "SELECT username, role, action, detail, created_at FROM activity_log ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT username, role, action, detail, created_at FROM activity_log WHERE username = ? ORDER BY id DESC LIMIT ?",
            (request.user["username"], limit),
        ).fetchall()
    conn.close()

    return jsonify({"status": "success", "logs": [dict(r) for r in rows]})


# --------------------------------------------------------------------------
# Health check - berguna untuk indikator status koneksi di dashboard
# --------------------------------------------------------------------------
@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "success", "server_time": datetime.now().isoformat()})


if __name__ == "__main__":
    # host="0.0.0.0" wajib saat berjalan di dalam container Docker,
    # supaya port bisa diakses dari luar container.
    app.run(host="0.0.0.0", debug=True, port=5000)
