FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 5000

# Inisialisasi database (idempotent, pakai INSERT OR IGNORE) lalu jalankan API.
CMD ["sh", "-c", "python database_setup.py && python app.py"]
