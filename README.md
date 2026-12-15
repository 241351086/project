# Arena Turnamen: Manajemen Event Turnamen Game Online

Aplikasi Flask + SQLite yang dijalankan di Docker.

## Hak Akses
- **admin**: kelola turnamen, daftarkan tim, ubah status pembayaran
- **user**: hanya melihat jadwal dan daftar tim

## Cara Menjalankan
1. Buat file `.env` di folder project:
   ```
   SECRET_KEY=isi-teks-acak-panjang
   ADMIN_PASSWORD=isi-password-admin
   USER_PASSWORD=isi-password-user
   ```
2. Build image:
   ```bash
   docker build -t arena-turnamen .
   ```
3. Jalankan container:
   ```bash
   docker run -d -p 5000:5000 --env-file .env --name arena arena-turnamen
   ```
4. Buka http://localhost:5000

## Menghentikan dan Menyalakan Lagi

Lewat CMD / PowerShell:

| Perintah | Fungsi | Data |
|---|---|---|
| `docker stop arena` | Mematikan container | Tetap ada |
| `docker start arena` | Menyalakan lagi | Tetap ada |
| `docker ps -a` | Melihat semua container | - |
| `docker rm -f arena` | Mematikan paksa dan menghapus container | **Hilang** |

Lewat Docker Desktop: buka menu **Containers**, cari `arena`, lalu klik **Stop** (kotak), **Start** (segitiga), atau **Delete** (tempat sampah, data hilang).

## Mengubah Password
Ubah nilainya di file `.env`, lalu buat ulang container:
```bash
docker rm -f arena
docker run -d -p 5000:5000 --env-file .env --name arena arena-turnamen
```

## Mengubah atau Menambah Username
File: `app.py`, **baris 49-51** (di dalam fungsi `init_db`). Ganti tiga baris perulangan akun dengan kode berikut. Contoh untuk 4 akun:

```python
    accounts = (
        # (username, nama variabel di .env, role)
        ("admin", "ADMIN_PASSWORD", "admin"),
        ("user", "USER_PASSWORD", "user"),
        ("admin1", "ADMIN_PASSWORD1", "admin"),
        ("user2", "USER_PASSWORD2", "user"),
    )
    for name, env, role in accounts:
        db.execute("INSERT OR REPLACE INTO users VALUES (?, ?, ?)",
                   (name, generate_password_hash(os.environ[env]), role))
```

Isi file `.env` untuk 4 akun tersebut:

```
SECRET_KEY=isi-teks-acak-panjang
ADMIN_PASSWORD=isi-password-admin
USER_PASSWORD=isi-password-user
ADMIN_PASSWORD1=isi-password-admin1
USER_PASSWORD2=isi-password-user2
```

Aturan:
- Teks pertama adalah username, boleh bebas tetapi tidak boleh sama.
- Teks kedua harus sama persis dengan nama variabel di `.env`.
- Teks ketiga adalah role, hanya `admin` atau `user`.
- `SECRET_KEY` cukup satu untuk semua akun.
- Jaga indentasi (spasi di awal baris).

Setelah mengubah `app.py`, build ulang:
```bash
docker build -t arena-turnamen .
docker rm -f arena
docker run -d -p 5000:5000 --env-file .env --name arena arena-turnamen
```

Jika ada variabel yang belum ditulis di `.env`, container langsung mati. Cek dengan `docker logs arena`, akan muncul `KeyError` beserta nama variabelnya.

## Pengujian
1. Login benar: masuk dashboard.
2. Password salah: ditolak. Setelah 3 kali gagal, dijeda 60 detik.
3. Login `user`, buka `/admin`: 403 ACCESS DENIED.
4. `app.py` tidak berisi password (dibaca dari environment).
5. `docker exec arena id`: uid=10001(appuser), bukan root.

Log: `docker logs arena`

#test keamanan otomatis
docker cp test_security.py arena:/tmp/
docker exec -e PYTHONPATH=/app arena python /tmp/test_security.py