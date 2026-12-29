"""Offline regression test for the DigitalXSh bot handlers (no network needed).

Run:  python3 tests/test_bot.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bot.app import BotApp  # noqa: E402
from bot.store import Store  # noqa: E402

TMP = tempfile.mkdtemp(prefix="dxsbot-")
passed = []
failed = []


def ok(cond, label, extra=""):
    if cond:
        passed.append(label)
        print("  ✔", label)
    else:
        failed.append(f"{label} {extra}")
        print("  ✘", label, extra)


class FakeApi:
    def __init__(self):
        self.calls = []
        self.member_status = "member"

    def _rec(self, method, **params):
        self.calls.append({"method": method, "params": params})
        return {"message_id": 1}

    def __getattr__(self, item):
        def fn(*a, **kw):
            return self._rec(item, **kw, _args=a)
        return fn

    # explicit wrappers used by the app
    def send_message(self, chat_id, text, keyboard=None, **kw):
        self.calls.append({"method": "sendMessage", "params": {"chat_id": chat_id, "text": text, "kb": keyboard}})
        return {"message_id": len(self.calls)}

    def answer_callback(self, cid, text="", alert=False):
        self.calls.append({"method": "answerCallbackQuery", "params": {"text": text}})
        return True

    def get_chat_member(self, chat_id, user_id):
        return {"status": self.member_status}

    def send_invoice_stars(self, chat_id, title, desc, payload, stars):
        self.calls.append({"method": "sendInvoice", "params": {"chat_id": chat_id, "payload": payload, "stars": stars}})
        return {"message_id": 9}

    def call(self, method, files=None, **params):
        self.calls.append({"method": method, "params": params})
        return True

    def last(self, method):
        for c in reversed(self.calls):
            if c["method"] == method:
                return c["params"]
        return None

    def texts(self):
        return [c["params"].get("text", "") for c in self.calls if c["method"] == "sendMessage"]


def msg(uid, text, **extra):
    m = {"message_id": 1, "from": {"id": uid, "first_name": "Tester", "username": "tester"}, "chat": {"id": uid}, "text": text}
    m.update(extra)
    return m


def cb(uid, data):
    return {"id": "cb1", "from": {"id": uid, "first_name": "Tester"}, "data": data,
            "message": {"message_id": 5, "chat": {"id": uid}}}


db = Store(os.path.join(TMP, "bot.db"))
api = FakeApi()
app = BotApp(api, db, {"bot_username": "dxs_test_bot"})
ADMIN = 777
USER = 555

print("\n── bootstrap ──")
db.set_setting("admins", str(ADMIN))
db.set_setting("card_number", "6037-0000-0000-0000")
db.set_setting("card_holder", "Test Holder")
db.set_setting("ton_address", "UQ_test_address")
ok(len(db.categories()) >= 4, "seed categories", len(db.categories()))
ok(len(db.products()) >= 7, "seed products", len(db.products()))

print("\n── user: /start → menu ──")
app.handle_update({"message": msg(USER, "/start")})
last = api.last("sendMessage")
ok(last is not None and ("ایکسش" in last["text"] or "DigitalXSh" in last["text"]), "welcome message sent")
ok(last["kb"] and len(last["kb"]["inline_keyboard"]) >= 4, "main menu keyboard has rows")
ok(db.user(USER) is not None, "user stored")

print("\n── user: shop → category → product ──")
app.handle_update({"callback_query": cb(USER, "shop")})
ok("فروشگاه" in api.texts()[-1], "shop screen")
cats = db.categories()
app.handle_update({"callback_query": cb(USER, f"cat:{cats[0]['id']}")})
ok(any("یک محصول را انتخاب" in t for t in api.texts()[-3:]), "products list")
pid = db.products(cats[0]["id"])[0]["id"]
app.handle_update({"callback_query": cb(USER, f"p:{pid}")})
ok("قیمت" in api.texts()[-1] or "Price" in api.texts()[-1], "product card shows price")

print("\n── user: qty → order → card payment ──")
app.handle_update({"callback_query": cb(USER, f"buy:{pid}")})
app.handle_update({"callback_query": cb(USER, f"qty:{pid}:2")})
app.handle_update({"callback_query": cb(USER, f"pm:{pid}:2")})
ok("روش پرداخت" in api.texts()[-1], "payment methods screen")
order = db.orders(user_id=USER)[0]
ok(order["qty"] == 2, "order quantity = 2", order["qty"])
app.handle_update({"callback_query": cb(USER, f"po:{order['id']}:card")})
ok("6037-0000-0000-0000" in api.texts()[-1], "card number shown")
ok(db.user(USER)["state"] == "pay:receipt", "state → pay:receipt")

print("\n── payment receipt (photo) ──")
app.handle_update({"message": {"message_id": 3, "from": {"id": USER, "first_name": "T"}, "chat": {"id": USER},
                               "photo": [{"file_id": "small"}, {"file_id": "big"}]}})
order = db.order(order["id"])
ok(order["status"] == "review", "order → review", order["status"])
ok(order["receipt"] == "big", "receipt stored")
ok(api.last("sendPhoto") or any(c["method"] == "sendPhoto" for c in api.calls), "admins got receipt photo")

print("\n── admin: panel, approve, user notification ──")
api.calls.clear()
app.handle_update({"message": msg(ADMIN, "/admin")})
ok("پنل مدیریت" in api.texts()[-1], "admin panel opens")
app.handle_update({"callback_query": cb(ADMIN, "adm:o:pending")})
ok(any("سفارش" in t for t in api.texts()[-3:]), "pending orders listed")
app.handle_update({"callback_query": cb(ADMIN, f"adm:ok:{order['id']}")})
appr = db.order(order["id"])
ok(appr["status"] == "approved", "order approved by admin")
ok(any("تأیید شد" in t for t in api.texts()), "user notified about approval")

print("\n── admin: stats / products / new product wizard ──")
app.handle_update({"callback_query": cb(ADMIN, "adm:stats")})
ok("آمار" in api.texts()[-1], "stats screen")
app.handle_update({"callback_query": cb(ADMIN, "adm:p:add")})
ok("نام محصول" in api.texts()[-1], "product wizard starts")
for value in ["محصول تستی", "🧪", "500000", "10", "99", "توضیح تست", "۱ دقیقه"]:
    app.handle_update({"message": msg(ADMIN, value)})
cats = db.categories()
app.handle_update({"callback_query": cb(ADMIN, f"adm:pnew:cat:{cats[0]['id']}")})
newp = db.one("SELECT * FROM products WHERE title_fa='محصول تستی'")
ok(newp is not None, "product created via wizard")
if newp:
    ok(newp["price_toman"] == 500000 and newp["stock"] == 99, "product fields stored",
       f'{newp["price_toman"]}/{newp["stock"]}')

print("\n── admin: category, coupon, settings ──")
app.handle_update({"callback_query": cb(ADMIN, "adm:c:add")})
app.handle_update({"message": msg(ADMIN, "دسته تستی")})
app.handle_update({"message": msg(ADMIN, "🧩")})
ok(db.one("SELECT * FROM categories WHERE title_fa='دسته تستی'") is not None, "category created")

app.handle_update({"callback_query": cb(ADMIN, "adm:cpn:add")})
app.handle_update({"message": msg(ADMIN, "off20")})
app.handle_update({"message": msg(ADMIN, "20")})
app.handle_update({"message": msg(ADMIN, "5")})
cp = db.coupon("OFF20")
ok(cp is not None and cp["percent"] == 20, "coupon created", cp["percent"] if cp else None)

app.handle_update({"callback_query": cb(ADMIN, "adm:set:card_number")})
app.handle_update({"message": msg(ADMIN, "6037-1111-2222-3333")})
ok(db.setting("card_number") == "6037-1111-2222-3333", "setting updated from admin")

print("\n── user: coupon flow on a fresh order ──")
prod = db.products()[0]
app.handle_update({"callback_query": cb(USER, f"pm:{prod['id']}:1")})
o2 = db.orders(user_id=USER)[0]
app.handle_update({"callback_query": cb(USER, f"cpn:{o2['id']}")})
app.handle_update({"message": msg(USER, "OFF20")})
o2b = db.order(o2["id"])
ok(o2b["discount"] > 0, "coupon discount applied", o2b["discount"])
ok(o2b["total"] < o2b["amount"], "total reduced", f'{o2b["total"]}<{o2b["amount"]}')

print("\n── user: tickets ──")
app.handle_update({"callback_query": cb(USER, "support")})
app.handle_update({"message": msg(USER, "سلام، کمک لازم دارم")})
ok(any("تیکت جدید" in t for t in api.texts()), "admin notified about ticket")
ticket = db.open_tickets()[0]
app.handle_update({"callback_query": cb(ADMIN, f"adm:t:reply:{ticket['id']}")})
app.handle_update({"message": msg(ADMIN, "سلام، در خدمتیم")})
ok(any("پاسخ پشتیبانی" in t for t in api.texts()), "ticket reply delivered to user")

print("\n── Telegram Stars payment ──")
api.calls.clear()
app.handle_update({"callback_query": cb(USER, f"pm:{db.products()[0]['id']}:1")})
o3 = db.orders(user_id=USER)[0]
app.handle_update({"callback_query": cb(USER, f"po:{o3['id']}:stars")})
ok(any(c["method"] == "sendInvoice" for c in api.calls), "stars invoice sent")
app.handle_update({"message": {"message_id": 4, "from": {"id": USER}, "chat": {"id": USER},
                               "successful_payment": {"invoice_payload": f"ord:{o3['id']}:{o3['code']}",
                                                      "total_amount": o3["stars"], "currency": "XTR"}}})
ok(db.order(o3["id"])["status"] == "approved", "stars payment approves order")

print("\n── forced join gate ──")
db.set_setting("force_join", "1")
db.set_setting("channel_id", "@dxs_test")
api.member_status = "left"
api.calls.clear()
app.handle_update({"message": msg(999, "/start")})
app.handle_update({"callback_query": cb(999, "shop")})
ok(any("عضو" in t for t in api.texts()), "join gate blocks with join prompt")
api.member_status = "member"
api.calls.clear()
app.handle_update({"callback_query": cb(999, "shop")})
ok(any("فروشگاه" in t for t in api.texts()), "gate opens after joining")
db.set_setting("force_join", "0")

print("\n── referral reward ──")
referrer = 888
db.touch_user({"id": referrer, "first_name": "Ref"})
db.touch_user({"id": 1111, "first_name": "New"}, referrer=referrer)
ord_new = db.create_order(code=db.new_code(), user_id=1111, product_id=prod["id"], title="x", qty=1,
                          amount=1_000_000, stars=0, total=1_000_000, method="card", status="approved")
app.reward_referrer(db.order(ord_new.id if hasattr(ord_new, "id") else ord_new))
ok(db.user(referrer)["wallet"] == 50_000, "referrer got 5% wallet reward", db.user(referrer)["wallet"])

print("\n── stats & export ──")
s = db.stats()
ok(s["users"] >= 4 and s["orders_all"] >= 4, "stats counters", str(s["orders_all"]))
ok("code,user_id" in db.export_orders_csv(), "CSV export header")

print("\n" + "═" * 56)
print(f"  PASSED {len(passed)} / {len(passed) + len(failed)}")
if failed:
    print("  FAILURES:")
    for f in failed:
        print("   -", f)
    sys.exit(1)
print("  ALL BOT TESTS PASSED ✅")
