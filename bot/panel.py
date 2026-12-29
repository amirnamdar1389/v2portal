"""DigitalXSh bot — web setup wizard & admin dashboard (stdlib http.server).

Served behind the Node front-end at /bot  (Node proxies to 127.0.0.1:3010).

v1.3.1 fixes the "bot install error" class of problems:
  • the config lives in the service *StateDirectory* (/var/lib/digitalxsh) so a
    hardened unit (ProtectSystem=full) can still write it — /etc is read-only there
  • every request is wrapped: an exception is logged to journald and rendered as a
    readable error page instead of dropping the connection
  • restart/stop work without root: the panel exits and systemd (Restart=always)
    brings the service back
"""
from __future__ import annotations

import hashlib
import hmac
import html
import json
import logging
import os
import secrets
import shutil
import subprocess
import threading
import time
import traceback
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from .api import Api, TelegramError
from . import __version__
from . import emoji as emoji_lib
from .rates import Rates
from .store import Store

log = logging.getLogger("dxs.panel")

DATA_DIR = os.environ.get("BOT_DATA_DIR", "/var/lib/digitalxsh")
DB_PATH = os.environ.get("BOT_DB", os.path.join(DATA_DIR, "bot.db"))
SERVICE = os.environ.get("BOT_SERVICE", "digitalxsh-bot")
COOKIE = "dxs_bot"

# config location: env wins, then the state dir (writable under ProtectSystem=full),
# then the legacy /etc path created by v1.3.0 installs.
CONFIG_ENV = os.environ.get("BOT_CONFIG", "")
CONFIG_PRIMARY = os.path.join(DATA_DIR, "config.json")
CONFIG_LEGACY = "/etc/digitalxsh-bot/config.json"

CSS = """
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;min-height:100vh;font-family:"Vazirmatn",system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;
  color:#eaf1ff;background:
  radial-gradient(60% 45% at 85% -10%,rgba(91,139,255,.28),transparent 70%),
  radial-gradient(55% 42% at 5% 0%,rgba(180,120,255,.20),transparent 72%),
  radial-gradient(45% 40% at 50% 110%,rgba(53,230,183,.14),transparent 70%),#05060c;
  padding:clamp(16px,3vw,40px)}
a{color:#7fd8ff;text-decoration:none}
.wrap{max-width:980px;margin:0 auto}
.head{display:flex;align-items:center;gap:12px;margin-bottom:22px;flex-wrap:wrap}
.logo{width:46px;height:46px;border-radius:14px;display:grid;place-items:center;font-weight:900;color:#04121f;
  background:linear-gradient(120deg,#4dd6ff,#5b8bff 55%,#b478ff);font-size:.9rem;letter-spacing:.04em}
.head h1{font-size:1.15rem;margin:0}
.head p{margin:2px 0 0;font-size:.78rem;color:#8e9dbb;direction:ltr}
.pill{margin-inline-start:auto;display:inline-flex;align-items:center;gap:7px;font-size:.75rem;font-weight:700;
  padding:6px 13px;border-radius:999px;background:rgba(53,230,183,.14);color:#4ce0bb;border:1px solid rgba(53,230,183,.3)}
.pill.off{background:rgba(255,107,107,.12);color:#ff9b9b;border-color:rgba(255,107,107,.3)}
.pill i{width:8px;height:8px;border-radius:50%;background:currentColor;display:inline-block}
.card{background:linear-gradient(165deg,rgba(255,255,255,.075),rgba(255,255,255,.02));
  border:1px solid rgba(255,255,255,.10);border-radius:24px;padding:clamp(18px,3vw,28px);
  backdrop-filter:blur(18px);box-shadow:0 40px 90px -50px rgba(0,0,0,.9);margin-bottom:18px}
.card h2{margin:0 0 6px;font-size:1.05rem}
.card .sub{color:#8e9dbb;font-size:.8rem;margin:0 0 18px;line-height:1.9}
.grid{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(220px,1fr))}
label{display:block;font-size:.76rem;color:#9fb0cc;margin-bottom:6px;font-weight:600}
input,select,textarea{width:100%;padding:11px 13px;border-radius:13px;font-size:.86rem;color:#eaf1ff;
  background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.12);font-family:inherit;transition:.25s}
input:focus,select:focus,textarea:focus{outline:none;border-color:rgba(91,139,255,.65);
  box-shadow:0 0 0 3px rgba(91,139,255,.16);background:rgba(255,255,255,.09)}
.field{margin-bottom:14px}
.hint{font-size:.7rem;color:#7e8dab;margin-top:5px;line-height:1.7}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;padding:12px 20px;border-radius:14px;
  font-size:.86rem;font-weight:800;border:0;cursor:pointer;font-family:inherit;transition:transform .25s,box-shadow .25s}
.btn:hover{transform:translateY(-1px)}
.btn--primary{background:linear-gradient(120deg,#4dd3ff,#5b8bff 55%,#b478ff);color:#04121f;
  box-shadow:0 18px 40px -22px rgba(91,139,255,.95)}
.btn--ghost{background:rgba(255,255,255,.07);color:#eaf1ff;border:1px solid rgba(255,255,255,.14)}
.btn--danger{background:rgba(255,107,107,.15);color:#ffb3b3;border:1px solid rgba(255,107,107,.35)}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.stat{background:rgba(255,255,255,.045);border:1px solid rgba(255,255,255,.09);border-radius:18px;padding:14px 16px}
.stat b{display:block;font-size:1.4rem;background:linear-gradient(120deg,#4dd3ff,#b478ff);
  -webkit-background-clip:text;background-clip:text;color:transparent}
.stat span{font-size:.72rem;color:#8e9dbb}
table{width:100%;border-collapse:collapse;font-size:.78rem}
th,td{padding:9px 10px;text-align:start;border-bottom:1px solid rgba(255,255,255,.08)}
th{color:#8e9dbb;font-weight:600;font-size:.72rem}
.alert{padding:12px 15px;border-radius:14px;font-size:.82rem;margin-bottom:16px;line-height:1.8}
.alert--ok{background:rgba(53,230,183,.12);border:1px solid rgba(53,230,183,.32);color:#9df0d8}
.alert--err{background:rgba(255,107,107,.12);border:1px solid rgba(255,107,107,.32);color:#ffb4b4}
.alert--info{background:rgba(91,139,255,.12);border:1px solid rgba(91,139,255,.3);color:#b6ccff}
.steps{display:flex;gap:8px;margin-bottom:18px;flex-wrap:wrap}
.step{flex:1 1 130px;padding:9px 12px;border-radius:12px;font-size:.72rem;font-weight:700;color:#8e9dbb;
  background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.08)}
.step.on{color:#04121f;background:linear-gradient(120deg,#4dd3ff,#5b8bff)}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;direction:ltr}
.foot{text-align:center;font-size:.72rem;color:#6f7f9c;margin-top:26px;line-height:2}
.foot a{color:#8fd3ff}
.pw{position:relative}
.pw small{cursor:pointer;position:absolute;inset-inline-end:12px;top:38px;font-size:.7rem;color:#8fd3ff}
"""


# ─────────────────────────────────────────────────── config & system helpers
def config_target() -> str:
    """Where a *new* config should be written (must be writable by the service)."""
    if CONFIG_ENV:
        return CONFIG_ENV
    return CONFIG_PRIMARY


def _read_json(path: str) -> dict[str, Any] | None:
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError, PermissionError, IsADirectoryError):
        return None


def find_config_path() -> str | None:
    for path in (CONFIG_ENV, CONFIG_PRIMARY, CONFIG_LEGACY):
        if path and os.path.isfile(path):
            return path
    return None


def load_config() -> dict[str, Any] | None:
    path = find_config_path()
    return _read_json(path) if path else None


def save_config(cfg: dict[str, Any]) -> str:
    path = config_target()
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=2)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    return path


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()
    return salt, digest


def verify_password(password: str, cfg: dict[str, Any]) -> bool:
    salt, digest = cfg.get("salt", ""), cfg.get("password", "")
    if not salt or not digest:
        return False
    return hmac.compare_digest(hash_password(password, salt)[1], digest)


def sign(secret: str, exp: int) -> str:
    return hmac.new(secret.encode(), str(exp).encode(), hashlib.sha256).hexdigest()[:40]


def service_state() -> tuple[str, bool]:
    if not shutil.which("systemctl"):
        return "unknown (no systemd)", False
    try:
        out = subprocess.run(["systemctl", "is-active", SERVICE], capture_output=True, text=True, timeout=6)
        state = (out.stdout or out.stderr).strip() or "unknown"
        return state, state == "active"
    except Exception:  # noqa: BLE001
        return "unknown", False


def exit_for_restart(delay: float = 0.6) -> None:
    """systemd (Restart=always) brings us back — works without root/polkit."""
    threading.Timer(delay, lambda: os._exit(0)).start()


def service_action(action: str) -> tuple[bool, str]:
    if action not in ("restart", "start", "stop", "reload"):
        return False, "دستور نامعتبر"
    ok_cmd = False
    if shutil.which("systemctl"):
        try:
            subprocess.run(["systemctl", action, SERVICE], capture_output=True, text=True, timeout=20, check=False)
            ok_cmd = True
        except Exception:  # noqa: BLE001
            ok_cmd = False
    if action == "restart":
        state, active = service_state()
        if active:
            return True, state
        exit_for_restart()
        return True, "restarting (systemd will start it again)"
    state, active = service_state()
    if ok_cmd:
        return True, state
    return False, "systemctl در دسترس نیست — از داخل سرور اجرا کنید: systemctl " + action + " " + SERVICE


def tail_log(lines: int = 60) -> str:
    if not shutil.which("journalctl"):
        return "journalctl unavailable"
    try:
        out = subprocess.run(["journalctl", "-u", SERVICE, "-n", str(lines), "--no-pager"],
                             capture_output=True, text=True, timeout=10)
        return (out.stdout or out.stderr)[-8000:]
    except Exception as exc:  # noqa: BLE001
        return f"error: {exc}"


def open_store() -> Store | None:
    try:
        return Store(DB_PATH)
    except Exception:  # noqa: BLE001
        log.exception("cannot open store at %s", DB_PATH)
        return None


def rates_snapshot(store: Store | None) -> dict[str, Any]:
    """Rates as the bot sees them (cached — never blocks the panel on the network)."""
    if store is None:
        return {}
    try:
        return Rates(store).decorate(Rates(store).snapshot())
    except Exception:  # noqa: BLE001
        return {}


def age_text(seconds: Any) -> str:
    if not seconds:
        return "—"
    seconds = int(seconds)
    if seconds < 90:
        return "همین حالا"
    if seconds < 5400:
        return f"{seconds // 60} دقیقه پیش"
    return f"{seconds // 3600} ساعت پیش"


def rates_card(store: Store | None, settings: dict[str, str]) -> str:
    snap = rates_snapshot(store)
    ton = f"{snap.get('ton_toman', 0):,} تومان" if snap.get("ton_toman") else "—"
    stars = f"{snap.get('stars_toman', 0):,} تومان" if snap.get("stars_toman") else "—"
    usd = f"{snap.get('usd_toman', 0):,} تومان" if snap.get("usd_toman") else "—"
    ton_usd = f"${snap.get('ton_usd', 0):,.4f}" if snap.get("ton_usd") else "—"
    src = html.escape(str(snap.get("source") or "cache"))
    age = age_text(snap.get("age"))
    err = html.escape(str(snap.get("error") or settings.get("rate_error") or ""))
    bad = snap.get("stale") or not snap.get("ton_toman")
    cls = "alert--err" if bad else "alert--ok"
    msg = (f"⚠️ نرخ‌ها قدیمی یا ناموجودند ({err or 'بدون خطای ثبت‌شده'})" if bad
           else f"✅ نرخ‌ها زنده‌اند — منبع {src} · {age}")
    stars_pay = settings.get("stars_pay_enabled", "0") == "1"
    pay_cls = "alert--err" if stars_pay else "alert--ok"
    pay_txt = ("⚠️ درگاه استارز روشن است" if stars_pay
               else "✅ درگاه استارز غیرفعال است (خرید استارز فقط با کارت/گرام/کیف پول)")
    emoji_on = settings.get("emoji_premium", "1") == "1"
    emoji_txt = f"{'✅' if emoji_on else '⚠️'} ایموجی پرمیوم {'روشن' if emoji_on else 'خاموش'}"
    return f"""
<div class="card">
  <h2>💱 نرخ لحظه‌ای بازار</h2>
  <p class="sub">ربات قیمت گرام و استارز را از API زنده می‌گیرد و محصولاتِ نرخ‌محور را خودکار به‌روز می‌کند.</p>
  <div class="grid">
    <div class="stat"><b>{usd}</b><span>دلار</span></div>
    <div class="stat"><b>{ton}</b><span>گرام (TON) · {ton_usd}</span></div>
    <div class="stat"><b>{stars}</b><span>هر استارز</span></div>
  </div>
  <div class="alert {cls}">{msg}</div>
  <div class="alert {pay_cls}">{pay_txt}</div>
  <div class="alert alert--ok">{emoji_txt} · {len(emoji_lib.current().ids)} شناسه در کتابخانه</div>
  <form method="post" action="/bot/rates/refresh" style="margin-top:.6rem">
    <button class="btn btn--primary" type="submit">🔄 به‌روزرسانی نرخ‌ها</button>
  </form>
</div>"""


def mask(token: str) -> str:
    if not token:
        return "—"
    return token[:8] + "…" + token[-4:] if len(token) > 14 else "•••"


def bot_status(store: Store | None) -> dict[str, Any]:
    """What the polling loop last reported (written by BotApp.poll_once)."""
    if store is None:
        return {"ready": False, "heartbeat": 0, "age": None, "last_error": "دیتابیس باز نشد", "username": ""}
    hb = int(store.setting("heartbeat", "0") or 0)
    age = int(time.time()) - hb if hb else None
    return {
        "ready": store.setting("bot_ready", "0") == "1",
        "heartbeat": hb,
        "age": age,
        "last_error": store.setting("last_error", "") or "",
        "username": store.setting("bot_username", "") or "",
    }


def diagnose(cfg: dict[str, Any], store: Store | None, ping_admin: bool = False) -> dict[str, Any]:
    """Talk to Telegram from the server and report exactly what is wrong."""
    token = (cfg.get("bot_token") or "").strip()
    steps: list[dict[str, Any]] = []
    ok_all = True

    def add(name: str, ok: bool, detail: str = "") -> None:
        nonlocal ok_all
        steps.append({"step": name, "ok": ok, "detail": detail})
        ok_all = ok_all and ok

    if not token:
        add("توکن", False, "توکنی ذخیره نشده — دوباره از /bot راه‌اندازی کنید")
        return {"ok": False, "steps": steps, "status": bot_status(store)}

    api = Api(token, timeout=15)
    try:
        me = api.get_me()
        add("getMe", True, f"@{me.get('username','?')} (id {me.get('id','?')})")
    except TelegramError as exc:
        add("getMe", False, f"تلگرام توکن را رد کرد: {exc.description}")
        return {"ok": False, "steps": steps, "status": bot_status(store)}
    except Exception as exc:  # noqa: BLE001
        add("getMe", False, f"اتصال به api.telegram.org برقرار نشد: {exc}")
        return {"ok": False, "steps": steps, "status": bot_status(store)}

    try:
        info = api.get_webhook_info()
        url = info.get("url") or ""
        if url:
            api.delete_webhook()
            add("webhook", True, f"وب‌هوک قبلی ({url}) حذف شد تا polling کار کند")
        else:
            add("webhook", True, "وب‌هوک تنظیم نشده (درست است)")
    except Exception as exc:  # noqa: BLE001
        add("webhook", False, f"بررسی وب‌هوک ناموفق: {exc}")

    try:
        pending = api.get_updates(offset=-1, timeout=0)
        add("getUpdates", True, f"آپدیت‌های معلق: {len(pending)} — polling آزاد است")
    except TelegramError as exc:
        hint = ""
        if exc.code == 409:
            hint = " (یک نسخه دیگر از ربات یا وب‌هوک فعال است)"
        add("getUpdates", False, f"{exc.description}{hint}")
    except Exception as exc:  # noqa: BLE001
        add("getUpdates", False, str(exc))

    st = bot_status(store)
    fresh = st["age"] is not None and st["age"] < 90
    add("polling", fresh,
        f"آخرین فعالیت {st['age']}s پیش" if st["age"] is not None else "هنوز هیچ polling ثبت نشده")

    if ping_admin:
        admins = [a for a in (cfg.get("admins") or []) if str(a).isdigit()]
        if admins:
            try:
                api.send_message(int(admins[0]),
                                 "🧪 <b>تست ربات DigitalXSh</b>\nاگر این پیام را می‌بینید، توکن و "
                                 "polling درست کار می‌کنند. /start را بزنید.")
                add("پیام تست", True, f"به آیدی {admins[0]} ارسال شد")
            except TelegramError as exc:
                add("پیام تست", False, f"ارسال ناموفق: {exc.description} (آیا کاربر /start زده است؟)")

    try:
        if store:
            store.log(0, "panel_diagnose")
    except Exception:  # noqa: BLE001
        pass
    return {"ok": ok_all, "steps": steps, "status": st}


def diag_rows() -> list[tuple[str, str, bool]]:
    """(label, value, ok) rows shown on the dashboard for fast troubleshooting."""
    import platform  # noqa: PLC0415

    cfg_path = find_config_path()
    rows: list[tuple[str, str, bool]] = []
    rows.append(("نسخه پایتون", platform.python_version(), True))
    rows.append(("مسیر کد ربات", os.path.dirname(os.path.dirname(os.path.abspath(__file__))), True))
    rows.append(("فایل تنظیمات", cfg_path or config_target(), bool(cfg_path)))
    data_dir = os.path.dirname(DB_PATH) or "."
    rows.append(("دیتابیس", DB_PATH, os.path.isfile(DB_PATH)))
    rows.append(("نوشتن در مسیر داده", data_dir, os.access(data_dir, os.W_OK)))
    if cfg_path:
        rows.append(("نوشتن در فایل تنظیمات", cfg_path, os.access(cfg_path, os.W_OK)))
    return rows


# ─────────────────────────────────────────────────────────────── pages
def layout(title: str, body: str, state: str = "", active: bool = False) -> str:
    pill = (f'<span class="pill"><i></i>{html.escape(state)}</span>' if active
            else f'<span class="pill off"><i></i>{html.escape(state or "offline")}</span>')
    return f"""<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>{html.escape(title)} · DigitalXSh</title>
<style>{CSS}</style></head><body><div class="wrap">
<div class="head">
  <span class="logo">DX</span>
  <div><h1>{html.escape(title)}</h1><p>bot.digitalxsh.ir / /bot</p></div>
  {pill}
</div>
{body}
<div class="foot">DigitalXSh Bot Panel · نسخه ۱.۳.۲ — <a href="/">بازگشت به سایت</a></div>
</div>
<script>
document.querySelectorAll('[data-act]').forEach(function (b) {{
  b.addEventListener('click', async function () {{
    b.disabled = true; b.textContent = '…';
    try {{
      const r = await fetch('/bot/api/action', {{method:'POST', headers:{{'Content-Type':'application/x-www-form-urlencoded'}}, body:'act=' + encodeURIComponent(b.dataset.act)}});
      const j = await r.json();
      b.textContent = j.ok ? '✔ ' + j.state : '✖ ' + j.state;
    }} catch (e) {{ b.textContent = '✖ خطا'; }}
    setTimeout(function () {{ location.reload(); }}, 2500);
  }});
}});
var diagBtn = document.getElementById('diagBtn');
if (diagBtn) diagBtn.addEventListener('click', async function () {{
  const out = document.getElementById('diagOut');
  out.innerHTML = 'در حال تست…';
  try {{
    const r = await fetch('/bot/api/diagnose', {{method:'POST', headers:{{'Content-Type':'application/x-www-form-urlencoded'}}, body:'ping=1'}});
    const j = await r.json();
    out.innerHTML = j.steps.map(function (s) {{
      return '<div>' + (s.ok ? '✔' : '✖') + ' <b>' + s.step + '</b> — ' + (s.detail || '') + '</div>';
    }}).join('') + '<div style="margin-top:8px;color:' + (j.ok ? '#4ce0bb' : '#ff9b9b') + '">' +
      (j.ok ? 'ربات سالم است ✅' : 'موارد بالا را برطرف کنید ❌') + '</div>';
  }} catch (e) {{ out.textContent = 'خطا در تست: ' + e; }}
}});
</script></body></html>"""


def error_page(message: str, detail: str = "", state: str = "", active: bool = False) -> str:
    body = f"""
<div class="card" style="max-width:560px;margin:40px auto">
  <h2>خطا در پردازش درخواست</h2>
  <div class="alert alert--err">{html.escape(message)}</div>
  {f'<pre class="mono" style="white-space:pre-wrap;font-size:.72rem;color:#93a3c2">{html.escape(detail[-1500:])}</pre>' if detail else ''}
  <p class="sub">این خطا در <span class="mono">journalctl -u {html.escape(SERVICE)} -n 40</span> هم ثبت شده است.</p>
  <div class="row">
    <a class="btn btn--ghost" href="/bot">تلاش مجدد</a>
    <a class="btn btn--ghost" href="/">بازگشت به سایت</a>
  </div>
</div>"""
    return layout("خطا", body, state, active)


def setup_page(error: str = "", data: dict[str, str] | None = None) -> str:
    d = data or {}
    err = f'<div class="alert alert--err">{html.escape(error)}</div>' if error else ""
    ok = f'<div class="alert alert--ok">{html.escape(error)}</div>' if error.startswith("✅") else ""
    writable = os.access(os.path.dirname(config_target()) or ".", os.W_OK)
    warn = "" if writable else (
        '<div class="alert alert--err">مسیر ذخیره تنظیمات قابل نوشتن نیست: '
        f'<span class="mono">{html.escape(os.path.dirname(config_target()))}</span> — '
        'روی سرور اجرا کنید: <span class="mono">bash /opt/digitalxsh/update.sh</span></div>')
    body = f"""
<div class="card">
  <div class="steps"><span class="step on">۱. توکن ربات</span><span class="step">۲. مدیران</span>
  <span class="step">۳. پرداخت</span><span class="step">۴. راه‌اندازی</span></div>
  <h2>راه‌اندازی ربات تلگرام</h2>
  <p class="sub">اولین ورود است: توکن ربات و آیدی مدیر را وارد کنید. اطلاعات فقط روی همین سرور
  (در <span class="mono">{html.escape(config_target())}</span> با دسترسی ۶۰۰) ذخیره می‌شود.</p>
  {warn}{ok}{err}
  <form method="post" action="/bot/setup">
    <div class="field">
      <label>توکن ربات (از @BotFather)</label>
      <input name="token" placeholder="123456789:AA…" value="{html.escape(d.get('token',''))}" required class="mono">
      <div class="hint">در تلگرام به @BotFather → /newbot → توکن را کپی کنید.</div>
    </div>
    <div class="grid">
      <div class="field"><label>آیدی عددی مدیران (با کاما)</label>
        <input name="admins" placeholder="123456789,987654321" value="{html.escape(d.get('admins',''))}" required class="mono">
        <div class="hint">آیدی خود را از @userinfobot بگیرید.</div></div>
      <div class="field"><label>کانال عضویت اجباری (اختیاری)</label>
        <input name="channel" placeholder="@digitalxsh" value="{html.escape(d.get('channel',''))}" class="mono"></div>
    </div>
    <div class="grid">
      <div class="field"><label>شماره کارت</label>
        <input name="card" placeholder="6037-9977-1234-5678" value="{html.escape(d.get('card',''))}" class="mono"></div>
      <div class="field"><label>نام صاحب کارت</label>
        <input name="card_holder" placeholder="امیرسام نامدار" value="{html.escape(d.get('card_holder',''))}"></div>
    </div>
    <div class="grid">
      <div class="field"><label>آدرس TON (گرام)</label>
        <input name="ton" placeholder="UQ…" value="{html.escape(d.get('ton',''))}" class="mono"></div>
      <div class="field"><label>آدرس USDT (TRC20)</label>
        <input name="usdt" placeholder="T…" value="{html.escape(d.get('usdt',''))}" class="mono"></div>
    </div>
    <div class="grid">
      <div class="field"><label>آیدی پشتیبانی (اختیاری)</label>
        <input name="support" placeholder="@digitalxshagent" value="{html.escape(d.get('support',''))}" class="mono"></div>
      <div class="field pw"><label>رمز پنل مدیریت</label>
        <input name="password" type="password" id="pw" placeholder="حداقل ۸ کاراکتر" required>
        <small onclick="const p=document.getElementById('pw');p.type=p.type==='password'?'text':'password'">نمایش</small>
        <div class="hint">با این رمز وارد همین پنل می‌شوید.</div></div>
    </div>
    <button class="btn btn--primary" type="submit">🚀 ساخت و راه‌اندازی ربات</button>
  </form>
</div>
<div class="card">
  <h2>چطور کار می‌کند؟</h2>
  <p class="sub">پس از ثبت، توکن اعتبارسنجی می‌شود، دیتابیس ساخته می‌شود و سرویس
  <span class="mono">{html.escape(SERVICE)}</span> به‌صورت خودکار اجرا می‌شود. بعد از آن ربات با
  <span class="mono">/start</span> آماده فروش است. پنل مدیریت درون ربات با دستور
  <span class="mono">/admin</span> باز می‌شود.</p>
</div>"""
    return layout("راه‌اندازی ربات", body, *service_state())


def login_page(error: str = "") -> str:
    err = f'<div class="alert alert--err">{html.escape(error)}</div>' if error else ""
    body = f"""
<div class="card" style="max-width:440px;margin:40px auto">
  <h2>ورود به پنل ربات</h2>
  <p class="sub">ربات ساخته شده است. برای مدیریت، رمز پنل را وارد کنید.</p>
  {err}
  <form method="post" action="/bot/login">
    <div class="field"><label>رمز پنل</label><input type="password" name="password" autofocus required></div>
    <button class="btn btn--primary" type="submit">ورود</button>
  </form>
</div>"""
    return layout("ورود", body, *service_state())


def dashboard_page(cfg: dict[str, Any], store: Store | None, notice: str = "", error: str = "") -> str:
    state, active = service_state()
    s = store.stats() if store else {}
    orders = store.orders(limit=8) if store else []
    settings = store.all_settings() if store else {}
    alerts = ""
    if notice:
        alerts += f'<div class="alert alert--ok">{html.escape(notice)}</div>'
    if error:
        alerts += f'<div class="alert alert--err">{html.escape(error)}</div>'
    if not active:
        alerts += ('<div class="alert alert--err">سرویس ربات فعال نیست. اگر اولین بار است، چند ثانیه صبر کنید '
                   'یا دکمه «ری‌استارت» را بزنید. برای لاگ: <span class="mono">journalctl -u '
                   f'{html.escape(SERVICE)} -n 40</span></div>')

    rows = "".join(
        f"<tr><td class='mono'>{html.escape(o['code'])}</td><td>{html.escape(str(o['title']))}</td>"
        f"<td class='mono'>{o['total']:,}</td><td>{html.escape(o['method'])}</td>"
        f"<td>{html.escape(o['status'])}</td><td class='mono'>{html.escape(o['created_at'] or '')}</td></tr>"
        for o in orders
    ) or "<tr><td colspan='6'>هنوز سفارشی ثبت نشده</td></tr>"

    diag = "".join(
        f"<tr><td>{html.escape(label)}</td><td class='mono'>{html.escape(str(value))}</td>"
        f"<td style='color:{'#4ce0bb' if good else '#ff9b9b'}'>{'✔' if good else '✖'}</td></tr>"
        for label, value, good in diag_rows()
    )

    stats = f"""
<div class="grid">
  <div class="stat"><b>{s.get('users',0):,}</b><span>کاربر</span></div>
  <div class="stat"><b>{s.get('orders_all',0):,}</b><span>سفارش</span></div>
  <div class="stat"><b>{s.get('pending',0):,}</b><span>در انتظار تأیید</span></div>
  <div class="stat"><b>{s.get('revenue',0):,}</b><span>درآمد (تومان)</span></div>
  <div class="stat"><b>{s.get('products',0):,}</b><span>محصول</span></div>
  <div class="stat"><b>{s.get('categories',0):,}</b><span>دسته</span></div>
</div>"""

    st = bot_status(store)
    if st["age"] is None:
        live_cls, live_txt = "alert--err", "polling هنوز شروع نشده (یا سرویس تازه ری‌استارت شده)"
    elif st["age"] < 90 and st["ready"]:
        live_cls, live_txt = "alert--ok", f"polling فعال است — آخرین فعالیت {st['age']} ثانیه پیش"
    else:
        live_cls, live_txt = "alert--err", (f"polling غیرفعال است — آخرین فعالیت {st['age']} ثانیه پیش"
                                           + (f" · خطا: {st['last_error']}" if st["last_error"] else ""))
    live = f'<div class="alert {live_cls}">{html.escape(live_txt)}</div>'

    body = f"""
{alerts}
{rates_card(store, settings)}

<div class="card">
  <h2>وضعیت ربات</h2>
  <p class="sub">ربات متصل است: <b class="mono">@{html.escape(cfg.get('bot_username') or 'unknown')}</b> ·
  توکن: <span class="mono">{html.escape(mask(cfg.get('bot_token','')))}</span> ·
  سرویس: <span class="mono">{html.escape(state)}</span></p>
  <div class="row">
    <a class="btn btn--primary" href="https://t.me/{html.escape((cfg.get('bot_username') or '').lstrip('@'))}" target="_blank" rel="noopener">باز کردن ربات</a>
    <button class="btn btn--ghost" data-act="restart">♻️ ری‌استارت سرویس</button>
    <button class="btn btn--ghost" id="diagBtn">🧪 تست ربات</button>
    <a class="btn btn--ghost" href="/bot/logs" target="_blank">📜 لاگ زنده</a>
    <a class="btn btn--danger" href="/bot/logout">خروج</a>
  </div>
  {live}
  <div id="diagOut" style="font-size:.78rem;line-height:2"></div>
  {stats}
</div>

<div class="card">
  <h2>تنظیمات پرداخت و فروش</h2>
  <p class="sub">این مقادیر مستقیم در ربات نمایش داده می‌شوند.</p>
  <form method="post" action="/bot/settings">
    <div class="grid">
      <div class="field"><label>کانال عضویت اجباری</label>
        <input name="channel_id" value="{html.escape(settings.get('channel_id',''))}" class="mono" placeholder="@channel"></div>
      <div class="field"><label>عضویت اجباری</label>
        <select name="force_join"><option value="0">خاموش</option>
        <option value="1" {'selected' if settings.get('force_join')=='1' else ''}>روشن</option></select></div>
      <div class="field"><label>شماره کارت</label>
        <input name="card_number" value="{html.escape(settings.get('card_number',''))}" class="mono"></div>
      <div class="field"><label>نام صاحب کارت</label>
        <input name="card_holder" value="{html.escape(settings.get('card_holder',''))}"></div>
      <div class="field"><label>آدرس TON</label>
        <input name="ton_address" value="{html.escape(settings.get('ton_address',''))}" class="mono"></div>
      <div class="field"><label>قیمت هر TON (تومان)</label>
        <input name="ton_price_toman" value="{html.escape(settings.get('ton_price_toman','1200000'))}" class="mono"></div>
      <div class="field"><label>آدرس USDT (TRC20)</label>
        <input name="usdt_trc20" value="{html.escape(settings.get('usdt_trc20',''))}" class="mono"></div>
      <div class="field"><label>درصد پاداش دعوت</label>
        <input name="wallet_reward_percent" value="{html.escape(settings.get('wallet_reward_percent','5'))}" class="mono"></div>
      <div class="field"><label>درگاه پرداخت استارز</label>
        <select name="stars_pay_enabled">
          <option value="0" {'selected' if settings.get('stars_pay_enabled','0')!='1' else ''}>غیرفعال (پیش‌فرض)</option>
          <option value="1" {'selected' if settings.get('stars_pay_enabled')=='1' else ''}>فعال</option>
        </select></div>
      <div class="field"><label>فاصله به‌روزرسانی نرخ (ثانیه)</label>
        <input name="rate_ttl" value="{html.escape(settings.get('rate_ttl','300'))}" class="mono"></div>
      <div class="field"><label>نرخ دستی دلار (۰ = خودکار)</label>
        <input name="usd_toman_manual" value="{html.escape(settings.get('usd_toman_manual','0'))}" class="mono"></div>
      <div class="field"><label>قیمت دلاری هر استارز</label>
        <input name="stars_usd" value="{html.escape(settings.get('stars_usd','0.0175'))}" class="mono"></div>
      <div class="field"><label>مارک‌آپ استارز (٪)</label>
        <input name="stars_markup_percent" value="{html.escape(settings.get('stars_markup_percent','12'))}" class="mono"></div>
      <div class="field"><label>مارک‌آپ گرام (٪)</label>
        <input name="ton_markup_percent" value="{html.escape(settings.get('ton_markup_percent','3'))}" class="mono"></div>
      <div class="field"><label>ایموجی پرمیوم</label>
        <select name="emoji_premium">
          <option value="1" {'selected' if settings.get('emoji_premium','1')=='1' else ''}>روشن</option>
          <option value="0" {'selected' if settings.get('emoji_premium')=='0' else ''}>خاموش</option>
        </select></div>
    </div>
    <div class="field" style="margin-top:.6rem"><label>بازنویسی شناسه ایموجی‌ها (JSON: کلید → custom_emoji_id)</label>
      <textarea name="emoji_overrides" rows="3" class="mono" style="width:100%">{html.escape(settings.get('emoji_overrides','{}'))}</textarea></div>
    <button class="btn btn--primary" type="submit">💾 ذخیره تنظیمات</button>
  </form>
</div>

<div class="card">
  <h2>آخرین سفارش‌ها</h2>
  <p class="sub">تأیید یا رد سفارش‌ها از داخل ربات انجام می‌شود (دکمه‌های زیر هر سفارش).</p>
  <table><thead><tr><th>کد</th><th>محصول</th><th>مبلغ</th><th>روش</th><th>وضعیت</th><th>زمان</th></tr></thead>
  <tbody>{rows}</tbody></table>
</div>

<div class="card">
  <h2>سلامت نصب (Diagnostics)</h2>
  <p class="sub">اگر جایی ✖ دیدید، خروجی این دستور را بفرستید:
  <span class="mono">journalctl -u {html.escape(SERVICE)} -n 60</span></p>
  <table><tbody>{diag}</tbody></table>
</div>"""
    return layout("پنل ربات", body, state, active)


# ─────────────────────────────────────────────────────────────── handler
class PanelHandler(BaseHTTPRequestHandler):
    server_version = f"DigitalXShBotPanel/{__version__}"
    protocol_version = "HTTP/1.1"

    # ---------------------------------------------------------- utilities
    def _send(self, status: int, body: str | bytes, ctype: str = "text/html; charset=utf-8",
              extra: dict[str, str] | None = None) -> None:
        raw = body.encode() if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Robots-Tag", "noindex, nofollow")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(raw)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _redirect(self, location: str, cookie: str | None = None) -> None:
        self.send_response(HTTPStatus.SEE_OTHER)
        self.send_header("Location", location)
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _form(self) -> dict[str, str]:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(min(length, 200_000)).decode("utf-8", "replace")
        return {k: v[0] for k, v in parse_qs(raw, keep_blank_values=True).items()}

    def _cookie(self, name: str) -> str:
        for part in (self.headers.get("Cookie") or "").split(";"):
            if "=" in part:
                k, v = part.strip().split("=", 1)
                if k == name:
                    return v
        return ""

    def _authed(self) -> bool:
        cfg = load_config() or {}
        secret = cfg.get("session_secret", "")
        token = self._cookie(COOKIE)
        if not secret or "." not in token:
            return False
        exp_s, sig = token.split(".", 1)
        if not exp_s.isdigit() or int(exp_s) < time.time():
            return False
        return hmac.compare_digest(sig, sign(secret, int(exp_s)))

    def log_message(self, fmt: str, *args: Any) -> None:  # keep journald tidy
        return

    # -------------------------------------------------------------- routes
    def do_GET(self) -> None:  # noqa: N802
        try:
            self.route_get()
        except Exception as exc:  # noqa: BLE001
            self.fail(exc)

    def do_HEAD(self) -> None:  # noqa: N802
        try:
            self.route_get()
        except Exception as exc:  # noqa: BLE001
            self.fail(exc)

    def do_POST(self) -> None:  # noqa: N802
        try:
            self.route_post()
        except Exception as exc:  # noqa: BLE001
            self.fail(exc)

    def fail(self, exc: Exception) -> None:
        """Never drop the connection: log to journald and show a readable page."""
        detail = traceback.format_exc()
        log.exception("panel request failed: %s %s", self.path, exc)
        try:
            self._send(500, error_page(f"{type(exc).__name__}: {exc}", detail, *service_state()))
        except Exception:  # noqa: BLE001
            pass

    def route_get(self) -> None:
        path = urlparse(self.path).path.rstrip("/") or "/"
        cfg = load_config()
        if path in ("/bot", "/"):
            if not cfg:
                return self._send(200, setup_page())
            if not self._authed():
                return self._send(200, login_page())
            return self._send(200, dashboard_page(cfg, open_store()))
        if path == "/bot/logout":
            return self._redirect("/bot", f"{COOKIE}=; Path=/bot; Max-Age=0")
        if path == "/bot/logs":
            if not self._authed():
                return self._send(401, "unauthorized", "text/plain; charset=utf-8")
            return self._send(200, tail_log(), "text/plain; charset=utf-8")
        if path == "/bot/api/diagnose":
            if not self._authed():
                return self._send(401, json.dumps({"error": "unauthorized"}), "application/json")
            cfg = load_config() or {}
            store = open_store()
            form = self._form()
            result = diagnose(cfg, store, ping_admin=form.get("ping") == "1")
            return self._send(200, json.dumps(result, ensure_ascii=False), "application/json")

        if path == "/bot/api/stats":
            if not self._authed():
                return self._send(401, json.dumps({"error": "unauthorized"}), "application/json")
            store = open_store()
            state, active = service_state()
            data = {"service": state, "active": active, "stats": store.stats() if store else {}}
            return self._send(200, json.dumps(data, ensure_ascii=False), "application/json")
        if path == "/bot/health":
            store = open_store()
            st = bot_status(store)
            payload = {
                "ok": True,
                "configured": bool(cfg),
                "panel": __version__,
                "service": service_state()[0],
                "config": find_config_path() or config_target(),
                "config_writable": os.access(os.path.dirname(config_target()) or ".", os.W_OK),
                "db": DB_PATH,
                "ready": st["ready"],
                "heartbeat_age": st["age"],
                "last_error": st["last_error"],
                "bot_username": (cfg or {}).get("bot_username") or st["username"],
                "rates": {k: (rates_snapshot(store) or {}).get(k) for k in
                          ("ton_toman", "stars_toman", "usd_toman", "age", "stale", "source")},
                "emoji": {"enabled": (store.setting("emoji_premium", "1") == "1") if store else False,
                          "ids": len(emoji_lib.CATALOG)},
                "stars_pay_enabled": (store.setting("stars_pay_enabled", "0") == "1") if store else False,
            }
            return self._send(200, json.dumps(payload, ensure_ascii=False), "application/json")
        return self._send(404, layout("404", '<div class="card"><h2>صفحه پیدا نشد</h2>'
                                             '<p class="sub"><a href="/bot">بازگشت به پنل</a></p></div>'))

    def route_post(self) -> None:
        path = urlparse(self.path).path.rstrip("/") or "/"

        if path == "/bot/setup":
            return self.handle_setup()

        if path == "/bot/login":
            cfg = load_config() or {}
            form = self._form()
            if verify_password(form.get("password", ""), cfg):
                exp = int(time.time()) + 12 * 3600
                cookie = (f"{COOKIE}={exp}.{sign(cfg.get('session_secret',''), exp)}; "
                          "Path=/bot; HttpOnly; SameSite=Lax; Max-Age=43200")
                return self._redirect("/bot", cookie)
            time.sleep(0.6)
            return self._send(401, login_page("رمز اشتباه است."))

        if path == "/bot/settings":
            if not self._authed():
                return self._send(401, "unauthorized", "text/plain; charset=utf-8")
            store = open_store()
            form = self._form()
            if store:
                for key in ("channel_id", "force_join", "card_number", "card_holder", "ton_address",
                            "ton_price_toman", "usdt_trc20", "wallet_reward_percent",
                            "stars_pay_enabled", "rate_ttl", "usd_toman_manual", "stars_usd",
                            "stars_markup_percent", "ton_markup_percent", "emoji_premium",
                            "emoji_overrides"):
                    if key in form:
                        store.set_setting(key, form[key].strip())
                raw = (form.get("emoji_overrides") or "").strip()
                if raw:
                    store.set_setting("emoji_overrides", raw if emoji_lib.parse_overrides(raw) else "{}")
                store.log(0, "panel_settings")
            cfg = load_config() or {}
            return self._send(200, dashboard_page(cfg, store, notice="✅ تنظیمات ذخیره شد."))

        if path == "/bot/rates/refresh":
            if not self._authed():
                return self._send(401, "unauthorized", "text/plain; charset=utf-8")
            store = open_store()
            notice = "⚠️ به‌روزرسانی نرخ ناموفق بود — لاگ سرویس را ببینید."
            if store:
                try:
                    snap = Rates(store).refresh(force=True)
                    if snap.get("ton_toman") or snap.get("stars_toman"):
                        notice = (f"✅ نرخ‌ها به‌روز شد — گرام {snap.get('ton_toman', 0):,} · "
                                  f"استارز {snap.get('stars_toman', 0):,} تومان")
                except Exception as exc:  # noqa: BLE001
                    log.warning("panel rate refresh failed: %s", exc)
            return self._send(200, dashboard_page(load_config() or {}, store, notice=notice))

        if path == "/bot/api/diagnose":
            if not self._authed():
                return self._send(401, json.dumps({"error": "unauthorized"}), "application/json")
            cfg = load_config() or {}
            store = open_store()
            form = self._form()
            result = diagnose(cfg, store, ping_admin=form.get("ping") == "1")
            return self._send(200, json.dumps(result, ensure_ascii=False), "application/json")

        if path == "/bot/api/action":
            if not self._authed():
                return self._send(401, json.dumps({"error": "unauthorized"}), "application/json")
            form = self._form()
            ok, info = service_action(form.get("act", "restart"))
            return self._send(200 if ok else 500, json.dumps({"ok": ok, "state": info}, ensure_ascii=False),
                              "application/json")

        return self._send(404, "not found", "text/plain; charset=utf-8")

    # --------------------------------------------------------------- setup
    def handle_setup(self) -> None:
        if load_config():
            return self._send(400, setup_page("ربات قبلاً راه‌اندازی شده است."))
        form = self._form()
        token = (form.get("token") or "").strip()
        admins_raw = (form.get("admins") or "").strip()
        password = form.get("password") or ""

        if not token or token.count(":") != 1 or not token.split(":")[0].isdigit():
            return self._send(400, setup_page("توکن ربات معتبر نیست (قالب درست: 123456:ABC…).", form))
        admins = [int(x) for x in admins_raw.replace(" ", "").split(",") if x.isdigit()]
        if not admins:
            return self._send(400, setup_page("حداقل یک آیدی عددی مدیر لازم است.", form))
        if len(password) < 8:
            return self._send(400, setup_page("رمز پنل باید حداقل ۸ کاراکتر باشد.", form))

        api = Api(token, timeout=20)
        try:
            me = api.get_me()
        except TelegramError as exc:
            return self._send(400, setup_page(f"تلگرام توکن را نپذیرفت: {exc.description}", form))
        except Exception as exc:  # noqa: BLE001
            return self._send(400, setup_page(
                f"اتصال به تلگرام ناموفق بود: {exc} — اگر سرور به api.telegram.org دسترسی دارد "
                "این پیام نباید ظاهر شود؛ وگرنه توکن را دوباره بررسی کنید.", form))

        salt, digest = hash_password(password)
        cfg = {
            "bot_token": token,
            "bot_username": me.get("username", ""),
            "bot_name": me.get("first_name", "DigitalXSh"),
            "admins": admins,
            "salt": salt,
            "password": digest,
            "session_secret": secrets.token_hex(24),
            "created_at": int(time.time()),
            "panel": __version__,
        }
        try:
            saved_to = save_config(cfg)
        except OSError as exc:
            log.error("cannot write config: %s", exc)
            return self._send(500, setup_page(
                f"ذخیره تنظیمات ناموفق بود ({exc}). روی سرور اجرا کنید: "
                "bash /opt/digitalxsh/update.sh — این نسخه مسیر نوشتن را اصلاح می‌کند.", form))

        store = open_store()
        if store:
            store.set_setting("admins", ",".join(str(a) for a in admins))
            store.set_setting("bot_username", me.get("username", ""))
            for key, form_key in (("channel_id", "channel"), ("card_number", "card"),
                                  ("card_holder", "card_holder"), ("ton_address", "ton"),
                                  ("usdt_trc20", "usdt"), ("support_id", "support")):
                val = (form.get(form_key) or "").strip()
                if val:
                    store.set_setting(key, val)
            store.set_setting("force_join", "1" if (form.get("channel") or "").strip() else "0")
            store.log(admins[0], "panel_setup")
        else:
            log.warning("store unavailable at %s — settings will use defaults", DB_PATH)

        log.info("bot configured for @%s (config: %s)", me.get("username", "?"), saved_to)
        # No systemctl restart needed: the supervisor in run.py re-reads the config
        # every couple of seconds and starts polling in-place (v1.3.2). This is what
        # makes setup work even when polkit forbids the service user from restarting
        # its own unit — the old behaviour left the bot "installed but silent".
        exp = int(time.time()) + 12 * 3600
        cookie = (f"{COOKIE}={exp}.{sign(cfg['session_secret'], exp)}; Path=/bot; "
                  "HttpOnly; SameSite=Lax; Max-Age=43200")
        self.send_response(HTTPStatus.SEE_OTHER)
        self.send_header("Location", "/bot")
        self.send_header("Set-Cookie", cookie)
        self.send_header("Content-Length", "0")
        self.end_headers()


def serve(host: str = "127.0.0.1", port: int = 3010) -> ThreadingHTTPServer:
    httpd = ThreadingHTTPServer((host, port), PanelHandler)
    httpd.daemon_threads = True
    return httpd
