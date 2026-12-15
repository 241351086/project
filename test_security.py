import os, re
from app import app

ADMIN = os.environ["ADMIN_PASSWORD"]
USER = os.environ["USER_PASSWORD"]


def login(username, password):
    client = app.test_client()
    page = client.get("/login").get_data(as_text=True)
    token = re.search(r'name="csrf" value="(\w+)"', page).group(1)
    res = client.post("/login", data={"username": username, "password": password, "csrf": token})
    return client, res, token


def cek(nama, lolos):
    print(("LOLOS" if lolos else "GAGAL"), "-", nama)


admin, res, _ = login("admin", ADMIN)
cek("Test 1: login benar berhasil", res.status_code == 302 and admin.get("/admin").status_code == 200)

_, res, _ = login("admin", "password-salah")
cek("Test 2: password salah ditolak", "salah" in res.get_data(as_text=True))

user, _, _ = login("user", USER)
res = user.get("/admin")
cek("Test 3: user ditolak di /admin", res.status_code == 403)

with open(app.root_path + "/app.py") as f:
    source = f.read()
secrets_env = (ADMIN, USER, os.environ["SECRET_KEY"])
cek("Test 4: secret tidak ada di source code", not any(s in source for s in secrets_env))

uid = os.getuid() if hasattr(os, "getuid") else 0
cek(f"Test 5: bukan root (uid={uid})", uid != 0)

for _ in range(3):
    _, res, _ = login("penyusup", "tebak")
cek("Test 6: login dijeda setelah 3 kali gagal", "Terlalu banyak" in res.get_data(as_text=True))