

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

