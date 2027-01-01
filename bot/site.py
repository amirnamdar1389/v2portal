"""DigitalXSh — website ⇄ bot bridge (v1.5.0).

Everything that the website needs in order to share accounts, orders and the
reporting pipeline with the Telegram bot lives here, so the panel HTTP layer
stays a thin adapter:

* scrypt password hashing (no external deps)
* site accounts / sessions (stored in SQLite next to the bot data)
* checkout → real `orders` rows with ``source='site'``
* the very same admin + sales-report-group notifications the bot sends
"""
from __future__ import annotations

import hashlib
import hmac
import html
import json
import logging
import secrets
import sqlite3
import time
from typing import Any

from . import emoji as emoji_lib
from . import aban as aban_lib
from . import gateways as gw_lib
from . import features as feat_lib
from . import features100 as f2_lib
from . import ui
from .api import Api, TelegramError

log = logging.getLogger("dxs.site")

SCRYPT_N = 2 ** 14
SCRYPT_R = 8
SCRYPT_P = 1


def esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=False)


# ─────────────────────────────────────────────────────────── passwords
def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(salt),
                            n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, dklen=32)
    return digest.hex(), salt


def verify_password(password: str, stored_hash: str, salt: str) -> bool:
    try:
        candidate, _ = hash_password(password, salt)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(candidate, stored_hash or "")


def valid_email(email: str) -> bool:
    email = (email or "").strip().lower()
    if len(email) > 120 or email.count("@") != 1:
        return False
    name, _, domain = email.partition("@")
    return bool(name) and "." in domain and not domain.startswith(".") and " " not in email


# ─────────────────────────────────────────────────────────── notifications
def buyer_line(store: Any, order: sqlite3.Row) -> str:
    user = store.user(order["user_id"])
    username = ((user["username"] if user else "") or order["buyer_username"] or "").lstrip("@")
    handle = f"@{username}" if username else "—"
    name = (user["first_name"] if user else "") or "—"
    return f"{esc(handle)} · <code>{order['user_id']}</code> · {esc(name)}"


def report_order(store: Any, cfg: dict[str, Any] | None, api: Api | None, order: sqlite3.Row,
                 event: str = "new") -> bool:
    """Mirror an order event into the sales-report group (if configured)."""
    if not order:
        return False
    chat = (store.setting("report_chat_id", "") or "").strip()
    if not chat or api is None:
        return False
    try:
        chat_id = int(chat)
    except ValueError:
        return False
    head = {
        "new": "🆕 سفارش تازه",
        "receipt": "🧾 رسید پرداخت",
        "approved": "✅ سفارش تأیید شد",
        "rejected": "❌ سفارش رد شد",
        "site": "🌐 سفارش از سایت",
        "paid": "💰 پرداخت انجام شد",
    }.get(event, "📄 به‌روزرسانی سفارش")
    lines = [
        f"{head} · <code>{esc(order['code'])}</code>",
        f"🛍 {esc(order['title'])} × {order['qty']}",
        f"💳 {esc(order['method'])} · {esc(ui.status_label(order['status'], 'fa'))}",
        f"💰 {esc(ui.fmt_money(order['total'], 'fa'))}",
        f"👤 خریدار: {buyer_line(store, order)}",
    ]
    if order["gift"]:
        lines.append(f"🎁 هدیه برای: {esc(order['recipient'] or '—')}")
    if order["source"] and order["source"] != "bot":
        lines.append(f"📍 منبع: {esc(order['source'])}")
    try:
        api.send_message(chat_id, "\n".join(lines))
        return True
    except TelegramError as exc:
        log.warning("report group failed (%s): %s", chat, exc)
        return False


def order_card(store: Any, order: sqlite3.Row) -> str:
    return (
        f"🧾 <code>{esc(order['code'])}</code>\n"
        f"📦 {esc(order['title'])} × {order['qty']}\n"
        f"💸 مبلغ: <b>{esc(ui.fmt_money(order['total'], 'fa'))}</b>\n"
        f"💳 روش: {esc(order['method'])}\n"
        f"📍 منبع: {esc(order['source'] or 'bot')}"
    )


def notify_new_order(store: Any, cfg: dict[str, Any] | None, api: Api | None,
                     order: sqlite3.Row, event: str = "site") -> None:
    if api is None or not order:
        return
    report_order(store, cfg, api, order, event)
    card = order_card(store, order) + "\n👤 خریدار: " + buyer_line(store, order)
    if order["gift"]:
        card += "\n🎁 هدیه برای: " + esc(order["recipient"] or "—")
    rows = [[ui.btn(ui.T("fa", "adm_approve"), f"adm:ok:{order['id']}"),
             ui.btn(ui.T("fa", "adm_reject"), f"adm:no:{order['id']}", style="danger")]]
    for admin in store.admins():
        try:
            api.send_message(admin, "🔔 سفارش جدید از سایت\n\n" + card, ui.kb(*rows))
        except TelegramError as exc:
            log.warning("admin notify failed for %s: %s", admin, exc)


def api_for(cfg: dict[str, Any] | None) -> Api | None:
    token = ((cfg or {}).get("bot_token") or "").strip()
    if not token:
        return None
    try:
        return Api(token)
    except Exception:  # noqa: BLE001
        return None


# ─────────────────────────────────────────────────────────── cart / orders
def price_of(store: Any, product: sqlite3.Row) -> int:
    """Site prices are the Toman prices, with the manual rate override kept."""
    return int(product["price_toman"] or 0)


def product_public(store: Any, product: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": product["id"],
        "title_fa": product["title_fa"],
        "title_en": product["title_en"] or product["title_fa"],
        "emoji": product["emoji"] or "📦",
        "price": price_of(store, product),
        "price_label": ui.fmt_money(price_of(store, product), "fa"),
        "stock": int(product["stock"] or 0),
        "desc": product["desc_fa"] or "",
        "delivery": product["delivery_fa"] or "",
        "requires_target": int(product["requires_target"] or 0),
    }


def orders_for(store: Any, account: sqlite3.Row, limit: int = 30) -> list[sqlite3.Row]:
    """Orders placed by this account — linked by account id or Telegram id."""
    tg = int(account["telegram_id"] or 0)
    return store.q(
        """SELECT * FROM orders WHERE account_id=? OR (user_id<>0 AND user_id=?)
           ORDER BY id DESC LIMIT ?""", (int(account["id"] or 0), tg, limit))


METHODS = ("card", "wallet", "crypto", "aban", "parspal", "vandar")


def gateways(store: Any) -> dict[str, bool]:
    """Which payment methods the storefront may offer right now."""
    ok, _why, _ = aban_lib.ready(store)
    return {
        "card": True, "wallet": True, "crypto": True, "aban": ok,
        "parspal": gw_lib.enabled(store, "parspal"),
        "vandar": gw_lib.enabled(store, "vandar"),
    }


def delivery_text(store: Any, order: sqlite3.Row) -> str:
    product = store.product(order["product_id"]) if order["product_id"] else None
    text = (product["delivery_fa"] if product and product["delivery_fa"] else "") or order["title"]
    return text


def after_delivery(store: Any, order: sqlite3.Row, api: Api | None = None) -> None:
    """v1.7.0 hooks shared by bot + site: cashback, subscription, survey invite."""
    try:
        cash = feat_lib.cashback_amount(store, int(order["total"] or 0))
        if cash and order["user_id"]:
            store.add_wallet(int(order["user_id"]), cash)
        feat_lib.register_sub(store, order)
        if api and order["user_id"] and feat_lib.enabled(store, "survey"):
            api.send_message(int(order["user_id"]),
                             f"⭐️ از خریدتان راضی بودید؟ (سفارش {order['code']})")
    except Exception as exc:  # noqa: BLE001
        log.warning("after_delivery hooks: %s", exc)


def deliver_order(store: Any, cfg: dict[str, Any] | None, order: sqlite3.Row,
                  payment_id: str = "", api: Api | None = None) -> bool:
    """Approve an order once, mark the payment paid and notify everybody."""
    if not order or order["status"] == "approved":
        return False
    store.set_order_status(order["id"], "approved", 0)
    if payment_id:
        store.set_payment_status(payment_id, "paid")
    order = store.order(order["id"])
    api = api or api_for(cfg)
    if api and order["user_id"]:
        try:
            api.send_message(order["user_id"],
                             ui.T("fa", "order_approved", code=order["code"],
                                  delivery=esc(delivery_text(store, order))))
        except TelegramError:
            pass
    if api:
        report_order(store, cfg, api, order, "paid")
        for admin in store.admins():
            try:
                api.send_message(admin, "✅ پرداخت خودکار تأیید شد\n\n" + order_card(store, order)
                                 + "\n👤 خریدار: " + buyer_line(store, order))
            except TelegramError:
                pass
    store.add_event(order["id"], "approved", f"aban {payment_id[:12]}")
    after_delivery(store, order, api)
    return True


def deliver_aban_payment(store: Any, cfg: dict[str, Any] | None, payment_id: str = "",
                         order_ref: str = "", raw_status: str = "",
                         signature: str = "", raw_body: bytes | str = "") -> dict[str, Any]:
    """Verify an AbanGateway invoice server-side and deliver the order exactly once."""
    client = aban_lib.client_from(store, cfg)
    if not client:
        return {"ok": False, "error": "gateway_off", "status": 503}
    payment = store.payment(payment_id) if payment_id else None
    if payment is None and order_ref:
        order = store.order_by_code(order_ref)
        if order is None and str(order_ref).isdigit():
            order = store.order(int(order_ref))
        if order:
            payment = store.payment_for_order(order["id"])
    if not payment:
        return {"ok": False, "error": "payment_not_found", "status": 404}
    if payment["status"] == "paid":
        order = store.order(payment["order_id"])
        return {"ok": True, "state": "paid", "duplicate": True,
                "code": order["code"] if order else ""}
    # امضای وبهوک (اگر ارسال شده باشد) قبل از هر کاری بررسی می‌شود
    if signature:
        secret = (store.setting("aban_webhook_secret", "") or "").strip()
        if secret and not aban_lib.verify_signature(raw_body, signature, secret):
            return {"ok": False, "error": "bad_signature", "status": 401}
    try:
        data = client.verify(payment["payment_id"])
    except aban_lib.AbanError as exc:
        if exc.code == "not_yet_paid":
            store.set_payment_status(payment["payment_id"], "pending")
            return {"ok": True, "state": "pending", "hint": exc.hint}
        if exc.code in ("invoice_expired", "invoice_not_payable"):
            store.set_payment_status(payment["payment_id"], "expired")
            return {"ok": True, "state": "expired", "hint": exc.hint}
        if exc.code == "already_verified":
            order = store.order(payment["order_id"])
            if order and order["status"] != "approved":
                deliver_order(store, cfg, order, payment["payment_id"])
                return {"ok": True, "state": "paid", "code": order["code"], "delivered": True}
            return {"ok": True, "state": "paid", "duplicate": True,
                    "code": order["code"] if order else ""}
        log.warning("aban verify (%s): %s", payment["payment_id"], exc)
        return {"ok": False, "error": exc.code, "hint": exc.hint, "status": 502}
    except Exception as exc:  # noqa: BLE001
        log.warning("aban verify crashed (%s): %s", payment_id, exc)
        return {"ok": False, "error": "network_error", "status": 502}
    if not data.get("verified"):
        return {"ok": True, "state": str(data.get("status") or "pending"), "hint": "هنوز پرداخت نشده"}
    order = store.order(payment["order_id"])
    if not order:
        return {"ok": False, "error": "order_missing", "status": 404}
    delivered = deliver_order(store, cfg, order, payment["payment_id"])
    return {"ok": True, "state": "paid", "code": order["code"], "delivered": bool(delivered)}



def deliver_gateway_payment(store: Any, cfg: dict[str, Any] | None, provider: str,
                            token: str = "", order_ref: str = "",
                            state: str = "") -> dict[str, Any]:
    """تأیید سرور-به-سرور پرداخت پارس‌پال/وندار و تحویل سفارش فقط یک بار.

    پارامترهای مرورگر (`state`, `token`) فقط برای پیدا کردن تراکنش استفاده
    می‌شوند؛ تأیید نهایی همیشه با API درگاه انجام می‌شود.
    """
    provider = (provider or "").strip().lower()
    client = gw_lib.client_from(store, provider, cfg)
    if client is None:
        return {"ok": False, "error": "gateway_off", "status": 503}
    token = (token or "").strip()[:120]
    payment = store.payment(token) if token else None
    order = None
    if payment is None and order_ref:
        order = store.order_by_code(order_ref)
        if order is None and str(order_ref).isdigit():
            order = store.order(int(order_ref))
        if order is not None:
            payment = store.payment_for_order(order["id"])
            token = token or (payment["payment_id"] if payment else "")
    if payment is None:
        return {"ok": False, "error": "payment_not_found", "status": 404}
    if payment["status"] == "paid":
        order = store.order(payment["order_id"])
        return {"ok": True, "state": "paid", "duplicate": True,
                "code": order["code"] if order else ""}
    order = store.order(payment["order_id"])
    if order is None:
        return {"ok": False, "error": "order_missing", "status": 404}
    if not token:
        token = payment["payment_id"]
    try:
        verified = client.verify(token, int(payment["amount"] or 0))
    except gw_lib.GatewayError as exc:
        if exc.code == "network_error":
            log.warning("%s verify network: %s", provider, exc)
            return {"ok": False, "error": "network_error", "hint": exc.hint, "status": 502}
        store.set_payment_status(payment["payment_id"], "failed")
        store.log(0, f"{provider}_verify", f"{payment['payment_id']} {exc.code}")
        return {"ok": False, "error": exc.code, "hint": exc.hint, "status": 200}
    if not verified.get("verified"):
        store.set_payment_status(payment["payment_id"], "pending")
        return {"ok": True, "state": "pending", "hint": "پرداخت هنوز تأیید نشده است.",
                "provider": provider, "code": order["code"]}
    if not gw_lib.amount_matches(int(verified.get("toman") or 0), int(order["total"] or 0)):
        store.set_payment_status(payment["payment_id"], "mismatch")
        store.log(0, f"{provider}_mismatch",
                  f"{order['code']} paid={verified.get('toman')} total={order['total']}")
        return {"ok": False, "error": "amount_mismatch", "status": 409,
                "hint": gw_lib.HINTS["amount_mismatch"]}
    delivered = deliver_order(store, cfg, order, payment["payment_id"])
    store.log(0, f"{provider}_paid",
              f"{order['code']} ref={str(verified.get('ref_id') or '')[:24]}")
    return {"ok": True, "state": "paid", "code": order["code"], "delivered": bool(delivered),
            "provider": provider, "ref_id": verified.get("ref_id") or ""}


def catalog(store: Any) -> dict[str, Any]:
    cats = []
    for c in store.categories():
        items = [product_public(store, p) for p in store.products(c["id"]) if int(p["stock"] or 0) > 0]
        cats.append({"id": c["id"], "title": c["title_fa"], "emoji": c["emoji"] or "🗂", "products": items})
    return {"categories": cats, "currency": "IRT", "gateways": gateways(store),
            "updated_at": int(time.time())}


def checkout(store: Any, cfg: dict[str, Any] | None, account: sqlite3.Row,
             items: list[dict[str, Any]], method: str = "card", note: str = "",
             recipient: str = "", terms: bool = False, phone: str = "") -> dict[str, Any]:
    """Create one order per cart line — same rows the bot uses."""
    if not items:
        return {"ok": False, "error": "empty"}
    if method not in METHODS:
        method = "card"
    if method in ("aban", "parspal", "vandar") and not gateways(store).get(method):
        return {"ok": False, "error": "gateway_off"}
    astro = (cfg or {}).get("bot_username") or ""
    created: list[dict[str, Any]] = []
    api = api_for(cfg)
    tg_id = int(account["telegram_id"] or 0)
    buyer = store.user(tg_id) if tg_id else None
    if buyer is None:
        # keep the reporting pipeline intact for e-mail only accounts
        buyer_username = account["email"].split("@")[0]
        buyer_name = account["name"] or ""
    else:
        buyer_username = buyer["username"] or ""
        buyer_name = buyer["first_name"] or ""

    safe, reason = f2_lib.validate_checkout(store, {"terms": terms, "phone": phone, "note": note})
    if not safe:
        return {"ok": False, "error": "checkout_blocked", "hint": reason}

    target = str((items[0] or {}).get("target") or "") if items else ""
    if target and len(target) > 120:
        target = target[:120]
    for item in items[:20]:
        try:
            pid = int(item.get("id"))
            qty = max(1, min(50, int(item.get("qty") or 1)))
        except (TypeError, ValueError):
            continue
        product = store.product(pid)
        if not product or int(product["stock"] or 0) < qty:
            continue
        if int(product["requires_target"] or 0) and not target:
            return {"ok": False, "error": "target_required", "hint": "آیدی یا لینک کانال/گروه را وارد کنید."}
        guard_ok, guard_err = f2_lib.security_check(store, tg_id or 0, kind="order")
        if not guard_ok:
            hint = {"daily_cap": "سقف خرید روزانه پر شده است.",
                    "rate_limited": "کمی صبر کنید و دوباره تلاش کنید."}.get(guard_err, "")
            return {"ok": False, "error": guard_err, "hint": hint}
        if f2_lib.duplicate_order(store, tg_id or 0, pid, qty):
            return {"ok": False, "error": "duplicate_order",
                    "hint": "همین سفارش چند لحظه پیش ثبت شده است."}
        unit = price_of(store, product)
        amount = unit * qty
        title = product["title_fa"]
        promo = f2_lib.quote(store, [{"product_id": pid, "title": title, "price": unit, "qty": qty}],
                             uid=tg_id or 0, method=method)
        if promo["blocked"]:
            return {"ok": False, "error": promo["blocked"], "hint": promo["reason"]}
        discount = promo["discount"] + promo["fee_total"]
        oid = store.create_order(
            code=store.new_code(), user_id=tg_id or 0, product_id=pid, title=title, qty=qty,
            amount=amount, stars=0, total=max(0, promo["total"]), method=method, status="pending",
            note=(note or "")[:160], coupon=None, discount=discount,
            gift=1 if recipient else 0, recipient=recipient, buyer_username=buyer_username,
            source="app" if str((items[0] or {}).get("source") or "") == "app" else "site",
            account_id=int(account["id"] or 0),
            target=target, priority=max(feat_lib.priority_of(store, tg_id, amount),
                                        1 if (items[0] or {}).get("priority") else 0),
        )
        order = store.order(oid)
        plan = f2_lib.order_plan(store, dict(order))
        created.append({"id": oid, "code": order["code"], "title": title, "qty": qty,
                        "total": int(order["total"]), "discount": discount,
                        "eta_hours": plan["eta_hours"], "tags": plan["tags"],
                        "track": plan["track_link"]})
        notify_new_order(store, cfg, api, order, "site")

    if not created:
        return {"ok": False, "error": "no_stock"}
    if method == "aban":
        client = aban_lib.client_from(store, cfg)
        callback = aban_lib.callback_base(store, cfg)
        first = store.order(created[0]["id"])
        try:
            data = client.create_toman(first["total"], first["code"], callback,
                                       return_url=aban_lib.return_url(store, cfg),
                                       description=f"سفارش {first['code']} · {first['title']}",
                                       metadata={"order_id": first["id"], "code": first["code"]},
                                       expiry_minutes=int(store.setting("aban_expiry_min", "30") or 30))
        except aban_lib.AbanError as exc:
            log.warning("site aban create failed: %s", exc)
            return {"ok": False, "error": exc.code, "hint": exc.hint}
        payable = aban_lib.Aban.payable_toman(data)
        store.add_payment(first["id"], str(data.get("invoice_id") or ""), first["total"],
                          payable, data, provider="aban")
        store.x("UPDATE orders SET method='aban' WHERE id=?", (first["id"],))
        card, holder, bank = aban_lib.Aban.card_of(data)
        return {"ok": True, "paid": False, "aban": True, "orders": created,
                "total": sum(c["total"] for c in created),
                "pay_url": data.get("payment_url"), "payment_id": data.get("invoice_id"),
                "payable_toman": payable, "card": card, "holder": holder, "bank": bank}
    if method in ("parspal", "vandar"):
        client = gw_lib.client_from(store, method, cfg)
        if client is None:
            return {"ok": False, "error": "gateway_off"}
        callback = gw_lib.callback_url(store, method, cfg)
        first = store.order(created[0]["id"])
        try:
            started = client.create(first["total"], first["code"], callback,
                                    description=f"سفارش {first['code']} · {first['title']}",
                                    mobile=phone or "")
        except gw_lib.GatewayError as exc:
            log.warning("%s create failed: %s", method, exc)
            store.x("UPDATE orders SET method='card' WHERE id=?", (first["id"],))
            return {"ok": False, "error": exc.code, "hint": exc.hint}
        except Exception as exc:  # noqa: BLE001
            log.warning("%s create crashed: %s", method, exc)
            store.x("UPDATE orders SET method='card' WHERE id=?", (first["id"],))
            return {"ok": False, "error": "network_error", "hint": gw_lib.HINTS["network_error"]}
        store.add_payment(first["id"], started["payment_id"], first["total"], first["total"],
                          started.get("raw") or {}, provider=method)
        store.x("UPDATE orders SET method=? WHERE id=?", (method, first["id"]))
        return {"ok": True, "paid": False, "redirect": True, "provider": method,
                "orders": created, "total": sum(c["total"] for c in created),
                "pay_url": started["pay_url"], "payment_id": started["payment_id"]}
    if method == "wallet" and tg_id:
        total = sum(c["total"] for c in created)
        wallet = int((buyer["wallet"] if buyer else 0) or 0)
        if wallet >= total:
            store.x("UPDATE users SET wallet=wallet-? WHERE user_id=?", (total, tg_id))
            for c in created:
                store.set_order_status(c["id"], "approved")
                order = store.order(c["id"])
                report_order(store, cfg, api, order, "paid")
                after_delivery(store, order, api)
            return {"ok": True, "paid": True, "orders": created, "total": total}
        return {"ok": True, "paid": False, "wallet_short": True, "orders": created,
                "total": total, "wallet": wallet}
    return {"ok": True, "paid": False, "orders": created,
            "total": sum(c["total"] for c in created),
            "pay_to": store.setting("card_number") or "", "holder": store.setting("card_holder") or "",
            "bot": astro}
