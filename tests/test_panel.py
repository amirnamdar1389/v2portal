"""Offline regression test for the /bot web panel (wizard → login → dashboard).

Run:  python3 tests/test_panel.py
No network, no systemd: Telegram's getMe is stubbed and service actions are faked.
"""
import json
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
ok(data["configured"] is True and data["panel"].startswith("1.6."), "health endpoint reports config", data.get("panel"))
ok("rates" in data and "emoji" in data, "health reports live rates + emoji state", str(list(data)[-3:]))
ok(data.get("stars_pay_enabled") is False, "health confirms the Stars gateway is off")

status, body, _ = post("/bot/settings",
                       {"channel_id": "@new_ch", "force_join": "0", "card_number": "6037-9999",
                        "card_holder": "T", "ton_address": "UQ_new", "ton_price_toman": "1500000",
                        "usdt_trc20": "T_new", "wallet_reward_percent": "7"}, cookie)
ok(status == 200 and "تنظیمات ذخیره شد" in body, "settings saved from panel")

from bot.store import Store  # noqa: E402
store = Store(os.environ["BOT_DB"])
ok(store.setting("card_number") == "6037-9999", "setting persisted to sqlite")
ok(store.setting("wallet_reward_percent") == "7", "reward percent persisted")

status, body, _ = post("/bot/settings",
                       {"report_chat_id": "-100555", "site_url": "https://dxs.test",
                        "maintenance": "0", "loyalty_enabled": "1", "gift_enabled": "1"}, cookie)
ok(status == 200, "v1.5.0 settings accepted", status)
store = Store(os.environ["BOT_DB"])
ok(store.setting("report_chat_id") == "-100555", "report group persisted from the bot panel")
ok(store.setting("site_url") == "https://dxs.test", "site url persisted from the bot panel")
ok("گروه گزارشات" in body and "حالت تعمیرات" in body, "panel form shows the v1.5.0 fields")

status, body, _ = post("/bot/settings",
                       {"pexn_enabled": "1", "pexn_api_key": "px_panel_key", "pexn_sandbox": "1",
                        "pexn_callback_url": "https://shop.test/api/pay/pexn", "order_ttl_min": "40"},
                       cookie)
ok(status == 200, "v1.6.0 gateway settings accepted", status)
store = Store(os.environ["BOT_DB"])
ok(store.setting("pexn_enabled") == "1" and store.setting("pexn_api_key") == "px_panel_key",
   "PAYEXA key/enabled persisted from the panel")
ok(store.setting("pexn_sandbox") == "1" and store.setting("order_ttl_min") == "40",
   "sandbox + order TTL persisted")
ok("درگاه پی‌اکسا" in body or "پی‌اکسا" in body, "panel form shows the PAYEXA block")

status, body, _ = get("/bot/api/pexn/test", cookie)
data = json.loads(body)
ok(status == 200 and "ok" in data, "gateway test endpoint answers", body[:120])

status, body, _ = get("/bot/logs")
ok(status == 401, "logs endpoint requires auth")
status, body, _ = get("/bot/logs", cookie)
ok(status == 200, "logs endpoint returns text when authed")

status, body, _ = get("/bot/nope")
ok(status == 404, "unknown page → 404 page")
status, body, _ = post("/bot/api/action", {"act": "explode"}, cookie)
ok(status == 500 and "ok" in body, "invalid service action rejected politely")

httpd.shutdown()

print("\n" + "═" * 56)
print(f"  PASSED {len(passed)} / {len(passed) + len(failed)}")
if failed:
    print("  FAILURES:")
    for f in failed:
        print("   -", f)
    sys.exit(1)
print("  ALL PANEL TESTS PASSED ✅")
