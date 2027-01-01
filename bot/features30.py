"""۳۰ قابلیت تخصصی نسخهٔ ۲.۲.۰ — «بستهٔ حرفه‌ای».

هر قابلیت هم یک **کلید روشن/خاموش** دارد (کنار ۱۰۰ امکان نسخهٔ ۲.۰) و هم یک
**تابع واقعی** در همین ماژول. پنل، ربات و سایت از همان توابع استفاده می‌کنند؛
هیچ‌کدام فقط «برچسب» نیستند.

گروه‌ها
-------
پرداخت هوشمند · سفارش و تحویل · مشتری و بازاریابی · عملیات · امنیت · تجربهٔ سایت
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import sqlite3
import time
from typing import Any

# ── تنظیمات تازه ───────────────────────────────────────────────────────────
DEFAULTS: dict[str, str] = {
    "f30_installment_fee_pct": "4",      # کارمزد هر قسط
    "f30_installment_months": "3",       # تعداد قسط پیش‌فرض
    "f30_price_lock_min": "15",          # اعتبار قفل قیمت
    "f30_refund_window_days": "7",       # مهلت درخواست استرداد
    "f30_birthday_pct": "10",            # درصد هدیهٔ تولد
    "f30_winback_days": "30",            # آستانهٔ مشتری خاموش
    "f30_recent_limit": "8",             # تعداد «اخیراً دیده‌شده»
    "f30_queue_sla_hours": "6",          # زمان تقریبی هر سفارش در صف
    "f30_stock_warn_days": "3",          # هشدار اتمام موجودی
    "f30_export_flags": "",              # آخرین خروجی JSON امکانات
    "totp_secret": "",                   # کلید ۲FA پنل (Base32)
    "ip_allowlist": "",                  # لیست مجاز IP پنل
    "secret_rotated_at": "",             # تاریخ آخرین چرخش کلیدها
    "login_alert_last": "",              # آخرین هشدار ورود
}

# ── ۳۰ قابلیت ──────────────────────────────────────────────────────────────
FEATURES: list[dict[str, Any]] = [
    # ── پرداخت هوشمند (۵)
    {"key": "split_wallet", "group": "پرداخت هوشمند", "n": 101,
     "fa": "پرداخت ترکیبی کیف پول + درگاه",
     "desc": "بخشی از مبلغ از کیف پول کم می‌شود و مانده به درگاه می‌رود؛ هیچ سکه‌ای بی‌استفاده نمی‌ماند.",
     "default": 1, "hook": "pay"},
    {"key": "price_hold", "group": "پرداخت هوشمند", "n": 102,
     "fa": "قفل قیمت ۱۵ دقیقه‌ای",
     "desc": "قیمت لحظه‌ای نرخ‌دار تا ۱۵ دقیقه برای خریدار قفل می‌شود تا وسط پرداخت عوض نشود.",
     "default": 1, "hook": "pay"},
    {"key": "installments", "group": "پرداخت هوشمند", "n": 103,
     "fa": "پرداخت اقساطی ۳/۶ ماهه",
     "desc": "برنامهٔ اقساط با کارمزد شفاف و مبلغ هر قسط، مخصوص سفارش‌های بالای سقف.",
     "default": 1, "hook": "pay"},
    {"key": "refund_flow", "group": "پرداخت هوشمند", "n": 104,
     "fa": "جریان استرداد با کد پیگیری",
     "desc": "درخواست استرداد در بازهٔ مجاز ثبت می‌شود و خریدار کد پیگیری و وضعیت می‌گیرد.",
     "default": 1, "hook": "pay"},
    {"key": "gateway_routing", "group": "پرداخت هوشمند", "n": 105,
     "fa": "مسیریابی هوشمند درگاه",
     "desc": "درگاه فعالی که بیشترین موفقیت اخیر را داشته انتخاب می‌شود تا نرخ پرداخت موفق بالا بماند.",
     "default": 1, "hook": "pay"},

    # ── سفارش و تحویل (۶)
    {"key": "order_timeline", "group": "سفارش و تحویل", "n": 106,
     "fa": "تایم‌لاین زندهٔ سفارش",
     "desc": "همهٔ رویدادهای سفارش (ثبت، پرداخت، تحویل، تیکت) در یک خط زمانی مرتب دیده می‌شود.",
     "default": 1, "hook": "order"},
    {"key": "queue_position", "group": "سفارش و تحویل", "n": 107,
     "fa": "رتبهٔ خریدار در صف",
     "desc": "خریدار می‌بیند چند سفارش جلوتر اوست و تخمین زمان تحویل چقدر است.",
     "default": 1, "hook": "order"},
    {"key": "reorder_link", "group": "سفارش و تحویل", "n": 108,
     "fa": "خرید مجدد با یک کلیک",
     "desc": "از هر سفارش قبلی، سبد همان محصول با قیمت روز بازسازی می‌شود.",
     "default": 1, "hook": "order"},
    {"key": "warranty_claim", "group": "سفارش و تحویل", "n": 109,
     "fa": "ثبت گارانتی و تعویض",
     "desc": "خریدار در بازهٔ گارانتی می‌تواند ادعای تعویض ثبت کند و شمارندهٔ گارانتی ببیند.",
     "default": 1, "hook": "order"},
    {"key": "sla_badge", "group": "سفارش و تحویل", "n": 110,
     "fa": "نشان SLA روی هر سفارش",
     "desc": "سبز/زرد/قرمز بر اساس زمان باقی‌مانده تا موعد تحویل، هم برای خریدار هم مدیر.",
     "default": 1, "hook": "order"},
    {"key": "bulk_csv", "group": "سفارش و تحویل", "n": 111,
     "fa": "سفارش گروهی از CSV",
     "desc": "چند سفارش با یک فایل CSV (شناسه producto، تعداد، مقصد) ثبت می‌شود — با اعتبارسنجی هر خط.",
     "default": 1, "hook": "admin"},

    # ── مشتری و بازاریابی (۶)
    {"key": "referral_tiers", "group": "مشتری و بازاریابی", "n": 112,
     "fa": "پله‌های پاداش معرفی",
     "desc": "پاداش دعوت با تعداد دعوت‌های موفق پله‌ای می‌شود (۵٪ → ۷٪ → ۱۰٪).",
     "default": 1, "hook": "growth"},
    {"key": "birthday_gift", "group": "مشتری و بازاریابی", "n": 113,
     "fa": "هدیهٔ تولد مشتری",
     "desc": "تاریخ تولد ذخیره می‌شود و در روز تولد، کد تخفیف اختصاصی صادر می‌گردد.",
     "default": 1, "hook": "growth"},
    {"key": "winback_list", "group": "مشتری و بازاریابی", "n": 114,
     "fa": "کمپین بازگشت مشتری خاموش",
     "desc": "خریدارانی که مدت طولانی خرید نکرده‌اند دسته‌بندی می‌شوند تا پیام بازگشت بگیرند.",
     "default": 1, "hook": "growth"},
    {"key": "support_macros", "group": "مشتری و بازاریابی", "n": 115,
     "fa": "پاسخ‌های آمادهٔ پشتیبانی",
     "desc": "متن‌های آمادهٔ فارسی برای سؤالات پرتکرار با جای‌گذاری نام خریدار و کد سفارش.",
     "default": 1, "hook": "support"},
    {"key": "coupon_analytics", "group": "مشتری و بازاریابی", "n": 116,
     "fa": "تحلیل عملکرد کوپن‌ها",
     "desc": "هر کد تخفیف چند بار و با چه مبلغی استفاده شده و چقدر تخفیف داده است.",
     "default": 1, "hook": "growth"},
    {"key": "gift_note", "group": "مشتری و بازاریابی", "n": 117,
     "fa": "کارت هدیه با پیام اختصاصی",
     "desc": "خرید هدیه با یادداشت شخصی و متن آماده برای ارسال به گیرنده.",
     "default": 1, "hook": "growth"},

    # ── عملیات (۶)
    {"key": "kpi_board", "group": "عملیات", "n": 118,
     "fa": "داشبورد KPI فروش",
     "desc": "درآمد، میانگین سبد، نرخ تأیید و تعداد سفارش ۷ روز اخیر در یک نگاه.",
     "default": 1, "hook": "admin"},
    {"key": "stock_forecast", "group": "عملیات", "n": 119,
     "fa": "پیش‌بینی اتمام موجودی",
     "desc": "بر اساس فروش ۷ روز گذشته، هر محصول چند روز دیگر تمام می‌شود.",
     "default": 1, "hook": "admin"},
    {"key": "bulk_price", "group": "عملیات", "n": 120,
     "fa": "تغییر گروهی قیمت‌ها",
     "desc": "افزایش/کاهش درصدی همهٔ قیمت‌ها با پیش‌نمایش قبل از اعمال و ثبت در لاگ.",
     "default": 1, "hook": "admin"},
    {"key": "audit_search", "group": "عملیات", "n": 121,
     "fa": "جست‌وجوی لاگ عملیات",
     "desc": "جست‌وجو در اقدامات مدیر و خریدار با فیلتر تاریخ/کاربر.",
     "default": 1, "hook": "admin"},
    {"key": "backup_verify", "group": "عملیات", "n": 122,
     "fa": "بررسی صحت فایل پشتیبان",
     "desc": "پیش از بازگردانی، فایل SQLite باز و integrity_check روی آن اجرا می‌شود.",
     "default": 1, "hook": "admin"},
    {"key": "flags_export", "group": "عملیات", "n": 123,
     "fa": "خروجی/ورودی تنظیمات امکانات",
     "desc": "وضعیت ۱۳۰ امکان به JSON گرفته یا از فایل دیگری بازگردانی می‌شود.",
     "default": 1, "hook": "admin"},

    # ── امنیت (۴)
    {"key": "totp_2fa", "group": "امنیت", "n": 124,
     "fa": "ورود دو مرحله‌ای پنل (TOTP)",
     "desc": "کد ۶ رقمی Google Authenticator بدون هیچ کتابخانهٔ بیرونی؛ سازگار با RFC 6238.",
     "default": 1, "hook": "security"},
    {"key": "ip_allowlist", "group": "امنیت", "n": 125,
     "fa": "لیست مجاز IP برای پنل",
     "desc": "اگر تنظیم شده باشد، فقط آدرس‌های فهرست می‌توانند وارد پنل شوند.",
     "default": 0, "hook": "security"},
    {"key": "secret_rotation", "group": "امنیت", "n": 126,
     "fa": "هشدار چرخش کلیدها",
     "desc": "اگر بیشتر از ۹۰ روز از آخرین تغییر کلید/توکن گذشته باشد، هشدار داده می‌شود.",
     "default": 1, "hook": "security"},
    {"key": "login_alert", "group": "امنیت", "n": 127,
     "fa": "هشدار ورود مشکوک",
     "desc": "ورودهای پنل با IP و مرورگر ثبت می‌شوند و ورود جدید هشدار می‌دهد.",
     "default": 1, "hook": "security"},

    # ── تجربهٔ سایت (۳)
    {"key": "recently_viewed", "group": "تجربهٔ سایت", "n": 128,
     "fa": "اخیراً دیده‌شده‌ها",
     "desc": "۸ محصول آخر بازدیدشده در نوار لطیف بالای فروشگاه نمایش داده می‌شود.",
     "default": 1, "hook": "ui"},
    {"key": "command_palette", "group": "تجربهٔ سایت", "n": 129,
     "fa": "جست‌وجوی سریع (Ctrl+K)",
     "desc": "پالت جست‌وجو با میان‌بر Ctrl+K برای محصولات، صفحات و کانال‌ها.",
     "default": 1, "hook": "ui"},
    {"key": "offline_catalog", "group": "تجربهٔ سایت", "n": 130,
     "fa": "کاتالوگ آفلاین",
     "desc": "کاتالوگ سبک با نسخه و checksum برای سرویس‌ورکر تا بدون اینترنت هم قیمت‌ها دیده شوند.",
     "default": 1, "hook": "ui"},
]


def register(features: list, by_key: dict, groups: list, defaults: dict) -> int:
    """ثبت ۳۰ قابلیت در رجیستری نسخهٔ ۲.۰ (idempotent)."""
    added = 0
    for item in FEATURES:
        if item["key"] in by_key:
            continue
        features.append(item)
        by_key[item["key"]] = item
        if item["group"] not in groups:
            groups.append(item["group"])
        added += 1
    for key, value in DEFAULTS.items():
        defaults.setdefault(key, value)
    return added


# ─────────────────────────────────────────────────────── helpers
def _s(db, key: str, default: str = "") -> str:
    try:
        val = db.setting(key, default)
    except Exception:  # noqa: BLE001
        val = default
    return default if val in (None, "") else str(val)


def _num(db, key: str, default: int = 0) -> int:
    try:
        return int(float(_s(db, key, str(default))))
    except (TypeError, ValueError):
        return default


def _on(db, key: str) -> bool:
    from . import features100 as f2  # وارد کردن تداخلی نیست؛ فقط برای on()

    return f2.on(db, key)


def _now() -> float:
    return time.time()


# ═══════════════════════════════════════════════ ۱) پرداخت هوشمند
def split_payment(total: int, wallet: int) -> dict[str, Any]:
    """۱۰۱ — تقسیم مبلغ بین کیف پول و درگاه (بدون منفی‌شدن)."""
    total = max(0, int(total or 0))
    wallet = max(0, int(wallet or 0))
    used = min(wallet, total)
    gateway = total - used
    return {"total": total, "wallet": used, "gateway": gateway,
            "fully_wallet": gateway == 0, "wallet_left": wallet - used}


def lock_quote(db, total: int, ttl_min: int = 0) -> dict[str, Any]:
    """۱۰۲ — قفل قیمت با توکن یکتا؛ قیمت تا پایان اعتبار تغییرناپذیر است."""
    ttl = int(ttl_min or _num(db, "f30_price_lock_min", 15))
    expires = int(_now()) + max(1, ttl) * 60
    token = hashlib.sha256(f"{total}:{expires}:{_now()}".encode()).hexdigest()[:20]
    payload = json.dumps({"total": int(total), "exp": expires})
    db.set_setting(f"quote_{token}", payload)
    return {"token": token, "total": int(total), "expires": expires, "ttl_min": ttl}


def check_quote(db, token: str) -> dict[str, Any]:
    """۱۰۲ — بررسی اعتبار قفل قیمت."""
    raw = ""
    try:
        raw = db.setting(f"quote_{token}", "") or ""
    except Exception:  # noqa: BLE001
        raw = ""
    if not raw:
        return {"valid": False, "reason": "not_found"}
    try:
        data = json.loads(raw)
    except ValueError:
        return {"valid": False, "reason": "corrupt"}
    left = int(data.get("exp") or 0) - int(_now())
    if left <= 0:
        return {"valid": False, "reason": "expired", "total": int(data.get("total") or 0)}
    return {"valid": True, "total": int(data.get("total") or 0), "left_sec": left}


def installment_plan(db, total: int, months: int = 0) -> dict[str, Any]:
    """۱۰۳ — برنامهٔ اقساط با کارمزد شفاف."""
    total = max(0, int(total or 0))
    months = int(months or _num(db, "f30_installment_months", 3))
    months = max(2, min(12, months))
    fee_pct = max(0, min(40, _num(db, "f30_installment_fee_pct", 4)))
    grand = int(round(total * (1 + fee_pct / 100.0)))
    each = int(round(grand / months))
    schedule = [{"n": i + 1, "amount": each} for i in range(months)]
    schedule[-1]["amount"] = grand - each * (months - 1)
    return {"total": total, "months": months, "fee_pct": fee_pct, "grand": grand,
            "each": each, "schedule": schedule,
            "min_total": 500000, "eligible": total >= 500000}


def refund_request(db, order: Any, reason: str = "") -> dict[str, Any]:
    """۱۰۴ — ثبت درخواست استرداد با کد پیگیری."""
    window = _num(db, "f30_refund_window_days", 7) * 86400
    created = str(order["created_at"] if hasattr(order, "keys") else order.get("created_at") or "")
    try:
        stamp = time.mktime(time.strptime(created[:19], "%Y-%m-%dT%H:%M:%S"))
    except (ValueError, TypeError):
        stamp = _now()
    code = str(order["code"] if hasattr(order, "keys") else order.get("code") or "")
    if _now() - stamp > window:
        return {"ok": False, "error": "window_closed", "code": code,
                "hint": f"مهلت استرداد {window // 86400} روز است."}
    ref = "RF-" + hashlib.sha256(f"{code}:{_now()}".encode()).hexdigest()[:8].upper()
    db.set_setting(f"refund_{ref}", json.dumps({"code": code, "reason": (reason or "")[:160],
                                                "at": int(_now()), "status": "open"}))
    try:
        db.log(0, "refund_request", f"{code} {ref}")
    except Exception:  # noqa: BLE001
        pass
    return {"ok": True, "ref": ref, "code": code, "status": "open",
            "hint": "درخواست ثبت شد؛ نتیجه به همین چت اطلاع داده می‌شود."}


def refund_state(db, ref: str) -> dict[str, Any]:
    raw = ""
    try:
        raw = db.setting(f"refund_{ref}", "") or ""
    except Exception:  # noqa: BLE001
        raw = ""
    if not raw:
        return {"found": False}
    try:
        data = json.loads(raw)
    except ValueError:
        return {"found": False}
    data["found"] = True
    return data


def pick_gateway(db, methods: list[str], total: int = 0) -> str:
    """۱۰۵ — انتخاب درگاه با بیشترین موفقیت اخیر (پیش‌فرض: اولین گزینه)."""
    pool = [m for m in (methods or []) if m]
    if not pool:
        return "card"
    try:
        rows = db.q("SELECT provider, status, COUNT(*) n FROM payments GROUP BY provider, status")
    except sqlite3.DatabaseError:
        return pool[0]
    stats: dict[str, dict[str, int]] = {}
    for row in rows:
        stats.setdefault(str(row["provider"]), {})[str(row["status"])] = int(row["n"])
    best, best_score = pool[0], -1.0
    for method in pool:
        data = stats.get(method, {})
        paid = data.get("paid", 0)
        failed = data.get("failed", 0) + data.get("mismatch", 0)
        score = (paid + 1) / (paid + failed + 2)  # لاپلاس
        if score > best_score:
            best, best_score = method, score
    return best


# ═══════════════════════════════════════════════ ۲) سفارش و تحویل
def timeline(db, order_id: int, limit: int = 40) -> list[dict[str, Any]]:
    """۱۰۶ — خط زمانی رویدادهای سفارش."""
    try:
        rows = db.q("SELECT * FROM order_events WHERE order_id=? ORDER BY id ASC LIMIT ?",
                    (int(order_id), int(limit)))
    except sqlite3.DatabaseError:
        return []
    out = []
    for row in rows:
        keys = row.keys()
        state = row["status"] if "status" in keys else (row["state"] if "state" in keys else "")
        out.append({"at": str(row["created_at"] or "")[:19], "state": state or "",
                    "note": (row["note"] if "note" in keys else "") or ""})
    return out


def queue_position(db, order: Any) -> dict[str, Any]:
    """۱۰۷ — چند سفارش در انتظار قبل از این سفارش است و ETA چقدر."""
    oid = int(order["id"] if hasattr(order, "keys") else order.get("id") or 0)
    try:
        row = db.one("SELECT COUNT(*) n FROM orders WHERE status='pending' AND id<?", (oid,))
        ahead = int(row["n"] if row else 0)
    except sqlite3.DatabaseError:
        ahead = 0
    per = max(1, _num(db, "f30_queue_sla_hours", 6))
    return {"ahead": ahead, "position": ahead + 1, "eta_hours": per * (ahead + 1)}


def reorder_payload(db, order: Any) -> dict[str, Any]:
    """۱۰۸ — سبد آمادهٔ خرید مجدد با قیمت روز."""
    pid = int(order["product_id"] if hasattr(order, "keys") else order.get("product_id") or 0)
    qty = int(order["qty"] if hasattr(order, "keys") else order.get("qty") or 1)
    product = db.product(pid) if pid else None
    if not product:
        return {"ok": False, "error": "product_gone"}
    price = int(product["price_toman"] or 0)
    return {"ok": True, "id": pid, "qty": max(1, qty), "title": product["title_fa"],
            "price": price, "total": price * max(1, qty),
            "stock": int(product["stock"] or 0), "available": int(product["stock"] or 0) >= qty}


def warranty_claim(db, order: Any, note: str = "") -> dict[str, Any]:
    """۱۰۹ — ثبت ادعای گارانتی/تعویض."""
    code = str(order["code"] if hasattr(order, "keys") else order.get("code") or "")
    paid_at = str(order["created_at"] if hasattr(order, "keys") else order.get("created_at") or "")
    days = _num(db, "warranty_days", 7) or 7
    try:
        stamp = time.mktime(time.strptime(paid_at[:19], "%Y-%m-%dT%H:%M:%S"))
    except (ValueError, TypeError):
        stamp = _now()
    left = int(days - (_now() - stamp) / 86400)
    if left < 0:
        return {"ok": False, "error": "warranty_over", "days_left": 0}
    ref = "WR-" + hashlib.sha256(f"{code}:{_now()}".encode()).hexdigest()[:8].upper()
    db.set_setting(f"warranty_{ref}", json.dumps({"code": code, "note": (note or "")[:200],
                                                   "at": int(_now()), "status": "open"}))
    try:
        db.log(0, "warranty_claim", f"{code} {ref}")
    except Exception:  # noqa: BLE001
        pass
    return {"ok": True, "ref": ref, "days_left": max(0, left)}


def sla_badge(db, order: Any) -> dict[str, Any]:
    """۱۱۰ — نشان SLA بر اساس زمان باقی‌مانده."""
    created = str(order["created_at"] if hasattr(order, "keys") else order.get("created_at") or "")
    sla = _num(db, "sla_hours", 24) or 24
    try:
        stamp = time.mktime(time.strptime(created[:19], "%Y-%m-%dT%H:%M:%S"))
    except (ValueError, TypeError):
        stamp = _now()
    left_h = sla - (_now() - stamp) / 3600
    if left_h > sla / 2:
        return {"level": "ok", "label": f"⏱ {int(left_h)} ساعت تا موعد", "left_hours": int(left_h)}
    if left_h > 0:
        return {"level": "warn", "label": f"⚠️ فقط {int(left_h)} ساعت مانده", "left_hours": int(left_h)}
    return {"level": "late", "label": f"⛔️ {int(-left_h)} ساعت تأخیر", "left_hours": int(left_h)}


def parse_bulk_csv(db, text: str) -> dict[str, Any]:
    """۱۱۱ — تحلیل CSV سفارش گروهی: id,qty,target در هر خط."""
    rows, errors = [], []
    for idx, raw in enumerate((text or "").splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if idx == 1 and not re.match(r"^\d+\s*[,;\t]", line):
            continue  # سرستون
        parts = [p.strip() for p in re.split(r"[,;\t]", line)]
        if len(parts) < 2:
            errors.append({"line": idx, "error": "columns"})
            continue
        try:
            pid, qty = int(parts[0]), int(parts[1])
        except ValueError:
            errors.append({"line": idx, "error": "bad_number"})
            continue
        product = db.product(pid)
        if not product:
            errors.append({"line": idx, "error": "no_product"})
            continue
        if int(product["stock"] or 0) < qty:
            errors.append({"line": idx, "error": "no_stock"})
            continue
        rows.append({"line": idx, "product_id": pid, "title": product["title_fa"],
                     "qty": max(1, qty), "total": int(product["price_toman"] or 0) * max(1, qty),
                     "target": parts[2] if len(parts) > 2 else ""})
    return {"rows": rows, "errors": errors, "count": len(rows),
            "total": sum(r["total"] for r in rows)}


# ═══════════════════════════════════════════════ ۳) مشتری و بازاریابی
def referral_tier(db, invites: int) -> dict[str, Any]:
    """۱۱۲ — پلهٔ پاداش معرفی."""
    invites = max(0, int(invites or 0))
    base = _num(db, "wallet_reward_percent", 5) or 5
    if invites >= 20:
        pct, tier = base + 5, "gold"
    elif invites >= 10:
        pct, tier = base + 3, "silver"
    elif invites >= 3:
        pct, tier = base + 1, "bronze"
    else:
        pct, tier = base, "starter"
    nxt = 3 if invites < 3 else 10 if invites < 10 else 20 if invites < 20 else None
    return {"tier": tier, "pct": pct, "invites": invites,
            "next_at": nxt, "to_next": (nxt - invites) if nxt else 0}


def set_birthday(db, uid: int, value: str) -> dict[str, Any]:
    """۱۱۳ — ثبت تاریخ تولد (MM-DD) و بررسی اعتبار."""
    value = (value or "").strip()
    if not re.match(r"^\d{2}-\d{2}$", value):
        return {"ok": False, "error": "bad_format", "hint": "قالب درست: ۰۳-۲۵"}
    month, day = int(value[:2]), int(value[3:])
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return {"ok": False, "error": "bad_date"}
    db.set_setting(f"birthday_{int(uid)}", value)
    return {"ok": True, "value": value}


def birthday_today(db, today: str = "") -> list[dict[str, Any]]:
    """۱۱۳ — امروز تولد کیست (برای ارسال کد هدیه)."""
    today = today or time.strftime("%m-%d", time.gmtime())
    out = []
    try:
        rows = db.q("SELECT key,value FROM settings WHERE key LIKE 'birthday_%'")
    except sqlite3.DatabaseError:
        return []
    for row in rows:
        if str(row["value"] or "").strip() != today:
            continue
        try:
            uid = int(str(row["key"]).split("_", 1)[1])
        except ValueError:
            continue
        out.append({"user_id": uid, "pct": _num(db, "f30_birthday_pct", 10)})
    return out


def winback_list(db, days: int = 0, limit: int = 200) -> list[dict[str, Any]]:
    """۱۱۴ — مشتریانی که مدتی خرید نکرده‌اند."""
    days = int(days or _num(db, "f30_winback_days", 30))
    cutoff = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(_now() - days * 86400))
    try:
        rows = db.q("""SELECT user_id, username, first_name, last_seen FROM users
                       WHERE last_seen < ? AND last_seen <> '' ORDER BY last_seen ASC LIMIT ?""",
                    (cutoff, int(limit)))
    except sqlite3.DatabaseError:
        return []
    return [{"user_id": r["user_id"], "username": r["username"] or "",
             "name": r["first_name"] or "", "last_seen": str(r["last_seen"])[:10],
             "email": ""} for r in rows]


MACROS: dict[str, str] = {
    "welcome": "سلام {name} عزیز 👋\nبه دیجیتال ایکس‌ش خوش آمدید. برای خرید پریمیوم، استارز یا کارت ولت تلگرام کافیست محصول را انتخاب کنید.",
    "delivery": "سفارش {code} در حال تحویل است ⏳\nمحصول: {title}\nبه‌محض آماده‌شدن، همین‌جا اطلاع می‌دهیم.",
    "payment": "برای سفارش {code} مبلغ {total} تومان باید پرداخت شود.\nبعد از پرداخت، رسید را همین‌جا بفرستید تا سریع تأیید شود.",
    "delay": "از تأخیر سفارش {code} عذرخواهی می‌کنیم 🙏\nتیم فنی در حال پیگیری است و حداکثر تا {hours} ساعت آینده تحویل می‌شود.",
    "refund": "درخواست استرداد شما ثبت شد ✅\nکد پیگیری: {ref}\nنتیجه حداکثر تا ۲۴ ساعت آینده اعلام می‌شود.",
    "thanks": "ممنون از خرید شما {name} 🌟\nاگر راضی بودید، معرفی دوستانتان تا {pct}٪ پاداش دارد.",
}


def macro_reply(key: str, **fields: Any) -> str:
    """۱۱۵ — رندر پاسخ آماده با جای‌گذاری امن."""
    template = MACROS.get((key or "").strip())
    if not template:
        return ""
    safe = {k: str(v) for k, v in fields.items()}
    safe.setdefault("name", "دوست عزیز")
    safe.setdefault("pct", "10")
    safe.setdefault("hours", "6")
    try:
        return template.format(**safe)
    except (KeyError, IndexError):
        return template


def coupon_stats(db, limit: int = 50) -> list[dict[str, Any]]:
    """۱۱۶ — عملکرد کوپن‌ها از جدول coupons + سفارش‌ها."""
    out: list[dict[str, Any]] = []
    try:
        coupons = db.q("SELECT * FROM coupons ORDER BY code ASC LIMIT ?", (int(limit),))
    except sqlite3.DatabaseError:
        return out
    for coupon in coupons:
        code = str(coupon["code"] or "")
        try:
            row = db.one("SELECT COUNT(*) n, COALESCE(SUM(discount),0) d FROM orders WHERE coupon=?",
                         (code,))
        except sqlite3.DatabaseError:
            row = None
        out.append({"code": code, "percent": int(coupon["percent"] or 0),
                    "max_uses": int(coupon["max_uses"] or 0), "used": int(coupon["used"] or 0),
                    "orders": int(row["n"] if row else 0),
                    "discount_given": int(row["d"] if row else 0),
                    "active": bool(coupon["active"])})
    return out


def gift_card_text(db, order: Any, note: str = "", sender: str = "") -> dict[str, Any]:
    """۱۱۷ — متن کارت هدیه برای ارسال به گیرنده."""
    code = str(order["code"] if hasattr(order, "keys") else order.get("code") or "")
    title = str(order["title"] if hasattr(order, "keys") else order.get("title") or "")
    recipient = str(order["recipient"] if hasattr(order, "keys") else order.get("recipient") or "")
    clean_note = re.sub(r"\s+", " ", (note or "")).strip()[:200]
    text = (f"🎁 هدیه‌ای برای {recipient or 'شما'}\n"
            f"محصول: {title}\nکد سفارش: {code}\n")
    if sender:
        text += f"از طرف: {sender}\n"
    if clean_note:
        text += f"\n💬 «{clean_note}»"
    return {"code": code, "text": text, "note": clean_note, "recipient": recipient}


# ═══════════════════════════════════════════════ ۴) عملیات
def kpis(db, days: int = 7) -> dict[str, Any]:
    """۱۱۸ — KPIهای فروش."""
    since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(_now() - days * 86400))
    try:
        row = db.one("""SELECT COUNT(*) n, COALESCE(SUM(total),0) rev,
                               COALESCE(SUM(CASE WHEN status='approved' THEN total ELSE 0 END),0) paid,
                               COALESCE(SUM(CASE WHEN status='approved' THEN 1 ELSE 0 END),0) approved
                        FROM orders WHERE created_at >= ?""", (since,))
    except sqlite3.DatabaseError:
        row = None
    n = int(row["n"] if row else 0)
    approved = int(row["approved"] if row else 0)
    paid = int(row["paid"] if row else 0)
    return {"days": days, "orders": n, "approved": approved, "revenue": paid,
            "aov": int(paid / approved) if approved else 0,
            "approve_rate": round(approved * 100.0 / n, 1) if n else 0.0,
            "unpaid": n - approved}


def stock_forecast(db) -> list[dict[str, Any]]:
    """۱۱۹ — پیش‌بینی اتمام موجودی بر اساس فروش ۷ روز."""
    since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(_now() - 7 * 86400))
    out = []
    try:
        products = db.q("SELECT id,title_fa,stock,active FROM products")
        sold = {int(r["product_id"]): int(r["q"] or 0) for r in
                db.q("""SELECT product_id, SUM(qty) q FROM orders
                        WHERE created_at>=? AND product_id IS NOT NULL GROUP BY product_id""",
                     (since,))}
    except sqlite3.DatabaseError:
        return out
    for product in products:
        stock_qty = int(product["stock"] or 0)
        weekly = sold.get(int(product["id"]), 0)
        per_day = weekly / 7.0
        days_left = (stock_qty / per_day) if per_day else None
        out.append({"id": product["id"], "title": product["title_fa"], "stock": stock_qty,
                    "sold_7d": weekly, "days_left": round(days_left, 1) if days_left is not None else None,
                    "urgent": bool(days_left is not None and days_left <= _num(db, "f30_stock_warn_days", 3))})
    out.sort(key=lambda r: (r["days_left"] is None, r["days_left"] or 0))
    return out


def bulk_price_preview(db, pct: float) -> dict[str, Any]:
    """۱۲۰ — پیش‌نمایش تغییر گروهی قیمت‌ها."""
    pct = max(-70.0, min(200.0, float(pct or 0)))
    rows = []
    total_before = total_after = 0
    for product in db.products(active_only=False):
        before = int(product["price_toman"] or 0)
        after = max(1000, int(round(before * (1 + pct / 100.0) / 1000) * 1000))
        total_before += before
        total_after += after
        rows.append({"id": product["id"], "title": product["title_fa"],
                     "before": before, "after": after, "delta": after - before})
    return {"pct": pct, "rows": rows, "total_before": total_before, "total_after": total_after}


def bulk_price_apply(db, pct: float) -> dict[str, Any]:
    """۱۲۰ — اعمال واقعی تغییر گروهی + لاگ."""
    preview = bulk_price_preview(db, pct)
    for row in preview["rows"]:
        if row["after"] != row["before"]:
            db.x("UPDATE products SET price_toman=? WHERE id=?", (row["after"], row["id"]))
    try:
        db.log(0, "bulk_price", f"{preview['pct']}% → {len(preview['rows'])} products")
    except Exception:  # noqa: BLE001
        pass
    return {"applied": len([r for r in preview["rows"] if r["delta"]]), "pct": preview["pct"],
            "total_before": preview["total_before"], "total_after": preview["total_after"]}


def audit_search(db, query: str = "", limit: int = 60) -> list[dict[str, Any]]:
    """۱۲۱ — جست‌وجوی لاگ‌ها."""
    q = (query or "").strip()
    try:
        if q:
            rows = db.q("""SELECT * FROM logs WHERE action LIKE ? OR meta LIKE ?
                           ORDER BY id DESC LIMIT ?""", (f"%{q}%", f"%{q}%", int(limit)))
        else:
            rows = db.q("SELECT * FROM logs ORDER BY id DESC LIMIT ?", (int(limit),))
    except sqlite3.DatabaseError:
        return []
    out = []
    for row in rows:
        keys = row.keys()
        target = ""
        for name in ("meta", "target", "payload"):
            if name in keys and row[name]:
                target = str(row[name])
                break
        out.append({"at": str(row["created_at"] or "")[:19], "action": row["action"],
                    "target": target, "user_id": int(row["user_id"] or 0) if "user_id" in keys else 0})
    return out


def verify_backup(path: str) -> dict[str, Any]:
    """۱۲۲ — بررسی صحت فایل پشتیبان SQLite."""
    import os

    if not path or not os.path.exists(path):
        return {"ok": False, "error": "missing"}
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
    except sqlite3.DatabaseError as exc:
        return {"ok": False, "error": f"open:{exc}"}
    try:
        row = conn.execute("PRAGMA integrity_check(1)").fetchone()
        result = (row[0] if row else "") or ""
        tables = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()
        orders = 0
        try:
            orders = int(conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0])
        except sqlite3.DatabaseError:
            orders = 0
        return {"ok": result.lower() == "ok", "detail": result,
                "tables": int(tables[0] if tables else 0), "orders": orders,
                "size": os.path.getsize(path)}
    except sqlite3.DatabaseError as exc:
        return {"ok": False, "error": str(exc)}
    finally:
        conn.close()


def export_flags(db) -> str:
    """۱۲۳ — خروجی JSON وضعیت همهٔ امکانات."""
    from . import features100 as f2

    payload = {"version": 2, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "flags": {k: f2.on(db, k) for k in f2.BY_KEY}}
    return json.dumps(payload, ensure_ascii=False, indent=1)


def import_flags(db, raw: str) -> dict[str, Any]:
    """۱۲۳ — بازگردانی امکانات از JSON (فقط کلیدهای شناخته‌شده)."""
    from . import features100 as f2

    try:
        data = json.loads(raw or "{}")
    except ValueError:
        return {"ok": False, "error": "bad_json"}
    flags = data.get("flags") if isinstance(data, dict) else None
    if not isinstance(flags, dict):
        return {"ok": False, "error": "bad_format"}
    changed = 0
    unknown = 0
    for key, value in flags.items():
        if key not in f2.BY_KEY:
            unknown += 1
            continue
        if f2.on(db, key) != bool(value):
            changed += 1
        f2.set_feature(db, key, bool(value))
    return {"ok": True, "changed": changed, "unknown": unknown, "total": len(flags)}


# ═══════════════════════════════════════════════ ۵) امنیت
_B32 = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"


def _b32decode(secret: str) -> bytes:
    secret = re.sub(r"[^A-Z2-7]", "", (secret or "").upper())
    if not secret:
        return b""
    bits = "".join(f"{_B32.index(c):05b}" for c in secret)
    out = bytearray()
    for i in range(0, len(bits) - 4, 8):
        out.append(int(bits[i:i + 8], 2))
    return bytes(out)


def new_totp_secret(length: int = 32) -> str:
    import secrets

    return "".join(secrets.choice(_B32) for _ in range(length))


def totp_now(secret: str, at: float | None = None, step: int = 30, digits: int = 6) -> str:
    """۱۲۴ — کد ۶ رقمی TOTP (RFC 6238، SHA1) بدون کتابخانهٔ بیرونی."""
    key = _b32decode(secret)
    if not key:
        return ""
    counter = int((at if at is not None else _now()) // step)
    msg = counter.to_bytes(8, "big")
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = (int.from_bytes(digest[offset:offset + 4], "big") & 0x7FFFFFFF) % (10 ** digits)
    return str(code).zfill(digits)


def totp_verify(secret: str, code: str, at: float | None = None, window: int = 1) -> bool:
    """۱۲۴ — بررسی کد با پنجرهٔ ±۳۰ ثانیه."""
    code = re.sub(r"\D", "", str(code or ""))
    if len(code) != 6 or not secret:
        return False
    base = at if at is not None else _now()
    for drift in range(-window, window + 1):
        if hmac.compare_digest(totp_now(secret, base + drift * 30), code):
            return True
    return False


def totp_uri(secret: str, account: str = "admin", issuer: str = "DigitalXSh") -> str:
    """۱۲۴ — URI برای اسکن در Google Authenticator."""
    return (f"otpauth://totp/{issuer}:{account}?secret={secret}"
            f"&issuer={issuer}&algorithm=SHA1&digits=6&period=30")


def ip_allowed(db, ip: str) -> bool:
    """۱۲۵ — لیست مجاز IP (خالی = همه مجاز)."""
    raw = _s(db, "ip_allowlist", "")
    if not raw.strip():
        return True
    ip = (ip or "").strip()
    for entry in re.split(r"[\s,;]+", raw):
        entry = entry.strip()
        if not entry:
            continue
        if entry == ip:
            return True
        if entry.endswith("*") and ip.startswith(entry[:-1]):
            return True
    return False


def rotation_warnings(db) -> list[dict[str, str]]:
    """۱۲۶ — هشدار چرخش کلیدها/توکن‌ها."""
    out = []
    last = _s(db, "secret_rotated_at", "")
    age_days = None
    if last:
        try:
            age_days = int((_now() - time.mktime(time.strptime(last[:19], "%Y-%m-%dT%H:%M:%S"))) / 86400)
        except (ValueError, TypeError):
            age_days = None
    if age_days is None:
        out.append({"key": "secret_rotated_at", "label": "تاریخ چرخش کلیدها ثبت نشده",
                    "level": "warn", "hint": "در پنل، «کلیدها را چرخش دادم» را بزنید."})
    elif age_days > 90:
        out.append({"key": "secret_rotated_at", "label": f"{age_days} روز از آخرین چرخش گذشته",
                    "level": "danger", "hint": "توکن ربات، کلید درگاه‌ها و رمز پنل را عوض کنید."})
    for name in ("parspal", "vandar", "aban"):
        if _s(db, f"{name}_api_key", ""):
            out.append({"key": f"{name}_api_key", "label": f"کلید {name} فعال است",
                        "level": "ok", "hint": "در صورت لو رفتن، فوراً از پنل درگاه تعویض کنید."})
    return out


def record_login(db, ip: str, ua: str = "") -> dict[str, Any]:
    """۱۲۷ — ثبت ورود پنل و ساخت پیام هشدار."""
    ip = (ip or "").strip()[:60]
    ua = (ua or "").strip()[:120]
    previous = _s(db, "login_alert_last", "")
    stamp = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    payload = f"{stamp} | {ip} | {ua[:60]}"
    db.set_setting("login_alert_last", payload)
    new_ip = previous and previous.split("|")[1].strip() != ip if "|" in previous else False
    text = f"🔐 ورود به پنل\n🕒 {stamp}\n🌐 {ip or '—'}"
    if new_ip:
        text += "\n⚠️ این IP با ورود قبلی متفاوت است."
    return {"text": text, "new_ip": bool(new_ip), "previous": previous,
            "suspicious": bool(new_ip)}


# ═══════════════════════════════════════════════ ۶) تجربهٔ سایت
def merge_recent(items: list[int], pid: int, limit: int = 8) -> list[int]:
    """۱۲۸ — افزودن محصول به فهرست «اخیراً دیده‌شده» بدون تکرار."""
    out = [int(x) for x in (items or []) if str(x).isdigit() or isinstance(x, int)]
    pid = int(pid)
    out = [x for x in out if x != pid]
    out.insert(0, pid)
    return out[:max(1, int(limit or 8))]


def palette_items(db, lang: str = "fa") -> list[dict[str, str]]:
    """۱۲۹ — فهرست جست‌وجوی سریع (محصولات + صفحات + دستورها)."""
    items: list[dict[str, str]] = []
    for product in db.products(active_only=False):
        if not int(product["active"] or 1):
            continue
        title = product["title_fa"] or product["title_en"] or ""
        items.append({"type": "product", "title": title,
                      "sub": f"{int(product['price_toman'] or 0):,} تومان".replace(",", "٬"),
                      "id": str(product["id"]), "url": f"/#order?p={product['id']}"})
    pages = [
        ("داشبورد", "/fa/dashboard"), ("پیگیری سفارش", "/fa/track"),
        ("حساب کاربری", "/account"), ("اپلیکیشن", "/app"),
        ("وبلاگ", "/blog"), ("تماس با ما", "/fa/contact"), ("وضعیت سرویس", "/fa/status"),
    ]
    for title, url in pages:
        items.append({"type": "page", "title": title, "sub": url, "id": "", "url": url})
    items.append({"type": "action", "title": "خرید از ربات", "sub": "Telegram",
                  "id": "", "url": "https://t.me/digitalxshagent"})
    return items


def offline_payload(db) -> dict[str, Any]:
    """۱۳۰ — کاتالوگ سبک برای سرویس‌ورکر + checksum."""
    products = []
    for product in db.products(active_only=False):
        if not int(product["active"] or 1):
            continue
        products.append({"id": product["id"], "t": product["title_fa"],
                         "p": int(product["price_toman"] or 0),
                         "e": product["emoji"] or "📦", "s": int(product["stock"] or 0)})
    raw = json.dumps(products, ensure_ascii=False, sort_keys=True).encode()
    return {"v": 2, "at": int(_now()), "products": products,
            "checksum": hashlib.sha256(raw).hexdigest()[:16]}


# ── نمای کلی برای پنل/ربات
def overview(db) -> list[dict[str, Any]]:
    """خلاصهٔ ۳۰ قابلیت با وضعیت و شمارهٔ نمایشی."""
    from . import features100 as f2

    return [{"n": f["n"], "key": f["key"], "fa": f["fa"], "group": f["group"],
             "enabled": f2.on(db, f["key"])} for f in FEATURES]
