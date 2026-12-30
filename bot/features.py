"""۳۰ امکان اختصاصی فروشگاه — موتور مشترک ربات، سایت و پنل (v1.7.0).

هر امکان یک کلید `feat_<key>` در جدول settings دارد و از پنل ربات/سایت خاموش و روشن می‌شود.
همهٔ توابع فقط به `Store` (sqlite) نیاز دارند تا در تست‌ها بدون شبکه قابل استفاده باشند.
"""
from __future__ import annotations

import hmac
import os
import random
import secrets
import shutil
import string
import time
from typing import Any, Iterable

# ── فهرست رسمی ۳۰ امکان ────────────────────────────────────────────────────
FEATURES: list[dict[str, Any]] = [
    # فروش و قیمت‌گذاری
    {"key": "qty_tiers", "n": 1, "group": "فروش", "title": "تخفیف پلکانی تعداد",
     "desc": "خرید ۳/۵/۱۰ عدد به بالا درصد تخفیف خودکار می‌گیرد.", "default": 1},
    {"key": "loyalty", "n": 2, "group": "فروش", "title": "سطح‌بندی مشتری (برنز/نقره/طلا)",
     "desc": "بر اساس مجموع خرید، تخفیف دائمی خودکار روی همهٔ سفارش‌ها.", "default": 1},
    {"key": "golden_hour", "n": 3, "group": "فروش", "title": "ساعت طلایی",
     "desc": "یک بازهٔ ساعتی (پیش‌فرض ۲۲ تا ۲۳) با تخفیف ویژه برای تحریک فروش.", "default": 1},
    {"key": "first_order", "n": 4, "group": "فروش", "title": "تخفیف اولین خرید",
     "desc": "خریدار تازه در سفارش اول تخفیف می‌گیرد تا دوباره برگردد.", "default": 1},
    {"key": "cashback", "n": 5, "group": "فروش", "title": "بازگشت نقدی به کیف پول",
     "desc": "درصدی از هر سفارش تأییدشده به کیف پول خریدار برمی‌گردد.", "default": 1},
    {"key": "wallet_bonus", "n": 6, "group": "فروش", "title": "پاداش شارژ کیف پول",
     "desc": "شارژ بیش از حد مشخص، پاداش پلکانی روی موجودی می‌گیرد.", "default": 1},
    # کدها و هدیه
    {"key": "coupon_bulk", "n": 7, "group": "بازاریابی", "title": "ساخت انبوه کوپن یک‌بارمصرف",
     "desc": "با یک دستور، ده‌ها کد تخفیف یک‌بارمصرف با درصد دلخواه ساخته می‌شود.", "default": 1},
    {"key": "gift_cards", "n": 8, "group": "بازاریابی", "title": "کارت هدیه",
     "desc": "کد شارژ کیف پول قابل ساخت و هدیه دادن؛ هر کد یک‌بار مصرف می‌شود.", "default": 1},
    {"key": "gift_purchase", "n": 9, "group": "بازاریابی", "title": "خرید هدیه برای دیگران",
     "desc": "سفارش به نام خریدار ثبت و با کد تحویل به دوستش داده می‌شود.", "default": 1},
    {"key": "referral_pro", "n": 10, "group": "بازاریابی", "title": "پورسانت دو سطحی",
     "desc": "پاداش دعوت مستقیم + پورسانت نیم‌درصدی از زیرمجموعهٔ سطح دوم.", "default": 1},
    # سفارش
    {"key": "order_track", "n": 11, "group": "سفارش", "title": "پیگیری سفارش با کد",
     "desc": "خریدار با کد سفارش، وضعیت لحظه‌ای و مراحل تحویل را می‌بیند.", "default": 1},
    {"key": "status_push", "n": 12, "group": "سفارش", "title": "اعلان لحظه‌ای وضعیت",
     "desc": "هر تغییر وضعیت سفارش فوراً به خریدار و گزارش گروه ادمین می‌رود.", "default": 1},
    {"key": "resend_delivery", "n": 13, "group": "سفارش", "title": "ارسال مجدد تحویل",
     "desc": "خریدار می‌تواند بستهٔ تحویل سفارش تأییدشده را دوباره دریافت کند.", "default": 1},
    {"key": "refund_request", "n": 14, "group": "سفارش", "title": "درخواست مرجوعی",
     "desc": "دکمهٔ مرجوعی در کارت سفارش، با تأیید ادمین و بازگشت وجه به کیف پول.", "default": 1},
    {"key": "split_delivery", "n": 15, "group": "سفارش", "title": "تحویل مرحله‌ای",
     "desc": "سفارش‌های سنگین در چند بسته تحویل و پیشرفت هر مرحله ثبت می‌شود.", "default": 1},
    {"key": "priority_queue", "n": 16, "group": "سفارش", "title": "صف اولویت‌دار",
     "desc": "سفارش مشتریان طلایی و کیف‌پولی در صف ادمین جلو می‌افتد.", "default": 1},
    # پشتیبانی
    {"key": "tickets", "n": 17, "group": "پشتیبانی", "title": "سیستم تیکت",
     "desc": "تیکت درون ربات و سایت با شمارهٔ پیگیری و پاسخ ادمین.", "default": 1},
    {"key": "survey", "n": 18, "group": "پشتیبانی", "title": "نظرسنجی رضایت",
     "desc": "بعد از تحویل، امتیاز ۱ تا ۵ گرفته و میانگین در پنل نشان داده می‌شود.", "default": 1},
    {"key": "waitlist", "n": 19, "group": "پشتیبانی", "title": "لیست انتظار موجودی",
     "desc": "محصول ناموجود را دنبال می‌کند و با شارژ موجودی خبر می‌دهد.", "default": 1},
    {"key": "stock_alert", "n": 20, "group": "پشتیبانی", "title": "هشدار موجودی کم",
     "desc": "وقتی موجودی به آستانه برسد، ادمین در همان لحظه خبردار می‌شود.", "default": 1},
    {"key": "daily_digest", "n": 21, "group": "پشتیبانی", "title": "گزارش روزانه خودکار",
     "desc": "خلاصهٔ فروش روز در ساعت مشخص برای ادمین‌ها ارسال می‌شود.", "default": 1},
    # امنیت
    {"key": "rate_limit", "n": 22, "group": "امنیت", "title": "ضد اسپم و محدودیت نرخ",
     "desc": "از کلیک و پیام پشت‌سرهم جلوگیری می‌کند تا ربات و درگاه اذیت نشوند.", "default": 1},
    {"key": "blacklist", "n": 23, "group": "امنیت", "title": "لیست سیاه کاربران",
     "desc": "مسدودسازی فوری کاربر مزاحم با یک دستور، بدون حذف داده‌ها.", "default": 1},
    {"key": "audit_log", "n": 24, "group": "امنیت", "title": "لاگ کامل عملیات ادمین",
     "desc": "هر تأیید، رد، تغییر قیمت و تنظیم با نام و زمان ثبت می‌شود.", "default": 1},
    {"key": "fraud_guard", "n": 25, "group": "امنیت", "title": "سقف خرید روزانه",
     "desc": "از سفارش‌های انبوه و مشکوک یک کاربر در یک روز جلوگیری می‌کند.", "default": 1},
    {"key": "backup_restore", "n": 26, "group": "امنیت", "title": "پشتیبان نسخه‌دار",
     "desc": "از دیتابیس نسخهٔ زمان‌دار نگه می‌دارد و آخرین نسخه‌ها را فهرست می‌کند.", "default": 1},
    # تجربه کاربر
    {"key": "wishlist", "n": 27, "group": "تجربه", "title": "علاقه‌مندی‌ها",
     "desc": "خریدار محصول را ذخیره می‌کند و از تخفیف/موجودی آن باخبر می‌شود.", "default": 1},
    {"key": "quick_buy", "n": 28, "group": "تجربه", "title": "خرید سریع",
     "desc": "خرید با یک خط: «/buy کد تعداد» بدون گشتن در منو.", "default": 1},
    {"key": "search", "n": 29, "group": "تجربه", "title": "جستجوی هوشمند محصول",
     "desc": "جستجو در عنوان و توضیح محصولات با رتبه‌بندی در ربات و سایت.", "default": 1},
    {"key": "member_guard", "n": 30, "group": "تجربه", "title": "رصد ریزش ممبر",
     "desc": "تاریخ پایان ممبر هر خریدار ثبت و قبل از اتمام یادآوری می‌شود.", "default": 1},
]

BY_KEY = {f["key"]: f for f in FEATURES}


# ── پایه‌ها ────────────────────────────────────────────────────────────────
def _s(db, key: str, default: str = "") -> str:
    return db.setting(key, default) or default


def _n(db, key: str, default: int = 0) -> int:
    try:
        return int(_s(db, key, str(default)) or default)
    except (TypeError, ValueError):
        return default


def enabled(db, key: str) -> bool:
    if key not in BY_KEY:
        return False
    return _s(db, f"feat_{key}", str(BY_KEY[key]["default"])) == "1"


def listing(db, only_on: bool = False) -> list[dict[str, Any]]:
    out = []
    for f in FEATURES:
        row = dict(f)
        row["enabled"] = enabled(db, f["key"])
        if only_on and not row["enabled"]:
            continue
        out.append(row)
    return out


def set_feature(db, key: str, on: bool) -> bool:
    if key not in BY_KEY:
        return False
    db.set_setting(f"feat_{key}", "1" if on else "0")
    return True


def apply_many(db, values: dict[str, bool]) -> int:
    changed = 0
    for key, on in (values or {}).items():
        if set_feature(db, key, bool(on)):
            changed += 1
    return changed


def enabled_count(db) -> tuple[int, int]:
    on = sum(1 for f in FEATURES if enabled(db, f["key"]))
    return on, len(FEATURES)


# ── ۱ تا ۶: قیمت‌گذاری ───────────────────────────────────────────────────
def _rules(db, key: str, fallback: str) -> list[tuple[int, int]]:
    raw = _s(db, key, fallback) or fallback
    out = []
    for part in raw.split(","):
        if ":" in part:
            a, b = part.split(":", 1)
            try:
                out.append((int(a), int(b)))
            except ValueError:
                continue
    return sorted(out)


def loyalty_level(spend: int) -> tuple[str, str, int]:
    """(کلید، عنوان، درصد) — آستانه‌ها با رشد فروشگاه قابل تغییرند ولی پیش‌فرض ثابت است."""
    if spend >= 20_000_000:
        return "gold", "🥇 طلایی", 7
    if spend >= 5_000_000:
        return "silver", "🥈 نقره‌ای", 4
    if spend >= 1_000_000:
        return "bronze", "🥉 برنزی", 2
    return "basic", "🌱 تازه‌کار", 0


def loyalty_of(db, uid: int) -> tuple[str, str, int]:
    row = db.user(uid) if uid else None
    return loyalty_level(int(row["spend"] or 0) if row else 0)


def is_first_order(db, uid: int) -> bool:
    if not uid:
        return False
    row = db.one("SELECT COUNT(*) AS c FROM orders WHERE user_id=? AND status='approved'", (uid,))
    return int(row["c"] if row else 0) == 0


def golden_hour_active(db, ts: float | None = None) -> bool:
    raw = _s(db, "golden_hour", "22-23")
    try:
        start, end = [int(x) for x in raw.split("-", 1)]
    except ValueError:
        return False
    hour = time.localtime(ts or time.time()).tm_hour
    if start <= end:
        return start <= hour < end
    return hour >= start or hour < end  # بازهٔ شب‌گذر


def price_breakdown(db, uid: int, subtotal: int, qty: int = 1) -> dict[str, Any]:
    """تخفیف‌های خودکار فعال را روی هم می‌گذارد (سقف ۴۵٪)."""
    lines: list[tuple[str, int]] = []
    subtotal = max(0, int(subtotal))
    if enabled(db, "qty_tiers") and qty > 1:
        best = 0
        for need, pct in _rules(db, "qty_tier_rules", "3:2,5:4,10:7"):
            if qty >= need:
                best = max(best, pct)
        if best:
            lines.append((f"تخفیف تعداد ({qty} عدد)", best))
    if enabled(db, "loyalty"):
        key, title, pct = loyalty_of(db, uid)
        if pct:
            lines.append((f"سطح {title}", pct))
    if enabled(db, "golden_hour") and golden_hour_active(db):
        lines.append(("ساعت طلایی", _n(db, "golden_hour_pct", 5)))
    if enabled(db, "first_order") and is_first_order(db, uid):
        lines.append(("تخفیف اولین خرید", _n(db, "first_order_pct", 5)))
    total_pct = min(45, sum(p for _, p in lines))
    return {
        "pct": total_pct,
        "discount": int(subtotal * total_pct / 100),
        "lines": [{"title": t, "pct": p} for t, p in lines],
    }


def price_rules_text(db) -> str:
    out = []
    if enabled(db, "qty_tiers"):
        out.append("تعداد: " + "، ".join(f"{n}+ → {p}٪" for n, p in _rules(db, "qty_tier_rules", "3:2,5:4,10:7")))
    if enabled(db, "golden_hour"):
        out.append(f"ساعت طلایی {_s(db, 'golden_hour', '22-23')} → {_n(db, 'golden_hour_pct', 5)}٪")
    if enabled(db, "first_order"):
        out.append(f"اولین خرید → {_n(db, 'first_order_pct', 5)}٪")
    if enabled(db, "loyalty"):
        out.append("سطح‌ها: ۱م/۵م/۲۰م تومان → ۲/۴/۷٪")
    return "\n".join(out) or "—"


def cashback_amount(db, total: int) -> int:
    if not enabled(db, "cashback"):
        return 0
    pct = _n(db, "cashback_pct", 2)
    return int(max(0, total) * pct / 100)


def wallet_bonus(db, amount: int) -> tuple[int, int]:
    """(پاداش تومان، درصد) برای شارژ کیف پول."""
    if not enabled(db, "wallet_bonus") or amount <= 0:
        return 0, 0
    pct = 0
    for need, p in _rules(db, "wallet_bonus_rules", "500000:3,1000000:6"):
        if amount >= need:
            pct = max(pct, p)
    return int(amount * pct / 100), pct


# ── ۱۰: پورسانت دو سطحی ───────────────────────────────────────────────────
def referral_chain(db, uid: int) -> list[int]:
    chain: list[int] = []
    row = db.user(uid) if uid else None
    ref = int(row["referrer"] or 0) if row else 0
    if ref:
        chain.append(ref)
        if enabled(db, "referral_pro"):
            second = db.user(ref)
            if second and second["referrer"]:
                chain.append(int(second["referrer"]))
    return [x for x in chain if x and x != uid]


def referral_rewards(db, order, percent: int | None = None) -> list[dict[str, Any]]:
    """پاداش سطح ۱ (درصد کامل) و سطح ۲ (نصف درصد) — فقط سفارش اول خریدار."""
    user = db.user(order["user_id"])
    if not user or not user["referrer"]:
        return []
    if int(user["orders_count"] or 0) > 1:
        return []
    base = percent if percent is not None else _n(db, "wallet_reward_percent", 5)
    out = []
    for idx, uid in enumerate(referral_chain(db, order["user_id"])):
        pct = base if idx == 0 else max(1, base // 2)
        amount = int(int(order["total"] or 0) * pct / 100)
        if amount > 0:
            out.append({"user_id": uid, "amount": amount, "level": idx + 1, "pct": pct})
    return out


# ── ۷ و ۸: کوپن انبوه و کارت هدیه ─────────────────────────────────────────
def _code(prefix: str, parts: int = 2, size: int = 4) -> str:
    alphabet = string.ascii_uppercase + string.digits
    body = "-".join("".join(random.choice(alphabet) for _ in range(size)) for _ in range(parts))
    return f"{prefix}-{body}"


def bulk_coupons(db, count: int, percent: int) -> list[str]:
    if not enabled(db, "coupon_bulk"):
        return []
    count = max(1, min(200, int(count)))
    percent = max(1, min(90, int(percent)))
    made = []
    for _ in range(count):
        code = _code("DX", 2, 4)
        try:
            db.add_coupon(code, percent, max_uses=1)
        except Exception:  # noqa: BLE001
            continue
        made.append(code)
    return made


def gift_new(db, amount: int, created_by: int = 0) -> str | None:
    if not enabled(db, "gift_cards"):
        return None
    amount = int(amount)
    if amount <= 0:
        return None
    for _ in range(5):
        code = _code("GC", 3, 4)
        if not db.one("SELECT 1 FROM gift_cards WHERE code=?", (code,)):
            db.x("INSERT INTO gift_cards(code,amount,created_by,created_at) VALUES(?,?,?,?)",
                 (code, amount, created_by, _now()))
            return code
    return None


def gift_redeem(db, code: str, uid: int) -> tuple[bool, int, str]:
    if not enabled(db, "gift_cards"):
        return False, 0, "کارت هدیه در این فروشگاه فعال نیست."
    code = (code or "").strip().upper()
    row = db.one("SELECT * FROM gift_cards WHERE code=?", (code,))
    if not row:
        return False, 0, "کد کارت هدیه پیدا نشد."
    if row["used_by"]:
        return False, 0, "این کارت هدیه قبلاً استفاده شده است."
    db.x("UPDATE gift_cards SET used_by=?, used_at=? WHERE code=? AND used_by IS NULL",
         (uid, _now(), code))
    db.add_wallet(uid, int(row["amount"]))
    return True, int(row["amount"]), "به کیف پول اضافه شد."


def gift_cards(db, limit: int = 20) -> list[Any]:
    return db.q("SELECT * FROM gift_cards ORDER BY created_at DESC LIMIT ?", (limit,))


# ── ۹: خرید هدیه ──────────────────────────────────────────────────────────
def gift_claim(db, code: str, uid: int) -> tuple[bool, Any]:
    if not enabled(db, "gift_purchase"):
        return False, "خرید هدیه فعال نیست."
    order = db.order_by_code((code or "").strip().upper())
    if not order or not order["gift"]:
        return False, "کد هدیه معتبر نیست."
    if order["status"] != "approved":
        return False, "این هدیه هنوز تأیید نشده است."
    if int(order["user_id"]) == uid:
        return False, "این هدیه متعلق به خود شماست."
    db.x("UPDATE orders SET recipient=?, updated_at=? WHERE id=?", (str(uid), _now(), order["id"]))
    return True, db.order(order["id"])


# ── ۱۱: پیگیری ────────────────────────────────────────────────────────────
STATUS_FA = {
    "pending": "در انتظار پرداخت", "review": "در حال بررسی", "approved": "تأیید و تحویل",
    "rejected": "رد شده", "refund": "درخواست مرجوعی", "canceled": "لغو شده",
}


def track_summary(db, code: str, uid: int | None = None) -> dict[str, Any] | None:
    order = db.order_by_code((code or "").strip().upper())
    if not order:
        return None
    if uid is not None and int(order["user_id"]) != int(uid):
        return None
    events = db.events(order["id"])
    return {
        "code": order["code"], "status": order["status"],
        "status_fa": STATUS_FA.get(order["status"], order["status"]),
        "title": order["title"], "qty": order["qty"], "total": order["total"],
        "created_at": order["created_at"],
        "parts": int(order["parts"] or 1), "parts_done": int(order["parts_done"] or 0),
        "timeline": [{"status": e["status"], "note": e["note"] or "",
                      "at": e["created_at"]} for e in events],
    }


def track_text(db, code: str, uid: int | None = None) -> str:
    data = track_summary(db, code, uid)
    if not data:
        return "سفارشی با این کد پیدا نشد."
    lines = [f"🧾 سفارش {data['code']}",
             f"وضعیت: {data['status_fa']}",
             f"محصول: {data['title']} × {data['qty']}",
             f"مبلغ: {int(data['total']):,} تومان"]
    if data["parts"] > 1:
        lines.append(f"تحویل: {data['parts_done']} از {data['parts']} مرحله")
    if data["timeline"]:
        lines.append("\nمراحل:")
        for item in data["timeline"][-6:]:
            lines.append(f"• {STATUS_FA.get(item['status'], item['status'])} — {item['note']}")
    return "\n".join(lines)


# ── ۱۲: اعلان وضعیت ───────────────────────────────────────────────────────
def status_message(order, status: str) -> str:
    return (f"🔔 وضعیت سفارش <code>{order['code']}</code> تغییر کرد:\n"
            f"{STATUS_FA.get(status, status)}")


# ── ۱۳ و ۱۵: تحویل ────────────────────────────────────────────────────────
def delivery_of(db, order) -> str:
    product = db.product(order["product_id"]) if order["product_id"] else None
    text = (product["delivery_fa"] if product else "") or "سفارش شما تأیید شد؛ جزئیات تحویل به‌زودی ارسال می‌شود."
    if order["target"]:
        text += f"\n🎯 مقصد ثبت‌شده: <code>{order['target']}</code>"
    return text


def split_delivery(db, order, parts: int) -> int:
    """تعداد بستهٔ تحویل را ثبت می‌کند؛ بازگشت: تعداد بسته‌ها."""
    if not enabled(db, "split_delivery"):
        return 1
    parts = max(1, min(20, int(parts)))
    db.x("UPDATE orders SET parts=?, parts_done=0, updated_at=? WHERE id=?", (parts, _now(), order["id"]))
    return parts


def part_delivered(db, order, count: int = 1) -> dict[str, Any]:
    total = int(order["parts"] or 1)
    done = min(total, int(order["parts_done"] or 0) + max(1, int(count)))
    db.x("UPDATE orders SET parts_done=?, updated_at=? WHERE id=?", (done, _now(), order["id"]))
    if done >= total:
        db.x("UPDATE orders SET status='approved' WHERE id=? AND status!='approved'", (order["id"],))
    return {"done": done, "total": total, "complete": done >= total}


# ── ۱۴: مرجوعی ────────────────────────────────────────────────────────────
def refund_request(db, oid: int, uid: int, reason: str = "") -> tuple[bool, str]:
    if not enabled(db, "refund_request"):
        return False, "درخواست مرجوعی فعال نیست."
    order = db.order(oid)
    if not order or int(order["user_id"]) != int(uid):
        return False, "سفارش پیدا نشد."
    if order["status"] not in ("approved", "review", "pending"):
        return False, "برای این سفارش امکان ثبت درخواست نیست."
    db.x("UPDATE orders SET status='refund', note=?, updated_at=? WHERE id=?",
         (f"refund: {reason}"[:400], _now(), oid))
    db.add_event(oid, "refund", reason or "requested by buyer", by_user=uid)
    return True, "درخواست مرجوعی ثبت شد و در صف بررسی است."


def refund_decide(db, oid: int, approve: bool, admin_id: int | None = None) -> tuple[bool, str, int]:
    order = db.order(oid)
    if not order:
        return False, "سفارش پیدا نشد.", 0
    if order["status"] != "refund":
        return False, "این سفارش درخواست مرجوعی ندارد.", 0
    if approve:
        credit = int(order["total"] or 0)
        db.add_wallet(int(order["user_id"]), credit)
        db.set_order_status(oid, "canceled", admin_id)
        db.add_event(oid, "canceled", f"refunded {credit}", by_user=admin_id)
        return True, "وجه به کیف پول خریدار برگشت.", credit
    db.set_order_status(oid, "approved", admin_id)
    db.add_event(oid, "approved", "refund rejected", by_user=admin_id)
    return True, "درخواست رد شد و سفارش تأیید ماند.", 0


# ── ۱۶: اولویت ────────────────────────────────────────────────────────────
def priority_of(db, uid: int, total: int = 0) -> int:
    if not enabled(db, "priority_queue"):
        return 0
    key, _title, pct = loyalty_of(db, uid) if uid else ("basic", "", 0)
    base = {"gold": 3, "silver": 2, "bronze": 1}.get(key, 0)
    if total >= 1_000_000:
        base += 1
    return base


# ── ۱۷: تیکت ──────────────────────────────────────────────────────────────
def ticket_open(db, uid: int, body: str) -> int:
    tid = db.open_ticket(uid, body)
    db.log(uid, "ticket_open", f"#{tid}")
    return tid


def ticket_reply(db, tid: int, body: str, admin_id: int | None = None) -> None:
    db.ticket_reply(tid, body, admin_id)


def ticket_list(db, limit: int = 20, status: str = "open") -> list[Any]:
    if status:
        return db.q("SELECT * FROM tickets WHERE status=? ORDER BY id DESC LIMIT ?", (status, limit))
    return db.q("SELECT * FROM tickets ORDER BY id DESC LIMIT ?", (limit,))


def ticket_messages(db, tid: int) -> list[Any]:
    return db.q("SELECT * FROM ticket_messages WHERE ticket_id=? ORDER BY id", (tid,))


def ticket_close(db, tid: int) -> bool:
    db.x("UPDATE tickets SET status='closed' WHERE id=?", (tid,))
    return True


# ── ۱۸: نظرسنجی ───────────────────────────────────────────────────────────
def survey_save(db, order_id: int, uid: int, score: int, comment: str = "") -> bool:
    if not enabled(db, "survey"):
        return False
    score = max(1, min(5, int(score)))
    row = db.one("SELECT 1 FROM survey WHERE order_id=?", (order_id,))
    if row:
        return False
    db.x("INSERT INTO survey(order_id,user_id,score,comment,created_at) VALUES(?,?,?,?,?)",
         (order_id, uid, score, (comment or "")[:500], _now()))
    return True


def survey_stats(db) -> dict[str, Any]:
    row = db.one("SELECT COUNT(*) AS c, COALESCE(AVG(score),0) AS avg FROM survey")
    dist = {r["score"]: r["c"] for r in db.q(
        "SELECT score, COUNT(*) AS c FROM survey GROUP BY score")}
    return {"count": int(row["c"] if row else 0),
            "avg": round(float(row["avg"] if row else 0), 2),
            "dist": dist}


def survey_avg(db) -> float:
    return survey_stats(db)["avg"]


# ── ۱۹ و ۲۰: لیست انتظار و موجودی ─────────────────────────────────────────
def waitlist_add(db, uid: int, pid: int) -> bool:
    if not enabled(db, "waitlist"):
        return False
    db.x("INSERT OR IGNORE INTO waitlist(user_id,product_id,created_at) VALUES(?,?,?)",
         (uid, pid, _now()))
    return True


def waitlist_drop(db, uid: int, pid: int) -> None:
    db.x("DELETE FROM waitlist WHERE user_id=? AND product_id=?", (uid, pid))


def waitlist_users(db, pid: int) -> list[int]:
    return [int(r["user_id"]) for r in
            db.q("SELECT user_id FROM waitlist WHERE product_id=? AND notified=0", (pid,))]


def waitlist_clear(db, pid: int) -> None:
    db.x("UPDATE waitlist SET notified=1 WHERE product_id=?", (pid,))


def waitlisted(db, uid: int, pid: int) -> bool:
    return bool(db.one("SELECT 1 FROM waitlist WHERE user_id=? AND product_id=?", (uid, pid)))


def low_stock_list(db, threshold: int | None = None) -> list[Any]:
    limit = threshold if threshold is not None else _n(db, "low_stock_threshold", 3)
    return db.q("SELECT * FROM products WHERE active=1 AND stock<=? ORDER BY stock ASC", (limit,))


# ── ۲۱: گزارش روزانه ──────────────────────────────────────────────────────
def today_prefix(ts: float | None = None) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(ts or time.time()))


def digest_text(db) -> str:
    day = today_prefix()
    row = db.one("""SELECT COUNT(*) AS c, COALESCE(SUM(total),0) AS sum
                    FROM orders WHERE status='approved' AND created_at LIKE ?""", (day + "%",))
    pending = db.one("SELECT COUNT(*) AS c FROM orders WHERE status IN ('pending','review')")
    tickets = db.one("SELECT COUNT(*) AS c FROM tickets WHERE status='open'")
    stats = db.payment_stats() if hasattr(db, "payment_stats") else {}
    paid = stats.get("paid", {}).get("count", 0) if isinstance(stats, dict) else 0
    on, total = enabled_count(db)
    return (f"📊 گزارش {day}\n"
            f"سفارش تأییدشده: {int(row['c'] if row else 0)} · فروش: {int(row['sum'] if row else 0):,} تومان\n"
            f"در انتظار: {int(pending['c'] if pending else 0)} · تیکت باز: {int(tickets['c'] if tickets else 0)}\n"
            f"پرداخت موفق درگاه: {paid} · امکانات فعال: {on}/{total}")


def should_digest(db, ts: float | None = None) -> bool:
    if not enabled(db, "daily_digest"):
        return False
    hour = time.localtime(ts or time.time()).tm_hour
    if hour < _n(db, "digest_hour", 9):
        return False
    last = _n(db, "digest_last", 0)
    return time.strftime("%Y-%m-%d", time.localtime(last)) != today_prefix(ts)


def mark_digest(db) -> None:
    db.set_setting("digest_last", str(int(time.time())))


# ── ۲۲: ضد اسپم ───────────────────────────────────────────────────────────
_HITS: dict[tuple[str, int], list[float]] = {}


def rate_ok(db, uid: int, bucket: str = "msg", limit: int | None = None, window: int = 60) -> bool:
    if not enabled(db, "rate_limit"):
        return True
    cap = limit if limit is not None else _n(db, "rate_limit_per_min", 25)
    now = time.time()
    key = (bucket, int(uid or 0))
    hits = [t for t in _HITS.get(key, []) if now - t < window]
    if len(hits) >= cap:
        _HITS[key] = hits
        return False
    hits.append(now)
    _HITS[key] = hits
    return True


def reset_rate(uid: int | None = None) -> None:
    if uid is None:
        _HITS.clear()
        return
    for key in [k for k in _HITS if k[1] == int(uid)]:
        _HITS.pop(key, None)


# ── ۲۳: لیست سیاه ─────────────────────────────────────────────────────────
def blacklisted(db, uid: int) -> bool:
    if not enabled(db, "blacklist"):
        return False
    row = db.user(uid)
    return bool(row and row["blocked"])


def set_blacklist(db, uid: int, on: bool) -> None:
    if not db.user(uid):
        db.touch_user({"id": int(uid), "first_name": ""})
    db.x("UPDATE users SET blocked=? WHERE user_id=?", (1 if on else 0, uid))


# ── ۲۴: لاگ ادمین ─────────────────────────────────────────────────────────
def audit(db, admin_id: int | None, action: str, detail: str = "") -> None:
    db.x("INSERT INTO audit(admin_id,action,detail,created_at) VALUES(?,?,?,?)",
         (admin_id, action, (detail or "")[:500], _now()))
    db.log(admin_id, action, detail)


def audit_log(db, limit: int = 30) -> list[Any]:
    return db.q("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (limit,))


# ── ۲۵: سقف خرید روزانه ───────────────────────────────────────────────────
def fraud_ok(db, uid: int, limit: int | None = None) -> tuple[bool, int, int]:
    cap = limit if limit is not None else _n(db, "fraud_daily_limit", 20)
    if not enabled(db, "fraud_guard"):
        return True, 0, cap
    row = db.one("SELECT COUNT(*) AS c FROM orders WHERE user_id=? AND created_at LIKE ?",
                 (uid, today_prefix() + "%"))
    count = int(row["c"] if row else 0)
    return count < cap, count, cap


# ── ۲۶: پشتیبان نسخه‌دار ──────────────────────────────────────────────────
def backup_dir(db) -> str:
    base = os.path.join(os.path.dirname(getattr(db, "path", "") or "."), "backups")
    os.makedirs(base, exist_ok=True)
    return base


def snapshot(db, keep: int = 8) -> str:
    path = getattr(db, "path", "")
    if not path or not os.path.exists(path):
        return ""
    stamp = time.strftime("%Y%m%d-%H%M%S")
    target = os.path.join(backup_dir(db), f"bot-{stamp}.db")
    shutil.copy2(path, target)
    files = sorted(f for f in os.listdir(os.path.dirname(target)) if f.endswith(".db"))
    for old in files[:-keep]:
        try:
            os.remove(os.path.join(os.path.dirname(target), old))
        except OSError:
            pass
    return target


def backup_list(db) -> list[dict[str, Any]]:
    base = os.path.join(os.path.dirname(getattr(db, "path", "") or "."), "backups")
    if not os.path.isdir(base):
        return []
    out = []
    for name in sorted(os.listdir(base), reverse=True):
        if name.endswith(".db"):
            full = os.path.join(base, name)
            out.append({"name": name, "size": os.path.getsize(full), "path": full})
    return out


# ── ۲۷ تا ۲۹: تجربه کاربر ─────────────────────────────────────────────────
def wishlist_toggle(db, uid: int, pid: int) -> bool:
    if not enabled(db, "wishlist"):
        return False
    if db.is_favorite(uid, pid):
        db.del_favorite(uid, pid)
        return False
    db.add_favorite(uid, pid)
    return True


def wishlist_of(db, uid: int) -> list[Any]:
    return db.favorites(uid)


def wishlist_fans(db, pid: int) -> list[int]:
    return [int(r["user_id"]) for r in db.q("SELECT user_id FROM favorites WHERE product_id=?", (pid,))]


def parse_buy(text: str) -> tuple[str, int]:
    """/buy 12 2 → ("12", 2)"""
    parts = (text or "").split()
    if len(parts) < 2:
        return "", 1
    try:
        qty = int(parts[2]) if len(parts) > 2 else 1
    except (ValueError, IndexError):
        qty = 1
    return parts[1], max(1, min(100, qty))


def find_product(db, token: str):
    token = (token or "").strip().lower()
    if not token:
        return None
    if token.isdigit():
        row = db.product(int(token))
        if row and row["active"]:
            return row
    row = db.one("SELECT * FROM products WHERE active=1 AND lower(title_fa)=?", (token,))
    if row:
        return row
    hits = search(db, token, limit=1)
    return hits[0] if hits else None


def search(db, term: str, limit: int = 8) -> list[Any]:
    if not enabled(db, "search"):
        return db.search_products(term, limit)
    term = (term or "").strip()
    if not term:
        return []
    like = f"%{term}%"
    return db.q("""SELECT * FROM products WHERE active=1 AND
                   (title_fa LIKE ? OR title_en LIKE ? OR desc_fa LIKE ? OR desc_en LIKE ?)
                   ORDER BY (title_fa LIKE ?) DESC, price_toman ASC LIMIT ?""",
                (like, like, like, like, like, int(limit)))


# ── ۳۰: رصد ریزش ممبر ─────────────────────────────────────────────────────
def register_sub(db, order, months: int = 3) -> int | None:
    if not enabled(db, "member_guard"):
        return None
    expires = time.strftime("%Y-%m-%dT%H:%M:%SZ",
                            time.gmtime(time.time() + months * 30 * 86400))
    return db.x("""INSERT INTO subs(user_id,order_id,product_id,target,seats,expires_at,status,created_at)
                   VALUES(?,?,?,?,?,?,'active',?)""",
                (order["user_id"], order["id"], order["product_id"], order["target"] or "",
                 int(order["qty"] or 1), expires, _now()))


def due_subs(db, days: int | None = None) -> list[Any]:
    if not enabled(db, "member_guard"):
        return []
    margin = days if days is not None else _n(db, "member_remind_days", 3)
    limit = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + margin * 86400))
    return db.q("""SELECT * FROM subs WHERE status='active' AND reminded_at IS NULL
                   AND expires_at <= ? ORDER BY expires_at ASC LIMIT 40""", (limit,))


def mark_sub_reminded(db, sub_id: int) -> None:
    db.x("UPDATE subs SET reminded_at=? WHERE id=?", (_now(), sub_id))


def subs_of(db, uid: int) -> list[Any]:
    return db.q("SELECT * FROM subs WHERE user_id=? ORDER BY expires_at DESC", (uid,))


# ── کمکی‌ها ───────────────────────────────────────────────────────────────
def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def feature_card(db, key: str) -> dict[str, Any] | None:
    f = BY_KEY.get(key)
    if not f:
        return None
    row = dict(f)
    row["enabled"] = enabled(db, key)
    return row


def summary(db) -> dict[str, Any]:
    on, total = enabled_count(db)
    return {
        "enabled": on, "total": total,
        "items": listing(db),
        "survey": survey_stats(db),
        "open_tickets": len(ticket_list(db)),
        "waitlist": db.one("SELECT COUNT(*) AS c FROM waitlist")["c"],
        "subs": db.one("SELECT COUNT(*) AS c FROM subs WHERE status='active'")["c"],
        "gift_cards": db.one("SELECT COUNT(*) AS c FROM gift_cards")["c"],
        "audit": [dict(r) for r in audit_log(db, 12)],
        "backups": backup_list(db)[:5],
    }
