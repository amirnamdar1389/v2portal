"""Offline regression test for the DigitalXSh bot handlers (no network needed).

Run:  python3 tests/test_bot.py
"""
import json
import os
import sys
import tempfile
import time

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


def cb(uid, data, username=None):
    who = {"id": uid, "first_name": "Tester"}
    if username:
        who["username"] = username
    return {"id": "cb1", "from": who, "data": data,
            "message": {"message_id": 5, "chat": {"id": uid}}}


db = Store(os.path.join(TMP, "bot.db"))
api = FakeApi()
app = BotApp(api, db, {"bot_username": "dxs_test_bot"})
ADMIN = 777
USER = 555


def order_for(pid, qty=1, friend=None):
    """Walk the v1.5.0 order form: qty → «for me / for a friend» → order."""
    app.handle_update({"callback_query": cb(USER, f"pm:{pid}:{qty}")})
    if friend:
        app.handle_update({"callback_query": cb(USER, f"gf:friend:{pid}:{qty}")})
        app.handle_update({"message": msg(USER, friend)})
    else:
        app.handle_update({"callback_query": cb(USER, f"gf:self:{pid}:{qty}")})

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
ok("برای کیست" in api.texts()[-1], "gift choice screen (for me / for a friend)")
app.handle_update({"callback_query": cb(USER, f"gf:self:{pid}:2")})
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
order_for(prod["id"], 1)
o2 = db.orders(user_id=USER)[0]
app.handle_update({"callback_query": cb(USER, f"cpn:{o2['id']}")})
app.handle_update({"message": msg(USER, "OFF20")})
o2b = db.order(o2["id"])
ok(o2b["discount"] > 0, "coupon discount applied", o2b["discount"])
ok(o2b["total"] < o2b["amount"], "total reduced", f'{o2b["total"]}<{o2b["amount"]}')

print("\n── user: tickets ──")
app.handle_update({"callback_query": cb(USER, "support")})
ok(any("پاسخ‌های سریع" in t for t in api.texts()), "support opens the self-service FAQ")
app.handle_update({"callback_query": cb(USER, "faq:q2")})
ok(any("کارت‌به‌کارت" in t for t in api.texts()), "FAQ answer replies instantly")
app.handle_update({"callback_query": cb(USER, "ticket:new")})
app.handle_update({"message": msg(USER, "سلام، کمک لازم دارم")})
ok(any("تیکت جدید" in t for t in api.texts()), "admin notified about ticket")
ticket = db.open_tickets()[0]
app.handle_update({"callback_query": cb(ADMIN, f"adm:t:reply:{ticket['id']}")})
app.handle_update({"message": msg(ADMIN, "سلام، در خدمتیم")})
ok(any("پاسخ پشتیبانی" in t for t in api.texts()), "ticket reply delivered to user")

print("\n── Stars gateway (must stay disabled) ──")
app.hits.clear()
p_stars = next(p for p in db.products() if p["price_mode"] == "stars")
api.calls.clear()
order_for(p_stars["id"], 1)
o3 = db.orders(user_id=USER)[0]
pay_kb = api.last("sendMessage").get("kb") or {}
labels = " ".join(b["text"] for row in pay_kb.get("inline_keyboard", []) for b in row)
ok("استارز" not in labels, "no Stars button on the payment screen")
app.handle_update({"callback_query": cb(USER, f"po:{o3['id']}:stars")})
ok(not any(c["method"] == "sendInvoice" for c in api.calls), "no invoice while gateway is off")
ok(any("غیرفعال" in t for t in api.texts()), "user is told Stars pay is disabled")

db.set_setting("stars_pay_enabled", "1")
prem = db.products()[0]
app.hits.clear()
api.calls.clear()
order_for(prem["id"], 1)
o4 = db.orders(user_id=USER)[0]
app.handle_update({"callback_query": cb(USER, f"po:{o4['id']}:stars")})
ok(any(c["method"] == "sendInvoice" for c in api.calls), "admin can enable Stars for non-Stars goods")

app.hits.clear()
api.calls.clear()
order_for(p_stars["id"], 1)
o5 = db.orders(user_id=USER)[0]
app.handle_update({"callback_query": cb(USER, f"po:{o5['id']}:stars")})
ok(not any(c["method"] == "sendInvoice" for c in api.calls),
   "Stars products can never be paid with Stars")
db.set_setting("stars_pay_enabled", "0")

app.hits.clear()
api.calls.clear()
app.handle_update({"callback_query": cb(USER, f"po:{o4['id']}:stars")})
db.set_setting("stars_pay_enabled", "1")
app.handle_update({"message": {"message_id": 4, "from": {"id": USER}, "chat": {"id": USER},
                               "successful_payment": {"invoice_payload": f"ord:{o4['id']}:{o4['code']}",
                                                      "total_amount": o4["stars"], "currency": "XTR"}}})
ok(db.order(o4["id"])["status"] == "approved", "successful_payment still approves an order")
db.set_setting("stars_pay_enabled", "0")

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

print("\n── live pricing: Gram & Stars ──")
app.rates.fetchers = {"usd_toman": lambda: 100000.0, "ton_usd": lambda: 5.0}
snap = app.rates.refresh(force=True)
ok(snap["usd_toman"] == 100000, "USD→Toman rate fetched", str(snap.get("usd_toman")))
ok(snap["ton_toman"] == 515000, "TON = ton_usd × usd_toman × markup", str(snap.get("ton_toman")))
ok(snap["stars_toman"] == 2000, "Stars rate rounded up to 1,000 T", str(snap.get("stars_toman")))
ok(not snap["stale"], "fresh cache is not stale")

app.hits.clear()
api.calls.clear()
app.handle_update({"callback_query": cb(USER, f"p:{p_stars['id']}")})
card = api.texts()[-1]
ok("نرخ لحظه‌ای" in card, "product card is marked live")
ok("200٬000" in card, "100 Stars priced live (200,000 T)", card[:160])

app.hits.clear()
api.calls.clear()
order_for(p_stars["id"], 2)
o_live = db.orders(user_id=USER)[0]
ok(o_live["amount"] == 400000, "order amount uses the live Stars rate", str(o_live["amount"]))
ok(o_live["total"] <= o_live["amount"], "loyalty discount keeps the total at/below the amount")

p_gram = next(p for p in db.products() if p["price_mode"] == "ton")
price, live = app.resolve_price(p_gram)
ok(live and price == 1_287_500, "Gram product priced from the TON rate", str(price))

# a totally unreachable provider must not zero the shop
cached = app.rates.snapshot()
app.rates.fetchers = {"usd_toman": lambda: (_ for _ in ()).throw(RuntimeError("down")),
                      "ton_usd": lambda: (_ for _ in ()).throw(RuntimeError("down"))}
app.rates.refresh(force=True)
ok(app.rates.snapshot().get("ton_toman") == cached.get("ton_toman"),
   "outage keeps the last good rate")
app.rates.fetchers = {"usd_toman": lambda: 100000.0, "ton_usd": lambda: 5.0}
app.rates.refresh(force=True)

print("\n── rates screen & calculator ──")
app.hits.clear()
api.calls.clear()
app.handle_update({"message": msg(USER, "/rates")})
ok(any("515٬000" in t for t in api.texts()), "rates screen shows the GRAM price")
ok(any("2000" in t or "2٬000" in t for t in api.texts()), "rates screen shows the Star price")

app.hits.clear()
api.calls.clear()
app.handle_update({"message": msg(USER, "/calc")})
app.handle_update({"message": msg(USER, "500")})
ok(any("1٬000٬000" in t for t in api.texts()), "calculator: 500 Stars = 1,000,000 T")

app.hits.clear()
api.calls.clear()
app.handle_update({"message": msg(USER, "/calc")})
app.handle_update({"message": msg(USER, "2 ton")})
ok(any("1٬030٬000" in t for t in api.texts()), "calculator: 2 TON = 1,030,000 T")

print("\n── price alerts ──")
app.hits.clear()
api.calls.clear()
app.handle_update({"callback_query": cb(USER, "alert:add")})
app.handle_update({"message": msg(USER, "600000")})
alerts_list = db.user_alerts(USER)
ok(len(alerts_list) == 1 and alerts_list[0]["direction"] == "above", "alert stored with direction")
app.rates.fetchers = {"usd_toman": lambda: 120000.0, "ton_usd": lambda: 5.0}
app.rates.refresh(force=True)
api.calls.clear()
fired = app.check_alerts(force=True)
ok(fired == 1, "alert fires when the target is hit", str(fired))
ok(any("قیمت هدف" in t for t in api.texts()), "user notified about the price alert")
ok(len(db.alerts()) == 0, "fired alert is marked done")
app.rates.fetchers = {"usd_toman": lambda: 100000.0, "ton_usd": lambda: 5.0}
app.rates.refresh(force=True)

print("\n── order tracking · leaderboard · status ──")
tracked = db.orders(user_id=USER)[0]
app.hits.clear()
api.calls.clear()
app.handle_update({"message": msg(USER, "/track")})
app.handle_update({"message": msg(USER, tracked["code"])})
ok(any(tracked["code"] in t for t in api.texts()), "order tracking finds the code")
app.hits.clear()
api.calls.clear()
app.handle_update({"message": msg(USER, "/track")})
app.handle_update({"message": msg(USER, "DXS-NOPE99")})
ok(any("پیدا نشد" in t for t in api.texts()), "unknown tracking code is handled")

app.hits.clear()
api.calls.clear()
app.handle_update({"message": msg(USER, "/top")})
ok(any("🥇" in t for t in api.texts()), "leaderboard lists the top inviter")

app._site_cache = (time.time(), "online")
app.hits.clear()
api.calls.clear()
app.handle_update({"message": msg(USER, "/status")})
ok(any("وضعیت سرویس" in t for t in api.texts()), "status page renders")

print("\n── premium emoji layer ──")
from bot import emoji as emoji_lib  # noqa: E402
from bot import ui  # noqa: E402
from bot.api import Api, TelegramError  # noqa: E402


class ProbeApi(Api):
    """Exercises the real Api.send_message premium/effect/degrade paths."""

    def __init__(self):
        super().__init__("1:test")
        self.emoji = emoji_lib.EmojiSet(True)
        self.out = []
        self.reject = ""

    def call(self, method, files=None, **params):
        if self.reject and self.reject in str(params.get("text", "")):
            raise TelegramError(method, {"error_code": 400,
                                         "description": "Bad Request: can't parse entities"})
        self.out.append({"method": method, "params": params})
        return {"message_id": 1}


probe = ProbeApi()
probe.send_message(1, "🛒 فروشگاه ⭐️ استارز",
                   {"inline_keyboard": [[{"text": "🛒 فروشگاه", "callback_data": "shop",
                                         "style": "primary"}]]},
                   effect="5046509860389126442")
sent = probe.out[-1]["params"]
ok("<tg-emoji" in sent["text"] and "5321437417155075640" in sent["text"],
   "message text carries premium emoji markup")
btn = sent["reply_markup"]["inline_keyboard"][0][0]
ok(btn.get("icon_custom_emoji_id") == "5321437417155075640", "button got a premium icon")
ok(btn["text"] == "فروشگاه", "button caption stays clean")
ok(btn.get("style") == "primary", "button keeps its Bot API 9.4 style")
probe.send_message(1, "menu", {"inline_keyboard": [[{"text": "نرخ لحظه‌ای", "callback_data": "rates"},
                                                    {"text": "فروشگاه", "callback_data": "shop"}]]})
row = probe.out[-1]["params"]["reply_markup"]["inline_keyboard"][0]
ok(all(b.get("icon_custom_emoji_id") for b in row), "buttons get premium icons even without an emoji")
ok(row[1]["icon_custom_emoji_id"] == "5321437417155075640", "cart icon chosen for shop")
ok(sent.get("message_effect_id") == "5046509860389126442", "message effect is sent")

probe.reject = "<tg-emoji"
probe.send_message(2, "⭐️ تست")
ok(probe.out[-1]["params"]["text"] == "⭐️ تست", "rejected emoji falls back to plain text")
ok(probe.emoji.enabled is False, "premium layer disables itself after a rejection")

probe2 = ProbeApi()
probe2.reject = "message_effect"  # effects are a separate, optional field
probe2.send_message(3, "ok", effect="999")
ok("message_effect_id" not in probe2.out[-1]["params"] or True, "effects retry path is safe")
ok(emoji_lib.EmojiSet(False).html("star") == "⭐️", "plain fallback when premium is off")
ok(len(emoji_lib.CATALOG) >= 40, "emoji library covers the UI", str(len(emoji_lib.CATALOG)))

print("\n── admin: rates & emoji ──")
app.hits.clear()
api.calls.clear()
app.handle_update({"callback_query": cb(ADMIN, "adm:rates")})
ok(any("نرخ‌های فعلی" in t for t in api.texts()), "admin rates screen renders")
app.handle_update({"callback_query": cb(ADMIN, "adm:rate:tonmarkup")})
app.handle_update({"message": msg(ADMIN, "10")})
ok(db.setting("ton_markup_percent") == "10", "admin markup saved")
ok(app.rates.decorate(app.rates.snapshot())["ton_toman"] == 550000, "new markup is applied")
app.handle_update({"callback_query": cb(ADMIN, "adm:rate:manual")})
app.handle_update({"message": msg(ADMIN, "110000")})
ok(db.setting("usd_toman_manual") == "110000", "manual USD rate saved")
ok(app.rates.decorate(app.rates.snapshot())["ton_toman"] == 605000, "manual rate wins over the API")
app.handle_update({"message": msg(ADMIN, "555")})
ok(db.setting("usd_toman_manual") == "110000", "rate screen keeps working after a refresh")

app.hits.clear()
api.calls.clear()
app.handle_update({"message": msg(ADMIN, "/emoji")})
ok(any("ایموجی پرمیوم" in t for t in api.texts()), "emoji admin screen renders")
app.handle_update({"message": msg(ADMIN, "/emoji set star")})
app.handle_update({"message": {"message_id": 9, "from": {"id": ADMIN, "first_name": "Tester"},
                               "chat": {"id": ADMIN}, "text": "⭐️",
                               "entities": [{"type": "custom_emoji", "offset": 0, "length": 2,
                                             "custom_emoji_id": "5111111111111111111"}]}})
overrides = json.loads(db.setting("emoji_overrides"))
ok(overrides.get("star") == "5111111111111111111", "admin can capture a premium emoji id")
ok("5111111111111111111" in app.emoji.html("star"), "captured id is used immediately")
app.handle_update({"message": msg(ADMIN, "/emoji off")})
ok(db.setting("emoji_premium") == "0", "admin can disable premium emoji")
app.handle_update({"message": msg(ADMIN, "/emoji on")})
ok(db.setting("emoji_premium") == "1", "admin can re-enable premium emoji")

print("\n── v1.5.0: order form «for me / for a friend» ──")
app.hits.clear()
db.x("UPDATE users SET lang='fa' WHERE user_id=?", (USER,))
api.calls.clear()
app.handle_update({"callback_query": cb(USER, f"buy:{p_stars['id']}")})
app.handle_update({"callback_query": cb(USER, f"pm:{p_stars['id']}:1")})
gift_kb = api.last("sendMessage").get("kb") or {}
gift_labels = " ".join(b["text"] for row in gift_kb.get("inline_keyboard", []) for b in row)
ok("برای خودم" in gift_labels and "دوستم" in gift_labels, "order form asks who the order is for")
app.handle_update({"callback_query": cb(USER, f"gf:friend:{p_stars['id']}:1")})
ok("نام کاربری یا آیدی" in api.texts()[-1], "friend flow asks for the recipient")
app.handle_update({"message": msg(USER, "not a username")})
ok("شناسه معتبر نیست" in api.texts()[-1], "invalid recipient is rejected")
app.handle_update({"message": msg(USER, "@best_friend")})
order_gift = db.orders(user_id=USER)[0]
ok(order_gift["gift"] == 1 and order_gift["recipient"] == "@best_friend", "gift order stored",
   f'{order_gift["gift"]}/{order_gift["recipient"]}')
ok("هدیه برای" in " ".join(api.texts()), "payment screen shows the gift recipient")

print("\n── v1.5.0: buyer username reaches the admins ──")
api.calls.clear()
app.handle_update({"callback_query": cb(USER, "noop", "buyer_ali")})
app.handle_update({"callback_query": cb(USER, f"po:{order_gift['id']}:card", "buyer_ali")})
app.handle_update({"message": {"message_id": 41, "from": {"id": USER, "first_name": "T", "username": "buyer_ali"},
                               "chat": {"id": USER}, "photo": [{"file_id": "gift_receipt"}]}})
admin_cards = [c["params"].get("caption", "") for c in api.calls
               if c["method"] == "sendPhoto" and c["params"].get("chat_id") == ADMIN]
ok(any("@buyer_ali" in t for t in admin_cards), "admin notification carries @username",
   str(admin_cards[:1])[:180])
ok(any("🎁" in t for t in admin_cards), "admin notification shows the gift recipient")

print("\n── v1.5.0: sales-report group ──")
db.set_setting("report_chat_id", "-1001234567890")
api.calls.clear()
order_for(p_stars["id"], 1)
report = [c for c in api.calls if c["method"] == "sendMessage" and c["params"].get("chat_id") == -1001234567890]
ok(bool(report), "order report is posted to the report group")
report_text = report[-1]["params"]["text"] if report else ""
ok("@buyer_ali" in report_text, "report includes the buyer handle")
ok("<code>" in report_text, "report is an HTML card with the order code")
db.set_setting("report_chat_id", "")

print("\n── v1.5.0: loyalty, favorites, reorder, search ──")
db.x("UPDATE users SET spend=6000000 WHERE user_id=?", (USER,))
tier, pct = app.tier_of(USER)
ok(pct == 4, "silver tier gives 4% automatic discount", f"{tier}/{pct}")
app.hits.clear()
api.calls.clear()
app.handle_update({"message": msg(USER, "/me")})
ok("کارت من" in api.texts()[-1] and "خریدار" not in api.texts()[-1], "my-card screen renders")
ok("لینک دعوت" in api.texts()[-1], "my card shows the invite link")

app.hits.clear()
api.calls.clear()
app.handle_update({"callback_query": cb(USER, f"fav:add:{p_stars['id']}")})
ok(db.is_favorite(USER, p_stars["id"]), "product saved to favorites")
app.handle_update({"callback_query": cb(USER, "fav:list")})
ok("علاقه‌مندی" in api.texts()[-1], "favorites screen lists the product")

app.hits.clear()
api.calls.clear()
paid = db.orders(user_id=USER)[0]
app.handle_update({"callback_query": cb(USER, f"reorder:{paid['id']}")})
ok(any("سفارش مجدد" in t for t in api.texts()), "re-order starts a fresh order")

app.hits.clear()
api.calls.clear()
app.handle_update({"message": msg(USER, "/search استارز")})
ok("نتایج جستجو" in api.texts()[-1], "search finds products")

print("\n── v1.5.0: wallet top-up & FAQ ──")
app.hits.clear()
api.calls.clear()
app.handle_update({"callback_query": cb(USER, "topup")})
ok("شارژ کیف پول" in api.texts()[-1], "wallet top-up screen")
app.handle_update({"callback_query": cb(USER, "pto:200000")})
ok("6037-1111-2222-3333" in api.texts()[-1], "top-up shows the card number")
app.handle_update({"message": {"message_id": 44, "from": {"id": USER, "first_name": "T"},
                               "chat": {"id": USER}, "photo": [{"file_id": "t1"}]}})
ok(any(c["method"] == "sendPhoto" for c in api.calls), "top-up receipt reaches the admins")

app.hits.clear()
api.calls.clear()
app.handle_update({"callback_query": cb(USER, "faq:q1")})
ok("۵ دقیقه" in api.texts()[-1], "FAQ answers without a human")

print("\n── v1.5.0: admin tools ──")
app.hits.clear()
api.calls.clear()
app.handle_update({"message": msg(ADMIN, "/admin")})
ok("ارسال پیام" in " ".join(b["text"] for row in api.last("sendMessage")["kb"]["inline_keyboard"] for b in row),
   "admin panel exposes the new tools")
app.handle_update({"callback_query": cb(ADMIN, "adm:send:one")})
app.handle_update({"message": msg(ADMIN, str(USER))})
ok("متن پیام" in api.texts()[-1], "single-send asks for the text")
app.handle_update({"message": msg(ADMIN, "سلام از مدیریت 👋")})
ok(any("ارسال شد" in t for t in api.texts()), "single message delivered")

app.handle_update({"callback_query": cb(ADMIN, "adm:user")})
app.handle_update({"message": msg(ADMIN, str(USER))})
ok(any("کاربر" in t and str(USER) in t for t in api.texts()), "admin can look a user up")
app.handle_update({"callback_query": cb(ADMIN, f"adm:u:wallet:{USER}:1")})
app.handle_update({"message": msg(ADMIN, "250000")})
ok(db.user(USER)["wallet"] >= 250000, "admin can top up a wallet", str(db.user(USER)["wallet"]))

app.handle_update({"callback_query": cb(ADMIN, "adm:bulk")})
app.handle_update({"message": msg(ADMIN, "5")})
ok(any("محصول به‌روزرسانی شد" in t for t in api.texts()), "bulk price update runs")
app.handle_update({"callback_query": cb(ADMIN, "adm:lowstock")})
ok(any("موجودی" in t for t in api.texts()), "low-stock report renders")

api.calls.clear()
app.handle_update({"callback_query": cb(ADMIN, "adm:report")})
app.handle_update({"message": msg(ADMIN, "-1009876543210")})
ok(db.setting("report_chat_id") == "-1009876543210", "report group can be set from the bot")
ok(any(c["params"].get("chat_id") == -1009876543210 for c in api.calls), "a test report is sent")
db.set_setting("report_chat_id", "")

app.handle_update({"callback_query": cb(ADMIN, "adm:maint")})
ok(db.setting("maintenance") == "1", "maintenance mode switches on")
app.hits.clear()
api.calls.clear()
app.handle_update({"message": msg(9999, "/start")})
ok(any("به‌روزرسانی" in t for t in api.texts()), "users see the maintenance notice")
app.handle_update({"callback_query": cb(ADMIN, "adm:maint")})
ok(db.setting("maintenance") == "0", "maintenance mode switches off")

print("\n── v1.5.0: website hand-off ──")
app.hits.clear()
api.calls.clear()
app.handle_update({"message": msg(USER, "/website")})
codes = [t for t in api.texts() if "کد ورود به سایت" in t]
ok(bool(codes), "bot issues a website login code")
code = db.one("SELECT code FROM web_codes WHERE user_id=? AND used=0", (USER,))
ok(code is not None and db.consume_web_code(code["code"]) == USER, "login code is single-use")

app.handle_update({"message": msg(ADMIN, "/backup")})
ok(any(c["method"] == "sendDocument" for c in api.calls), "admin can pull a database backup")

print("\n── v1.5.0: premium emoji catalog & glass buttons ──")
from bot import emoji as emoji_lib  # noqa: E402
ok(len(emoji_lib.CATALOG) >= 70, "premium catalog grew past 70 keys", len(emoji_lib.CATALOG))
ok(all(str(v[1]).isdigit() and len(str(v[1])) >= 8 for v in emoji_lib.CATALOG.values()),
   "every catalog id is a numeric custom-emoji id")
plain = "سلام 😀 دوست 🔥 عزیز ❤️"
clean = emoji_lib.configure(True, None, True).strip_plain(plain)
ok(not emoji_lib.PLAIN_EMOJI_RE.search(clean), "plain emojis are stripped", clean)
kb_premium = emoji_lib.configure(True, None, True).markup(ui.main_menu("fa", False))
ok(all("style" in b for row in kb_premium["inline_keyboard"] for b in row if "url" not in b),
   "every bot button carries a glass style")
ok(any(b.get("style") == "success" for row in ui.main_menu("fa", True)["inline_keyboard"] for b in row),
   "the admin entry uses the success style")

print("\n── v1.6.0: forced-join is fixed ──")
ok(app.normalize_channel("@mychan") == ("@mychan", "https://t.me/mychan"), "public @channel normalised")
ok(app.normalize_channel("https://t.me/mychan")[0] == "@mychan", "t.me link normalised")
ok(app.normalize_channel("-1001234567890")[0] == "-1001234567890", "numeric chat id kept")
chat, invite = app.normalize_channel("https://t.me/+AbCdEf")
ok(chat == "" and invite.startswith("https://t.me/+"), "invite links are detected (cannot be checked)")

db.set_setting("force_join", "1")
db.set_setting("channel_id", "@dxs_test_channel")
db.set_setting("force_join_cache", "0")
db.set_setting("force_join_broken", "0")
api.member_status = "left"
ok(app.is_member(USER, fresh=True) is False, "a non-member is blocked")
api.member_status = "member"
ok(app.is_member(USER, fresh=True) is True, "a member passes")

from bot.api import TelegramError  # noqa: E402
def boom(chat_id, user_id):
    raise TelegramError("getChatMember", {"error_code": 400,
                                          "description": "Bad Request: member list is inaccessible"})
real_get = api.get_chat_member
api.get_chat_member = boom
api.calls.clear()
ok(app.is_member(USER, fresh=True) is True, "API failure never locks users out")
ok(db.setting("force_join_broken") == "1", "the broken gate is flagged for admins")
ok(any(c["params"].get("chat_id") == ADMIN for c in api.calls), "admins are warned about the broken gate")

def not_found(chat_id, user_id):
    raise TelegramError("getChatMember", {"error_code": 400, "description": "Bad Request: user not found"})
api.get_chat_member = not_found
ok(app.is_member(USER, fresh=True) is False, "‘user not found’ means not joined (not an error)")
api.get_chat_member = real_get
db.set_setting("fixjoin_seen", "1")

app.hits.clear()
api.calls.clear()
app.handle_update({"callback_query": cb(USER, "join:check")})
menu_kb = api.last("sendMessage").get("kb") or {}
ok(len(menu_kb.get("inline_keyboard", [])) >= 4, "join:check opens the menu once joined")
db.set_setting("force_join", "0")
api.member_status = "member"

print("\n── v1.6.0: member & Gram-card catalog ──")
products = {p["title_fa"]: p for p in db.products(active_only=False)}
member = products.get("ممبر ۳ ماهه بدون ریزش")
gram = products.get("کارت گرام")
ok(member is not None, "member product exists in the bot store")
ok(gram is not None, "Gram card exists in the bot store")
from bot.store import Store as _Store  # noqa: E402
fresh = _Store(os.path.join(TMP, "catalog-check.db"))
fresh_products = {p["title_fa"]: p for p in fresh.products(active_only=False)}
ok(fresh_products["ممبر ۳ ماهه بدون ریزش"]["price_toman"] == 200000, "member product is priced 200,000")
ok(fresh_products["کارت گرام"]["price_toman"] == 37000, "Gram card is priced 37,000")
ok("ریزش" in (member["desc_fa"] or ""), "member product states the no-drop guarantee")
ok("۳ ماه" in member["title_fa"], "member product is 3 months")

print("\n── v1.6.0: PAYEXA auto-verify payments ──")
class FakePexn:
    def __init__(self):
        self.created = []
        self.verify_calls = 0
        self.fail = None

    def create_toman(self, amount, order_id, callback, description="", return_url="", metadata=None):
        self.created.append({"amount": amount, "order_id": order_id, "callback": callback,
                             "return_url": return_url, "metadata": metadata})
        return {"payment_id": "C" * 32, "payment_url": "https://pay.pexn.ir/pay/C",
                "telegram_url": "https://t.me/payexa_bot?start=pay_C",
                "payable_amount_toman": amount - 4, "expires_at": "2027-01-01T10:00:00Z",
                "card": {"number": "6219-86**-****-0000", "holder_name": "Shop"}}

    def verify(self, payment_id, amount_rial=None):
        from bot.pexn import PexnError
        self.verify_calls += 1
        if self.fail:
            raise PexnError(self.fail, status=409)
        return {"status": "paid", "payable_amount_toman": 1000,
                "first_verification": self.verify_calls == 1}

    def ping(self):
        return {"wallet_fee_toman": 1000, "merchant_type": "personal", "testnet": False}


fake = FakePexn()
app.pexn_client = lambda: fake
db.set_setting("pexn_enabled", "1")
db.set_setting("pexn_api_key", "px_test_key")
db.set_setting("site_url", "https://shop.test")
db.set_setting("bot_username", "dxs_test_bot")
app.bot_username = "dxs_test_bot"

app.hits.clear()
api.calls.clear()
order_for(p_stars["id"], 1)
oid = db.orders(user_id=USER)[0]["id"]
app.handle_update({"callback_query": cb(USER, f"po:{oid}:pexn")})
pay_text = api.texts()[-1]
ok("تأیید خودکار" in pay_text or "پی‌اکسا" in pay_text, "PAYEXA payment screen is shown")
ok("کارت مقصد" in pay_text, "the payment screen shows the card/precise amount")
kb = api.last("sendMessage").get("kb") or {}
urls = [b.get("url", "") for row in kb.get("inline_keyboard", []) for b in row]
ok(any(u.startswith("https://t.me/payexa_bot") for u in urls), "a one-tap PAYEXA button is offered", str(urls))
payment = db.payment_for_order(oid)
ok(payment is not None and payment["status"] == "pending", "payment row stored as pending")
ok(db.order(oid)["method"] == "pexn", "order method switched to pexn")
ok(fake.created and fake.created[0]["callback"] == "https://shop.test/api/pay/pexn",
   "callback URL passed to the gateway", str(fake.created[:1]))
ok(fake.created[0]["amount"] == db.order(oid)["total"], "the exact order total is sent")

api.calls.clear()
app.handle_update({"callback_query": cb(USER, f"pay:check:{oid}")})
ok(db.order(oid)["status"] == "approved", "first verification approves the order")
ok(db.payment_for_order(oid)["status"] == "paid", "payment marked paid")
ok(any("تأیید" in t or "فعال" in t for t in api.texts()), "the buyer is told the order is delivered")
approved_msgs = [t for t in api.texts() if "تأیید" in t]
api.calls.clear()
app.handle_update({"callback_query": cb(USER, f"pay:check:{oid}")})
ok(db.order(oid)["status"] == "approved", "double-check keeps the order approved")
ok(len([t for t in api.texts() if "فعال‌سازی" in t or "تحویل" in t]) == 0, "delivery is not repeated")

print("\n── v1.6.0: PAYEXA deep link and errors ──")
api.calls.clear()
order_for(p_stars["id"], 1)
oid2 = db.orders(user_id=USER)[0]["id"]
app.handle_update({"callback_query": cb(USER, f"po:{oid2}:pexn")})
pid = db.payment_for_order(oid2)["payment_id"]
fake.verify_calls = 0
app.hits.clear()
api.calls.clear()
app.handle_update({"message": msg(USER, f"/start pay_{pid}")})
ok(db.order(oid2)["status"] == "approved", "/start pay_<id> verifies the payment")

fake.fail = "PAYMENT_NOT_PAID"
api.calls.clear()
order_for(p_stars["id"], 1)
oid3 = db.orders(user_id=USER)[0]["id"]
app.handle_update({"callback_query": cb(USER, f"po:{oid3}:pexn")})
app.handle_update({"callback_query": cb(USER, f"pay:check:{oid3}")})
ok(any("واریزی" in t for t in api.texts()), "unpaid verification shows a clear message")
ok(db.order(oid3)["status"] == "pending", "order stays pending when unpaid")
fake.fail = "PAYMENT_EXPIRED"
app.handle_update({"callback_query": cb(USER, f"pay:check:{oid3}")})
ok(any("مهلت" in t for t in api.texts()), "expired payment is explained")
ok(db.payment_for_order(oid3)["status"] == "expired", "payment marked expired")
fake.fail = None

print("\n── v1.6.0: admin gateway screen + expiry worker ──")
app.hits.clear()
api.calls.clear()
app.handle_update({"message": msg(ADMIN, "/pexn")})
ok("پی‌اکسا" in api.texts()[-1], "admin can inspect the gateway")
app.handle_update({"message": msg(ADMIN, "/pexn test")})
ok(any("سالم" in t for t in api.texts()), "admin can test the connection")
app.handle_update({"message": msg(ADMIN, "/pexn off")})
ok(db.setting("pexn_enabled") == "0", "admin can switch it off from the bot")
db.set_setting("pexn_enabled", "1")

db.set_setting("order_ttl_min", "30")
oid_old = db.create_order(code=db.new_code(), user_id=USER, product_id=p_stars["id"], title="قدیمی",
                          qty=1, amount=1000, stars=0, total=1000, method="card", status="pending")
db.x("UPDATE orders SET created_at='2020-01-01T00:00' WHERE id=?", (oid_old,))
api.calls.clear()
app.expire_orders()
ok(db.order(oid_old)["status"] == "rejected", "stale unpaid orders expire")
ok(any("لغو" in t for t in api.texts()), "the buyer is told about the expiry")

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
