"""Offline regression test for the /bot web panel (wizard → login → dashboard).

Run:  python3 tests/test_panel.py
No network, no systemd: Telegram's getMe is stubbed and service actions are faked.
"""
import json
import re
import os
import sys
import tempfile
import threading
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

TMP = tempfile.mkdtemp(prefix="dxspanel-")
os.environ["BOT_DATA_DIR"] = TMP
os.environ["BOT_CONFIG"] = os.path.join(TMP, "config.json")
os.environ["BOT_DB"] = os.path.join(TMP, "bot.db")
os.environ["BOT_SERVICE"] = "digitalxsh-bot"

import bot.panel as panel  # noqa: E402
from bot.store import Store  # noqa: E402

PORT = 3321
BASE = f"http://127.0.0.1:{PORT}"
passed, failed = [], []


def ok(cond, label, extra=""):
    if cond:
        passed.append(label)
        print("  ✔", label)
    else:
        failed.append(f"{label} {extra}")
        print("  ✘", label, extra)


class FakeApi:
    def __init__(self, token, timeout=20):
        self.token = token

    def get_me(self):
        if "good" not in self.token:
            from bot.api import TelegramError
            raise TelegramError("getMe", {"error_code": 401, "description": "Unauthorized"})
        return {"username": "dxs_test_bot", "first_name": "DigitalXSh"}


panel.Api = FakeApi
panel.service_action = lambda action: (action in ("restart", "start", "stop", "reload"), "active (stub)")
panel.service_state = lambda: ("active", True)

httpd = panel.serve("127.0.0.1", PORT)
threading.Thread(target=httpd.serve_forever, daemon=True).start()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def get(path, cookie=None):
    req = urllib.request.Request(BASE + path)
    if cookie:
        req.add_header("Cookie", cookie)
    try:
        with OPENER.open(req, timeout=10) as r:
            return r.status, r.read().decode(), r.headers
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(), e.headers


def post(path, data, cookie=None):
    body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(BASE + path, data=body, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    if cookie:
        req.add_header("Cookie", cookie)
    try:
        with OPENER.open(req, timeout=10) as r:
            return r.status, r.read().decode(), r.headers
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(), e.headers


import urllib.parse  # noqa: E402

print("\n── wizard ──")
status, body, _ = get("/bot")
ok(status == 200 and "راه‌اندازی ربات تلگرام" in body, "first visit shows setup wizard")
ok("config" in body or "تنظیمات" in body, "wizard mentions config path")

status, body, _ = post("/bot/setup", {"token": "123456:bad", "admins": "777", "password": "secret123"})
ok(status == 400, "invalid token rejected with a readable page", status)
ok("نپذیرفت" in body or "معتبر نیست" in body, "error text shown")

status, body, _ = post("/bot/setup", {"token": "123456:good", "admins": "abc", "password": "secret123"})
ok(status == 400 and "آیدی" in body, "non-numeric admin id rejected")

status, body, _ = post("/bot/setup", {"token": "123456:good", "admins": "777", "password": "short"})
ok(status == 400 and "۸" in body, "short password rejected")

print("\n── setup success ──")
status, body, headers = post("/bot/setup", {
    "token": "123456:good", "admins": "777,888", "password": "secret123",
    "channel": "@dxs_test", "card": "6037-0000", "card_holder": "Amirsam",
    "ton": "UQ_test", "usdt": "T_test", "support": "@dxsagent",
})
ok(status == 303 and headers.get("Location") == "/bot", "setup redirects to /bot", status)
cookie = (headers.get("Set-Cookie") or "").split(";")[0]
ok("dxs_bot=" in cookie, "session cookie issued")

cfg_path = os.environ["BOT_CONFIG"]
ok(os.path.isfile(cfg_path), "config file written")
with open(cfg_path, encoding="utf-8") as fh:
    cfg = json.load(fh)
ok(cfg.get("bot_username") == "dxs_test_bot", "bot username stored")
ok(cfg.get("admins") == [777, 888], "admins stored")
ok(oct(os.stat(cfg_path).st_mode)[-3:] == "600", "config is 0600",
   oct(os.stat(cfg_path).st_mode)[-3:])
ok("bot_token" not in get("/bot")[1], "token never rendered on the setup page")

print("\n── dashboard ──")
status, body, _ = get("/bot")
ok(status == 200 and "ورود به پنل ربات" in body, "unauthorised visitor sees login")
status, body, _ = post("/bot/login", {"password": "wrong"})
ok(status == 401, "wrong password rejected")
status, body, headers = post("/bot/login", {"password": "secret123"})
ok(status == 303, "right password → redirect", status)
cookie = (headers.get("Set-Cookie") or "").split(";")[0]

status, body, _ = get("/bot", cookie)
ok(status == 200 and "وضعیت ربات" in body, "dashboard renders")
ok("dxs_test_bot" in body, "bot username shown")
ok("تنظیمات پرداخت" in body, "payment settings form present")
ok("سلامت نصب" in body, "diagnostics card present")
ok("good" not in body or "…" in body, "token masked in dashboard")
ok("نرخ لحظه‌ای بازار" in body, "live rates card present")
ok("درگاه استارز غیرفعال است" in body, "panel shows the Stars gateway as disabled")
ok('name="emoji_overrides"' in body, "premium emoji overrides editable")
ok('name="stars_pay_enabled"' in body, "Stars gateway toggle present")
ok("نرخ دستی دلار" in body, "manual USD rate field present")

status, body, _ = get("/bot/api/stats", cookie)
ok(status == 200 and json.loads(body)["active"] is True, "stats API works")
data = json.loads(get("/bot/health")[1])
ok(data["configured"] is True and re.match(r"^\d+\.\d+\.", data["panel"]), "health endpoint reports config", data.get("panel"))
ok("rates" in data and "emoji" in data, "health reports live rates + emoji state", str(list(data)[-3:]))
ok(data.get("stars_pay_enabled") is False, "health confirms the Stars gateway is off")

status, body, _ = post("/bot/settings",
                       {"aban_enabled": "1", "aban_api_key": "ag_test_panel", "aban_webhook_secret": "whsec_p",
                        "aban_callback_url": "https://shop.test/api/pay/aban", "aban_expiry_min": "40",
                        "feat_survey": "1", "feat_gift_cards": "0", "golden_hour": "21-23"},
                       cookie)
ok(status == 200, "v1.7.0 gateway + feature settings accepted", status)
store = Store(os.environ["BOT_DB"])
ok(store.setting("aban_enabled") == "1" and store.setting("aban_api_key") == "ag_test_panel",
   "Aban key/enabled persisted from the panel")
ok(store.setting("aban_webhook_secret") == "whsec_p" and store.setting("aban_expiry_min") == "40",
   "webhook secret + invoice expiry persisted")
ok(store.setting("feat_gift_cards") == "0" and store.setting("golden_hour") == "21-23",
   "feature toggle + tuning persisted from the panel")
ok("آبان" in body or "aban" in body, "panel form shows the Aban gateway block")
ok("aban_api_key" in body and "aban_webhook_secret" in body, "panel form renders gateway inputs")

status, body, _ = get("/bot/api/aban/test", cookie)
data = json.loads(body)
ok(status == 200 and data.get("ok") is False, "gateway test answers (no live network in tests)",
   body[:120])
ok(data.get("error") in ("no_api_key", "network_error", "unauthorized", "http_0"),
   "gateway test reports a clear reason", body[:120])

status, body, _ = get("/bot/logs")
ok(status == 401, "logs endpoint requires auth")
status, body, _ = get("/bot/logs", cookie)
ok(status == 200, "logs endpoint returns text when authed")

status, body, _ = get("/bot/nope")
ok(status == 404, "unknown page → 404 page")
status, body, _ = post("/bot/api/action", {"act": "explode"}, cookie)
ok(status == 500 and "ok" in body, "invalid service action rejected politely")


status, body, _ = get("/bot/selfcheck")
ok(status == 401 or "ورود" in body, "self-check page needs a login")

status, body, _ = get("/bot/selfcheck", cookie)
ok(status == 200 and "عیب‌یابی" in body, "self-check page renders")
ok("polling" in body and "سلامت دیتابیس" in body, "self-check lists polling and database health")

status, body, _ = get("/bot/api/selfcheck")
data = json.loads(body)
ok(status == 401 and data.get("error") == "unauthorized", "self-check API requires auth")

status, body, _ = get("/bot/api/selfcheck?fresh=1", cookie)
data = json.loads(body)
ok(status == 200 and isinstance(data.get("items"), list) and len(data["items"]) >= 8,
   "self-check API returns the full checklist", len(data.get("items") or []))
ok("failing" in data and "status" in data, "self-check API reports failures and status")
ok(any(i["label"] == "توکن ربات" for i in data["items"]), "self-check verifies the bot token")

status, body, _ = get("/bot/health")
health = json.loads(body)
ok("selfcheck_ok" in health and "watchdog_restarts" in health,
   "health endpoint exposes the self-check summary", str(list(health))[:120])

site_cfg = json.load(open(os.environ["BOT_CONFIG"], encoding="utf-8"))
exp = int(__import__("time").time()) + 3600
site_hdr = {"X-DXS-Site-Admin": f"{exp}.{panel.sign(site_cfg['session_secret'], exp)}"}


def site_post(payload):
    req = urllib.request.Request(BASE + "/site/admin/features100", method="POST",
                                 data=json.dumps(payload).encode(),
                                 headers={**site_hdr, "Content-Type": "application/json"})
    with OPENER.open(req, timeout=10) as resp:
        return resp.status, json.loads(resp.read().decode())


status, data = site_post({"all": True})
ok(status == 200 and data.get("summary", {}).get("on") == 130,
   "bulk enable turns on all 130 features", str(data)[:120])
status, data = site_post({"all": False})
ok(status == 200 and data.get("summary", {}).get("on") == 0,
   "bulk disable turns everything off", str(data)[:120])
status, data = site_post({"all": True})
ok(status == 200 and data.get("summary", {}).get("on") == 130,
   "bulk enable is repeatable (all features on)")

status, body, _ = get("/bot/features", cookie)
ok(status == 200 and "امکانات" in body and "۱۳۰" in body, "features page renders")
ok("f2row" in body and body.count("data-key=") >= 90, "feature page lists every toggle")
ok("data-ops" in body, "feature page exposes ops tools")

status, body, _ = get("/bot")
ok("/app/" in body, "dashboard links the web app")

print("\n── v2.2.0: بینش فروش، ابزارها، درگاه‌ها و ۲FA ──")

status, body, _ = get("/bot/insights", cookie)
ok(status == 200 and "بینش فروش" in body, "insights page renders for the admin")
ok("پیش‌بینی اتمام موجودی" in body and "تولدهای امروز" in body, "insights shows stock and birthdays")

status, body, _ = get("/bot/tools", cookie)
ok(status == 200 and "ابزارهای فروش" in body, "tools page renders")
ok("تغییر گروهی قیمت" in body and "لیست مجاز IP" in body, "tools page exposes pricing and IP tools")

status, body, _ = post("/bot/tools", {"action": "audit", "q": "panel_settings"}, cookie)
ok(status == 200 and "panel_settings" in body, "audit search finds panel actions")

status, body, _ = post("/bot/tools", {"action": "bulk_price", "pct": "8", "apply": "0"}, cookie)
ok(status == 200 and "پیش‌نمایش" in body, "bulk pricing preview is shown")

status, body, _ = post("/bot/tools", {"action": "flags_export"}, cookie)
ok(status == 200 and ("&quot;flags&quot;" in body or '"flags"' in body),
   "feature flags can be exported from the panel")

status, body, _ = post("/bot/tools", {"action": "backup_verify", "path": ""}, cookie)
ok(status == 200 and "سالم" in body, "the panel verifies the live database")

# gateway settings through the site-admin API
req = urllib.request.Request(BASE + "/site/admin/gateways", method="POST",
                             data=json.dumps({"save": True, "parspal_api_key": "pp_test_key",
                                              "parspal_amount_unit": "rial",
                                              "vandar_api_key": "vd_test_key",
                                              "vandar_amount_unit": "toman"}).encode(),
                             headers={**site_hdr, "Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=10) as resp:
    status, data = resp.status, json.loads(resp.read().decode())
ok(status == 200 and data["gateways"]["parspal"]["has_key"] is True,
   "gateway keys are saved by the storefront admin", str(data)[:120])
ok(data["gateways"]["vandar"]["unit"] == "toman", "the amount unit is stored per gateway")

status, body, _ = get("/bot/insights", cookie)
ok("پارس‌پال" in body and "وندار" in body, "insights shows both new gateways")

# hosted-payment callback with an unknown token
req = urllib.request.Request(BASE + "/site/parspal/callback", method="POST",
                             data=json.dumps({"token": "NOPE", "state": "ok"}).encode(),
                             headers={"Content-Type": "application/json"})
try:
    with urllib.request.urlopen(req, timeout=10) as resp:
        status, data = resp.status, json.loads(resp.read().decode())
except urllib.error.HTTPError as exc:
    status, data = exc.code, json.loads(exc.read().decode() or "{}")
ok(status == 404 and data.get("error") == "payment_not_found",
   "an unknown hosted-payment token is rejected", str(data)[:120])

# TOTP gate on the panel login
import bot.features30 as f30  # noqa: E402
secret = f30.new_totp_secret()
store = panel.open_store()
store.set_setting("totp_secret", secret)
status, body, _ = post("/bot/login", {"password": "secret123"})
ok(status == 401 and "2FA" in body, "login without the 2FA code is refused")
status, body, _ = post("/bot/login", {"password": "secret123", "code2fa": f30.totp_now(secret)})
ok(status in (302, 303), "login with a valid 2FA code works")
store.set_setting("totp_secret", "")
store.set_setting("ip_allowlist", "")
status, body, _ = post("/bot/login", {"password": "secret123"})
ok(status in (302, 303), "login still works once 2FA is off")

httpd.shutdown()

print("\n" + "═" * 56)
print(f"  PASSED {len(passed)} / {len(passed) + len(failed)}")
if failed:
    print("  FAILURES:")
    for f in failed:
        print("   -", f)
    sys.exit(1)
print("  ALL PANEL TESTS PASSED ✅")
