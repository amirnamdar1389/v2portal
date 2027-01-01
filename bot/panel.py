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
from . import aban as aban_lib
from . import gateways as gw_lib
from . import features30 as f30_lib
from . import features as feat_lib
from . import features100 as f2_lib
from . import site as site_lib
from . import selfcheck as selfcheck_lib
from . import ui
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
               else "✅ درگاه استارز غیرفعال است (خرید استارز فقط با کارت/درگاه/کیف پول)")
    emoji_on = settings.get("emoji_premium", "1") == "1"
    emoji_txt = f"{'✅' if emoji_on else '⚠️'} ایموجی پرمیوم {'روشن' if emoji_on else 'خاموش'}"
    return f"""
<div class="card">
  <h2>💱 نرخ لحظه‌ای بازار</h2>
  <p class="sub">ربات نرخ لحظه‌ای استارز را از API زنده می‌گیرد و محصولاتِ نرخ‌محور را خودکار به‌روز می‌کند.</p>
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
<div class="foot">DigitalXSh Bot Panel · نسخه {__version__} — <a href="/">سایت</a> · <a href="/app/">اپلیکیشن</a> · <a href="/manage">فروشگاه</a></div>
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
    <div class="field"><label>کد دو مرحله‌ای (اگر 2FA روشن است)</label>
      <input name="code2fa" inputmode="numeric" autocomplete="one-time-code" class="mono"
             placeholder="123456" maxlength="6"></div>
    <button class="btn btn--primary" type="submit">ورود</button>
  </form>
</div>"""
    return layout("ورود", body, *service_state())


def selfcheck_snapshot(store: Store | None, cfg: dict | None = None, fresh: bool = False) -> dict:
    """چک‌لیست محلی (بدون شبکه) — منبع مشترک صفحه و API."""
    return selfcheck_lib.run(
        store,
        cfg or load_config(),
        db_path=DB_PATH,
        data_dir=DATA_DIR,
        use_cache=not fresh,
        version=__version__,
    )


def selfcheck_page(store: Store | None, fresh: bool = False) -> str:
    """صفحهٔ «🩺 عیب‌یابی» — چک‌لیست محلی + تست زندهٔ تلگرام."""
    state, active = service_state()
    data = selfcheck_snapshot(store, fresh=fresh)
    rows = "".join(
        f"""<div class="f2row" data-ok="{1 if i['ok'] else 0}">
          <span style="font-size:1.1rem">{'✅' if i['ok'] else '⛔️'}</span>
          <div class="f2txt"><b>{html.escape(i['label'])}</b>
          <small>{html.escape(i['detail'] or '—')}</small></div>
        </div>""" for i in data["items"]
    )
    st = data["status"]
    head = (
        '<div class="alert alert--ok">✅ همه‌چیز سالم است — ربات آماده است.</div>'
        if data["ok"] else
        '<div class="alert alert--err">⛔️ موارد نیازمند رسیدگی: <b>'
        + html.escape("، ".join(data["failing"])) + "</b></div>"
    )
    body = f"""
{head}
<div class="card">
  <h2>وضعیت ربات <span class="pill">{html.escape(str(data.get('version') or ''))}</span></h2>
  <div class="row" style="flex-wrap:wrap;gap:8px;margin-bottom:10px">
    <span class="pill">{'🟢 polling فعال' if st['ready'] else '⚪️ polling خاموش'}</span>
    <span class="pill">آخرین فعالیت: {html.escape(str(st['age']) + ' ثانیه پیش' if st['age'] is not None else '—')}</span>
    <span class="pill">احیای خودکار: {st['watchdog_restarts']}</span>
    <span class="pill">@{html.escape(st['username'] or '—')}</span>
  </div>
  <div class="f2grid">{rows}</div>
  <div class="row" style="margin-top:14px;flex-wrap:wrap">
    <button class="btn btn--primary" id="sc-refresh">🔄 بررسی دوباره</button>
    <button class="btn btn--ghost" id="sc-tg">🧪 تست زندهٔ تلگرام</button>
    <a class="btn btn--ghost" href="/bot">بازگشت به پنل</a>
    <a class="btn btn--ghost" href="/bot/features">✨ ۱۳۰ امکانات</a>
    <a class="btn btn--ghost" href="/bot/tools">🧰 ابزارها</a>
  </div>
  <pre id="sc-out" class="mono" style="white-space:pre-wrap;font-size:.72rem;color:#93a3c2;margin-top:12px"></pre>
</div>
<div class="card">
  <h2>چه کاری انجام دهم؟</h2>
  <ol class="sub" style="line-height:2.1;padding-inline-start:18px">
    <li>اگر «polling» قرمز است: در <a href="/bot">پنل</a> دکمهٔ «تست ربات» را بزنید؛ اگر وب‌هوک فعال بود خودکار حذف می‌شود.</li>
    <li>اگر «سلامت دیتابیس» قرمز است: یک‌بار «🧪 بررسی دیتابیس» در صفحهٔ ۱۳۰ امکانات را بزنید.</li>
    <li>اگر «توکن ربات» قرمز است: توکن را از BotFather بگیرید و دوباره در پنل ذخیره کنید.</li>
    <li>در ربات: <code>/doctor</code> همین گزارش را در چت می‌دهد (فقط مدیر).</li>
    <li>روی سرور: <code>bash doctor.sh --yes</code> برای مشکلات nginx/۵۲۱ و سرویس.</li>
  </ol>
</div>
<style>
.f2grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:8px}}
.f2row{{display:flex;align-items:center;gap:10px;padding:9px 11px;border:1px solid #ffffff14;border-radius:12px;background:#ffffff08}}
.f2txt{{flex:1;min-width:0}}
.f2txt b{{display:block;font-size:.82rem}}
.f2txt small{{color:#93a3c2;font-size:.7rem;line-height:1.6;display:block}}
</style>
<script>
document.getElementById('sc-refresh')?.addEventListener('click', async function () {{
  const r = await fetch('/bot/api/selfcheck?fresh=1');
  const j = await r.json().catch(function () {{ return {{}}; }});
  document.getElementById('sc-out').textContent = JSON.stringify(j, null, 2);
  setTimeout(function () {{ location.reload(); }}, 400);
}});
document.getElementById('sc-tg')?.addEventListener('click', async function () {{
  const out = document.getElementById('sc-out');
  out.textContent = 'در حال تست تلگرام…';
  const r = await fetch('/bot/api/diagnose', {{method:'POST', headers:{{'Content-Type':'application/json'}},
    body: JSON.stringify({{ping: false}})}});
  const j = await r.json().catch(function () {{ return {{}}; }});
  out.textContent = (j.steps || []).map(function (s) {{
    return (s.ok ? '✅ ' : '⛔️ ') + s.step + ' — ' + (s.detail || '');
  }}).join('\n') || JSON.stringify(j, null, 2);
}});
</script>
"""
    return layout("🩺 عیب‌یابی", body, state, active)


def _money(value: Any) -> str:
    try:
        return f"{int(value):,}".replace(",", "٬")
    except (TypeError, ValueError):
        return "۰"


def insights_page(store: Store | None, cfg: dict[str, Any]) -> str:
    """📊 بینش فروش — KPI، پیش‌بینی موجودی، کوپن‌ها، مشتری خاموش و تولدها."""
    state, active = service_state()
    if not store:
        return layout("بینش فروش", '<div class="card">دیتابیس باز نشد.</div>', state, active)
    week = f30_lib.kpis(store, days=7)
    month = f30_lib.kpis(store, days=30)
    stock = f30_lib.stock_forecast(store)
    coupons = f30_lib.coupon_stats(store, limit=10)
    winback = f30_lib.winback_list(store, limit=12)
    birthdays = f30_lib.birthday_today(store)
    gateways = gw_lib.flags(store, cfg)

    kpi_cards = "".join(
        f'<div class="stat"><b>{_money(v)}</b><span>{html.escape(label)}</span></div>'
        for label, v in (
            ("درآمد ۷ روز (تومان)", week["revenue"]),
            ("سفارش ۷ روز", week["orders"]),
            ("میانگین سبد (۷ روز)", week["aov"]),
            ("نرخ تأیید (۷ روز) ٪", week["approve_rate"]),
            ("درآمد ۳۰ روز", month["revenue"]),
            ("سفارش ۳۰ روز", month["orders"]),
        )
    )
    stock_rows = "".join(
        f"<tr><td>{html.escape(str(r['title']))}</td><td class='mono'>{r['stock']}</td>"
        f"<td class='mono'>{r['sold_7d']}</td>"
        f"<td class='mono'>{'—' if r['days_left'] is None else r['days_left']}</td>"
        f"<td>{'⛔️ فوری' if r['urgent'] else '✅'}</td></tr>"
        for r in stock[:10]
    ) or "<tr><td colspan='5'>محصولی نیست</td></tr>"
    coupon_rows = "".join(
        f"<tr><td class='mono'>{html.escape(c['code'])}</td><td class='mono'>{c['percent']}٪</td>"
        f"<td class='mono'>{c['used']}</td><td class='mono'>{c['orders']}</td>"
        f"<td class='mono'>{_money(c['discount_given'])}</td>"
        f"<td>{'🟢' if c['active'] else '⚪️'}</td></tr>" for c in coupons
    ) or "<tr><td colspan='6'>کوپنی تعریف نشده</td></tr>"
    win_rows = "".join(
        f"<tr><td class='mono'>{r['user_id']}</td><td>{html.escape(r['name'] or '—')}</td>"
        f"<td class='mono'>{html.escape(r['username'] or '—')}</td>"
        f"<td class='mono'>{html.escape(r['last_seen'])}</td></tr>" for r in winback
    ) or "<tr><td colspan='4'>همهٔ مشتری‌ها فعال‌اند 🎉</td></tr>"
    gw_rows = "".join(
        f"<tr><td>{html.escape(g['label'])}</td>"
        f"<td class='mono'>{'🟢 آماده' if g['ready'] else '⚪️ تنظیم نشده'}</td>"
        f"<td class='mono'>{html.escape(g['unit'])}</td>"
        f"<td class='mono' style='font-size:.7rem'>{html.escape(g['callback'])}</td></tr>"
        for g in gateways.values()
    )
    bday = ("، ".join(str(b["user_id"]) for b in birthdays)
            if birthdays else "امروز تولدی ثبت نشده")
    macros = "".join(
        f"<details><summary>{html.escape(k)}</summary><pre class='mono' style='white-space:pre-wrap'>"
        f"{html.escape(v)}</pre></details>" for k, v in f30_lib.MACROS.items()
    )
    body = f"""
<div class="alert alert--ok">📊 هر عدد از دیتابیس واقعی همین لحظه محاسبه شده است.</div>
<div class="grid">{kpi_cards}</div>
<div class="card"><h2>📦 پیش‌بینی اتمام موجودی <span class="pill">۷ روز</span></h2>
  <table><thead><tr><th>محصول</th><th>موجودی</th><th>فروش ۷ روز</th><th>روز تا اتمام</th><th>وضعیت</th></tr></thead>
  <tbody>{stock_rows}</tbody></table></div>
<div class="card"><h2>🎟 عملکرد کوپن‌ها</h2>
  <table><thead><tr><th>کد</th><th>درصد</th><th>سقف</th><th>سفارش</th><th>تخفیف داده‌شده</th><th></th></tr></thead>
  <tbody>{coupon_rows}</tbody></table></div>
<div class="card"><h2>💤 مشتریان خاموش <span class="pill">{len(winback)}</span></h2>
  <table><thead><tr><th>آیدی</th><th>نام</th><th>یوزرنیم</th><th>آخرین فعالیت</th></tr></thead>
  <tbody>{win_rows}</tbody></table></div>
<div class="card"><h2>🎂 تولدهای امروز</h2><p>{html.escape(bday)}</p></div>
<div class="card"><h2>💳 درگاه‌های پرداخت</h2>
  <table><thead><tr><th>درگاه</th><th>وضعیت</th><th>واحد</th><th>کال‌بک</th></tr></thead>
  <tbody>{gw_rows}</tbody></table>
  <div class="row" style="margin-top:10px">
    <a class="btn btn--ghost" href="/bot/settings">⚙️ تنظیم کلید درگاه‌ها</a>
    <a class="btn btn--ghost" href="/bot/tools">🧰 ابزارهای فروش</a>
  </div></div>
<div class="card"><h2>💬 پاسخ‌های آمادهٔ پشتیبانی</h2>{macros}</div>
"""
    return layout("بینش فروش", body, state, active)


def tools_page(store: Store | None, cfg: dict[str, Any], notice: str = "",
               error: str = "", audit: str = "", exported: str = "",
               verify: dict[str, Any] | None = None) -> str:
    """🧰 ابزارهای فروش — قیمت گروهی، لاگ، فلگ‌ها، بکاپ، ۲FA و IP."""
    state, active = service_state()
    if not store:
        return layout("ابزارها", '<div class="card">دیتابیس باز نشد.</div>', state, active)
    on, total = f2_lib.count(store)
    gateways = gw_lib.flags(store, cfg)
    preview = f30_lib.bulk_price_preview(store, 0)
    price_rows = "".join(
        f"<tr><td>{html.escape(str(r['title']))}</td><td class='mono'>{_money(r['before'])}</td></tr>"
        for r in preview["rows"][:12]
    )
    secret = (store.setting("totp_secret", "") or "").strip()
    totp_block = (
        f"<p class='mono'>کلید فعال: <b>{html.escape(secret[:8])}…</b> · "
        f"<a href='{html.escape(f30_lib.totp_uri(secret))}'>افزودن به Google Authenticator</a></p>"
        f"<p class='mono' style='font-size:.72rem'>کد فعلی: <b>{f30_lib.totp_now(secret)}</b></p>"
        if secret else "<p>۲FA خاموش است. با دکمهٔ زیر کلید تازه بسازید.</p>"
    )
    ips = html.escape(store.setting("ip_allowlist", "") or "همه مجاز")
    alerts = ""
    if notice:
        alerts += f'<div class="alert alert--ok">{html.escape(notice)}</div>'
    if error:
        alerts += f'<div class="alert alert--err">{html.escape(error)}</div>'
    if verify is not None:
        alerts += (
            f'<div class="alert {"alert--ok" if verify.get("ok") else "alert--err"}">'
            f'پشتیبان: {"سالم ✅" if verify.get("ok") else "خراب ⛔️"} · '
            f'{html.escape(str(verify.get("detail") or verify.get("error") or ""))} · '
            f'جدول‌ها {verify.get("tables", 0)} · سفارش‌ها {verify.get("orders", 0)}</div>'
        )
    gw_rows = "".join(
        f"<tr><td>{html.escape(g['label'])}</td>"
        f"<td class='mono'>{'🟢' if g['ready'] else '⚪️'}</td>"
        f"<td class='mono' style='font-size:.7rem'>{html.escape(g['callback'])}</td></tr>"
        for g in gateways.values()
    )
    audit_html = ""
    if audit:
        audit_html = f"<pre class='mono' style='white-space:pre-wrap;font-size:.72rem'>{html.escape(audit)}</pre>"
    flags_hint = '{"flags": {"kpi_board": true}}'
    export_html = ""
    if exported:
        export_html = (f"<textarea class='mono' rows='10' name='json' "
                       f"style='width:100%'>{html.escape(exported)}</textarea>")
    body = f"""
{alerts}
<div class="alert alert--ok">🧰 {on} از {total} امکان روشن است · {html.escape(gw_lib.summary(store))}</div>

<div class="card"><h2>💰 تغییر گروهی قیمت‌ها</h2>
  <form method="post" action="/bot/tools" class="row">
    <input type="hidden" name="action" value="bulk_price">
    <div class="field"><label>درصد تغییر (مثلاً 5 یا -3)</label>
      <input name="pct" class="mono" value="5" required></div>
    <div class="field"><label>حالت</label>
      <select name="apply"><option value="0">فقط پیش‌نمایش</option>
      <option value="1">اعمال کن</option></select></div>
    <button class="btn btn--primary" type="submit">اجرا</button>
  </form>
  <table><thead><tr><th>محصول</th><th>قیمت فعلی</th></tr></thead><tbody>{price_rows}</tbody></table>
</div>

<div class="card"><h2>🔎 جست‌وجوی لاگ عملیات</h2>
  <form method="post" action="/bot/tools" class="row">
    <input type="hidden" name="action" value="audit">
    <div class="field"><label>عبارت (action یا هدف)</label><input name="q" class="mono" placeholder="order …"></div>
    <button class="btn btn--ghost" type="submit">جست‌وجو</button>
  </form>{audit_html}</div>

<div class="card"><h2>🧾 خروجی/ورودی امکانات</h2>
  <form method="post" action="/bot/tools" class="row">
    <input type="hidden" name="action" value="flags_export">
    <button class="btn btn--ghost" type="submit">⬇️ گرفتن JSON همهٔ {total} امکان</button>
  </form>
  <form method="post" action="/bot/tools">
    <input type="hidden" name="action" value="flags_import">
    {export_html or f"<textarea class='mono' rows='6' name='json' style='width:100%' placeholder='{flags_hint}'></textarea>"}
    <button class="btn btn--ghost" type="submit">⬆️ بازگردانی از JSON</button>
  </form></div>

<div class="card"><h2>🗄 بررسی فایل پشتیبان</h2>
  <form method="post" action="/bot/tools" class="row">
    <input type="hidden" name="action" value="backup_verify">
    <div class="field"><label>مسیر فایل SQLite (خالی = دیتابیس فعلی)</label>
      <input name="path" class="mono" placeholder="{html.escape(store.path)}"></div>
    <button class="btn btn--ghost" type="submit">بررسی صحت</button>
  </form></div>

<div class="card"><h2>🔐 امنیت پنل</h2>
  {totp_block}
  <div class="row" style="margin-top:8px">
    <form method="post" action="/bot/tools"><input type="hidden" name="action" value="totp_new">
      <button class="btn btn--ghost" type="submit">🔑 ساخت کلید ۲FA تازه</button></form>
    <form method="post" action="/bot/tools"><input type="hidden" name="action" value="totp_off">
      <button class="btn btn--ghost" type="submit">خاموش کردن ۲FA</button></form>
    <form method="post" action="/bot/tools"><input type="hidden" name="action" value="rotation_stamp">
      <button class="btn btn--ghost" type="submit">✅ کلیدها را امروز چرخش دادم</button></form>
  </div>
  <form method="post" action="/bot/tools" class="row" style="margin-top:10px">
    <input type="hidden" name="action" value="ip_save">
    <div class="field"><label>لیست مجاز IP (خالی = همه، مثلاً 5.6.7.*, 1.2.3.4)</label>
      <input name="ips" class="mono" value="{html.escape(store.setting('ip_allowlist',''))}"></div>
    <button class="btn btn--ghost" type="submit">ذخیره</button>
  </form>
  <p class="mono" style="font-size:.72rem">وضعیت فعلی: {ips}</p>
</div>

<div class="card"><h2>💳 درگاه‌ها</h2>
  <table><thead><tr><th>درگاه</th><th>آماده؟</th><th>آدرس کال‌بک</th></tr></thead><tbody>{gw_rows}</tbody></table>
  <a class="btn btn--ghost" href="/bot/settings" style="margin-top:10px">⚙️ ویرایش کلیدها</a>
</div>
"""
    return layout("ابزارهای فروش", body, state, active)


def features100_page(store: Store | None) -> str:
    """صفحهٔ مدیریت ۱۳۰ امکان (۱۰۰ + ۳۰ تخصصی) — گروه‌بندی، جستجو و روشن/خاموش فوری."""
    state, active = service_state()
    if not store:
        return layout("۱۳۰ امکانات", '<div class="card">دیتابیس باز نشد.</div>', state, active)
    on, total = f2_lib.count(store)
    groups = f2_lib.groups_summary(store)
    cards = []
    for g in groups:
        items = f2_lib.listing(store, g["group"])
        rows = "".join(
            f"""<div class="f2row" data-key="{html.escape(i['key'])}" data-on="{1 if i['enabled'] else 0}">
              <div class="f2txt"><b>{i['n']:03d}. {html.escape(i['fa'])}</b>
              <small>{html.escape(i['desc'])}</small></div>
              <button class="btn btn--ghost f2btn {'is-on' if i['enabled'] else ''}" data-key="{html.escape(i['key'])}"
                data-val="{0 if i['enabled'] else 1}">{'🟢 روشن' if i['enabled'] else '⚪️ خاموش'}</button>
            </div>""" for i in items)
        cards.append(f"""<div class="card"><h2>{html.escape(g['group'])}
          <span class="pill">{g['on']} / {g['total']}</span></h2><div class="f2grid">{rows}</div></div>""")
    body = f"""
<div class="alert alert--ok">✨ مجموعاً <b>{on} از {total}</b> امکان تازه فعال است. هر تغییر فوراً روی سایت و اپلیکیشن اعمال می‌شود.</div>
<div class="card">
  <h2>ابزارهای عمومی</h2>
  <div class="row">
    <a class="btn btn--primary" href="/app/" target="_blank" rel="noopener">📱 باز کردن اپلیکیشن</a>
    <a class="btn btn--ghost" href="/bot/settings">⚙️ تنظیمات ربات</a>
    <a class="btn btn--ghost" href="/manage">🛍 پنل فروشگاه</a>
  </div>
  <div class="row" style="margin-top:10px">
    <button class="btn btn--ghost" data-ops="export">⬇️ خروجی CSV سفارش‌ها</button>
    <button class="btn btn--ghost" data-ops="health">💚 امتیاز سلامت</button>
    <button class="btn btn--ghost" data-ops="integrity">🧪 بررسی دیتابیس</button>
    <button class="btn btn--ghost" data-ops="vacuum">🗜 فشرده‌سازی</button>
  </div>
  <div class="row" style="margin-top:10px">
    <button class="btn btn--ghost" data-f2all="1">✅ روشن‌کردن همهٔ امکانات</button>
    <button class="btn btn--ghost" data-f2all="0">⚪️ خاموش‌کردن همه</button>
  </div>
  <pre id="opsout" class="mono" style="white-space:pre-wrap;font-size:.72rem;color:#93a3c2;margin-top:12px"></pre>
</div>
{''.join(cards)}
<style>
.f2grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:8px}}
.f2row{{display:flex;align-items:center;gap:10px;padding:9px 11px;border:1px solid #ffffff14;border-radius:12px;background:#ffffff08}}
.f2txt{{flex:1;min-width:0}}
.f2txt b{{display:block;font-size:.82rem}}
.f2txt small{{color:#93a3c2;font-size:.7rem;line-height:1.6;display:block}}
.f2btn.is-on{{border-color:#26d9a366;color:#7ff0cd}}
</style>
<script>
document.querySelectorAll('.f2btn').forEach(function (b) {{
  b.addEventListener('click', async function () {{
    b.disabled = true;
    const key = b.dataset.key, val = b.dataset.val;
    const r = await fetch('/site/admin/features100', {{method:'POST', headers:{{'Content-Type':'application/json'}},
      body: JSON.stringify({{key: key, value: val}})}});
    const j = await r.json().catch(function () {{ return {{}}; }});
    b.disabled = false;
    if (j.ok) {{
      const row = document.querySelector('.f2row[data-key="' + key + '"]');
      const nowOn = val === '1';
      b.dataset.val = nowOn ? '0' : '1';
      b.textContent = nowOn ? '🟢 روشن' : '⚪️ خاموش';
      b.classList.toggle('is-on', nowOn);
      if (row) row.dataset.on = nowOn ? '1' : '0';
    }} else {{ b.textContent = '✖ خطا'; }}
  }});
}});
document.querySelectorAll('[data-f2all]').forEach(function (b) {{
  b.addEventListener('click', async function () {{
    if (!confirm('همهٔ امکانات تغییر کند؟')) return;
    b.disabled = true;
    const val = b.dataset.f2all === '1';
    const r = await fetch('/site/admin/features100', {{method:'POST', headers:{{'Content-Type':'application/json'}},
      body: JSON.stringify({{all: val}})}});
    const j = await r.json().catch(function () {{ return {{}}; }});
    b.disabled = false;
    document.getElementById('opsout').textContent = j.ok
      ? '✅ ' + (j.changed || 0) + ' امکان به‌روزرسانی شد — صفحه بازخوانی می‌شود…'
      : '⛔️ ' + JSON.stringify(j);
    if (j.ok) setTimeout(function () {{ location.reload(); }}, 700);
  }});
}});
document.querySelectorAll('[data-ops]').forEach(function (b) {{
  b.addEventListener('click', async function () {{
    const out = document.getElementById('opsout');
    out.textContent = 'در حال اجرا…';
    const act = b.dataset.ops;
    if (act === 'export') {{ window.location = '/site/admin/ops?action=export'; out.textContent = 'دانلود شروع شد.'; return; }}
    const r = await fetch('/site/admin/ops', {{method:'POST', headers:{{'Content-Type':'application/json'}},
      body: JSON.stringify({{action: act}})}});
    out.textContent = JSON.stringify(await r.json(), null, 2);
  }});
}});
</script>"""
    return layout("۱۳۰ امکانات اختصاصی", body, state, active)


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
    <a class="btn btn--primary" href="/bot/features">✨ ۱۳۰ امکانات</a>
    <a class="btn btn--ghost" href="/bot/insights">📊 بینش فروش</a>
    <a class="btn btn--ghost" href="/bot/tools">🧰 ابزارها</a>
    <a class="btn btn--ghost" href="/bot/selfcheck">🩺 عیب‌یابی</a>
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
      <div class="field"><label>درگاه آبان گیت وی (تأیید خودکار)</label>
        <select name="aban_enabled">
          <option value="0" {'selected' if settings.get('aban_enabled','0')=='0' else ''}>خاموش</option>
          <option value="1" {'selected' if settings.get('aban_enabled')=='1' else ''}>روشن</option>
        </select></div>
      <div class="field"><label>کلید API آبان (ag_live_… / ag_test_…)</label>
        <input name="aban_api_key" type="password" autocomplete="off" class="mono"
               value="{html.escape(settings.get('aban_api_key',''))}" placeholder="ag_live_…"></div>
      <div class="field"><label>کلید امضای وبهوک آبان</label>
        <input name="aban_webhook_secret" type="password" autocomplete="off" class="mono"
               value="{html.escape(settings.get('aban_webhook_secret',''))}" placeholder="whsec_…"></div>
      <div class="field"><label>نشانی کال‌بک (خالی = آدرس سایت + /api/pay/aban)</label>
        <input name="aban_callback_url" class="mono" placeholder="https://your-site.ir/api/pay/aban"
               value="{html.escape(settings.get('aban_callback_url',''))}"></div>
      <div class="field"><label>بازگشت خریدار به ربات</label>
        <select name="aban_return_to_bot">
          <option value="1" {'selected' if settings.get('aban_return_to_bot','1')=='1' else ''}>بله</option>
          <option value="0" {'selected' if settings.get('aban_return_to_bot')=='0' else ''}>نه</option>
        </select></div>
      <div class="field"><label>مهلت فاکتور آبان (دقیقه)</label>
        <input name="aban_expiry_min" class="mono" value="{html.escape(settings.get('aban_expiry_min','30'))}"></div>
      <div class="field"><label>نمایش شماره کارت در چت</label>
        <select name="aban_show_card">
          <option value="1" {'selected' if settings.get('aban_show_card','1')=='1' else ''}>بله</option>
          <option value="0" {'selected' if settings.get('aban_show_card')=='0' else ''}>نه</option>
        </select></div>
      <div class="field"><label>درگاه پارس‌پال</label>
        <select name="parspal_enabled">
          <option value="1" {'selected' if settings.get('parspal_enabled','1')=='1' else ''}>روشن</option>
          <option value="0" {'selected' if settings.get('parspal_enabled','1')=='0' else ''}>خاموش</option>
        </select></div>
      <div class="field"><label>کلید API پارس‌پال</label>
        <input name="parspal_api_key" type="password" autocomplete="off" class="mono"
               value="{html.escape(settings.get('parspal_api_key',''))}" placeholder="pp_live_…"></div>
      <div class="field"><label>واحد مبلغ پارس‌پال</label>
        <select name="parspal_amount_unit">
          <option value="rial" {'selected' if settings.get('parspal_amount_unit','rial')=='rial' else ''}>ریال (پیش‌فرض رسمی)</option>
          <option value="toman" {'selected' if settings.get('parspal_amount_unit')=='toman' else ''}>تومان</option>
        </select></div>
      <div class="field"><label>پارس‌پال — حالت تست (sandbox)</label>
        <select name="parspal_sandbox">
          <option value="0" {'selected' if settings.get('parspal_sandbox','0')=='0' else ''}>پرداخت واقعی</option>
          <option value="1" {'selected' if settings.get('parspal_sandbox')=='1' else ''}>سندباکس</option>
        </select></div>
      <div class="field"><label>درگاه وندار</label>
        <select name="vandar_enabled">
          <option value="1" {'selected' if settings.get('vandar_enabled','1')=='1' else ''}>روشن</option>
          <option value="0" {'selected' if settings.get('vandar_enabled','1')=='0' else ''}>خاموش</option>
        </select></div>
      <div class="field"><label>کلید API وندار</label>
        <input name="vandar_api_key" type="password" autocomplete="off" class="mono"
               value="{html.escape(settings.get('vandar_api_key',''))}" placeholder="کلید درگاه وندار"></div>
      <div class="field"><label>واحد مبلغ وندار</label>
        <select name="vandar_amount_unit">
          <option value="toman" {'selected' if settings.get('vandar_amount_unit','toman')=='toman' else ''}>تومان (پیش‌فرض رسمی)</option>
          <option value="rial" {'selected' if settings.get('vandar_amount_unit')=='rial' else ''}>ریال</option>
        </select></div>
      <div class="field"><label>نشانی کال‌بک پارس‌پال/وندار (خالی = آدرس سایت + /api/pay/…)</label>
        <input name="parspal_callback_url" class="mono" placeholder="https://your-site.ir/api/pay/parspal"
               value="{html.escape(settings.get('parspal_callback_url',''))}"></div>
      <div class="field"><label>نشانی کال‌بک وندار</label>
        <input name="vandar_callback_url" class="mono" placeholder="https://your-site.ir/api/pay/vandar"
               value="{html.escape(settings.get('vandar_callback_url',''))}"></div>
      <div class="field"><label>آدرس پایه سایت (برای کال‌بک خودکار)</label>
        <input name="public_base_url" class="mono" placeholder="https://digitalxsh.ir"
               value="{html.escape(settings.get('public_base_url',''))}"></div>
      <div class="field"><label>لینک عضویت کانال (برای کانال خصوصی)</label>
        <input name="channel_link" class="mono" placeholder="https://t.me/+xxxx"
               value="{html.escape(settings.get('channel_link',''))}"></div>
      <div class="field"><label>مهلت پرداخت سفارش (دقیقه)</label>
        <input name="order_ttl_min" class="mono" value="{html.escape(settings.get('order_ttl_min','45'))}"></div>
      <div class="field"><label>گروه گزارشات خرید (chat id)</label>
        <input name="report_chat_id" value="{html.escape(settings.get('report_chat_id',''))}" class="mono" placeholder="-100…"></div>
      <div class="field"><label>آدرس سایت</label>
        <input name="site_url" value="{html.escape(settings.get('site_url',''))}" class="mono" placeholder="https://digitalxsh.ir"></div>
      <div class="field"><label>حالت تعمیرات</label>
        <select name="maintenance">
          <option value="0" {'selected' if settings.get('maintenance','0')=='0' else ''}>خاموش</option>
          <option value="1" {'selected' if settings.get('maintenance')=='1' else ''}>روشن</option>
        </select></div>
      <div class="field"><label>خرید هدیه (برای دوستم)</label>
        <select name="gift_enabled">
          <option value="1" {'selected' if settings.get('gift_enabled','1')=='1' else ''}>روشن</option>
          <option value="0" {'selected' if settings.get('gift_enabled')=='0' else ''}>خاموش</option>
        </select></div>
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

    def _ip_allowed(self) -> bool:
        """v2.2.0 — لیست مجاز IP برای پنل (خالی = همه)."""
        try:
            store = open_store()
        except Exception:  # noqa: BLE001
            return True
        if not store:
            return True
        raw = (store.setting("ip_allowlist", "") or "").strip()
        if not raw:
            return True
        client = self.client_address[0] if self.client_address else ""
        forwarded = (self.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
        ip = forwarded or client
        return f30_lib.ip_allowed(store, ip) or f30_lib.ip_allowed(store, client)

    def _totp_ok(self, code: str = "") -> bool:
        """v2.2.0 — اگر کلید ۲FA تنظیم شده باشد، کد ۶ رقمی اجباری است."""
        try:
            store = open_store()
        except Exception:  # noqa: BLE001
            return True
        if not store:
            return True
        secret = (store.setting("totp_secret", "") or "").strip()
        if not secret:
            return True
        return f30_lib.totp_verify(secret, code)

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
        if path.startswith("/site/"):
            return self.handle_site(path, cfg)
        if path in ("/bot", "/"):
            if not cfg:
                return self._send(200, setup_page())
            if not self._authed():
                return self._send(200, login_page())
            return self._send(200, dashboard_page(cfg, open_store()))
        if path == "/bot/logout":
            return self._redirect("/bot", f"{COOKIE}=; Path=/bot; Max-Age=0")
        if path == "/bot/selfcheck":
            if not cfg:
                return self._send(200, setup_page())
            if not self._authed():
                return self._send(200, login_page())
            fresh = "fresh=1" in (urlparse(self.path).query or "")
            return self._send(200, selfcheck_page(open_store(), fresh=fresh))
        if path == "/bot/api/selfcheck":
            if not cfg:
                return self._send(503, json.dumps({"ok": False, "error": "not_configured"}), "application/json")
            if not self._authed():
                return self._send(401, json.dumps({"ok": False, "error": "unauthorized"}), "application/json")
            fresh = "fresh=1" in (urlparse(self.path).query or "")
            data = selfcheck_snapshot(open_store(), fresh=fresh)
            return self._send(200, json.dumps(data, ensure_ascii=False), "application/json")
        if path == "/bot/features":
            if not cfg:
                return self._send(200, setup_page())
            if not self._authed():
                return self._send(200, login_page())
            return self._send(200, features100_page(open_store()))
        if path == "/bot/insights":
            if not cfg:
                return self._send(200, setup_page())
            if not self._authed():
                return self._send(200, login_page())
            if not self._ip_allowed():
                return self._send(403, "IP not allowed", "text/plain; charset=utf-8")
            return self._send(200, insights_page(open_store(), cfg))
        if path == "/bot/tools":
            if not cfg:
                return self._send(200, setup_page())
            if not self._authed():
                return self._send(200, login_page())
            if not self._ip_allowed():
                return self._send(403, "IP not allowed", "text/plain; charset=utf-8")
            store = open_store()
            if self.command == "POST":
                form = self._form()
                action = (form.get("action") or "").strip()
                notice, error, audit, exported, verify = "", "", "", "", None
                if store is None:
                    error = "دیتابیس باز نشد."
                elif action == "bulk_price":
                    try:
                        pct = float(form.get("pct") or 0)
                    except ValueError:
                        pct = 0.0
                    if str(form.get("apply") or "0") == "1":
                        res = f30_lib.bulk_price_apply(store, pct)
                        notice = (f"✅ {res['applied']} محصول با {res['pct']}٪ تغییر کرد — "
                                  f"جمع: {res['total_before']:,} → {res['total_after']:,}")
                    else:
                        prev = f30_lib.bulk_price_preview(store, pct)
                        lines = [f"{r['title']}: {r['before']:,} → {r['after']:,}"
                                 for r in prev["rows"]]
                        audit = "\n".join(lines)
                        notice = f"پیش‌نمایش {pct}٪ — برای اعمال، حالت «اعمال کن» را بزنید."
                elif action == "audit":
                    rows = f30_lib.audit_search(store, str(form.get("q") or ""))
                    audit = "\n".join(f"{r['at']}  {r['action']:<18} {r['target']}" for r in rows) or "موردی نیست."
                    notice = f"{len(rows)} رویداد"
                elif action == "flags_export":
                    exported = f30_lib.export_flags(store)
                    notice = "JSON آماده است — کپی کنید و جای امن نگه دارید."
                elif action == "flags_import":
                    res = f30_lib.import_flags(store, str(form.get("json") or ""))
                    if res.get("ok"):
                        notice = (f"✅ {res['changed']} تغییر اعمال شد "
                                  f"({res['unknown']} کلید ناشناخته نادیده گرفته شد)")
                    else:
                        error = f"ورودی نامعتبر: {res.get('error')}"
                elif action == "backup_verify":
                    verify = f30_lib.verify_backup(str(form.get("path") or "").strip() or store.path)
                elif action == "totp_new":
                    secret = f30_lib.new_totp_secret()
                    store.set_setting("totp_secret", secret)
                    store.set_setting("secret_rotated_at", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
                    notice = "🔑 کلید ۲FA ساخته شد — لینک otpauth را در برنامهٔ Authenticator باز کنید."
                elif action == "totp_off":
                    store.set_setting("totp_secret", "")
                    notice = "۲FA خاموش شد."
                elif action == "rotation_stamp":
                    store.set_setting("secret_rotated_at",
                                      time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
                    notice = "تاریخ چرخش کلیدها ثبت شد ✅"
                elif action == "ip_save":
                    store.set_setting("ip_allowlist", str(form.get("ips") or "").strip()[:400])
                    notice = "لیست مجاز IP ذخیره شد."
                else:
                    error = "دستور ناشناخته"
                store.log(0, "panel_tools", action)
                return self._send(200, tools_page(store, cfg, notice=notice, error=error,
                                                   audit=audit, exported=exported, verify=verify))
            return self._send(200, tools_page(store, cfg))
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

        if path == "/bot/api/gateways":
            if not self._session_ok():
                return self._json(401, {"ok": False, "error": "unauthorized"})
            if not store:
                return self._json(503, {"ok": False, "error": "db_unavailable"})
            if self.command == "POST" and data.get("save"):
                for provider in ("parspal", "vandar"):
                    for field in ("enabled", "api_key", "amount_unit", "sandbox", "callback_url"):
                        key = f"{provider}_{field}"
                        if key in data:
                            store.set_setting(key, str(data[key]).strip()[:200])
                store.log(0, "gateways_saved")
            return self._json(200, {"ok": True, "gateways": gw_lib.flags(store),
                                    "summary": gw_lib.summary(store)})

        if path == "/bot/api/aban/test":
            if not self._authed():
                return self._send(401, json.dumps({"error": "unauthorized"}), "application/json")
            store = open_store()
            client = aban_lib.client_from(store, load_config() or {}) if store else None
            if not client:
                return self._send(400, json.dumps({"ok": False, "error": "no_api_key",
                                                   "hint": "کلید API آبان تنظیم نشده است."},
                                                  ensure_ascii=False), "application/json")
            try:
                data = client.ping()
                payload = {"ok": True, "sandbox": client.sandbox, "base": client.base,
                           "callback": aban_lib.callback_base(store, load_config() or {}),
                           "message": data.get("message")}
                return self._send(200, json.dumps(payload, ensure_ascii=False), "application/json")
            except aban_lib.AbanError as exc:
                return self._send(200, json.dumps({"ok": False, "error": exc.code, "hint": exc.hint},
                                                  ensure_ascii=False), "application/json")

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
                "aban_enabled": (store.setting("aban_enabled", "0") == "1") if store else False,
                "aban_key": bool((store.setting("aban_api_key", "") or "").strip()) if store else False,
                "aban_secret": bool((store.setting("aban_webhook_secret", "") or "").strip()) if store else False,
                "features_enabled": feat_lib.enabled_count(store)[0] if store else 0,
            }
            try:
                sc = selfcheck_snapshot(store)
                payload["selfcheck_ok"] = sc["ok"]
                payload["selfcheck_failing"] = sc["failing"]
                payload["db_ok"] = next((i["ok"] for i in sc["items"] if i["label"] == "سلامت دیتابیس"), None)
                payload["watchdog_restarts"] = sc["status"].get("watchdog_restarts", 0)
            except Exception:  # noqa: BLE001
                payload["selfcheck_ok"] = None
            return self._send(200, json.dumps(payload, ensure_ascii=False), "application/json")
        return self._send(404, layout("404", '<div class="card"><h2>صفحه پیدا نشد</h2>'
                                             '<p class="sub"><a href="/bot">بازگشت به پنل</a></p></div>'))

    def route_post(self) -> None:
        path = urlparse(self.path).path.rstrip("/") or "/"

        if path.startswith("/site/"):
            return self.handle_site(path, load_config())

        if path in ("/bot/tools", "/bot/insights", "/bot/features", "/bot/selfcheck"):
            return self.route_get()  # these pages render their own POST result

        if path == "/bot/setup":
            return self.handle_setup()

        if path == "/bot/login":
            cfg = load_config() or {}
            form = self._form()
            if not self._ip_allowed():
                return self._send(403, "IP not allowed", "text/plain; charset=utf-8")
            if verify_password(form.get("password", ""), cfg):
                if not self._totp_ok(str(form.get("code2fa") or "")):
                    time.sleep(0.4)
                    return self._send(401, login_page("کد دو مرحله‌ای (2FA) نادرست است."))
                try:
                    store = open_store()
                    if store:
                        alert = f30_lib.record_login(store, self.client_address[0] if self.client_address else "",
                                                     self.headers.get("User-Agent") or "")
                        store.log(0, "panel_login", alert["text"].replace("\n", " | ")[:160])
                except Exception:  # noqa: BLE001
                    pass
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
                            "emoji_overrides", "report_chat_id", "site_url", "maintenance",
                            "gift_enabled", "low_stock_threshold",
                            "parspal_enabled", "parspal_api_key", "parspal_amount_unit",
                            "parspal_sandbox", "parspal_callback_url",
                            "vandar_enabled", "vandar_api_key", "vandar_amount_unit",
                            "vandar_callback_url", "public_base_url",
                            "aban_enabled", "aban_api_key", "aban_webhook_secret", "aban_callback_url",
                            "aban_return_to_bot", "aban_expiry_min", "aban_show_card",
                            "channel_link", "order_ttl_min", "golden_hour", "golden_hour_pct",
                            "first_order_pct", "cashback_pct", "qty_tier_rules", "wallet_bonus_rules",
                            "fraud_daily_limit", "rate_limit_per_min", "digest_hour",
                            "member_remind_days",
                            "feat_qty_tiers", "feat_golden_hour", "feat_first_order",
                            "feat_cashback", "feat_wallet_bonus", "feat_coupon_bulk", "feat_gift_cards",
                            "feat_gift_purchase", "feat_referral_pro", "feat_order_track",
                            "feat_status_push", "feat_resend_delivery", "feat_refund_request",
                            "feat_split_delivery", "feat_priority_queue", "feat_tickets",
                            "feat_survey", "feat_stock_alert", "feat_daily_digest",
                            "feat_rate_limit", "feat_audit_log", "feat_fraud_guard",
                            "feat_backup_restore", "feat_quick_buy", "feat_search",
                            "feat_member_guard",
                            "force_join_cache", "auto_backup_hours"):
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
    # ══════════════════════════════════════════════ v1.5.0 website API
    def _json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(min(length, 400_000)).decode("utf-8", "replace")
        try:
            data = json.loads(raw or "{}")
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            return {k: v[0] for k, v in parse_qs(raw, keep_blank_values=True).items()}

    def _json(self, status: int, payload: dict[str, Any]) -> None:
        self._send(status, json.dumps(payload, ensure_ascii=False), "application/json; charset=utf-8")

    def _admin_token(self) -> bool:
        """Validate the site-admin cookie that Node forwards as a header."""
        cfg = load_config() or {}
        secret = cfg.get("session_secret", "")
        token = (self.headers.get("X-DXS-Site-Admin") or "").strip()
        if not secret or "." not in token:
            return False
        exp_s, sig = token.split(".", 1)
        if not exp_s.isdigit() or int(exp_s) < time.time():
            return False
        return hmac.compare_digest(sig, sign(secret, int(exp_s)))

    def _account_from(self, data: dict[str, Any], query: dict[str, list[str]]) -> tuple[Store | None, Any]:
        store = open_store()
        if not store:
            return None, None
        token = (data.get("token") or (query.get("token", [""])[0])
                 or (self.headers.get("Authorization") or "").replace("Bearer ", "").strip())
        sess = store.web_session(token)
        if not sess:
            return store, None
        return store, store.web_account(sess["account_id"])

    def handle_site(self, path: str, cfg: dict[str, Any] | None) -> None:
        query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
        data = self._json_body() if self.command == "POST" else {}
        cfg = cfg or {}
        store = open_store()
        if path == "/site/health":
            return self._json(200, {"ok": True, "version": __version__, "db": bool(store),
                                    "web": store.web_count() if store else 0,
                                    "configured": bool(cfg)})
        if not store:
            return self._json(503, {"ok": False, "error": "db_unavailable"})

        if path == "/site/aban/callback":
            # Node forwards the browser return and the server-to-server webhook here.
            raw = data.get("raw") or ""
            signature = str(data.get("signature") or "")
            secret = str(data.get("secret") or "") or store.setting("aban_webhook_secret", "")
            if raw and signature and secret:
                if not aban_lib.verify_signature(raw, signature, secret):
                    store.log(0, "aban_badsig", str(data.get("payment_id") or "")[:32])
                    return self._json(401, {"ok": False, "error": "bad_signature"})
            result = site_lib.deliver_aban_payment(
                store, cfg,
                payment_id=str(data.get("payment_id") or ""),
                order_ref=str(data.get("order_id") or ""),
                raw_status=str(data.get("status") or ""),
                signature=signature, raw_body=raw,
            )
            status = int(result.pop("status", 200))
            store.log(0, "aban_callback",
                      f"{data.get('payment_id')} {result.get('state') or result.get('error')}")
            return self._json(status, result)

        if path in ("/site/parspal/callback", "/site/vandar/callback"):
            provider = "parspal" if "parspal" in path else "vandar"
            result = site_lib.deliver_gateway_payment(
                store, cfg, provider,
                token=str(data.get("token") or data.get("payment_id") or data.get("Authority") or ""),
                order_ref=str(data.get("order_id") or data.get("order") or ""),
                state=str(data.get("state") or data.get("status") or ""),
            )
            status = int(result.pop("status", 200))
            store.log(0, f"{provider}_callback",
                      f"{result.get('state') or result.get('error')}")
            return self._json(status, result)

        if path == "/site/catalog":
            return self._json(200, {"ok": True, **site_lib.catalog(store)})

        if path == "/site/register":
            email = str(data.get("email") or "").strip().lower()
            password = str(data.get("password") or "")
            name = str(data.get("name") or "").strip()
            if not site_lib.valid_email(email):
                return self._json(400, {"ok": False, "error": "bad_email"})
            if len(password) < 8:
                return self._json(400, {"ok": False, "error": "weak_password"})
            if store.web_account_by_email(email):
                return self._json(409, {"ok": False, "error": "email_taken"})
            pw_hash, salt = site_lib.hash_password(password)
            acc_id = store.create_web_account(email, pw_hash, salt, name)
            token = store.create_web_session(acc_id)
            store.log(0, "web_register", email)
            return self._json(200, {"ok": True, "token": token,
                                    "account": self._account_public(store, store.web_account(acc_id))})

        if path == "/site/login":
            email = str(data.get("email") or "").strip().lower()
            password = str(data.get("password") or "")
            acc = store.web_account_by_email(email)
            if not acc or not site_lib.verify_password(password, acc["pass_hash"], acc["salt"]):
                time.sleep(0.4)
                return self._json(401, {"ok": False, "error": "bad_credentials"})
            token = store.create_web_session(acc["id"])
            store.touch_web_login(acc["id"])
            return self._json(200, {"ok": True, "token": token,
                                    "account": self._account_public(store, acc)})

        if path == "/site/botcode":
            code = str(data.get("code") or "").strip()
            tg_id = store.consume_web_code(code)
            if not tg_id:
                return self._json(401, {"ok": False, "error": "bad_code"})
            acc = store.web_account_by_tg(tg_id)
            if not acc:
                email = f"tg{tg_id}@telegram.local"
                pw_hash, salt = site_lib.hash_password(secrets.token_urlsafe(24))
                user = store.user(tg_id)
                acc_id = store.create_web_account(email, pw_hash, salt,
                                                  (user["first_name"] if user else "") or "", tg_id)
                acc = store.web_account(acc_id)
            token = store.create_web_session(acc["id"])
            store.touch_web_login(acc["id"])
            return self._json(200, {"ok": True, "token": token,
                                    "account": self._account_public(store, acc)})

        if path == "/site/logout":
            token = str(data.get("token") or "")
            store.delete_web_session(token)
            return self._json(200, {"ok": True})

        if path == "/site/me":
            store, acc = self._account_from(data, query)
            if not acc:
                return self._json(401, {"ok": False, "error": "unauthorized"})
            return self._json(200, {"ok": True, "account": self._account_public(store, acc)})

        if path == "/site/orders":
            store, acc = self._account_from(data, query)
            if not acc:
                return self._json(401, {"ok": False, "error": "unauthorized"})
            orders = [{"id": o["id"], "code": o["code"], "title": o["title"], "qty": o["qty"],
                       "total": o["total"], "status": o["status"], "method": o["method"],
                       "source": o["source"], "created_at": str(o["created_at"] or "")[:16]}
                      for o in site_lib.orders_for(store, acc)]
            return self._json(200, {"ok": True, "orders": orders})

        if path == "/site/checkout":
            store, acc = self._account_from(data, query)
            if not acc:
                return self._json(401, {"ok": False, "error": "unauthorized"})
            items = data.get("items") or []
            if not isinstance(items, list):
                return self._json(400, {"ok": False, "error": "bad_items"})
            result = site_lib.checkout(store, cfg, acc, items,
                                       method=str(data.get("method") or "card"),
                                       note=str(data.get("note") or ""),
                                       recipient=str(data.get("recipient") or ""),
                                       terms=bool(data.get("terms")),
                                       phone=str(data.get("phone") or ""))
            store.log(int(acc["telegram_id"] or 0), "web_checkout",
                      f"{len(result.get('orders', []))} items")
            return self._json(200 if result.get("ok") else 400, result)

        if path == "/site/quote":
            items = data.get("items") or []
            if not isinstance(items, list) or not items:
                return self._json(400, {"ok": False, "error": "bad_items"})
            acc = self._account_from(data, query)[1]
            uid = int(acc["telegram_id"] or 0) if acc else 0
            clean = []
            for it in items[:20]:
                try:
                    pid, qty = int(it.get("id")), max(1, int(it.get("qty") or 1))
                except (TypeError, ValueError):
                    continue
                p = store.product(pid)
                if not p:
                    continue
                clean.append({"product_id": pid, "title": p["title_fa"],
                              "price": int(p["price_toman"] or 0), "qty": qty})
            if not clean:
                return self._json(400, {"ok": False, "error": "no_products"})
            coupon = None
            code = str(data.get("coupon") or "").strip().upper()
            if code:
                row = store.one("SELECT * FROM coupons WHERE code=? AND active=1", (code,))
                if row:
                    coupon = {"code": code, "percent": int(row["percent"] or 0)}
            q = f2_lib.quote(store, clean, uid, coupon=coupon,
                             method=str(data.get("method") or "card"),
                             express=bool(data.get("express")), priority=bool(data.get("priority")))
            return self._json(200, {"ok": True, "quote": q, "coupon_applied": bool(coupon)})

        if path == "/site/app/config":
            cfg_out = f2_lib.app_config(store)
            cfg_out["site_url"] = store.setting("site_url", "")
            cfg_out["support"] = store.setting("support_id", "")
            cfg_out["channel"] = store.setting("channel_link", "")
            cfg_out["version"] = __version__
            cfg_out["bot"] = (cfg or {}).get("bot_username") or ""
            return self._json(200, {"ok": True, "config": cfg_out})

        if path in ("/site/wishlist", "/site/waitlist", "/site/blacklist"):
            return self._json(404, {"ok": False, "error": "removed",
                                    "hint": "لیست‌ها در v2.0.0 حذف شدند؛ از «هشدار قیمت» استفاده کنید."})

        if path == "/site/price-alert":
            acc = self._account_from(data, query)[1]
            if not acc:
                return self._json(401, {"ok": False, "error": "login_required"})
            tg = int(acc["telegram_id"] or 0) or -int(acc["id"] or 1)
            try:
                pid = int(data.get("id"))
            except (TypeError, ValueError):
                return self._json(400, {"ok": False, "error": "bad_id"})
            row = store.one("SELECT 1 FROM product_alerts WHERE user_id=? AND product_id=?", (tg, pid))
            if row:
                store.x("DELETE FROM product_alerts WHERE user_id=? AND product_id=?", (tg, pid))
                return self._json(200, {"ok": True, "watching": False})
            price = store.one("SELECT price_toman FROM products WHERE id=?", (pid,))
            store.x("INSERT INTO product_alerts(user_id,product_id,price,created_at) VALUES(?,?,?,?)",
                    (tg, pid, int(price["price_toman"] if price else 0),
                     time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))
            return self._json(200, {"ok": True, "watching": True})

        if path == "/site/product":
            pid = str(query.get("id", [""])[0] or data.get("id") or "")
            row = store.product(int(pid)) if pid.isdigit() else store.one(
                "SELECT * FROM products WHERE title_fa=? OR title_en=?", (pid, pid))
            if not row:
                return self._json(404, {"ok": False, "error": "not_found"})
            qty = max(1, int(data.get("qty") or 1))
            q = f2_lib.quote(store, [{"product_id": row["id"], "title": row["title_fa"],
                                      "price": int(row["price_toman"] or 0), "qty": qty}])
            return self._json(200, {"ok": True, "product": {
                "id": row["id"], "title_fa": row["title_fa"], "title_en": row["title_en"],
                "desc_fa": row["desc_fa"], "desc_en": row["desc_en"], "emoji": row["emoji"],
                "price": int(row["price_toman"] or 0), "stock": int(row["stock"] or 0),
                "delivery": row["delivery_fa"], "requires_target": int(row["requires_target"] or 0),
                "target_kind": row["target_kind"] or "",
            }, "quote": q})

        # ── admin ────────────────────────────────────────────────────────
        # ── storefront features (public / logged-in)
        if path == "/site/track":
            code = str(query.get("code", [""])[0] or data.get("code") or "").strip()
            if not code:
                return self._json(400, {"ok": False, "error": "code_required"})
            if not feat_lib.enabled(store, "order_track"):
                return self._json(404, {"ok": False, "error": "track_off"})
            info = feat_lib.track_summary(store, code)
            if not info:
                return self._json(404, {"ok": False, "error": "not_found"})
            return self._json(200, {"ok": True, "order": info})


        if path == "/site/survey":
            try:
                oid, score = int(data.get("order_id")), int(data.get("score"))
            except (TypeError, ValueError):
                return self._json(400, {"ok": False, "error": "bad_numbers"})
            order = store.order(oid)
            if not order:
                return self._json(404, {"ok": False, "error": "order_not_found"})
            ok = feat_lib.survey_save(store, oid, int(order["user_id"]), score,
                                      str(data.get("comment") or ""))
            return self._json(200, {"ok": ok, "stats": feat_lib.survey_stats(store)})

        if path == "/site/gift/redeem":
            account = self._account_from(data, query)[1]
            if not account:
                return self._json(401, {"ok": False, "error": "login_required"})
            tg = int(account["telegram_id"] or 0)
            if not tg:
                return self._json(400, {"ok": False, "error": "telegram_required"})
            ok, amount, hint = feat_lib.gift_redeem(store, str(data.get("code") or ""), tg)
            return self._json(200 if ok else 400, {"ok": ok, "amount": amount, "hint": hint})

        if path == "/site/ticket":
            account = self._account_from(data, query)[1]
            if not account:
                return self._json(401, {"ok": False, "error": "login_required"})
            if data.get("text"):
                tg = int(account["telegram_id"] or 0) or -int(account["id"] or 1)
                tid = feat_lib.ticket_open(store, tg, str(data["text"])[:2000])
                return self._json(200, {"ok": True, "id": tid})
            tg = int(account["telegram_id"] or 0)
            rows = store.q("SELECT id,status,created_at FROM tickets WHERE user_id=? ORDER BY id DESC LIMIT 10",
                           (tg,))
            return self._json(200, {"ok": True, "tickets": [dict(r) for r in rows]})

        # ── v2.2.0 — قابلیت‌های تخصصی (۱۰۱ تا ۱۳۰) ──────────────────────
        if path == "/site/palette" or path == "/site/offline":
            if path == "/site/palette":
                if not f2_lib.on(store, "command_palette"):
                    return self._json(404, {"ok": False, "error": "feature_off"})
                return self._json(200, {"ok": True, "items": f30_lib.palette_items(store)})
            if not f2_lib.on(store, "offline_catalog"):
                return self._json(404, {"ok": False, "error": "feature_off"})
            return self._json(200, {"ok": True, **f30_lib.offline_payload(store)})

        if path in ("/site/quote-lock", "/site/quote-check", "/site/split", "/site/installment"):
            if path == "/site/quote-lock":
                if not f2_lib.on(store, "price_hold"):
                    return self._json(404, {"ok": False, "error": "feature_off"})
                total = int(data.get("total") or 0)
                if total <= 0:
                    return self._json(400, {"ok": False, "error": "bad_total"})
                return self._json(200, {"ok": True, **f30_lib.lock_quote(store, total)})
            if path == "/site/quote-check":
                res = f30_lib.check_quote(store, str(data.get("token") or "")[:40])
                return self._json(200 if res.get("valid") else 409, {"ok": res.get("valid", False), **res})
            if path == "/site/split":
                if not f2_lib.on(store, "split_wallet"):
                    return self._json(404, {"ok": False, "error": "feature_off"})
                acc = self._account_from(data, query)[1]
                wallet = 0
                if acc and acc["telegram_id"]:
                    user = store.user(int(acc["telegram_id"]))
                    wallet = int(user["wallet"] or 0) if user else 0
                return self._json(200, {"ok": True, "wallet_balance": wallet,
                                        **f30_lib.split_payment(int(data.get("total") or 0), wallet)})
            if not f2_lib.on(store, "installments"):
                return self._json(404, {"ok": False, "error": "feature_off"})
            plan = f30_lib.installment_plan(store, int(data.get("total") or 0),
                                            int(data.get("months") or 0))
            return self._json(200, {"ok": True, **plan})

        if path in ("/site/timeline", "/site/reorder", "/site/refund", "/site/warranty",
                    "/site/gift-note", "/site/support/macro", "/site/birthday"):
            order = None
            code = str(data.get("code") or "").strip()[:40]
            if code:
                order = store.order_by_code(code)
                if order is None and code.isdigit():
                    order = store.order(int(code))
            if path == "/site/support/macro":
                fields = {k: str(v)[:120] for k, v in (data.get("fields") or {}).items()} \
                    if isinstance(data.get("fields"), dict) else {}
                text = f30_lib.macro_reply(str(data.get("key") or ""), **fields)
                return self._json(200 if text else 404, {"ok": bool(text), "text": text})
            if path == "/site/birthday":
                acc = self._account_from(data, query)[1]
                if not acc:
                    return self._json(401, {"ok": False, "error": "login_required"})
                res = f30_lib.set_birthday(store, int(acc["telegram_id"] or acc["id"]),
                                           str(data.get("value") or ""))
                return self._json(200 if res.get("ok") else 400, res)
            if order is None:
                return self._json(404, {"ok": False, "error": "order_not_found"})
            if path == "/site/timeline":
                if not f2_lib.on(store, "order_timeline"):
                    return self._json(404, {"ok": False, "error": "feature_off"})
                return self._json(200, {"ok": True, "code": order["code"],
                                        "timeline": f30_lib.timeline(store, order["id"]),
                                        "sla": f30_lib.sla_badge(store, order),
                                        "queue": f30_lib.queue_position(store, order)})
            if path == "/site/reorder":
                if not f2_lib.on(store, "reorder_link"):
                    return self._json(404, {"ok": False, "error": "feature_off"})
                return self._json(200, f30_lib.reorder_payload(store, order))
            if path == "/site/refund":
                if not f2_lib.on(store, "refund_flow"):
                    return self._json(404, {"ok": False, "error": "feature_off"})
                res = f30_lib.refund_request(store, order, str(data.get("reason") or ""))
                return self._json(200 if res.get("ok") else 409, res)
            if path == "/site/warranty":
                if not f2_lib.on(store, "warranty_claim"):
                    return self._json(404, {"ok": False, "error": "feature_off"})
                res = f30_lib.warranty_claim(store, order, str(data.get("note") or ""))
                return self._json(200 if res.get("ok") else 409, res)
            if path == "/site/gift-note":
                if not f2_lib.on(store, "gift_note"):
                    return self._json(404, {"ok": False, "error": "feature_off"})
                res = f30_lib.gift_card_text(store, order, str(data.get("note") or ""),
                                             str(data.get("sender") or "")[:60])
                return self._json(200, {"ok": True, **res})
            return self._json(404, {"ok": False, "error": "not_found"})

        if path == "/site/admin/login":
            password = str(data.get("password") or "")
            if not cfg:
                return self._json(503, {"ok": False, "error": "not_configured"})
            if not verify_password(password, cfg):
                time.sleep(0.6)
                return self._json(401, {"ok": False, "error": "bad_password"})
            exp = int(time.time()) + 8 * 3600
            cookie = f"{exp}.{sign(cfg.get('session_secret', ''), exp)}"
            return self._json(200, {"ok": True, "session": cookie, "expires": exp})

        if not self._admin_token():
            return self._json(401, {"ok": False, "error": "unauthorized"})

        if path == "/site/admin/summary":
            stats = store.stats()
            orders = []
            for o in store.q("SELECT * FROM orders ORDER BY id DESC LIMIT 40"):
                orders.append({"id": o["id"], "code": o["code"], "title": o["title"], "qty": o["qty"],
                               "total": o["total"], "status": o["status"], "method": o["method"],
                               "source": o["source"], "created_at": str(o["created_at"] or "")[:16],
                               "user_id": o["user_id"], "username": o["buyer_username"] or ""})
            products = [{"id": p["id"], "title": p["title_fa"], "emoji": p["emoji"],
                         "price": p["price_toman"], "stock": p["stock"], "active": p["active"],
                         "category_id": p["category_id"]}
                        for p in store.products(active_only=False)]
            coupons = [{"code": c["code"], "percent": c["percent"], "uses": c["max_uses"],
                        "used": c["used"], "active": c["active"]}
                       for c in store.q("SELECT * FROM coupons ORDER BY code LIMIT 30")]
            accounts = [{"id": a["id"], "email": a["email"], "name": a["name"],
                         "telegram_id": a["telegram_id"], "last_login": str(a["last_login"] or "")[:16],
                         "created_at": str(a["created_at"] or "")[:16]} for a in store.web_accounts(40)]
            logs = [{"action": l["action"], "user_id": l["user_id"],
                     "created_at": str(l["created_at"] or "")[:16]}
                    for l in store.recent_logs(25)]
            return self._json(200, {
                "ok": True, "stats": stats, "orders": orders, "products": products,
                "coupons": coupons, "accounts": accounts, "logs": logs,
                "settings": {k: store.setting(k, "") for k in
                             ("site_url", "report_chat_id", "maintenance", "card_number",
                              "card_holder", "stars_pay_enabled", "gift_enabled",
                              "order_ttl_min", "low_stock_threshold", "aban_callback_url",
                              "aban_return_to_bot", "aban_expiry_min", "channel_id", "channel_link",
                              "golden_hour", "golden_hour_pct", "first_order_pct", "cashback_pct",
                              "wallet_bonus_rules", "qty_tier_rules", "fraud_daily_limit",
                              "rate_limit_per_min", "digest_hour", "member_remind_days")},
                "aban": {"enabled": store.setting("aban_enabled", "0") == "1",
                         "sandbox": (store.setting("aban_api_key", "") or "").startswith("ag_test_"),
                         "has_key": bool(store.setting("aban_api_key", "")),
                         "has_secret": bool(store.setting("aban_webhook_secret", "")),
                         "callback": aban_lib.callback_base(store, cfg),
                         "gateways": site_lib.gateways(store),
                         "stats": store.payment_stats(),
                         "payments": [{"payment_id": p["payment_id"], "order_id": p["order_id"],
                                       "amount": p["amount"], "payable": p["payable"],
                                       "status": p["status"],
                                       "created_at": str(p["created_at"] or "")[:16]}
                                      for p in store.payments(20)]},
                "payment_gateways": gw_lib.flags(store, cfg),
                "features": feat_lib.summary(store),
                "rates": rates_snapshot(store),
            })

        if path == "/site/admin/gateways":
            if data.get("save"):
                for provider in ("parspal", "vandar"):
                    for field in ("enabled", "api_key", "amount_unit", "sandbox", "callback_url"):
                        key = f"{provider}_{field}"
                        if key in data:
                            store.set_setting(key, str(data[key]).strip()[:200])
                store.log(0, "gateways_saved", "site-admin")
            return self._json(200, {"ok": True, "gateways": gw_lib.flags(store, cfg),
                                    "summary": gw_lib.summary(store)})

        if path == "/site/admin/insights":
            return self._json(200, {
                "ok": True,
                "kpis": f30_lib.kpis(store),
                "kpis30": f30_lib.kpis(store, days=30),
                "stock": f30_lib.stock_forecast(store)[:12],
                "coupons": f30_lib.coupon_stats(store, limit=12),
                "winback": f30_lib.winback_list(store, limit=40),
                "birthdays": f30_lib.birthday_today(store),
                "macros": list(f30_lib.MACROS),
                "features": f2_lib.summary(store),
                "gateways": gw_lib.flags(store, cfg),
            })

        if path == "/site/admin/bulk-price":
            try:
                pct = float(data.get("pct") or 0)
            except (TypeError, ValueError):
                return self._json(400, {"ok": False, "error": "bad_pct"})
            if not f2_lib.on(store, "bulk_price"):
                return self._json(404, {"ok": False, "error": "feature_off"})
            if data.get("apply"):
                return self._json(200, {"ok": True, **f30_lib.bulk_price_apply(store, pct)})
            return self._json(200, {"ok": True, **f30_lib.bulk_price_preview(store, pct)})

        if path == "/site/admin/audit":
            if not f2_lib.on(store, "audit_search"):
                return self._json(404, {"ok": False, "error": "feature_off"})
            q = str(data.get("q") or (query.get("q", [""])[0]) or "")
            return self._json(200, {"ok": True, "rows": f30_lib.audit_search(store, q)})

        if path == "/site/admin/flags":
            if not f2_lib.on(store, "flags_export"):
                return self._json(404, {"ok": False, "error": "feature_off"})
            if data.get("import"):
                return self._json(200, {"ok": True,
                                        **f30_lib.import_flags(store, str(data.get("json") or ""))})
            return self._json(200, {"ok": True, "json": f30_lib.export_flags(store)})

        if path == "/site/admin/backup-verify":
            if not f2_lib.on(store, "backup_verify"):
                return self._json(404, {"ok": False, "error": "feature_off"})
            target = str(data.get("path") or store.path)
            return self._json(200, {"ok": True, **f30_lib.verify_backup(target)})

        if path == "/site/admin/product":
            try:
                pid = int(data.get("id"))
            except (TypeError, ValueError):
                return self._json(400, {"ok": False, "error": "bad_id"})
            product = store.product(pid)
            if not product:
                return self._json(404, {"ok": False, "error": "not_found"})
            price = data.get("price")
            stock = data.get("stock")
            active = data.get("active")
            if price is not None:
                try:
                    store.x("UPDATE products SET price_toman=? WHERE id=?", (max(0, int(price)), pid))
                except (TypeError, ValueError):
                    return self._json(400, {"ok": False, "error": "bad_price"})
            if stock is not None:
                try:
                    store.x("UPDATE products SET stock=? WHERE id=?", (max(0, int(stock)), pid))
                except (TypeError, ValueError):
                    return self._json(400, {"ok": False, "error": "bad_stock"})
            if active is not None:
                store.x("UPDATE products SET active=? WHERE id=?", (1 if active else 0, pid))
            store.log(0, "web_product_update", f"{pid} {data}")
            return self._json(200, {"ok": True, "product": site_lib.product_public(store, store.product(pid))})

        if path == "/site/admin/order":
            try:
                oid = int(data.get("id"))
            except (TypeError, ValueError):
                return self._json(400, {"ok": False, "error": "bad_id"})
            status = str(data.get("status") or "")
            if status not in ("pending", "review", "approved", "rejected"):
                return self._json(400, {"ok": False, "error": "bad_status"})
            order = store.order(oid)
            if not order:
                return self._json(404, {"ok": False, "error": "not_found"})
            store.set_order_status(oid, status, 0)
            order = store.order(oid)
            api = site_lib.api_for(cfg)
            site_lib.report_order(store, cfg, api, order, status)
            if order["user_id"] and api:
                try:
                    api.send_message(order["user_id"],
                                     ui.T("fa", "order_approved", code=order["code"],
                                          delivery=order["title"] + " ✅")
                                     if status == "approved" else
                                     ui.T("fa", "order_rejected", code=order["code"], reason="—"))
                except TelegramError:
                    pass
            return self._json(200, {"ok": True})

        if path == "/site/admin/aban":
            client = aban_lib.client_from(store, cfg)
            if not client:
                return self._json(400, {"ok": False, "error": "no_api_key"})
            if data.get("action") == "test":
                try:
                    info = client.ping()
                    return self._json(200, {"ok": True, "sandbox": info.get("sandbox"),
                                            "callback": aban_lib.callback_base(store, cfg),
                                            "message": info.get("message")})
                except aban_lib.AbanError as exc:
                    return self._json(200, {"ok": False, "error": exc.code, "hint": exc.hint})
                except Exception as exc:  # noqa: BLE001
                    return self._json(200, {"ok": False, "error": "network_error", "hint": str(exc)})
            if data.get("action") == "simulate" and client.sandbox:
                result = site_lib.deliver_aban_payment(
                    store, cfg, payment_id=str(data.get("payment_id") or ""))
                return self._json(int(result.pop("status", 200)), result)
            order_ref = str(data.get("order_id") or "")
            result = site_lib.deliver_aban_payment(store, cfg, payment_id=str(data.get("payment_id") or ""),
                                                   order_ref=order_ref)
            return self._json(int(result.pop("status", 200)), result)

        # ═══════════ v1.7.0 — 30 exclusive features (site admin + storefront)
        if path == "/site/admin/features100":
            if data.get("key"):
                key = str(data["key"])
                val = str(data.get("value", "1")) in ("1", "on", "true")
                ok = f2_lib.set_feature(store, key, val)
                feat_lib.audit(store, 0, "f2_toggle", f"{key}={int(val)}")
                return self._json(200 if ok else 400,
                                  {"ok": ok, "summary": f2_lib.summary(store)})
            if "all" in data:
                target_on = str(data.get("all")).lower() in ("1", "true", "on", "yes")
                changed = f2_lib.apply_many(store, {f["key"]: target_on for f in f2_lib.FEATURES})
                feat_lib.audit(store, 0, "f2_bulk", f"all={int(target_on)}")
                selfcheck_lib.invalidate()
                return self._json(200, {"ok": True, "changed": changed,
                                        "summary": f2_lib.summary(store)})
            if isinstance(data.get("many"), dict):
                n = f2_lib.apply_many(store, {k: str(v) in ("1", "on", "true")
                                              for k, v in data["many"].items()})
                return self._json(200, {"ok": True, "changed": n,
                                        "summary": f2_lib.summary(store)})
            if isinstance(data.get("tune"), dict):
                changed = 0
                for key, value in data["tune"].items():
                    if key in f2_lib.DEFAULTS:
                        store.set_setting(key, str(value)[:120])
                        changed += 1
                return self._json(200, {"ok": True, "changed": changed,
                                        "summary": f2_lib.summary(store)})
            group = str(query.get("group", [""])[0] or "")
            return self._json(200, {"ok": True, "features": f2_lib.listing(store, group or None),
                                    "groups": f2_lib.groups_summary(store),
                                    "summary": f2_lib.summary(store),
                                    "tuning": {k: store.setting(k, v) for k, v in f2_lib.DEFAULTS.items()}})

        if path == "/site/admin/ops":
            action = str(data.get("action") or query.get("action", [""])[0] or "")
            if action == "export":
                csv_text = f2_lib.export_orders_csv(store)
                if not csv_text:
                    return self._json(400, {"ok": False, "error": "feature_off"})
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="orders.csv"')
                body = csv_text.encode("utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                return self.wfile.write(body)
            if action == "integrity":
                return self._json(200, {"ok": True, "integrity": f2_lib.integrity(store)})
            if action == "vacuum":
                return self._json(200, {"ok": True, "vacuum": f2_lib.vacuum(store)})
            if action == "logs":
                return self._json(200, {"ok": True, "logs": f2_lib.rotate_logs(store)})
            return self._json(200, {"ok": True, "health": f2_lib.health_score(store),
                                    "integrity": f2_lib.integrity(store),
                                    "report": f2_lib.report_text(store)})

        if path == "/site/admin/features":
            if data.get("key"):
                key = str(data["key"])
                on = str(data.get("value", "1")) in ("1", "on", "true")
                ok = feat_lib.set_feature(store, key, on)
                feat_lib.audit(store, 0, "feature_toggle", f"{key}={int(on)}")
                return self._json(200 if ok else 400,
                                  {"ok": ok, "features": feat_lib.summary(store)})
            if data.get("tune"):
                allowed = {"golden_hour", "golden_hour_pct", "first_order_pct", "cashback_pct",
                           "wallet_bonus_rules", "qty_tier_rules", "fraud_daily_limit",
                           "rate_limit_per_min", "digest_hour", "member_remind_days"}
                for key, value in (data.get("tune") or {}).items():
                    if key in allowed:
                        store.set_setting(key, str(value)[:120])
                return self._json(200, {"ok": True, "features": feat_lib.summary(store)})
            return self._json(200, {"ok": True, "features": feat_lib.summary(store)})

        if path == "/site/admin/feature-stats":
            return self._json(200, {
                "ok": True,
                "survey": feat_lib.survey_stats(store),
                "audit": [dict(r) for r in feat_lib.audit_log(store, 40)],
                "tickets": [{"id": t["id"], "user_id": t["user_id"], "status": t["status"],
                             "created_at": t["created_at"]} for t in feat_lib.ticket_list(store, 20, "")],
                "backups": feat_lib.backup_list(store)[:8],
                "low_stock": [{"id": p["id"], "title": p["title_fa"], "stock": p["stock"]}
                              for p in feat_lib.low_stock_list(store)],
            })

        if path == "/site/admin/ticket-reply":
            try:
                tid = int(data.get("id"))
            except (TypeError, ValueError):
                return self._json(400, {"ok": False, "error": "bad_id"})
            body = str(data.get("text") or "").strip()
            if not body:
                return self._json(400, {"ok": False, "error": "empty"})
            feat_lib.ticket_reply(store, tid, body, 0)
            ticket = store.ticket(tid)
            api = site_lib.api_for(cfg)
            if ticket and api:
                try:
                    api.send_message(int(ticket["user_id"]), f"🎫 پاسخ پشتیبانی:\n\n{body}")
                except TelegramError:
                    pass
            return self._json(200, {"ok": True})

        if path == "/site/admin/backup":
            path_out = feat_lib.snapshot(store) if feat_lib.enabled(store, "backup_restore") else ""
            feat_lib.audit(store, 0, "snapshot", os.path.basename(path_out or ""))
            return self._json(200, {"ok": bool(path_out), "backups": feat_lib.backup_list(store)[:8]})

        if path == "/site/admin/users":
            q = (query.get("q", [""])[0] or "").strip()
            rows = []
            if q:
                user = store.find_user(q)
                if user:
                    rows.append({"user_id": user["user_id"], "username": user["username"],
                                 "first_name": user["first_name"], "wallet": user["wallet"],
                                 "spend": user["spend"], "orders": user["orders_count"]})
            else:
                for u in store.q("SELECT * FROM users ORDER BY last_seen DESC LIMIT 30"):
                    rows.append({"user_id": u["user_id"], "username": u["username"],
                                 "first_name": u["first_name"], "wallet": u["wallet"],
                                 "spend": u["spend"], "orders": u["orders_count"]})
            return self._json(200, {"ok": True, "users": rows})

        if path == "/site/admin/wallet":
            try:
                uid = int(data.get("user_id"))
                delta = int(data.get("delta"))
            except (TypeError, ValueError):
                return self._json(400, {"ok": False, "error": "bad_input"})
            wallet = store.adjust_wallet(uid, delta)
            store.log(0, "web_wallet", f"{uid} {delta}")
            return self._json(200, {"ok": True, "wallet": wallet})

        if path == "/site/admin/coupon":
            code = str(data.get("code") or "").strip().upper()[:24]
            if not code:
                return self._json(400, {"ok": False, "error": "bad_code"})
            try:
                percent = max(1, min(90, int(data.get("percent") or 10)))
                uses = max(0, int(data.get("uses") or 0))
            except (TypeError, ValueError):
                return self._json(400, {"ok": False, "error": "bad_numbers"})
            store.add_coupon(code, percent, uses)
            return self._json(200, {"ok": True, "coupon": {"code": code, "percent": percent, "uses": uses}})

        if path == "/site/admin/setting":
            key = str(data.get("key") or "")
            allowed = {"site_url", "report_chat_id", "maintenance", "card_number", "card_holder",
                       "loyalty_enabled", "gift_enabled", "low_stock_threshold", "web_login_ttl",
                       "quick_amounts", "min_topup", "maintenance_text", "aban_enabled",
                       "aban_api_key", "aban_webhook_secret", "aban_callback_url",
                       "aban_return_to_bot", "aban_expiry_min", "aban_show_card",
                       "channel_id", "channel_link", "order_ttl_min"} | {
                           f"feat_{k}" for k in feat_lib.BY_KEY}
            if key not in allowed:
                return self._json(400, {"ok": False, "error": "not_allowed"})
            store.set_setting(key, str(data.get("value") or "")[:400])
            store.log(0, "web_setting", key)
            return self._json(200, {"ok": True, "settings": {k: store.setting(k, "") for k in allowed}})

        if path == "/site/admin/broadcast":
            body = str(data.get("text") or "").strip()
            if not body:
                return self._json(400, {"ok": False, "error": "empty"})
            api = site_lib.api_for(cfg)
            if not api:
                return self._json(503, {"ok": False, "error": "bot_offline"})
            sent = failed = 0
            for target in store.all_user_ids():
                try:
                    api.send_message(target, body)
                    sent += 1
                    time.sleep(0.04)
                except TelegramError:
                    failed += 1
            store.add_broadcast(0, body)
            store.log(0, "web_broadcast", f"{sent}/{failed}")
            return self._json(200, {"ok": True, "sent": sent, "failed": failed})

        if path == "/site/admin/rates":
            snap = Rates(store).refresh(force=True) if data.get("refresh") else rates_snapshot(store)
            return self._json(200, {"ok": True, "rates": snap})

        return self._json(404, {"ok": False, "error": "not_found"})

    @staticmethod
    def _account_public(store: Store, acc: Any) -> dict[str, Any]:
        user = store.user(int(acc["telegram_id"])) if acc["telegram_id"] else None
        return {
            "id": acc["id"], "email": acc["email"], "name": acc["name"] or "",
            "telegram_id": acc["telegram_id"], "username": (user["username"] if user else "") or "",
            "wallet": int(user["wallet"] or 0) if user else 0,
            "orders": int(user["orders_count"] or 0) if user else 0,
            "created_at": str(acc["created_at"] or "")[:16],
        }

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
