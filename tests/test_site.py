"""Regression test for the v1.5.0 website ⇄ bot API (accounts, orders, admin).

Run:  python3 tests/test_site.py
Everything stays offline: the Telegram API is never called because no
`bot_token` is configured in the temporary config.
"""
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

TMP = tempfile.mkdtemp(prefix="dxssite-")
os.environ["BOT_DATA_DIR"] = TMP
os.environ["BOT_CONFIG"] = os.path.join(TMP, "config.json")
os.environ["BOT_DB"] = os.path.join(TMP, "bot.db")

import bot.panel as panel  # noqa: E402
from bot import site as site_lib  # noqa: E402
from bot.store import Store  # noqa: E402

PORT = 3331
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
        self.sent = []

    def send_message(self, chat_id, text, keyboard=None, **kw):
        self.sent.append({"chat_id": chat_id, "text": text})
        return {"message_id": 1}


panel.Api = FakeApi


def call(path, payload=None, method=None, headers=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method or ("POST" if data else "GET"))
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            return resp.status, json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read().decode() or "{}")
        except Exception:  # noqa: BLE001
            return exc.code, {}


# ─────────────────────────────────────────────────────── boot the panel
cfg = {"bot_token": "", "admin_ids": [777], "password": "", "session_secret": "s3cr3t-site-test"}
salt, pw_hash = panel.hash_password("PanelPass!1")
cfg["password"] = pw_hash
cfg["salt"] = salt
with open(os.environ["BOT_CONFIG"], "w", encoding="utf-8") as fh:
    json.dump(cfg, fh)

HTTPD = panel.serve("127.0.0.1", PORT)
threading.Thread(target=HTTPD.serve_forever, daemon=True).start()
time.sleep(0.4)

db = Store(os.environ["BOT_DB"])
assert db.categories() and db.products(), "seed data must exist"

print("\n── health & catalog ──")
status, health = call("/site/health")
ok(status == 200 and health.get("ok"), "site health endpoint answers")
status, cat = call("/site/catalog")
ok(status == 200 and cat["categories"], "catalog is served to the website", str(status))
first = cat["categories"][0]["products"][0]
ok(first["price_label"] and first["title_fa"], "catalog items carry a formatted price")

print("\n── accounts: register / login / me ──")
status, reg = call("/site/register", {"email": "ali@example.com", "password": "12345678", "name": "علی"})
ok(status == 200 and reg.get("token"), "email+password signup works", str(reg))
token = reg["token"]
status, dup = call("/site/register", {"email": "ali@example.com", "password": "12345678"})
ok(status == 409 and dup.get("error") == "email_taken", "duplicate e-mail is refused")
status, weak = call("/site/register", {"email": "bob@example.com", "password": "123"})
ok(status == 400 and weak.get("error") == "weak_password", "short passwords are refused")
status, badm = call("/site/register", {"email": "not-an-email", "password": "12345678"})
ok(status == 400 and badm.get("error") == "bad_email", "invalid e-mail is refused")
status, login = call("/site/login", {"email": "ali@example.com", "password": "wrong-pass"})
ok(status == 401, "wrong password is rejected")
status, login = call("/site/login", {"email": "ALI@example.com", "password": "12345678"})
ok(status == 200 and login.get("token"), "login is case-insensitive on e-mail")
status, me = call("/site/me", {"token": token})
ok(status == 200 and me["account"]["email"] == "ali@example.com", "session resolves the account")
status, me2 = call("/site/me", {"token": "nope"})
ok(status == 401, "invalid session is rejected")

print("\n── checkout → real orders ──")
status, cart = call("/site/checkout", {"token": token, "items": [{"id": first["id"], "qty": 2}],
                                       "method": "card", "note": "site order"})
ok(status == 200 and cart.get("ok"), "checkout succeeds", str(cart))
ok(cart["orders"] and cart["total"] == first["price"] * 2, "total is computed server-side")
order = db.order(cart["orders"][0]["id"])
ok(order["source"] == "site", "order is tagged source='site'")
ok(order["status"] == "pending", "card orders wait for approval")
ok(len(db.events(order["id"])) >= 1, "order timeline event written")
status, empty = call("/site/checkout", {"token": token, "items": []})
ok(status == 400, "empty cart is refused")

print("\n── bot login code links the Telegram account ──")
db.x("INSERT OR REPLACE INTO users(user_id,username,first_name,lang,created_at,last_seen) "
     "VALUES(?,?,?,?,?,?)", (555, "ali_tg", "Ali", "fa", "2026-01-01", "2026-01-01"))
db.set_setting("card_number", "6037-1111-2222-3333")
code = db.issue_web_code(555, 600)
status, bot_login = call("/site/botcode", {"code": code})
ok(status == 200 and bot_login.get("token"), "bot code logs the user in", str(bot_login))
status, me3 = call("/site/me", {"token": bot_login["token"]})
ok(me3["account"]["telegram_id"] == 555, "account is linked to the Telegram id")
status, reuse = call("/site/botcode", {"code": code})
ok(status == 401, "login codes are single-use")
db.add_wallet(555, 20_000_000)
status, cart2 = call("/site/checkout", {"token": bot_login["token"],
                                        "items": [{"id": first["id"], "qty": 1}], "method": "wallet"})
ok(cart2.get("paid") is True, "wallet payment is instant", str(cart2))
ok(db.user(555)["wallet"] == 20_000_000 - first["price"], "wallet balance is deducted")
status, orders = call("/site/orders", {"token": bot_login["token"]})
ok(status == 200 and len(orders["orders"]) >= 1, "order history is listed", str(orders)[:200])
status, mail_orders = call("/site/orders", {"token": token})
ok(status == 200 and len(mail_orders["orders"]) >= 1, "e-mail accounts keep their own history")

print("\n── v1.6.0: PAYEXA auto-verify on the site ──")
import bot.site as site_mod  # noqa: E402


class FakePexnSite:
    def __init__(self):
        self.created = []
        self.verifies = 0

    def create_toman(self, amount, order_id, callback, description="", return_url="", metadata=None):
        self.created.append({"amount": amount, "order_id": order_id, "callback": callback})
        return {"payment_id": "S" * 32, "payment_url": "https://pay.pexn.ir/pay/site",
                "payable_amount_toman": amount - 5, "card": {"number": "6219-**", "holder_name": "Shop"}}

    def verify(self, payment_id, amount_rial=None):
        self.verifies += 1
        return {"status": "paid", "first_verification": self.verifies == 1}

    def ping(self):
        return {"wallet_fee_toman": 1000, "merchant_type": "admin", "testnet": False}


fake_site = FakePexnSite()
site_mod.pexn_lib.client_from = lambda store, cfg=None: fake_site
db.set_setting("pexn_enabled", "1")
db.set_setting("pexn_api_key", "px_site_key")
db.set_setting("site_url", "https://shop.test")

status, cat2 = call("/site/catalog")
ok(status == 200 and cat2.get("gateways", {}).get("pexn") is True, "catalog advertises the PAYEXA gateway")

status, cart3 = call("/site/checkout", {"token": token, "items": [{"id": first["id"], "qty": 1}],
                                        "method": "pexn"})
ok(status == 200 and cart3.get("pexn") is True, "site checkout can create a PAYEXA payment", str(cart3)[:160])
ok(cart3.get("pay_url") == "https://pay.pexn.ir/pay/site", "the buyer gets a payment URL")
pay_id = cart3["payment_id"]
stored = db.payment(pay_id)
ok(stored is not None and stored["status"] == "pending", "payment stored before redirect")
pexn_order = db.order(cart3["orders"][0]["id"])
ok(pexn_order["method"] == "pexn", "site order tagged as pexn")

status, cb1 = call("/site/pexn/callback", {"payment_id": pay_id, "status": "paid"})
ok(status == 200 and cb1.get("state") == "paid" and cb1.get("delivered"), "callback verifies and delivers",
   str(cb1))
ok(db.order(pexn_order["id"])["status"] == "approved", "order approved by the callback")
ok(db.payment(pay_id)["status"] == "paid", "payment marked paid")
status, cb2 = call("/site/pexn/callback", {"payment_id": pay_id, "status": "paid"})
ok(status == 200 and cb2.get("duplicate") is True, "a repeated callback never double-delivers", str(cb2))
status, cb3 = call("/site/pexn/callback", {"payment_id": "Z" * 32})
ok(status == 404, "unknown payment ids are rejected")

db.set_setting("pexn_enabled", "0")
status, cat3 = call("/site/catalog")
ok(cat3.get("gateways", {}).get("pexn") is False, "turning the gateway off hides it from the site")

print("\n── site admin panel API ──")
status, bad = call("/site/admin/login", {"password": "nope"})
ok(status == 401, "admin login rejects a wrong password")
status, adm = call("/site/admin/login", {"password": "PanelPass!1"})
ok(status == 200 and adm.get("session"), "admin login returns a signed session")
session = adm["session"]
hdr = {"X-DXS-Site-Admin": session}
status, denied = call("/site/admin/summary")
ok(status == 401, "admin endpoints need the session header")
status, summary = call("/site/admin/summary", headers=hdr)
ok(status == 200 and summary.get("stats", {}).get("orders_all", 0) >= 2, "summary returns live stats", str(summary)[:200])
ok(len(summary["accounts"]) >= 2, "web accounts are listed")
ok(len(summary["orders"]) >= 2, "orders are listed")

status, prod = call("/site/admin/product", {"id": first["id"], "price": 999000, "stock": 7,
                                            "active": 1}, headers=hdr)
ok(status == 200 and prod["product"]["price"] == 999000, "admin can re-price a product")
status, ordr = call("/site/admin/order", {"id": order["id"], "status": "approved"}, headers=hdr)
ok(status == 200 and db.order(order["id"])["status"] == "approved", "admin can approve an order")
status, cpn = call("/site/admin/coupon", {"code": "SITE10", "percent": 10, "uses": 5}, headers=hdr)
ok(status == 200 and cpn["coupon"]["code"] == "SITE10", "admin can create a coupon")
status, st = call("/site/admin/setting", {"key": "report_chat_id", "value": "-100999"}, headers=hdr)
ok(status == 200 and db.setting("report_chat_id") == "-100999", "admin can set the report group")
status, notallowed = call("/site/admin/setting", {"key": "bot_token", "value": "x"}, headers=hdr)
ok(status == 400, "settings are whitelisted")
status, users = call("/site/admin/users?q=555", headers=hdr)
ok(status == 200 and users["users"] and users["users"][0]["user_id"] == 555, "admin user lookup works")
status, wallet = call("/site/admin/wallet", {"user_id": 555, "delta": 100000}, headers=hdr)
ok(status == 200 and wallet["wallet"] == db.user(555)["wallet"], "admin wallet adjust works")
status, bc = call("/site/admin/broadcast", {"text": "سلام"}, headers=hdr)
ok(status == 503 and bc.get("error") == "bot_offline", "broadcast reports a missing bot token")
status, px_test = call("/site/admin/pexn", {"action": "test"}, headers=hdr)
ok(status == 200 and px_test.get("ok") is True, "site admin can test the gateway", str(px_test))
db.set_setting("pexn_enabled", "1")
status, sm2 = call("/site/admin/summary", headers=hdr)
ok(sm2.get("pexn", {}).get("has_key") is True, "summary exposes the gateway state")
ok(isinstance(sm2.get("pexn", {}).get("payments"), list), "summary lists the payments")
status, set_px = call("/site/admin/setting", {"key": "pexn_enabled", "value": "1"}, headers=hdr)
ok(status == 200, "gateway can be toggled from the site panel")

status, logout = call("/site/logout", {"token": token})
ok(status == 200 and db.web_session(token) is None, "logout invalidates the session")

print("\n" + "═" * 56)
if failed:
    print(f"  PASSED {len(passed)} / {len(passed) + len(failed)}")
    print("  FAILURES:")
    for f in failed:
        print("   -", f)
    sys.exit(1)
print(f"  PASSED {len(passed)} / {len(passed)}")
print("  ALL SITE TESTS PASSED ✅")
