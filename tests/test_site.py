"""Regression test for the v1.5.0 website ⇄ bot API (accounts, orders, admin).

Run:  python3 tests/test_site.py
Everything stays offline: the Telegram API is never called because no
`bot_token` is configured in the temporary config.
"""
import json
import re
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
wallet_total = int(cart2["orders"][0]["total"])
cash = wallet_total * int(db.setting("cashback_pct", "2")) // 100
ok(db.user(555)["wallet"] == 20_000_000 - wallet_total + cash,
   "wallet balance is deducted (auto cashback credited too)",
   (db.user(555)["wallet"], wallet_total, cash))
status, orders = call("/site/orders", {"token": bot_login["token"]})
ok(status == 200 and len(orders["orders"]) >= 1, "order history is listed", str(orders)[:200])
status, mail_orders = call("/site/orders", {"token": token})
ok(status == 200 and len(mail_orders["orders"]) >= 1, "e-mail accounts keep their own history")

print("\n── v1.7.0: AbanGateway auto-verify on the site ──")
import bot.site as site_mod  # noqa: E402


class FakeAbanSite:
    def __init__(self):
        self.created = []
        self.verifies = 0
        self.fail = None

    def create_toman(self, amount, order_id, callback, **kw):
        self.created.append({"amount": amount, "order_id": order_id, "callback": callback, **kw})
        return {"invoice_id": "inv_site_123", "payment_url": "https://abangateway.ir/pay/inv_site_123",
                "payable_rial": amount * 10 + 30, "payable_toman": amount + 3,
                "card_number": "6037991234567890", "card_holder": "Shop", "bank": "ملی"}

    def verify(self, invoice_id):
        from bot.aban import AbanError
        self.verifies += 1
        if self.fail:
            raise AbanError(self.fail, status=402)
        return {"verified": True, "invoice_id": invoice_id}

    def ping(self):
        return {"ok": True, "sandbox": True, "message": "کلید سالم است"}


fake_site = FakeAbanSite()
site_mod.aban_lib.client_from = lambda store, cfg=None: fake_site
db.set_setting("aban_enabled", "1")
db.set_setting("aban_api_key", "ag_test_site")
db.set_setting("aban_webhook_secret", "whsec_site")
db.set_setting("site_url", "https://shop.test")

status, cat2 = call("/site/catalog")
ok(status == 200 and cat2.get("gateways", {}).get("aban") is True, "catalog advertises the Aban gateway")

status, cart3 = call("/site/checkout", {"token": token, "items": [{"id": first["id"], "qty": 1}],
                                        "method": "aban"})
ok(status == 200 and cart3.get("aban") is True, "site checkout can create an Aban invoice", str(cart3)[:160])
ok(str(cart3.get("pay_url", "")).startswith("https://abangateway.ir/pay/"), "the buyer gets a payment URL")
ok(cart3.get("payable_toman") and cart3.get("card"), "exact payable amount + card returned")
pay_id = cart3["payment_id"]
stored = db.payment(pay_id)
ok(stored is not None and stored["status"] == "pending", "payment stored before redirect")
ok(stored["provider"] == "aban", "payment provider recorded as aban")
aban_order = db.order(cart3["orders"][0]["id"])
ok(aban_order["method"] == "aban", "site order tagged as aban")

status, cb1 = call("/site/aban/callback", {"payment_id": pay_id, "status": "paid"})
ok(status == 200 and cb1.get("state") == "paid" and cb1.get("delivered"), "callback verifies and delivers",
   str(cb1))
ok(db.order(aban_order["id"])["status"] == "approved", "order approved by the callback")
ok(db.payment(pay_id)["status"] == "paid", "payment marked paid")
status, cb2 = call("/site/aban/callback", {"payment_id": pay_id, "status": "paid"})
ok(status == 200 and cb2.get("duplicate") is True, "a repeated callback never double-delivers", str(cb2))
status, cb3 = call("/site/aban/callback", {"payment_id": "inv_missing000000"})
ok(status == 404, "unknown invoice ids are rejected")

import hashlib  # noqa: E402
import hmac  # noqa: E402
import json as _json  # noqa: E402

raw_body = _json.dumps({"event": "invoice.paid", "invoice_id": pay_id, "status": "paid"})
good_sig = hmac.new(b"whsec_site", raw_body.encode(), hashlib.sha256).hexdigest()
status, badsig = call("/site/aban/callback", {"payment_id": pay_id, "raw": raw_body, "signature": "0" * 64})
ok(status == 401 and badsig.get("error") == "bad_signature", "forged webhook signatures are refused", str(badsig))
status, goodsig = call("/site/aban/callback", {"payment_id": pay_id, "raw": raw_body, "signature": good_sig})
ok(status == 200, "a correctly signed webhook is accepted", str(goodsig))

db.set_setting("aban_enabled", "0")
status, cat3 = call("/site/catalog")
ok(cat3.get("gateways", {}).get("aban") is False, "turning the gateway off hides it from the site")
db.set_setting("aban_enabled", "1")

print("\n── v2.2.0: members/boosts retired, wallet card is the third service ──")
retired = [p for p in db.products(active_only=False) if int(p["requires_target"] or 0)]
ok(not retired, "no product needs a channel target any more", str(retired)[:120])
slugs = {c["slug"] for c in db.categories()}
ok(slugs == {"premium", "stars", "gramcard"}, "only premium, stars and gramcard remain", str(slugs))
wallet_card = [p for p in db.products(active_only=False) if "ولت" in (p["title_fa"] or "")][0]
ok(int(wallet_card["price_toman"]) == 37000, "wallet card price is 37,000 Toman")
status, wres = call("/site/checkout", {"token": token, "items": [{"id": wallet_card["id"], "qty": 1}],
                                       "method": "card", "terms": True, "phone": "09120000000"})
ok(wres.get("ok") is True, "wallet card checkout works", str(wres)[:140])
torder = db.order(wres["orders"][0]["id"])
ok(int(torder["amount"]) == 37000, "wallet card order total is exact", torder["amount"])

print("\n── v1.7.0: storefront feature endpoints ──")
status, track = call("/site/track?code=" + torder["code"])
ok(status == 200 and track["order"]["code"] == torder["code"], "order tracking endpoint works", str(track)[:120])
status, track_bad = call("/site/track?code=DX-NOPE99")
ok(status == 404, "unknown tracking codes return 404")
status, sv = call("/site/survey", {"order_id": aban_order["id"], "score": 5, "comment": "good"})
ok(status == 200 and sv.get("ok") is True, "survey can be submitted", str(sv)[:120])
status, sv2 = call("/site/survey", {"order_id": aban_order["id"], "score": 3})
ok(sv2.get("ok") is False, "survey cannot be submitted twice")
status, wl = call("/site/wishlist", {"token": token, "id": first["id"], "toggle": True})
ok(status == 404, "wishlist endpoint was removed in v2.0.0")
status, gift = call("/site/gift/redeem", {"token": token, "code": "GC-NOPE-NOPE"})
ok(status in (400, 401), "unknown gift cards are refused")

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
status, ab_test = call("/site/admin/aban", {"action": "test"}, headers=hdr)
ok(status in (200, 400), "site admin can test the gateway", str(ab_test))
db.set_setting("aban_enabled", "1")
status, sm2 = call("/site/admin/summary", headers=hdr)
ok(sm2.get("aban", {}).get("has_key") is True, "summary exposes the gateway state")
ok(isinstance(sm2.get("aban", {}).get("payments"), list), "summary lists the payments")
ok(sm2.get("features", {}).get("total") == 26, "summary lists the 26 kept features", str(sm2.get("features", {}).get("total")))
status, set_ab = call("/site/admin/setting", {"key": "aban_enabled", "value": "1"}, headers=hdr)
ok(status == 200, "gateway can be toggled from the site panel")

print("\n── v1.7.0: features API ──")
status, feats = call("/site/admin/features", headers=hdr)
ok(status == 200 and len(feats["features"]["items"]) == 26, "site admin reads the 26 features")
status, off = call("/site/admin/features", {"key": "survey", "value": "0"}, headers=hdr)
ok(status == 200 and off["features"]["survey"] is not None, "a feature can be switched off", str(off)[:80])
ok(db.setting("feat_survey") == "0", "feature toggle persisted")
call("/site/admin/features", {"key": "survey", "value": "1"}, headers=hdr)
status, tuned = call("/site/admin/features", {"tune": {"cashback_pct": "3", "golden_hour": "21-23"}}, headers=hdr)
ok(status == 200 and db.setting("cashback_pct") == "3", "feature tuning persists")
status, stats = call("/site/admin/feature-stats", headers=hdr)
ok(status == 200 and "survey" in stats and "audit" in stats, "feature stats endpoint works")
status, bk = call("/site/admin/backup", {}, headers=hdr)
ok(status == 200 and bk.get("ok") is True, "admin backup endpoint writes a snapshot", str(bk)[:80])


print("\n── v2.0.0 + v2.2.0: app config, quote and storefront capabilities ──")
status, app_cfg = call("/site/app/config")
ok(status == 200 and app_cfg["config"]["langs"] == ["fa", "en", "ar"],
   "app config exposes the three languages", str(app_cfg)[:100])
ok(len(app_cfg["config"]["flags"]) == 130, "app receives all 130 feature flags",
   len(app_cfg["config"]["flags"]))
ok(re.match(r"^\d+\.\d+\.", app_cfg["config"]["version"]), "app sees the running version")

status, pq = call("/site/product?id=" + str(first["id"]))
ok(status == 200 and pq["product"]["title_fa"] == first["title_fa"], "product endpoint returns the item",
   str(pq)[:100])
ok("total" in pq["quote"] and pq["quote"]["total"] > 0, "product endpoint embeds a live quote")
status, pq2 = call("/site/product?id=999999")
ok(status == 404, "unknown products return 404")

status, q3 = call("/site/quote", {"items": [{"id": first["id"], "qty": 5}], "method": "card"})
ok(status == 200 and q3["quote"]["discount"] > 0, "quote applies the tier discount", str(q3)[:120])
ok(q3["quote"]["total"] < q3["quote"]["subtotal"], "quote total is discounted")
status, q4 = call("/site/quote", {"items": []})
ok(status == 400 and q4["error"] == "bad_items", "empty quotes are rejected")

print("\n── v2.2.0: 30 specialised capabilities ──")
status, pal = call("/site/palette")
ok(status == 200 and any(i["type"] == "product" for i in pal["items"]), "command palette lists products")
ok(any(i["type"] == "page" for i in pal["items"]), "command palette lists pages")
status, off = call("/site/offline")
ok(status == 200 and off.get("checksum") and all("p" in p for p in off["products"]),
   "offline catalog carries prices and a checksum")
status, lock = call("/site/quote-lock", {"total": 37000})
ok(status == 200 and lock.get("token"), "price lock issues a token")
status, chk = call("/site/quote-check", {"token": lock["token"]})
ok(chk.get("valid") is True and chk["total"] == 37000, "price lock is valid and keeps the total")
status, chk2 = call("/site/quote-check", {"token": "nope"})
ok(status == 409 and chk2.get("valid") is False, "an unknown price lock is rejected")
status, inst = call("/site/installment", {"total": 5000000, "months": 3})
ok(status == 200 and len(inst["schedule"]) == 3 and inst["grand"] >= inst["total"],
   "installment plan has three parts and a fee", str(inst)[:120])
status, split = call("/site/split", {"total": 100000})
ok(status == 200 and split["gateway"] == 100000, "split payment without wallet credit goes to the gateway")
status, tl = call("/site/timeline", {"code": torder["code"]})
ok(status == 200 and isinstance(tl["timeline"], list) and tl["sla"]["level"] in ("ok", "warn", "late"),
   "order timeline returns events and an SLA badge", str(tl)[:120])
status, ro = call("/site/reorder", {"code": torder["code"]})
ok(ro.get("ok") is True and ro["id"] == wallet_card["id"], "reorder rebuilds the same cart line")
status, wr = call("/site/warranty", {"code": torder["code"], "note": "تست"})
ok(wr.get("ok") is True and wr["ref"].startswith("WR-"), "warranty claim gets a reference")
status, rf = call("/site/refund", {"code": torder["code"], "reason": "تست"})
ok(rf.get("ok") is True and rf["ref"].startswith("RF-"), "refund request gets a reference")
status, gn = call("/site/gift-note", {"code": torder["code"], "note": "تولدت مبارک"})
ok(status == 200 and "تولدت مبارک" in gn["text"], "gift card text includes the note")
status, mc = call("/site/support/macro", {"key": "welcome", "fields": {"name": "علی"}})
ok(status == 200 and "علی" in mc["text"], "support macro renders the buyer name")
status, mc2 = call("/site/support/macro", {"key": "nope"})
ok(status == 404, "unknown macros are a 404")

status, al = call("/site/price-alert", {"token": token, "id": first["id"]})
ok(status == 200 and al.get("watching") is True, "price alert can be enabled", str(al)[:100])
status, al2 = call("/site/price-alert", {"token": token, "id": first["id"]})
ok(al2.get("watching") is False, "price alert toggles off")
status, al3 = call("/site/price-alert", {"id": first["id"]})
ok(status == 401, "price alerts need a login")

status, f100 = call("/site/admin/features100", {}, headers=hdr)
ok(status == 200 and len(f100["features"]) == 130, "admin reads all 130 features",
   len(f100.get("features") or []))
ok(len(f100["groups"]) == len({f["group"] for f in f100["features"]}), "features are grouped")
status, tog = call("/site/admin/features100", {"key": "vat", "value": "1"}, headers=hdr)
ok(status == 200 and tog["summary"]["on"] >= 1, "feature toggles through the API")
status, bad_tog = call("/site/admin/features100", {"key": "nope", "value": "1"}, headers=hdr)
ok(status == 400, "unknown feature keys are rejected")
status, tune = call("/site/admin/features100", {"tune": {"min_order_toman": "0", "bundle_pct": "4"}}, headers=hdr)
ok(status == 200 and tune["changed"] == 2, "tuning values are saved", str(tune)[:100])

status, ops = call("/site/admin/ops", {}, headers=hdr)
ok(status == 200 and "health" in ops and "integrity" in ops, "ops dashboard reports health", str(ops)[:100])
ok(0 <= ops["health"]["score"] <= 100, "health score is in range")
status, integ = call("/site/admin/ops", {"action": "integrity"}, headers=hdr)
ok(integ["integrity"]["ok"] is True, "integrity check reports ok")
status, vac = call("/site/admin/ops", {"action": "vacuum"}, headers=hdr)
ok(status == 200 and vac["vacuum"]["ok"] is True, "vacuum runs from the admin API")
req = urllib.request.Request(BASE + "/site/admin/ops?action=export", method="GET")
for k2, v2 in hdr.items():
    req.add_header(k2, v2)
with urllib.request.urlopen(req, timeout=8) as resp:
    csv_body = resp.read().decode()
    ok(resp.status == 200 and csv_body.startswith("id,code,user_id"),
       "CSV export downloads real orders")

status, rem = call("/site/waitlist", {"token": token})
ok(status == 404, "removed list endpoints answer 404")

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
