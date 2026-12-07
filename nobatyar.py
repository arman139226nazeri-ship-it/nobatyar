# nobatyar.py
from flask import Flask, request, redirect, session, flash, render_template_string
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import sqlite3, re, os, secrets

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "nobatyar-secret-change-me")
DB = "nobatyar.db"
CATEGORIES = ["آرایشگاه", "مطب پزشکی", "دندانپزشکی", "کلینیک زیبایی", "تعمیرگاه", "مشاوره", "سایر"]
HOURS = [f"{h:02d}:{m:02d}" for h in range(8, 22) for m in (0, 30)]

def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init():
    conn = db(); c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS owners(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, phone TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL, created_at TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS businesses(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        owner_id INTEGER NOT NULL, title TEXT NOT NULL, category TEXT NOT NULL,
        address TEXT, slug TEXT UNIQUE NOT NULL, active INTEGER DEFAULT 1,
        plan TEXT DEFAULT 'trial', created_at TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS appointments(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        business_id INTEGER NOT NULL, customer_name TEXT NOT NULL,
        customer_phone TEXT NOT NULL, day TEXT NOT NULL, time_slot TEXT NOT NULL,
        note TEXT, status TEXT DEFAULT 'pending', created_at TEXT)""")
    conn.commit(); conn.close()

init()

def owner():
    if "owner_id" not in session: return None
    conn = db(); c = conn.cursor()
    c.execute("SELECT * FROM owners WHERE id=?", (session["owner_id"],))
    row = c.fetchone(); conn.close(); return row

def slugify(title):
    base = re.sub(r"\s+", "-", title.strip())
    base = re.sub(r"[^\w\-آ-ی]", "", base) or "biz"
    return (base[:20] + "-" + secrets.token_hex(2)).lower()

BASE = r"""
<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>نوبت‌یار</title>
<style>
:root{--bg:#0b1220;--card:#152238;--line:#2a3f63;--text:#eef3ff;--muted:#9db0d0;--ok:#059669;--bad:#dc2626;--warn:#d97706}
*{box-sizing:border-box}body{margin:0;font-family:Tahoma,sans-serif;background:linear-gradient(180deg,#0b1220,#101b31);color:var(--text);min-height:100vh}
.wrap{max-width:900px;margin:0 auto;padding:16px}
.hero{background:linear-gradient(135deg,#1d4ed8,#0f172a);border:1px solid #335;border-radius:18px;padding:18px;margin-bottom:12px}
.hero h1{margin:0 0 6px;font-size:22px}.hero p{margin:0;color:#c7d7ff;font-size:13px;line-height:1.8}
.badge{display:inline-block;background:#1e40af;border-radius:999px;padding:4px 10px;font-size:11px;margin-bottom:8px}
.nav{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}
.nav a,.btn{background:#1a2b48;color:#dbe7ff;text-decoration:none;border:1px solid var(--line);padding:10px 14px;border-radius:12px;display:inline-block;font-size:13px;cursor:pointer}
.btn{border:none}.btn.p{background:linear-gradient(135deg,#3b82f6,#1d4ed8);color:#fff;font-weight:bold}
.btn.g{background:var(--ok);color:#fff}.btn.r{background:var(--bad);color:#fff}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px;margin-bottom:12px}
input,select,textarea{width:100%;padding:12px;margin:6px 0 10px;border-radius:12px;border:1px solid var(--line);background:#0c1526;color:var(--text)}
.flash{background:#1e293b;border:1px solid #334155;padding:10px;border-radius:12px;margin-bottom:10px}
.muted{color:var(--muted);font-size:13px;line-height:1.8}
.tag{display:inline-block;background:#1e3a5f;color:#bfdbfe;padding:3px 10px;border-radius:999px;font-size:12px;margin-left:4px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}@media(max-width:700px){.grid{grid-template-columns:1fr}}
.item{border:1px solid var(--line);border-radius:12px;padding:12px;margin-top:8px;background:#0f1a2e}
.ok{color:#6ee7b7}.wait{color:#fcd34d}.no{color:#fca5a5}
.footer{text-align:center;color:#7c8db0;font-size:12px;margin:18px 0}
.price{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}@media(max-width:700px){.price{grid-template-columns:1fr}}
.price .card{text-align:center}
</style>
</head>
<body>
<div class="wrap">
  <div class="hero">
    <div class="badge">محصول قابل فروش · نسخه ۱</div>
    <h1>نوبت‌یار</h1>
    <p>نوبت‌دهی آنلاین برای آرایشگاه، مطب، کلینیک و تعمیرگاه</p>
  </div>
  <div class="nav">
    <a href="/">خانه</a>
    {% if u %}
      <a href="/panel">پنل من</a>
      <a href="/biz/new">کسب‌وکار جدید</a>
      <a href="/logout">خروج</a>
    {% else %}
      <a href="/login">ورود صاحب‌کار</a>
      <a href="/register">ثبت‌نام صاحب‌کار</a>
    {% endif %}
  </div>
  {% with messages = get_flashed_messages() %}
    {% for m in messages %}<div class="flash">{{m}}</div>{% endfor %}
  {% endwith %}
  {{body|safe}}
  <div class="footer">نوبت‌یار</div>
</div>
</body>
</html>
"""

def page(body):
    return render_template_string(BASE, body=body, u=owner())

@app.route("/")
def home():
    body = """
    <div class="card">
      <h2>برای صاحب کسب‌وکار</h2>
      <div class="muted">ثبت‌نام کن، کسب‌وکارت را بساز، لینک نوبت را برای مشتری بفرست.</div>
      <a class="btn p" href="/register">شروع رایگان آزمایشی</a>
    </div>
    <div class="card">
      <h2>امکانات نسخه ۱</h2>
      <div class="muted">لینک رزرو · ثبت نوبت · تأیید/لغو · لیست روز · چند کسب‌وکار · پلن آزمایشی</div>
    </div>
    <div class="price">
      <div class="card"><b>آزمایشی</b><div class="muted">۱۴ روز</div><div style="font-size:20px;margin:8px 0">۰ تومان</div></div>
      <div class="card"><b>پایه</b><div class="muted">ماهانه</div><div style="font-size:20px;margin:8px 0">۱۹۰ هزار</div></div>
      <div class="card"><b>حرفه‌ای</b><div class="muted">ماهانه</div><div style="font-size:20px;margin:8px 0">۳۹۰ هزار</div></div>
    </div>
    """
    return page(body)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "").strip()
        if not name or not phone or not password:
            flash("نام، موبایل و رمز الزامی است"); return redirect("/register")
        if not re.fullmatch(r"09\d{9}", phone):
            flash("موبایل را درست وارد کن"); return redirect("/register")
        conn = db(); c = conn.cursor()
        try:
            c.execute("INSERT INTO owners(name,phone,password,created_at) VALUES(?,?,?,?)",
                      (name, phone, generate_password_hash(password), datetime.now().strftime("%Y-%m-%d %H:%M")))
            conn.commit(); flash("ثبت‌نام موفق؛ وارد شو"); return redirect("/login")
        except sqlite3.IntegrityError:
            flash("این موبایل قبلاً ثبت شده")
        finally:
            conn.close()
    body = """
    <div class="card"><h2>ثبت‌نام صاحب‌کار</h2>
      <form method="post">
        <input name="name" placeholder="نام و نام خانوادگی">
        <input name="phone" placeholder="موبایل 09xxxxxxxxx">
        <input name="password" type="password" placeholder="رمز عبور">
        <button class="btn p" type="submit">ایجاد حساب</button>
      </form></div>"""
    return page(body)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "").strip()
        conn = db(); c = conn.cursor()
        c.execute("SELECT * FROM owners WHERE phone=?", (phone,))
        row = c.fetchone(); conn.close()
        if row and check_password_hash(row["password"], password):
            session["owner_id"] = row["id"]; flash("ورود موفق"); return redirect("/panel")
        flash("موبایل یا رمز اشتباه است")
    body = """
    <div class="card"><h2>ورود صاحب‌کار</h2>
      <form method="post">
        <input name="phone" placeholder="موبایل">
        <input name="password" type="password" placeholder="رمز">
        <button class="btn p" type="submit">ورود</button>
      </form></div>"""
    return page(body)

@app.route("/logout")
def logout():
    session.clear(); flash("خارج شدید"); return redirect("/")

@app.route("/panel")
def panel():
    u = owner()
    if not u: return redirect("/login")
    conn = db(); c = conn.cursor()
    c.execute("SELECT * FROM businesses WHERE owner_id=? ORDER BY id DESC", (u["id"],))
    businesses = c.fetchall()
    today = datetime.now().strftime("%Y-%m-%d")
    cards = ""
    for b in businesses:
        c.execute("SELECT COUNT(*) AS n FROM appointments WHERE business_id=? AND day=? AND status!='cancelled'", (b["id"], today))
        n = c.fetchone()["n"]
        link = f"/b/{b['slug']}"
        cards += f"""
        <div class="item">
          <b>{b['title']}</b> <span class="tag">{b['category']}</span> <span class="tag">{b['plan']}</span>
          <div class="muted">نوبت‌های امروز: {n}</div>
          <div class="muted">لینک مشتری: <a style="color:#93c5fd" href="{link}">{link}</a></div>
          <div style="margin-top:8px">
            <a class="btn p" href="/biz/{b['id']}">مدیریت نوبت‌ها</a>
            <a class="btn g" href="{link}" target="_blank">صفحه رزرو</a>
          </div>
        </div>"""
    conn.close()
    body = f"""
    <div class="card">
      <h2>پنل {u['name']}</h2>
      <a class="btn p" href="/biz/new">+ کسب‌وکار جدید</a>
    </div>
    <div class="card"><h3>کسب‌وکارها</h3>{cards or '<div class="muted">هنوز کسب‌وکاری نساختی.</div>'}</div>
    """
    return page(body)

@app.route("/biz/new", methods=["GET", "POST"])
def biz_new():
    u = owner()
    if not u: return redirect("/login")
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        category = request.form.get("category", "").strip()
        address = request.form.get("address", "").strip()
        if not title or category not in CATEGORIES:
            flash("نام و دسته الزامی است"); return redirect("/biz/new")
        slug = slugify(title)
        conn = db(); c = conn.cursor()
        c.execute("""INSERT INTO businesses(owner_id,title,category,address,slug,plan,created_at)
                     VALUES(?,?,?,?,?,'trial',?)""",
                  (u["id"], title, category, address, slug, datetime.now().strftime("%Y-%m-%d %H:%M")))
        conn.commit(); conn.close()
        flash("کسب‌وکار ساخته شد"); return redirect("/panel")
    opts = "".join([f"<option>{c}</option>" for c in CATEGORIES])
    body = f"""
    <div class="card"><h2>کسب‌وکار جدید</h2>
      <form method="post">
        <input name="title" placeholder="نام کسب‌وکار">
        <select name="category">{opts}</select>
        <input name="address" placeholder="آدرس (اختیاری)">
        <button class="btn p" type="submit">ایجاد + لینک رزرو</button>
      </form></div>"""
    return page(body)

@app.route("/biz/<int:bid>")
def biz_manage(bid):
    u = owner()
    if not u: return redirect("/login")
    day = request.args.get("day", datetime.now().strftime("%Y-%m-%d"))
    conn = db(); c = conn.cursor()
    c.execute("SELECT * FROM businesses WHERE id=? AND owner_id=?", (bid, u["id"]))
    b = c.fetchone()
    if not b:
        conn.close(); flash("دسترسی نداری"); return redirect("/panel")
    c.execute("SELECT * FROM appointments WHERE business_id=? AND day=? ORDER BY time_slot", (bid, day))
    rows = c.fetchall(); conn.close()
    items = ""
    for r in rows:
        st = {"pending": ("در انتظار", "wait"), "confirmed": ("تأیید", "ok"), "cancelled": ("لغو", "no")}.get(r["status"], (r["status"], ""))
        items += f"""
        <div class="item">
          <b>{r['time_slot']}</b> — {r['customer_name']} | {r['customer_phone']}
          <span class="{st[1]}"> {st[0]}</span>
          <div class="muted">{r['note'] or '-'}</div>
          <div style="margin-top:8px">
            <a class="btn g" href="/appt/{r['id']}/confirmed">تأیید</a>
            <a class="btn r" href="/appt/{r['id']}/cancelled">لغو</a>
          </div>
        </div>"""
    body = f"""
    <div class="card">
      <h2>{b['title']}</h2>
      <div class="muted">لینک رزرو: <a style="color:#93c5fd" href="/b/{b['slug']}">/b/{b['slug']}</a></div>
      <form method="get" class="grid">
        <input type="date" name="day" value="{day}">
        <button class="btn p" type="submit">نمایش روز</button>
      </form>
    </div>
    <div class="card"><h3>نوبت‌های {day}</h3>{items or '<div class="muted">نوبتی نیست</div>'}</div>
    <a class="btn" href="/panel">بازگشت</a>
    """
    return page(body)

@app.route("/appt/<int:aid>/<status>")
def appt_status(aid, status):
    u = owner()
    if not u: return redirect("/login")
    if status not in ("confirmed", "cancelled", "pending"):
        return redirect("/panel")
    conn = db(); c = conn.cursor()
    c.execute("""SELECT appointments.*, businesses.owner_id FROM appointments
                 JOIN businesses ON businesses.id=appointments.business_id
                 WHERE appointments.id=?""", (aid,))
    row = c.fetchone()
    if not row or row["owner_id"] != u["id"]:
        conn.close(); flash("نامعتبر"); return redirect("/panel")
    c.execute("UPDATE appointments SET status=? WHERE id=?", (status, aid))
    conn.commit(); conn.close()
    flash("وضعیت نوبت عوض شد")
    return redirect(f"/biz/{row['business_id']}?day={row['day']}")

@app.route("/b/<slug>", methods=["GET", "POST"])
def public_book(slug):
    conn = db(); c = conn.cursor()
    c.execute("SELECT * FROM businesses WHERE slug=? AND active=1", (slug,))
    b = c.fetchone()
    if not b:
        conn.close(); return page('<div class="card">این کسب‌وکار پیدا نشد.</div>')
    if request.method == "POST":
        name = request.form.get("customer_name", "").strip()
        phone = request.form.get("customer_phone", "").strip()
        day = request.form.get("day", "").strip()
        time_slot = request.form.get("time_slot", "").strip()
        note = request.form.get("note", "").strip()
        if not all([name, phone, day, time_slot]):
            flash("نام، موبایل، روز و ساعت الزامی است"); return redirect(f"/b/{slug}")
        if not re.fullmatch(r"09\d{9}", phone):
            flash("موبایل معتبر نیست"); return redirect(f"/b/{slug}")
        c.execute("""SELECT id FROM appointments WHERE business_id=? AND day=? AND time_slot=? AND status!='cancelled'""",
                  (b["id"], day, time_slot))
        if c.fetchone():
            conn.close(); flash("این ساعت پر است"); return redirect(f"/b/{slug}")
        c.execute("""INSERT INTO appointments(business_id,customer_name,customer_phone,day,time_slot,note,status,created_at)
                     VALUES(?,?,?,?,?,?,'pending',?)""",
                  (b["id"], name, phone, day, time_slot, note, datetime.now().strftime("%Y-%m-%d %H:%M")))
        conn.commit(); conn.close()
        flash("درخواست نوبت ثبت شد"); return redirect(f"/b/{slug}")
    day = request.args.get("day", datetime.now().strftime("%Y-%m-%d"))
    c.execute("SELECT time_slot FROM appointments WHERE business_id=? AND day=? AND status!='cancelled'", (b["id"], day))
    taken = {r["time_slot"] for r in c.fetchall()}; conn.close()
    opts = ""
    for t in HOURS:
        opts += f'<option value="{t}" {"disabled" if t in taken else ""}>{t}{" (پر)" if t in taken else ""}</option>'
    body = f"""
    <div class="card">
      <h2>{b['title']}</h2>
      <span class="tag">{b['category']}</span>
      <div class="muted">{b['address'] or ''}</div>
    </div>
    <div class="card"><h3>رزرو نوبت</h3>
      <form method="post">
        <input name="customer_name" placeholder="نام شما">
        <input name="customer_phone" placeholder="موبایل 09xxxxxxxxx">
        <input type="date" name="day" value="{day}" required>
        <select name="time_slot">{opts}</select>
        <textarea name="note" rows="2" placeholder="توضیح (اختیاری)"></textarea>
        <button class="btn p" type="submit">ثبت درخواست نوبت</button>
      </form>
    </div>
    """
    return page(body)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print("نوبت‌یار: http://127.0.0.1:%s" % port)
    app.run(host="0.0.0.0", port=port, debug=False)
