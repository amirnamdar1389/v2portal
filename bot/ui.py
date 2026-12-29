"""DigitalXSh bot — texts (fa/en) and keyboard helpers."""
from __future__ import annotations

from typing import Any

# ─────────────────────────────────────────────────────────────── texts
TEXTS: dict[str, dict[str, str]] = {
    "welcome": {
        "fa": "سلام <b>{name}</b> 👋\nبه <b>دیجیتال ایکسش</b> خوش آمدید.\n\n"
              "💎 پریمیوم · ⭐ استارز · 🎁 گرام · 🚀 بوست\n"
              "«گران نخرید، ارزان بخرید»\n\nاز منوی زیر انتخاب کنید:",
        "en": "Hi <b>{name}</b> 👋\nWelcome to <b>DigitalXSh</b>.\n\n"
              "💎 Premium · ⭐ Stars · 🎁 Gram · 🚀 Boosts\n"
              "“Don’t overpay, buy for less”\n\nPick an option below:",
    },
    "menu_shop": {"fa": "🛍 فروشگاه", "en": "🛍 Shop"},
    "menu_orders": {"fa": "🧾 سفارش‌های من", "en": "🧾 My orders"},
    "menu_profile": {"fa": "👤 پروفایل", "en": "👤 Profile"},
    "menu_invite": {"fa": "🎁 دعوت دوستان", "en": "🎁 Invite friends"},
    "menu_support": {"fa": "🆘 پشتیبانی", "en": "🆘 Support"},
    "menu_rules": {"fa": "📜 قوانین", "en": "📜 Rules"},
    "menu_admin": {"fa": "🛡 پنل مدیریت", "en": "🛡 Admin panel"},
    "menu_back": {"fa": "⬅️ بازگشت", "en": "⬅️ Back"},
    "menu_home": {"fa": "🏠 منوی اصلی", "en": "🏠 Main menu"},
    "shop_title": {"fa": "🛍 <b>فروشگاه</b>\nدسته‌بندی مورد نظر را انتخاب کنید:", "en": "🛍 <b>Shop</b>\nChoose a category:"},
    "cat_empty": {"fa": "این دسته فعلاً محصولی ندارد.", "en": "This category has no products yet."},
    "cat_products": {"fa": "🗂 <b>{title}</b>\nیک محصول را انتخاب کنید:", "en": "🗂 <b>{title}</b>\nPick a product:"},
    "price_negotiable": {"fa": "قیمت توافقی", "en": "Negotiable price"},
    "product_card": {
        "fa": "{emoji} <b>{title}</b>\n\n{desc}\n\n"
              "💰 قیمت: <b>{price}</b>\n⭐ معادل استارز: <b>{stars}</b>\n"
              "📦 موجودی: <b>{stock}</b>\n⏱ تحویل: <b>{delivery}</b>",
        "en": "{emoji} <b>{title}</b>\n\n{desc}\n\n"
              "💰 Price: <b>{price}</b>\n⭐ Stars equivalent: <b>{stars}</b>\n"
              "📦 Stock: <b>{stock}</b>\n⏱ Delivery: <b>{delivery}</b>",
    },
    "buy_now": {"fa": "🛒 خرید", "en": "🛒 Buy"},
    "out_of_stock": {"fa": "❌ ناموجود", "en": "❌ Out of stock"},
    "choose_qty": {"fa": "🔢 تعداد را انتخاب کنید:", "en": "🔢 Choose quantity:"},
    "qty_btn": {"fa": "{n}", "en": "{n}"},
    "confirm_qty": {"fa": "✅ ادامه", "en": "✅ Continue"},
    "choose_payment": {
        "fa": "💳 <b>روش پرداخت</b>\nمبلغ قابل پرداخت: <b>{total}</b>\n\nروش را انتخاب کنید:",
        "en": "💳 <b>Payment method</b>\nAmount due: <b>{total}</b>\n\nChoose a method:",
    },
    "pay_stars": {"fa": "⭐ پرداخت با استارز", "en": "⭐ Pay with Stars"},
    "pay_card": {"fa": "💳 کارت به کارت", "en": "💳 Card transfer"},
    "pay_gram": {"fa": "🎁 پرداخت با گرام/TON", "en": "🎁 Pay with Gram/TON"},
    "pay_wallet": {"fa": "👛 کیف پول", "en": "👛 Wallet"},
    "pay_usdt": {"fa": "🪙 USDT (TRC20)", "en": "🪙 USDT (TRC20)"},
    "coupon_btn": {"fa": "🎟 کد تخفیف", "en": "🎟 Coupon"},
    "coupon_prompt": {"fa": "کد تخفیف را ارسال کنید:", "en": "Send the coupon code:"},
    "coupon_ok": {"fa": "✅ کد اعمال شد — {percent}٪ تخفیف.", "en": "✅ Coupon applied — {percent}% off."},
    "coupon_bad": {"fa": "❌ کد تخفیف معتبر نیست یا منقضی شده.", "en": "❌ Invalid or expired coupon."},
    "card_instructions": {
        "fa": "💳 <b>کارت به کارت</b>\n\nمبلغ: <b>{total}</b>\nشماره کارت:\n<code>{card}</code>\nبه نام: <b>{holder}</b>\n\n"
              "پس از واریز، <b>عکس رسید</b> را همین‌جا ارسال کنید.\nکد سفارش: <code>{code}</code>",
        "en": "💳 <b>Card transfer</b>\n\nAmount: <b>{total}</b>\nCard number:\n<code>{card}</code>\nHolder: <b>{holder}</b>\n\n"
              "After paying, send a <b>photo of the receipt</b> here.\nOrder: <code>{code}</code>",
    },
    "gram_instructions": {
        "fa": "🎁 <b>پرداخت با گرام / TON</b>\n\nمعادل: <b>{ton}</b> TON\nآدرس:\n<code>{addr}</code>\n\n"
              "هش تراکنش را ارسال کنید. کد سفارش: <code>{code}</code>",
        "en": "🎁 <b>Pay with Gram / TON</b>\n\nAmount: <b>{ton}</b> TON\nAddress:\n<code>{addr}</code>\n\n"
              "Send the transaction hash. Order: <code>{code}</code>",
    },
    "usdt_instructions": {
        "fa": "🪙 <b>USDT (TRC20)</b>\nآدرس:\n<code>{addr}</code>\n\nهش تراکنش را ارسال کنید.",
        "en": "🪙 <b>USDT (TRC20)</b>\nAddress:\n<code>{addr}</code>\n\nSend the transaction hash.",
    },
    "order_created": {
        "fa": "🧾 <b>سفارش ثبت شد</b>\nکد: <code>{code}</code>\nمحصول: {title}\nتعداد: {qty}\nمبلغ: <b>{total}</b>\n\n"
              "وضعیت: در انتظار تأیید پرداخت ⏳",
        "en": "🧾 <b>Order created</b>\nCode: <code>{code}</code>\nProduct: {title}\nQty: {qty}\nTotal: <b>{total}</b>\n\n"
              "Status: awaiting payment confirmation ⏳",
    },
    "order_approved": {
        "fa": "✅ <b>سفارش تأیید شد</b>\nکد: <code>{code}</code>\n\n{delivery}\n\nاز خرید شما سپاسگزاریم 💙",
        "en": "✅ <b>Order approved</b>\nCode: <code>{code}</code>\n\n{delivery}\n\nThank you for your purchase 💙",
    },
    "order_rejected": {
        "fa": "❌ سفارش <code>{code}</code> رد شد.\nدلیل: {reason}\n\nبرای پیگیری با پشتیبانی در تماس باشید.",
        "en": "❌ Order <code>{code}</code> was rejected.\nReason: {reason}\n\nContact support for details.",
    },
    "orders_empty": {"fa": "هنوز سفارشی ثبت نکرده‌اید.", "en": "You have no orders yet."},
    "orders_title": {"fa": "🧾 <b>سفارش‌های من</b>", "en": "🧾 <b>My orders</b>"},
    "status_pending": {"fa": "⏳ در انتظار", "en": "⏳ Pending"},
    "status_approved": {"fa": "✅ تأیید شده", "en": "✅ Approved"},
    "status_rejected": {"fa": "❌ رد شده", "en": "❌ Rejected"},
    "profile": {
        "fa": "👤 <b>پروفایل</b>\n\nآیدی: <code>{uid}</code>\nنام: {name}\n"
              "🧾 تعداد سفارش: <b>{orders}</b>\n💸 مجموع خرید: <b>{spend}</b>\n👛 کیف پول: <b>{wallet}</b>\n"
              "🔗 لینک دعوت: {ref}",
        "en": "👤 <b>Profile</b>\n\nID: <code>{uid}</code>\nName: {name}\n"
              "🧾 Orders: <b>{orders}</b>\n💸 Total spent: <b>{spend}</b>\n👛 Wallet: <b>{wallet}</b>\n"
              "🔗 Invite link: {ref}",
    },
    "invite_text": {
        "fa": "🎁 <b>دعوت دوستان</b>\n\nبا هر دعوت و اولین خرید دوستتان، <b>{percent}٪</b> از مبلغ به کیف پول شما اضافه می‌شود.\n\n"
              "لینک اختصاصی شما:\n{link}",
        "en": "🎁 <b>Invite friends</b>\n\nFor every invited friend’s first purchase you get <b>{percent}%</b> in your wallet.\n\n"
              "Your link:\n{link}",
    },
    "support_prompt": {"fa": "🆘 پیام خود را بنویسید؛ تیم پشتیبانی پاسخ می‌دهد.", "en": "🆘 Write your message — support will reply."},
    "support_sent": {"fa": "✅ پیام شما ثبت شد. به‌زودی پاسخ می‌دهیم.", "en": "✅ Your message was recorded. We reply soon."},
    "must_join": {
        "fa": "🔒 برای استفاده از ربات ابتدا در کانال ما عضو شوید:\n{channel}\n\nسپس روی «عضو شدم» بزنید.",
        "en": "🔒 Please join our channel first:\n{channel}\n\nThen tap “I joined”.",
    },
    "join_btn": {"fa": "📣 عضویت در کانال", "en": "📣 Join channel"},
    "joined_btn": {"fa": "✅ عضو شدم", "en": "✅ I joined"},
    "not_joined": {"fa": "❌ هنوز عضو نشده‌اید.", "en": "❌ You have not joined yet."},
    "banned": {"fa": "⛔️ دسترسی شما محدود شده است.", "en": "⛔️ Your access is restricted."},
    "admin_only": {"fa": "⛔️ این بخش فقط برای مدیران است.", "en": "⛔️ Admins only."},
    # admin
    "adm_title": {"fa": "🛡 <b>پنل مدیریت</b>\nیکی را انتخاب کنید:", "en": "🛡 <b>Admin panel</b>\nPick an option:"},
    "adm_stats_btn": {"fa": "📊 آمار", "en": "📊 Stats"},
    "adm_orders_btn": {"fa": "🧾 سفارش‌ها", "en": "🧾 Orders"},
    "adm_products_btn": {"fa": "📦 محصولات", "en": "📦 Products"},
    "adm_cats_btn": {"fa": "🗂 دسته‌بندی‌ها", "en": "🗂 Categories"},
    "adm_coupons_btn": {"fa": "🎟 کدهای تخفیف", "en": "🎟 Coupons"},
    "adm_broadcast_btn": {"fa": "📢 ارسال همگانی", "en": "📢 Broadcast"},
    "adm_users_btn": {"fa": "👥 کاربران", "en": "👥 Users"},
    "adm_settings_btn": {"fa": "⚙️ تنظیمات", "en": "⚙️ Settings"},
    "adm_export_btn": {"fa": "📤 خروجی CSV سفارش‌ها", "en": "📤 Export orders CSV"},
    "adm_tickets_btn": {"fa": "🆘 تیکت‌ها", "en": "🆘 Tickets"},
    "adm_stats": {
        "fa": "📊 <b>آمار</b>\n\n👥 کاربران: <b>{users}</b>\n🧾 سفارش‌ها: <b>{orders_all}</b> "
              "(در انتظار: <b>{pending}</b>)\n✅ تأییدشده: <b>{approved}</b>\n"
              "💸 درآمد کل: <b>{revenue}</b>\n📈 امروز: <b>{today_orders}</b> سفارش — <b>{today_revenue}</b>\n"
              "📦 محصولات: <b>{products}</b> · 🗂 دسته‌ها: <b>{categories}</b>",
        "en": "📊 <b>Stats</b>\n\n👥 Users: <b>{users}</b>\n🧾 Orders: <b>{orders_all}</b> "
              "(pending: <b>{pending}</b>)\n✅ Approved: <b>{approved}</b>\n"
              "💸 Revenue: <b>{revenue}</b>\n📈 Today: <b>{today_orders}</b> orders — <b>{today_revenue}</b>\n"
              "📦 Products: <b>{products}</b> · 🗂 Categories: <b>{categories}</b>",
    },
    "adm_pending": {"fa": "⏳ <b>سفارش‌های در انتظار</b>\n{list}", "en": "⏳ <b>Pending orders</b>\n{list}"},
    "adm_no_pending": {"fa": "سفارش در انتظاری وجود ندارد ✅", "en": "No pending orders ✅"},
    "adm_order_card": {
        "fa": "🧾 <code>{code}</code>\n👤 کاربر: <code>{uid}</code>\n📦 {title} × {qty}\n"
              "💸 مبلغ: <b>{total}</b>\n💳 روش: {method}\n🔖 مرجع: {ref}\n🕒 {created}",
        "en": "🧾 <code>{code}</code>\n👤 User: <code>{uid}</code>\n📦 {title} × {qty}\n"
              "💸 Total: <b>{total}</b>\n💳 Method: {method}\n🔖 Ref: {ref}\n🕒 {created}",
    },
    "adm_approve": {"fa": "✅ تأیید", "en": "✅ Approve"},
    "adm_reject": {"fa": "❌ رد", "en": "❌ Reject"},
    "adm_new_order": {"fa": "🔔 <b>سفارش جدید</b>\n{card}", "en": "🔔 <b>New order</b>\n{card}"},
    "adm_reject_reason": {"fa": "دلیل رد سفارش <code>{code}</code> را بنویسید:", "en": "Send the rejection reason for <code>{code}</code>:"},
    "adm_products": {"fa": "📦 <b>محصولات</b> ({count})\nیکی را برای ویرایش انتخاب کنید:", "en": "📦 <b>Products</b> ({count})\nPick one to edit:"},
    "adm_add_product": {"fa": "➕ محصول جدید", "en": "➕ New product"},
    "adm_add_cat": {"fa": "➕ دسته جدید", "en": "➕ New category"},
    "adm_add_coupon": {"fa": "➕ کد تخفیف جدید", "en": "➕ New coupon"},
    "adm_ask_title": {"fa": "نام محصول (فارسی) را بنویسید:", "en": "Send the product title:"},
    "adm_ask_emoji": {"fa": "یک ایموجی برای محصول بفرستید (مثلاً 💎):", "en": "Send an emoji for the product (e.g. 💎):"},
    "adm_ask_price": {"fa": "قیمت به تومان؟ (۰ = توافقی)", "en": "Price in Toman? (0 = negotiable)"},
    "adm_ask_stars": {"fa": "معادل قیمت به استارز؟", "en": "Stars equivalent price?"},
    "adm_ask_stock": {"fa": "موجودی؟", "en": "Stock?"},
    "adm_ask_desc": {"fa": "توضیح کوتاه محصول:", "en": "Short description:"},
    "adm_ask_delivery": {"fa": "زمان تحویل (مثلاً ۱ تا ۵ دقیقه):", "en": "Delivery time (e.g. 1–5 minutes):"},
    "adm_ask_category": {"fa": "دسته‌بندی محصول را انتخاب کنید:", "en": "Choose the product category:"},
    "adm_saved": {"fa": "✅ ذخیره شد.", "en": "✅ Saved."},
    "adm_product_saved": {"fa": "✅ محصول «{title}» ساخته شد.", "en": "✅ Product “{title}” created."},
    "adm_ask_cat_title": {"fa": "نام دسته (فارسی) را بنویسید:", "en": "Send the category title:"},
    "adm_ask_cat_emoji": {"fa": "ایموجی دسته؟", "en": "Category emoji?"},
    "adm_cat_saved": {"fa": "✅ دسته ساخته شد.", "en": "✅ Category created."},
    "adm_ask_cpn_code": {"fa": "کد تخفیف را بنویسید (مثلاً OFF20):", "en": "Send the coupon code (e.g. OFF20):"},
    "adm_ask_cpn_percent": {"fa": "درصد تخفیف؟ (۱ تا ۹۰)", "en": "Discount percent? (1–90)"},
    "adm_ask_cpn_uses": {"fa": "حداکثر استفاده؟ (۰ = بی‌نهایت)", "en": "Max uses? (0 = unlimited)"},
    "adm_coupons_list": {"fa": "🎟 <b>کدهای تخفیف</b>\n{list}", "en": "🎟 <b>Coupons</b>\n{list}"},
    "adm_broadcast_prompt": {"fa": "📢 متن پیام همگانی را بفرستید:", "en": "📢 Send the broadcast text:"},
    "adm_broadcast_confirm": {"fa": "این پیام برای <b>{count}</b> کاربر ارسال شود؟", "en": "Send this message to <b>{count}</b> users?"},
    "adm_broadcast_done": {"fa": "📢 ارسال شد: {sent} ✅ / {failed} ❌", "en": "📢 Sent: {sent} ✅ / {failed} ❌"},
    "adm_users_list": {"fa": "👥 <b>کاربران</b> ({count})\n{list}", "en": "👥 <b>Users</b> ({count})\n{list}"},
    "adm_settings": {
        "fa": "⚙️ <b>تنظیمات</b>\n\n📣 کانال: {channel}\n🔒 عضویت اجباری: {join}\n"
              "💳 کارت: {card}\n🪙 TON: {ton}\n🎁 پاداش دعوت: {reward}٪",
        "en": "⚙️ <b>Settings</b>\n\n📣 Channel: {channel}\n🔒 Force join: {join}\n"
              "💳 Card: {card}\n🪙 TON: {ton}\n🎁 Referral reward: {reward}%",
    },
    "adm_set_channel": {"fa": "📣 کانال", "en": "📣 Channel"},
    "adm_set_card": {"fa": "💳 شماره کارت", "en": "💳 Card"},
    "adm_set_card_holder": {"fa": "👤 نام صاحب کارت", "en": "👤 Card holder"},
    "adm_set_ton": {"fa": "🪙 آدرس TON", "en": "🪙 TON address"},
    "adm_set_usdt": {"fa": "🪙 آدرس USDT", "en": "🪙 USDT address"},
    "adm_set_join": {"fa": "🔒 عضویت اجباری", "en": "🔒 Force join"},
    "adm_set_reward": {"fa": "🎁 درصد پاداش", "en": "🎁 Reward %"},
    "adm_ask_value": {"fa": "مقدار جدید را بفرستید:", "en": "Send the new value:"},
    "adm_tickets": {"fa": "🆘 <b>تیکت‌های باز</b>\n{list}", "en": "🆘 <b>Open tickets</b>\n{list}"},
    "adm_reply_ticket": {"fa": "✍️ پاسخ", "en": "✍️ Reply"},
    "adm_ask_reply": {"fa": "پاسخ خود را بنویسید:", "en": "Write your reply:"},
    "adm_reply_sent": {"fa": "✅ پاسخ ارسال شد.", "en": "✅ Reply sent."},
    "denied": {"fa": "دسترسی ندارید.", "en": "Access denied."},
    "error": {"fa": "خطایی رخ داد. دوباره تلاش کنید.", "en": "Something went wrong. Try again."},
    "cancelled": {"fa": "لغو شد.", "en": "Cancelled."},
    "language": {"fa": "🌐 زبان", "en": "🌐 Language"},
    "lang_set": {"fa": "✅ زبان روی فارسی تنظیم شد.", "en": "✅ Language set to English."},
    "payment_success": {
        "fa": "⭐ پرداخت استارز تأیید شد. سفارش <code>{code}</code> در حال پردازش است.",
        "en": "⭐ Stars payment confirmed. Order <code>{code}</code> is being processed.",
    },
    "need_config": {
        "fa": "⚙️ ربات هنوز تنظیم نشده است. برای راه‌اندازی به پنل وب <b>/bot</b> بروید.",
        "en": "⚙️ The bot is not configured yet. Open the web panel at <b>/bot</b>.",
    },
}


def T(lang: str, key: str, **kw: Any) -> str:
    entry = TEXTS.get(key, {})
    text = entry.get(lang) or entry.get("fa") or entry.get("en") or key
    try:
        return text.format(**kw) if kw else text
    except (KeyError, IndexError):
        return text


# ──────────────────────────────────────────────────────────── keyboards
STYLES = ("primary", "success", "danger")


def btn(text: str, data: str, style: str | None = None, icon: str | None = None) -> dict:
    """Inline button. `style` = primary/success/danger (Bot API 9.4).

    Button text can't contain `<tg-emoji>`, so `icon` is the *id* of a custom
    emoji (`icon_custom_emoji_id`); the emoji is also stripped from the caption
    if it sneaks in (keeps labels clean and the glass look tidy).
    """
    out: dict = {"text": text, "callback_data": data[:64]}
    if style in STYLES:
        out["style"] = style
    if icon:
        out["icon_custom_emoji_id"] = str(icon)
    return out


def url_btn(text: str, url: str, style: str | None = None, icon: str | None = None) -> dict:
    out: dict = {"text": text, "url": url}
    if style in STYLES:
        out["style"] = style
    if icon:
        out["icon_custom_emoji_id"] = str(icon)
    return out


def kb(*rows: list[dict]) -> dict:
    return {"inline_keyboard": [list(r) for r in rows if r]}


def main_menu(lang: str, is_admin: bool) -> dict:
    rows = [
        [btn(T(lang, "menu_shop"), "shop", style="primary")],
        [btn(T(lang, "menu_rates"), "rates"), btn(T(lang, "menu_calc"), "calc")],
        [btn(T(lang, "menu_orders"), "orders"), btn(T(lang, "menu_profile"), "profile")],
        [btn(T(lang, "menu_track"), "track"), btn(T(lang, "menu_alerts"), "alert:list")],
        [btn(T(lang, "menu_invite"), "invite"), btn(T(lang, "menu_support"), "support")],
        [btn(T(lang, "menu_rules"), "rules"), btn(T(lang, "language"), "lang:switch")],
    ]
    if is_admin:
        rows.append([btn(T(lang, "menu_admin"), "adm", style="success")])
    return kb(*rows)


def back_row(lang: str, data: str = "m") -> list[dict]:
    return [btn(T(lang, "menu_back"), data), btn(T(lang, "menu_home"), "m")]


def fmt_money(amount: int, lang: str = "fa") -> str:
    try:
        num = f"{int(amount):,}".replace(",", "٬") if lang == "fa" else f"{int(amount):,}"
    except Exception:  # noqa: BLE001
        num = str(amount)
    return f"{num} {'تومان' if lang == 'fa' else 'Toman'}"


STATUS_LABELS = {
    "pending": {"fa": "در انتظار پرداخت", "en": "Awaiting payment"},
    "review": {"fa": "در حال بررسی", "en": "Under review"},
    "approved": {"fa": "تأیید و تحویل شد", "en": "Approved & delivered"},
    "rejected": {"fa": "رد شده", "en": "Rejected"},
    "canceled": {"fa": "لغو شده", "en": "Cancelled"},
}


def status_label(status: str, lang: str = "fa") -> str:
    entry = STATUS_LABELS.get((status or "").lower(), {})
    return entry.get(lang) or entry.get("fa") or (status or "—")


def fmt_stars(amount: int) -> str:
    return f"⭐ {int(amount):,}"


# ───────────────────────────────────────────── v1.4.0 texts (live prices etc.)
TEXTS.update({
    "menu_rates": {"fa": "💱 نرخ لحظه‌ای", "en": "💱 Live rates"},
    "menu_calc": {"fa": "🧮 محاسبه‌گر قیمت", "en": "🧮 Price calculator"},
    "menu_track": {"fa": "🔎 پیگیری سفارش", "en": "🔎 Track order"},
    "menu_alerts": {"fa": "🔔 هشدار قیمت", "en": "🔔 Price alerts"},

    "rates_title": {
        "fa": "<b>💱 نرخ لحظه‌ای بازار</b>\n\n"
              "🇺🇸 دلار: <b>{usd}</b>\n"
              "💎 گرام (TON): <b>{ton_toman}</b>  ·  ${ton_usd}\n"
              "⭐️ استارز: <b>{stars}</b> برای هر استارز\n"
              "🕒 آخرین به‌روزرسانی: {age}\n\n"
              "<i>قیمت محصولات با همین نرخ‌ها محاسبه می‌شود؛ دیگر قیمت دستی نداریم.</i>",
        "en": "<b>💱 Live market rates</b>\n\n"
              "🇺🇸 USD: <b>{usd}</b>\n"
              "💎 Gram (TON): <b>{ton_toman}</b>  ·  ${ton_usd}\n"
              "⭐️ Stars: <b>{stars}</b> per star\n"
              "🕒 Updated: {age}\n\n"
              "<i>Product prices are computed from these rates.</i>"},
    "rates_refresh": {"fa": "🔄 به‌روزرسانی نرخ", "en": "🔄 Refresh rates"},
    "rates_stale": {"fa": "⚠️ نرخ‌ها قدیمی هستند — در حال به‌روزرسانی…",
                    "en": "⚠️ Rates are stale — refreshing…"},
    "rates_error": {"fa": "فعلاً نرخ‌ها در دسترس نیست؛ کمی بعد دوباره تلاش کنید.",
                    "en": "Rates are unavailable right now, try again shortly."},

    "calc_title": {
        "fa": "<b>🧮 محاسبه‌گر قیمت</b>\n\nعدد استارز یا مقدار گرام را بفرستید:\n"
              "• <code>100</code> → قیمت ۱۰۰ استارز\n• <code>2.5 TON</code> یا <code>2.5 gram</code> → قیمت گرام",
        "en": "<b>🧮 Price calculator</b>\n\nSend a number of Stars or an amount of Gram:\n"
              "• <code>100</code> → price for 100 Stars\n• <code>2.5 TON</code> or <code>2.5 gram</code> → Gram price"},
    "calc_result": {
        "fa": "⭐️ <b>{stars}</b> استارز ≈ <b>{stars_price}</b>\n💎 <b>{ton}</b> گرام ≈ <b>{ton_price}</b>\n\n"
              "<i>نرخ لحظه‌ای: {line}</i>",
        "en": "⭐️ <b>{stars}</b> Stars ≈ <b>{stars_price}</b>\n💎 <b>{ton}</b> Gram ≈ <b>{ton_price}</b>\n\n"
              "<i>Live: {line}</i>"},
    "calc_hint": {"fa": "مثلاً <code>500</code> یا <code>1.5 ton</code> را بفرستید.",
                  "en": "Send e.g. <code>500</code> or <code>1.5 ton</code>."},

    "alert_title": {
        "fa": "<b>🔔 هشدار قیمت</b>\n\nقیمت هدف گرام به تومان را بفرستید تا وقتی به آن رسید خبرتان کنم.\n"
              "مثال: <code>65000</code>\n\n{hint}",
        "en": "<b>🔔 Price alerts</b>\n\nSend a target Gram price in Toman and I'll ping you when it hits.\n"
              "Example: <code>65000</code>\n\n{hint}"},
    "alert_set": {"fa": "✅ هشدار ثبت شد: وقتی گرام به {target} برسد خبر می‌دهم.",
                  "en": "✅ Alert saved: I'll ping you when Gram reaches {target}."},
    "alert_none": {"fa": "هنوز هشداری ثبت نکرده‌اید.", "en": "You have no alerts yet."},
    "alert_list": {"fa": "<b>🔔 هشدارهای فعال</b>\n\n{items}", "en": "<b>🔔 Active alerts</b>\n\n{items}"},
    "alert_fired": {"fa": "🔔 <b>قیمت هدف رسید!</b>\n\nگرام الان {price} است (هدف شما: {target}).",
                    "en": "🔔 <b>Target hit!</b>\n\nGram is now {price} (your target: {target})."},
    "alert_clear": {"fa": "🗑 پاک کردن هشدارها", "en": "🗑 Clear alerts"},
    "alert_cleared": {"fa": "همه هشدارها پاک شد.", "en": "All alerts cleared."},

    "track_prompt": {"fa": "🔎 کد سفارش را بفرستید (مثل <code>DXS-4F2A9C</code>).",
                     "en": "🔎 Send your order code (e.g. <code>DXS-4F2A9C</code>)."},
    "track_found": {
        "fa": "🔎 <b>سفارش {code}</b>\n\nمحصول: {title}\nمبلغ: {total}\nوضعیت: {status}\nزمان: {when}",
        "en": "🔎 <b>Order {code}</b>\n\nItem: {title}\nAmount: {total}\nStatus: {status}\nWhen: {when}"},
    "track_missing": {"fa": "سفارشی با این کد پیدا نشد.", "en": "No order found with that code."},

    "top_title": {"fa": "<b>🏆 برترین دعوت‌کنندگان</b>\n\n{items}",
                  "en": "<b>🏆 Top inviters</b>\n\n{items}"},
    "top_empty": {"fa": "هنوز کسی دعوت نکرده — اولین نفر باشید!",
                  "en": "No invites yet — be the first!"},

    "status_title": {
        "fa": "<b>📊 وضعیت سرویس</b>\n\nسایت: {site}\nربات: {bot}\nنرخ‌ها: {rates}\nسفارش‌ها: {orders}",
        "en": "<b>📊 Service status</b>\n\nSite: {site}\nBot: {bot}\nRates: {rates}\nOrders: {orders}"},

    "stars_pay_disabled": {
        "fa": "پرداخت با استارز غیرفعال است — برای خرید استارز از کارت به کارت، گرام یا کیف پول استفاده کنید.",
        "en": "Stars payment is disabled — pay by card, Gram or wallet to buy Stars."},

    "live_badge": {"fa": "نرخ لحظه‌ای", "en": "live price"},
    "price_stale_warn": {"fa": "⚠️ نرخ لحظه‌ای در دسترس نیست؛ قیمت آخرین نرخ معتبر است.",
                         "en": "⚠️ Live rate unavailable; showing the last known price."},

    "adm_rates_btn": {"fa": "💱 نرخ‌ها", "en": "💱 Rates"},
    "adm_rates": {
        "fa": "<b>💱 نرخ‌های فعلی</b>\n\nدلار: {usd}\nگرام: {ton} (${ton_usd})\nاستارز: {stars}\n"
              "منبع: {source}\nبه‌روزرسانی: {age}\n\nمارک‌آپ گرام: {ton_markup}٪ · مارک‌آپ استارز: {stars_markup}٪\n"
              "نرخ دستی دلار: {manual}",
        "en": "<b>💱 Current rates</b>\n\nUSD: {usd}\nGram: {ton} (${ton_usd})\nStars: {stars}\n"
              "Source: {source}\nUpdated: {age}\n\nGram markup: {ton_markup}% · Stars markup: {stars_markup}%\n"
              "Manual USD: {manual}"},
    "adm_ask_manual_rate": {"fa": "نرخ دستی دلار (تومان) را بفرستید — 0 برای غیرفعال کردن:",
                            "en": "Send manual USD rate in Toman — 0 to disable:"},
    "adm_ask_stars_usd": {"fa": "قیمت دلاری هر استارز (مثلاً 0.0175):",
                          "en": "USD price per Star (e.g. 0.0175):"},
    "adm_ask_stars_markup": {"fa": "درصد مارک‌آپ استارز:", "en": "Stars markup percent:"},
    "adm_ask_ton_markup": {"fa": "درصد مارک‌آپ گرام:", "en": "Gram markup percent:"},
    "adm_rates_saved": {"fa": "✅ نرخ‌ها ذخیره شد.", "en": "✅ Rates saved."},

    "adm_emoji_btn": {"fa": "😀 ایموجی پرمیوم", "en": "😀 Premium emoji"},
    "adm_emoji_help": {
        "fa": "<b>😀 ایموجی پرمیوم</b>\n\nوضعیت: {state}\nتعداد شناسه‌ها: {count}\n\n"
              "برای افزودن، یک ایموجی پرمیوم را برای ربات بفرستید؛ شناسه‌اش را می‌گیرم و ذخیره می‌کنم.\n"
              "برای خاموش/روشن: <code>/emoji off</code> یا <code>/emoji on</code>",
        "en": "<b>😀 Premium emoji</b>\n\nState: {state}\nIDs: {count}\n\n"
              "Send any premium emoji to the bot and I'll capture its id.\n"
              "Toggle with <code>/emoji off</code> / <code>/emoji on</code>"},
    "adm_emoji_seen": {"fa": "✅ شناسه ثبت شد: <code>{id}</code>\nاز این پس به‌عنوان «{emoji}» استفاده می‌شود.",
                       "en": "✅ Saved id <code>{id}</code> for {emoji}."},
    "adm_emoji_off": {"fa": "ایموجی پرمیوم خاموش شد.", "en": "Premium emoji disabled."},
    "adm_emoji_on": {"fa": "ایموجی پرمیوم روشن شد.", "en": "Premium emoji enabled."},
})
