import logging, os, secrets, sqlite3, time
from functools import wraps
from flask import Flask, abort, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
# Secret wajib dari environment variable, tidak ada di source code
app.config.update(SECRET_KEY=os.environ["SECRET_KEY"], SESSION_COOKIE_SAMESITE="Lax")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("audit")

DATABASE = "/tmp/esports_tournament.db"
STATUS = ["Belum Bayar", "Lunas / Terverifikasi", "Diskualifikasi"]
FORMAT = ["Single Elimination", "Double Elimination", "Group + Knockout"]

MAX_LOGIN_ATTEMPTS = 3
LOGIN_COOLDOWN_SECONDS = 60
_login_attempts = {}


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY, password_hash TEXT NOT NULL, role TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS tournaments (
            id INTEGER PRIMARY KEY AUTOINCREMENT, nama_turnamen TEXT NOT NULL,
            game TEXT NOT NULL, tanggal TEXT NOT NULL,
            format_pertandingan TEXT NOT NULL, biaya_daftar INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS tim_peserta (
            id INTEGER PRIMARY KEY AUTOINCREMENT, tournament_id INTEGER NOT NULL,
            nama_tim TEXT NOT NULL, captain_wa TEXT NOT NULL,
            status_pembayaran TEXT NOT NULL DEFAULT 'Belum Bayar');
    """)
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
    db.commit()
    db.close()


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def check_csrf():
    if request.method == "POST":
        token = session.get("csrf")
        if not token or request.form.get("csrf") != token:
            abort(400)


def login_required(role=None):
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if "username" not in session:
                return redirect(url_for("login"))
            if role and session["role"] != role:
                log.warning("AKSES DITOLAK user=%s path=%s", session["username"], request.path)
                return "<h1>403 ACCESS DENIED</h1><p>Halaman ini khusus admin.</p><a href='/'>Kembali</a>", 403
            return view(*args, **kwargs)
        return wrapper
    return decorator


def _attempt_key(username, ip):
    return f"{ip}:{username.lower()}"


def _remaining_cooldown(key, now):
    entry = _login_attempts.get(key)
    if not entry:
        return 0
    blocked_until = entry.get("blocked_until", 0)
    if blocked_until > now:
        return int(blocked_until - now) + 1
    if blocked_until:
        _login_attempts.pop(key, None)
    return 0


def _record_failed_login(key, now):
    entry = _login_attempts.get(key, {"count": 0, "blocked_until": 0})
    entry["count"] += 1
    if entry["count"] >= MAX_LOGIN_ATTEMPTS:
        entry["blocked_until"] = now + LOGIN_COOLDOWN_SECONDS
        entry["count"] = 0
    _login_attempts[key] = entry
    return entry["blocked_until"]


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        ip = request.remote_addr or "unknown"
        now = time.monotonic()
        key = _attempt_key(username, ip)

        wait_sec = _remaining_cooldown(key, now)
        if wait_sec > 0:
            log.warning("LOGIN COOLDOWN user=%r ip=%s sisa=%ss", username, ip, wait_sec)
            error = f"Terlalu banyak percobaan login gagal. Coba lagi dalam {wait_sec} detik."
            return render_template("login.html", error=error)

        row = get_db().execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if row and check_password_hash(row["password_hash"], request.form.get("password", "")):
            _login_attempts.pop(key, None)
            session.clear()
            session.update(username=row["username"], role=row["role"])
            log.info("LOGIN BERHASIL user=%s", username)
            return redirect(url_for("index"))

        blocked_until = _record_failed_login(key, now)
        log.warning("LOGIN GAGAL user=%r ip=%s", username, ip)
        if blocked_until > now:
            error = f"Terlalu banyak percobaan login gagal. Coba lagi dalam {LOGIN_COOLDOWN_SECONDS} detik."
        else:
            error = "Username atau password salah."
    return render_template("login.html", error=error)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


def dashboard(admin):
    db = get_db()
    tournaments = db.execute("SELECT * FROM tournaments ORDER BY id DESC").fetchall()
    peserta = db.execute("""SELECT p.*, t.nama_turnamen, t.game FROM tim_peserta p
        JOIN tournaments t ON p.tournament_id = t.id ORDER BY p.id DESC""").fetchall()
    return render_template("index.html", tournaments=tournaments, peserta=peserta, admin=admin)


@app.route("/")
@login_required()
def index():
    if session["role"] == "admin":
        return redirect(url_for("admin_page"))
    return dashboard(False)


@app.route("/admin")
@login_required("admin")
def admin_page():
    return dashboard(True)


def write(sql, params):
    db = get_db()
    db.execute(sql, params)
    db.commit()
    log.info("UBAH DATA user=%s path=%s", session["username"], request.path)


@app.route("/turnamen/tambah", methods=["POST"])
@login_required("admin")
def tambah_turnamen():
    f = {k: request.form.get(k, "").strip() for k in
         ("nama_turnamen", "game", "tanggal", "format_pertandingan", "biaya_daftar")}
    if f["nama_turnamen"] and f["game"] and f["tanggal"] and f["format_pertandingan"] in FORMAT:
        biaya = int(f["biaya_daftar"]) if f["biaya_daftar"].isdecimal() else 0
        write("""INSERT INTO tournaments (nama_turnamen, game, tanggal, format_pertandingan, biaya_daftar)
              VALUES (?, ?, ?, ?, ?)""",
              (f["nama_turnamen"], f["game"], f["tanggal"], f["format_pertandingan"], biaya))
    return redirect(url_for("index"))


@app.route("/turnamen/hapus/<int:tournament_id>", methods=["POST"])
@login_required("admin")
def hapus_turnamen(tournament_id):
    write("DELETE FROM tim_peserta WHERE tournament_id = ?", (tournament_id,))
    write("DELETE FROM tournaments WHERE id = ?", (tournament_id,))
    return redirect(url_for("index"))


@app.route("/tim/daftar", methods=["POST"])
@login_required("admin")
def daftar_tim():
    tid = request.form.get("tournament_id", "")
    nama = request.form.get("nama_tim", "").strip()
    wa = request.form.get("captain_wa", "").strip()
    if nama and wa and get_db().execute("SELECT 1 FROM tournaments WHERE id = ?", (tid,)).fetchone():
        write("INSERT INTO tim_peserta (tournament_id, nama_tim, captain_wa) VALUES (?, ?, ?)",
              (tid, nama, wa))
    return redirect(url_for("index"))


@app.route("/tim/status/<int:tim_id>", methods=["POST"])
@login_required("admin")
def ubah_status_tim(tim_id):
    status = request.form.get("status_pembayaran")
    if status not in STATUS:
        abort(400)
    write("UPDATE tim_peserta SET status_pembayaran = ? WHERE id = ?", (status, tim_id))
    return redirect(url_for("index"))


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)