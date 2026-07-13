2. Arsitektur & Teknologi
2.1 Komponen Layanan
Aplikasi dijalankan sebagai empat layanan (service) yang saling terhubung melalui Docker Compose:
Layanan	Deskripsi	Port
frontend	Halaman web statis (login, dashboard admin/user, riwayat aktivitas) disajikan oleh Nginx	8000
backend	REST API Flask + boto3 yang menjadi otak aplikasi	5000
ministack	Emulator layanan AWS (EC2 dan S3) pengganti AWS asli	4566
stackport	Peramban resource AWS untuk memeriksa isi bucket S3 / instance EC2 secara langsung (opsional)	8080

2.2 Teknologi yang Digunakan
Lapisan	Teknologi
Backend	Python 3.11, Flask 3.0, flask-cors, boto3, python-dotenv, Werkzeug (hash password)
Basis data	SQLite (disimpan sebagai berkas cloudlab.db)
Frontend	HTML5, CSS3, JavaScript (vanilla, tanpa framework)
Emulator cloud	Ministack (kompatibel LocalStack) — EC2 & S3
Kontainerisasi	Docker & Docker Compose

2.3 Struktur Proyek
cloudlab-manager/
├── docker-compose.yml        # orkestrasi 4 layanan
├── CloudLab-Manager-Manual.pdf
├── backend/
│   ├── app.py                # REST API (autentikasi, EC2, S3, log)
│   ├── database_setup.py     # inisialisasi tabel & akun default
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example          # salin menjadi .env untuk mode manual
└── frontend/
    ├── index.html             # halaman login
    ├── register.html          # halaman registrasi akun baru
    ├── admin_dashboard.html   # dashboard EC2 (admin)
    ├── user_dashboard.html    # dashboard S3 (user)
    ├── activity.html          # riwayat aktivitas
    └── assets/
        ├── style.css
        └── app.js
3. Fitur Aplikasi
3.1 Autentikasi & Registrasi
•	Login berbasis token sesi; kata sandi disimpan dalam bentuk hash (werkzeug.security), tidak pernah plaintext.
•	Registrasi mandiri melalui halaman Daftar; akun baru otomatis mendapat peran "user". Peran "admin" hanya dapat dibuat melalui seeding basis data, tidak melalui formulir publik.
•	Endpoint sensitif diproteksi decorator login_required, dengan opsi pembatasan per peran (admin saja / semua peran yang login).

3.2 Manajemen EC2 (khusus Admin)
•	Melihat daftar instance beserta status (running/stopped/terminated), tipe instance, dan waktu peluncuran.
•	Deploy (membuat) instance baru dengan nama, tipe instance, dan AMI ID yang dapat ditentukan.
•	Start, Stop, Reboot, dan Terminate instance yang sudah ada.
•	Pencarian instance berdasarkan nama atau ID, serta filter berdasarkan status.
•	Kartu statistik ringkas: total instance, jumlah running, dan jumlah stopped.

3.3 Manajemen S3 (khusus User)
•	Melihat daftar berkas dalam bucket beserta ukuran dan waktu modifikasi terakhir.
•	Unggah berkas dengan validasi: ukuran maksimum 25 MB dan ekstensi executable (.exe, .sh, .bat, .cmd, .msi, .com, .jar) diblokir demi keamanan lab bersama.
•	Unduh dan hapus berkas.
•	Pencarian berkas berdasarkan nama.
•	Kartu statistik ringkas: total berkas dan total ukuran penyimpanan.

3.4 Riwayat Aktivitas
•	Mencatat setiap aksi penting: login, logout, registrasi, deploy/start/stop/reboot/terminate instance, serta upload/download/hapus berkas.
•	Pengguna biasa hanya dapat melihat riwayat aktivitasnya sendiri; admin dapat melihat riwayat seluruh pengguna untuk kebutuhan pengawasan laboratorium.

3.5 Keamanan Tambahan
•	Seluruh data dinamis di-escape sebelum disisipkan ke HTML untuk mencegah serangan XSS.
•	Validasi tipe dan ukuran berkas dilakukan sebelum proses unggah ke S3.
•	Kredensial dan konfigurasi backend diambil dari berkas .env, tidak ditulis langsung pada kode sumber.
4. Panduan Instalasi & Menjalankan Aplikasi
Tersedia dua cara menjalankan aplikasi: menggunakan Docker Compose (disarankan, satu perintah untuk semua layanan) atau menjalankan setiap komponen secara manual.

4.1 Prasyarat
•	Docker Desktop / Docker Engine dan Docker Compose (untuk cara yang disarankan).
•	Python 3.10 atau lebih baru (untuk cara manual).
•	Koneksi internet saat build/pull image pertama kali (image Ministack, StackPort, Nginx, dan paket Python).

4.2 Cara 1 — Menjalankan dengan Docker Compose 
1.	Ekstrak/salin folder proyek cloudlab-manager ke komputer.
2.	Buka terminal, arahkan ke folder proyek (folder yang berisi berkas docker-compose.yml).
3.	Jalankan perintah berikut untuk membangun dan menyalakan seluruh layanan:
docker compose up -d --build
4.	Tunggu hingga seluruh kontainer berstatus "healthy" / berjalan. Urutan penyalaan diatur otomatis: layanan ministack harus sehat terlebih dahulu sebelum backend dan stackport dijalankan.
5.	Setelah semua layanan aktif, akses aplikasi melalui peramban (browser) di alamat:
•	Frontend (aplikasi CloudLab Manager): http://localhost:8000 
•	Backend API: http://localhost:5000 
•	Emulator AWS (Ministack): http://localhost:4566 
•	StackPort (peramban resource AWS, opsional): http://localhost:8080 
Perintah operasional lain yang berguna:
docker compose logs -f backend   # melihat log backend secara real-time
docker compose down              # menghentikan seluruh layanan
docker compose down -v           # menghentikan + menghapus volume (reset total)
Catatan: Data basis data SQLite dan state Ministack disimpan pada Docker volume (backend_db dan ministack_data) sehingga tidak hilang saat kontainer di-restart. Gunakan "docker compose down -v" hanya jika ingin mengembalikan aplikasi ke kondisi awal (data akan terhapus)

4.3 Cara 2 — Menjalankan Secara Manual (Tanpa Docker)
Langkah 1: Menjalankan Emulator Ministack
pip install ministack
ministack

Langkah 2: Menyiapkan dan Menjalankan Backend
6.	Buka terminal baru, arahkan ke folder backend.
7.	Salin berkas konfigurasi contoh menjadi .env, lalu sesuaikan nilainya bila perlu:
cd backend
cp .env.example .env
8.	Instal seluruh pustaka Python yang dibutuhkan:
pip install -r requirements.txt
9.	Inisialisasi basis data (cukup dijalankan sekali; aman dijalankan ulang):
python database_setup.py
10.	Jalankan server backend:
python app.py
Backend akan berjalan di http://localhost:5000.

Langkah 3: Menjalankan Frontend
Buka berkas frontend/index.html melalui ekstensi "Live Server" pada VS Code, atau buka langsung melalui file:// pada peramban. CORS sudah ditangani oleh flask-cors sehingga akses lintas asal (cross-origin) tidak terblokir.
Catatan: Berkas frontend/assets/app.js memanggil API backend pada alamat http://localhost:5000 secara tetap (hardcoded). Pastikan backend benar-benar berjalan pada port tersebut.

4.4 Variabel Konfigurasi (.env)
Variabel	Keterangan	Nilai Contoh
LOCALSTACK_ENDPOINT	Alamat endpoint emulator Ministack/LocalStack	http://localhost:4566
AWS_ACCESS_KEY_ID	Kredensial dummy (bebas, tidak divalidasi AWS asli)	121212121212
AWS_SECRET_ACCESS_KEY	Kredensial dummy	admin123
AWS_REGION	Wilayah AWS simulasi	us-east-1
S3_BUCKET_NAME	Nama bucket S3 yang dipakai aplikasi	ember-data-akademik-lokal
SECRET_KEY	Kunci rahasia backend, ganti dengan string acak	(string acak panjang)

