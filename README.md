# Arena Turnamen: Manajemen Turnamen

1. Siapkan `.env`, lalu ganti ketiga nilainya.
2. Build image:
   ```bash
   docker build -t arena-turnamen .
Jalankan container (hapus container lama jika sudah ada):

Bash
docker rm -f arena
docker run -d -p 5000:5000 --env-file .env --name arena arena-turnamen
Buka http://localhost:5000 (username admin atau user).

Pengujian
Login benar: masuk dashboard.

Password salah: ditolak.

Login user, buka /admin: 403 ACCESS DENIED.

app.py tidak berisi password (dibaca dari environment).

docker exec arena id: uid=10001(appuser), bukan root.

Log: docker logs arena