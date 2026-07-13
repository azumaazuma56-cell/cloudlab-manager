# CloudLab Manager

Simulasi manajemen **Amazon S3** (file praktikum) dan **Amazon EC2** (Virtual
Machine) di atas emulator lokal **Ministack/LocalStack**, dengan backend
Flask + `boto3` dan frontend HTML/CSS/JS murni. UI bertema "buku catatan
laboratorium cloud" dengan palet **coklat – abu-abu – cream**.

> Manual penggunaan lengkap tersedia di `CloudLab-Manager-Manual.pdf`.

## Fitur

| Area | Detail |
|---|---|
| Autentikasi | Login berbasis token sesi, password di-hash (`werkzeug.security`), endpoint sensitif diproteksi `@login_required` per-role |
| Registrasi | Form pendaftaran mandiri (`register.html`) — username, email, password; selalu menghasilkan role `user`; role `admin` hanya lewat seed database |
| EC2 (Admin) | List, deploy, start, stop, **reboot**, terminate; pencarian nama/ID; filter status; kartu statistik (total/running/stopped) |
| S3 (User) | List, upload (validasi ukuran maks. 25 MB & ekstensi executable diblokir), download, delete; pencarian nama file; kartu statistik (total file/ukuran) |
| Riwayat Aktivitas | Audit log tiap aksi (login, register, deploy/start/stop/reboot/terminate, upload/download/delete) — user melihat miliknya sendiri, admin melihat semua |
| Keamanan tambahan | Semua data dinamis di-escape sebelum disisipkan ke HTML (anti-XSS), validasi tipe/ukuran file sebelum upload |
| Desain UI | Palet coklat–abu-abu–cream, panel bersudut siku ala skematik, label monospace ID resource, indikator status berdenyut |
| Cara menjalankan | `docker compose up -d --build` — satu perintah untuk Ministack, StackPort, backend, dan frontend, dengan volume persisten & healthcheck antar service |

## Struktur proyek

```
cloudlab-manager/
├── docker-compose.yml       # ministack + stackport + backend + frontend
├── CloudLab-Manager-Manual.pdf
├── backend/
│   ├── app.py
│   ├── database_setup.py
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── .dockerignore
│   └── .env.example        # salin jadi .env (dipakai saat run manual)
└── frontend/
    ├── index.html           # login
    ├── register.html        # registrasi akun baru (role user)
    ├── admin_dashboard.html # EC2
    ├── user_dashboard.html  # S3
    ├── activity.html        # riwayat aktivitas (admin & user)
    └── assets/
        ├── style.css
        └── app.js
```

## Cara menjalankan — Docker Compose (disarankan)

```bash
docker compose up -d --build
```

| Service | URL | Fungsi |
|---|---|---|
| `frontend` | http://localhost:8000 | Aplikasi CloudLab Manager (login → dashboard) |
| `backend` | http://localhost:5000 | REST API Flask |
| `ministack` | http://localhost:4566 | Emulator AWS (EC2 + S3) |
| `stackport` | http://localhost:8080 | Browser resource AWS — cek isi bucket S3 / instance EC2 langsung tanpa lewat dashboard aplikasi |

Urutan start otomatis diatur lewat `depends_on` + `healthcheck`: `ministack`
harus sehat dulu sebelum `backend` dan `stackport` jalan (healthcheck memakai
Python bawaan image karena image ministack tidak menyertakan `curl`/`wget`).
Database SQLite dan state Ministack disimpan di Docker volume (`backend_db`,
`ministack_data`) supaya tidak hilang saat container di-restart.

Perintah lain yang berguna:
```bash
docker compose logs -f backend   # lihat log backend
docker compose down              # hentikan semua service
docker compose down -v           # hentikan + hapus volume (reset total)
```

> Catatan: `frontend/assets/app.js` memanggil API di `http://localhost:5000`
> secara hardcoded — konsisten dengan port yang di-expose lewat Compose.

## Cara menjalankan — manual (tanpa Docker)

1. **Jalankan emulator** (Ministack/LocalStack):
   ```bash
   pip install ministack && ministack
   ```
2. **Siapkan backend:**
   ```bash
   cd backend
   cp .env.example .env        # sesuaikan bila perlu
   pip install -r requirements.txt
   python database_setup.py    # sekali saja (idempotent, aman dijalankan ulang)
   python app.py               # jalan di http://localhost:5000
   ```
3. **Jalankan frontend:** buka `frontend/index.html` lewat ekstensi "Live
   Server" (VS Code), atau langsung lewat `file://` (CORS sudah ditangani
   `flask-cors`).

## Akun

| Username | Password | Role |
|---|---|---|
| `admin` | `admin123` | admin → dashboard EC2 |
| `praktikan` | `mhs123` | user → dashboard S3 |

Akun baru bisa didaftarkan sendiri lewat halaman **Daftar** (`register.html`)
dan otomatis mendapat role `user`.

## Ide pengembangan lanjutan (opsional)

- Ganti token in-memory dengan JWT + masa kedaluwarsa, atau Redis kalau mau
  multi-instance backend.
- Tambahkan verifikasi email saat registrasi.
- Tambahkan grafik tren dari data `activity_log`.
- Tambahkan role tambahan (mis. asisten praktikum) dengan hak akses granular.
