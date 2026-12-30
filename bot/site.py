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
from . import pexn as pexn_lib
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
    }


def orders_for(store: Any, account: sqlite3.Row, limit: int = 30) -> list[sqlite3.Row]:
    """Orders placed by this account — linked by account id or Telegram id."""
    tg = int(account["telegram_id"] or 0)
    return store.q(
        """SELECT * FROM orders WHERE account_id=? OR (user_id<>0 AND user_id=?)
           ORDER BY id DESC LIMIT ?""", (int(account["id"] or 0), tg, limit))


def gateways(store: Any) -> dict[str, bool]:
    """Which payment methods the storefront may offer right now."""
    pexn_on = (store.setting("pexn_enabled", "0") == "1"
               and bool((store.setting("pexn_api_key", "") or "").strip())
               and bool(pexn_lib.callback_base(store)))
    return {"card": True, "wallet": True, "crypto": True, "pexn": pexn_on}


def delivery_text(store: Any, order: sqlite3.Row) -> str:
    product = store.product(order["product_id"]) if order["product_id"] else None
    text = (product["delivery_fa"] if product and product["delivery_fa"] else "") or order["title"]
    return text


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
    store.add_event(order["id"], "approved", f"pexn {payment_id[:10]}")
    return True


def deliver_pexn_payment(store: Any, cfg: dict[str, Any] | None, payment_id: str = "",
                         order_ref: str = "", raw_status: str = "") -> dict[str, Any]:
    """Verify a PAYEXA payment server-side and deliver the order exactly once."""
    client = pexn_lib.client_from(store, cfg)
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
    try:
        data = client.verify(payment["payment_id"])
    except pexn_lib.PexnError as exc:
        if exc.code == "PAYMENT_NOT_PAID":
            store.set_payment_status(payment["payment_id"], "pending")
            return {"ok": True, "state": "pending", "hint": exc.hint}
        if exc.code == "PAYMENT_EXPIRED":
            store.set_payment_status(payment["payment_id"], "expired")
            return {"ok": True, "state": "expired", "hint": exc.hint}
        log.warning("pexn verify (%s): %s", payment["payment_id"], exc)
        return {"ok": False, "error": exc.code, "hint": exc.hint, "status": 502}
    if str(data.get("status")) != "paid":
        return {"ok": True, "state": str(data.get("status") or "pending"), "hint": "هنوز پرداخت نشده"}
    order = store.order(payment["order_id"])
    if not order:
        return {"ok": False, "error": "order_missing", "status": 404}
    if data.get("first_verification"):
        deliver_order(store, cfg, order, payment["payment_id"])
        return {"ok": True, "state": "paid", "code": order["code"], "delivered": True}
    if order["status"] != "approved":
        deliver_order(store, cfg, order, payment["payment_id"])
    return {"ok": True, "state": "paid", "code": order["code"], "delivered": False}


def catalog(store: Any) -> dict[str, Any]:
    cats = []
    for c in store.categories():
        items = [product_public(store, p) for p in store.products(c["id"]) if int(p["stock"] or 0) > 0]
        cats.append({"id": c["id"], "title": c["title_fa"], "emoji": c["emoji"] or "🗂", "products": items})
    return {"categories": cats, "currency": "IRT", "gateways": gateways(store),
            "updated_at": int(time.time())}


def checkout(store: Any, cfg: dict[str, Any] | None, account: sqlite3.Row,
             items: list[dict[str, Any]], method: str = "card", note: str = "",
             recipient: str = "") -> dict[str, Any]:
    """Create one order per cart line — same rows the bot uses."""
    if not items:
        return {"ok": False, "error": "empty"}
    if method not in ("card", "wallet", "crypto", "pexn"):
        method = "card"
    if method == "pexn" and not gateways(store)["pexn"]:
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

    for item in items[:20]:
        try:
            pid = int(item.get("id"))
            qty = max(1, min(50, int(item.get("qty") or 1)))
        except (TypeError, ValueError):
            continue
        product = store.product(pid)
        if not product or int(product["stock"] or 0) < qty:
            continue
        unit = price_of(store, product)
        amount = unit * qty
        title = product["title_fa"]
        oid = store.create_order(
            code=store.new_code(), user_id=tg_id or 0, product_id=pid, title=title, qty=qty,
            amount=amount, stars=0, total=amount, method=method, status="pending",
            note=(note or "")[:200], coupon=None, discount=0,
            gift=1 if recipient else 0, recipient=recipient, buyer_username=buyer_username,
            source="site", account_id=int(account["id"] or 0),
        )
        order = store.order(oid)
        created.append({"id": oid, "code": order["code"], "title": title, "qty": qty, "total": amount})
        notify_new_order(store, cfg, api, order, "site")

    if not created:
        return {"ok": False, "error": "no_stock"}
    if method == "pexn":
        client = pexn_lib.client_from(store, cfg)
        callback = pexn_lib.callback_base(store, cfg)
        first = store.order(created[0]["id"])
        try:
            data = client.create_toman(first["total"], first["code"], callback,
                                       description=f"سفارش {first['code']} · {first['title']}",
                                       metadata={"order_id": first["id"], "account": account["id"]})
        except pexn_lib.PexnError as exc:
            log.warning("site pexn create failed: %s", exc)
            return {"ok": False, "error": exc.code, "hint": exc.hint}
        store.add_payment(first["id"], str(data.get("payment_id") or ""), first["total"],
                          int(data.get("payable_amount_toman") or 0), data)
        store.x("UPDATE orders SET method='pexn' WHERE id=?", (first["id"],))
        return {"ok": True, "paid": False, "pexn": True, "orders": created,
                "total": sum(c["total"] for c in created),
                "pay_url": data.get("payment_url"), "payment_id": data.get("payment_id"),
                "payable_toman": data.get("payable_amount_toman")}
    if method == "wallet" and tg_id:
        total = sum(c["total"] for c in created)
        wallet = int((buyer["wallet"] if buyer else 0) or 0)
        if wallet >= total:
            store.x("UPDATE users SET wallet=wallet-? WHERE user_id=?", (total, tg_id))
            for c in created:
                store.set_order_status(c["id"], "approved")
                order = store.order(c["id"])
                report_order(store, cfg, api, order, "paid")
            return {"ok": True, "paid": True, "orders": created, "total": total}
        return {"ok": True, "paid": False, "wallet_short": True, "orders": created,
                "total": total, "wallet": wallet}
    return {"ok": True, "paid": False, "orders": created,
            "total": sum(c["total"] for c in created),
            "pay_to": store.setting("card_number") or "", "holder": store.setting("card_holder") or "",
            "bot": astro}
