"""DigitalXSh bot — update router, user flows and admin panel."""
from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from typing import Any

from . import ui
from .api import Api, TelegramError, esc
from .store import Store

log = logging.getLogger("dxs.app")


class BotApp:
    """All Telegram logic. `handle_update` is pure enough to be unit-tested."""

    def __init__(self, api: Api, store: Store, cfg: dict[str, Any] | None = None):
        self.api = api
        self.db = store
        self.cfg = cfg or {}
        self.hits: dict[int, deque] = defaultdict(lambda: deque(maxlen=12))
        self.bot_username = (self.cfg.get("bot_username") or "").lstrip("@")

    # ══════════════════════════════════════════════════════════ polling
    # v1.3.2 — the loop is split into bootstrap() + poll_once() so the service can
    # (a) start polling the moment /bot writes the config, without a systemctl
    #     restart (works even when polkit forbids restart from inside the unit),
    # (b) recover from a leftover webhook (409 Conflict), network errors and
    #     bad tokens instead of exiting silently.
    def bootstrap(self) -> bool:
        """Validate the token, clear any webhook, publish the command menu.

        Returns True when Telegram accepted the token. Never raises.
        """
        ok = False
        try:
            me = self.api.get_me()
            self.bot_username = me.get("username", self.bot_username)
            self.db.set_setting("bot_username", self.bot_username)
            self.db.set_setting("bot_id", str(me.get("id", "")))
            ok = True
            log.info("connected as @%s", self.bot_username)
        except TelegramError as exc:
            log.error("getMe failed: %s", exc)
            self.db.set_setting("last_error", f"getMe: {exc}")

        # A webhook left over from another bot/instance blocks getUpdates with
        # 409 Conflict — the classic "installed but completely silent" case.
        try:
            info = self.api.get_webhook_info()
            if info.get("url"):
                log.warning("webhook %s was set — removing it so polling can work", info["url"])
            self.api.delete_webhook()
            self.db.set_setting("webhook_url", "")
        except TelegramError as exc:
            log.warning("deleteWebhook failed: %s", exc)

        try:
            self.api.set_my_commands([
                {"command": "start", "description": "شروع / Start"},
                {"command": "shop", "description": "فروشگاه / Shop"},
                {"command": "orders", "description": "سفارش‌ها / Orders"},
                {"command": "profile", "description": "پروفایل / Profile"},
                {"command": "support", "description": "پشتیبانی / Support"},
                {"command": "admin", "description": "پنل مدیریت / Admin"},
            ])
        except TelegramError as exc:
            log.warning("setMyCommands failed: %s", exc)

        self.db.set_setting("bot_ready", "1" if ok else "0")
        return ok

    def poll_once(self, offset: int | None, timeout: int = 25, retried: bool = False) -> int | None:
        """Fetch and dispatch one batch. Returns the new offset. Never raises."""
        try:
            updates = self.api.get_updates(offset=offset or None, timeout=timeout)
        except TelegramError as exc:
            self.db.set_setting("last_error", f"getUpdates: {exc}")
            log.warning("getUpdates failed: %s", exc)
            if exc.code == 409:
                # Either a leftover webhook or a second process polling the same token.
                if not retried:
                    try:
                        self.api.delete_webhook()
                        log.info("webhook cleared after 409 — retrying once")
                        return self.poll_once(offset, timeout, retried=True)
                    except TelegramError as exc2:
                        log.warning("cannot clear webhook: %s", exc2)
                self.db.set_setting(
                    "last_error",
                    "409 Conflict — یک نسخه دیگر از ربات با همین توکن در حال اجراست "
                    "یا وب‌هوک فعال است",
                )
            if exc.code in (401, 409):  # caller backs off instead of hammering Telegram
                self.db.set_setting("bot_ready", "0")
            return offset
        except Exception:  # noqa: BLE001  (socket/ssl oddities must not kill the loop)
            log.exception("getUpdates crashed")
            return offset

        for upd in updates:
            offset = int(upd["update_id"]) + 1
            try:
                self.handle_update(upd)
            except TelegramError as exc:
                log.warning("telegram error: %s", exc)
            except Exception:  # noqa: BLE001
                log.exception("handler crash")
        if updates:
            self.db.set_setting("update_offset", offset)
        self.db.set_setting("heartbeat", str(int(time.time())))
        self.db.set_setting("bot_ready", "1")
        self.db.set_setting("last_error", "")
        return offset

    def run_forever(self) -> None:
        self.bootstrap()
        offset = int(self.db.setting("update_offset", "0") or 0)
        backoff = 2
        while True:
            try:
                offset = self.poll_once(offset) or offset
                backoff = 2
            except KeyboardInterrupt:
                break
            if not self.db.setting("bot_ready", "0") == "1":
                time.sleep(backoff)
                backoff = min(backoff * 2, 30)

    # ══════════════════════════════════════════════════════════ router
    def handle_update(self, upd: dict[str, Any]) -> None:
        if "message" in upd:
            self.on_message(upd["message"])
        elif "callback_query" in upd:
            self.on_callback(upd["callback_query"])
        elif "pre_checkout_query" in upd:
            self.api.call("answerPreCheckoutQuery", pre_checkout_query_id=upd["pre_checkout_query"]["id"], ok=True)
        elif "my_chat_member" in upd:
            pass

    # ───────────────────────────────────────────────────────── helpers
    def lang_of(self, row) -> str:
        return (row["lang"] if row and row["lang"] in ("fa", "en") else "fa")

    def money(self, amount: int, lang: str) -> str:
        return ui.fmt_money(amount, lang)

    def is_member(self, uid: int) -> bool:
        if self.db.setting("force_join") != "1":
            return True
        channel = self.db.setting("channel_id")
        if not channel:
            return True
        try:
            res = self.api.get_chat_member(channel, uid)
            return res.get("status") in ("creator", "administrator", "member")
        except TelegramError:
            return True  # never lock users out because of API hiccups

    def gate(self, uid: int, lang: str) -> bool:
        if self.is_member(uid):
            return True
        channel = self.db.setting("channel_id")
        link = channel if str(channel).startswith("@") else channel
        url = f"https://t.me/{str(link).lstrip('@')}"
        self.api.send_message(
            uid,
            ui.T(lang, "must_join", channel=esc(link)),
            ui.kb([ui.url_btn(ui.T(lang, "join_btn"), url)], [ui.btn(ui.T(lang, "joined_btn"), "join:check")]),
        )
        return False

    def throttled(self, uid: int) -> bool:
        now = time.time()
        bucket = self.hits[uid]
        bucket.append(now)
        return len([t for t in bucket if now - t < 10]) > 12

    # ──────────────────────────────────────────────────────── messages
    def on_message(self, msg: dict[str, Any]) -> None:
        if msg.get("successful_payment"):
            return self.on_successful_payment(msg)
        user = msg.get("from") or {}
        uid = user.get("id")
        if not uid:
            return
        text = (msg.get("text") or "").strip()
        row = self.db.touch_user(user, self.referrer_of(text))
        lang = self.lang_of(row)
        if self.throttled(uid):
            return

        if text.startswith("/start"):
            if row["blocked"]:
                return self.api.send_message(uid, ui.T(lang, "banned"))
            self.db.set_state(uid, None)
            return self.show_home(uid, lang, row)

        if text in ("/admin", "/panel"):
            return self.show_admin(uid, lang)

        if text == "/shop":
            return self.show_categories(uid, lang)
        if text == "/orders":
            return self.show_orders(uid, lang)
        if text == "/profile":
            return self.show_profile(uid, lang)
        if text == "/support":
            self.db.set_state(uid, "ticket")
            return self.api.send_message(uid, ui.T(lang, "support_prompt"))
        if text == "/id":
            return self.api.send_message(uid, f"🆔 <code>{uid}</code>")

        # state machine
        state = row["state"] if row else None
        payload = self.db.payload(row)
        if msg.get("photo") and state == "pay:receipt":
            return self.save_receipt(uid, lang, msg, payload)

        if state:
            handled = self.handle_state(uid, lang, state, payload, text, msg)
            if handled:
                return

        if not self.gate(uid, lang):
            return
        self.show_home(uid, lang, row)

    def referrer_of(self, text: str) -> int | None:
        if text.startswith("/start ref_"):
            try:
                return int(text.split("ref_")[1].split()[0])
            except Exception:  # noqa: BLE001
                return None
        return None

    def handle_state(self, uid: int, lang: str, state: str, payload: dict, text: str, msg: dict) -> bool:
        db = self.db
        if not text and not (state == "pay:receipt"):
            return False

        # ── user: support ticket
        if state == "ticket":
            db.open_ticket(uid, text)
            db.set_state(uid, None)
            self.api.send_message(uid, ui.T(lang, "support_sent"))
            self.notify_ticket(uid, text)
            return True

        # ── user: coupon
        if state == "coupon":
            oid = payload.get("order_id")
            order = db.order(oid) if oid else None
            cp = db.coupon(text) if text else None
            if not order:
                db.set_state(uid, None)
                return False
            if not cp or not cp["active"]:
                self.api.send_message(uid, ui.T(lang, "coupon_bad"))
                return True
            discount = int(order["amount"] * cp["percent"] / 100)
            db.x("UPDATE orders SET coupon=?, discount=?, total=? WHERE id=?",
                 (cp["code"], discount, order["amount"] - discount, oid))
            db.use_coupon(cp["code"])
            db.set_state(uid, None)
            self.api.send_message(uid, ui.T(lang, "coupon_ok", percent=cp["percent"]))
            o = db.order(oid)
            return self.ask_payment(uid, lang, o)

        # ── payment reference (card/tx hash)
        if state == "pay:ref":
            oid = payload.get("order_id")
            order = db.order(oid) if oid else None
            if not order:
                db.set_state(uid, None)
                return False
            db.set_payment_ref(oid, text[:200])
            db.x("UPDATE orders SET status='review' WHERE id=?", (oid,))
            db.set_state(uid, None)
            self.api.send_message(uid, ui.T(lang, "order_created", code=order["code"], title=order["title"],
                                               qty=order["qty"], total=self.money(order["total"], lang)))
            self.notify_admins_new_order(db.order(oid))
            return True

        # ── admin flows
        if state.startswith("adm:"):
            return self.handle_admin_state(uid, lang, state, payload, text, msg)
        return False

    # ══════════════════════════════════════════════════ user: home/menus
    def show_home(self, uid: int, lang: str, row=None) -> None:
        row = row or self.db.user(uid)
        name = esc(row["first_name"] or "دوست عزیز")
        self.api.send_message(uid, ui.T(lang, "welcome", name=name), ui.main_menu(lang, self.db.is_admin(uid)))

    def show_categories(self, uid: int, lang: str) -> None:
        if not self.gate(uid, lang):
            return
        cats = self.db.categories()
        if not cats:
            return self.api.send_message(uid, ui.T(lang, "cat_empty"), ui.kb(ui.back_row(lang)))
        rows = [[ui.btn(f"{c['emoji']} {c['title_fa'] if lang == 'fa' else (c['title_en'] or c['title_fa'])}", f"cat:{c['id']}")]
                for c in cats]
        rows.append(ui.back_row(lang))
        self.api.send_message(uid, ui.T(lang, "shop_title"), ui.kb(*rows))

    def show_products(self, uid: int, lang: str, cid: int) -> None:
        cat = self.db.category(cid)
        if not cat:
            return self.show_categories(uid, lang)
        prods = self.db.products(cid)
        title = cat["title_fa"] if lang == "fa" else (cat["title_en"] or cat["title_fa"])
        if not prods:
            return self.api.send_message(uid, ui.T(lang, "cat_empty"), ui.kb([ui.btn(ui.T(lang, "menu_back"), "shop")]))
        rows = []
        for p in prods:
            price = self.money(p["price_toman"], lang) if p["price_toman"] else ui.T(lang, "price_negotiable")
            rows.append([ui.btn(f"{p['emoji']} {p['title_fa']} — {price}", f"p:{p['id']}")])
        rows.append([ui.btn(ui.T(lang, "menu_back"), "shop")])
        self.api.send_message(uid, ui.T(lang, "cat_products", title=esc(title)), ui.kb(*rows))

    def show_product(self, uid: int, lang: str, pid: int) -> None:
        p = self.db.product(pid)
        if not p:
            return self.show_categories(uid, lang)
        price = self.money(p["price_toman"], lang) if p["price_toman"] else ui.T(lang, "price_negotiable")
        stars = ui.fmt_stars(p["price_stars"]) if p["price_stars"] else "—"
        title = p["title_fa"] if lang == "fa" else (p["title_en"] or p["title_fa"])
        desc = (p["desc_fa"] if lang == "fa" else (p["desc_en"] or p["desc_fa"])) or "—"
        delivery = (p["delivery_fa"] if lang == "fa" else (p["delivery_en"] or p["delivery_fa"])) or "—"
        text = ui.T(lang, "product_card", emoji=p["emoji"], title=esc(title), desc=esc(desc),
                    price=esc(price), stars=stars, stock=p["stock"], delivery=esc(delivery))
        rows = []
        if p["stock"] > 0:
            rows.append([ui.btn(ui.T(lang, "buy_now"), f"buy:{pid}")])
        else:
            rows.append([ui.btn(ui.T(lang, "out_of_stock"), "noop")])
        rows.append([ui.btn(ui.T(lang, "menu_back"), f"cat:{p['category_id']}")])
        self.api.send_message(uid, text, ui.kb(*rows))

    def show_qty(self, uid: int, lang: str, pid: int, qty: int) -> None:
        p = self.db.product(pid)
        if not p:
            return self.show_categories(uid, lang)
        qty = max(1, min(20, qty))
        self.db.set_state(uid, "qty", {"pid": pid, "qty": qty})
        total = p["price_toman"] * qty
        total_txt = self.money(total, lang) if total else ui.T(lang, "price_negotiable")
        title = p["title_fa"] if lang == "fa" else (p["title_en"] or p["title_fa"])
        text = f"{ui.T(lang, 'choose_qty')}\n\n{p['emoji']} <b>{esc(title)}</b>\n🔢 {qty} × — <b>{esc(total_txt)}</b>"
        rows = [
            [ui.btn("➖", f"qty:{pid}:{qty - 1}"), ui.btn(f"{qty}", f"qty:{pid}:{qty}"), ui.btn("➕", f"qty:{pid}:{qty + 1}")],
            [ui.btn(ui.T(lang, "confirm_qty"), f"pm:{pid}:{qty}")],
            [ui.btn(ui.T(lang, "menu_back"), f"p:{pid}")],
        ]
        self.api.send_message(uid, text, ui.kb(*rows))

    # ═══════════════════════════════════════════════════════ user: order
    def ask_payment(self, uid: int, lang: str, order) -> None:
        rows = []
        if order["stars"]:
            rows.append([ui.btn(ui.T(lang, "pay_stars") + f" ({order['stars']}⭐)", f"po:{order['id']}:stars")])
        rows.append([ui.btn(ui.T(lang, "pay_card"), f"po:{order['id']}:card")])
        rows.append([ui.btn(ui.T(lang, "pay_gram"), f"po:{order['id']}:gram")])
        if self.db.setting("usdt_trc20"):
            rows.append([ui.btn(ui.T(lang, "pay_usdt"), f"po:{order['id']}:usdt")])
        user = self.db.user(uid)
        if user and user["wallet"] >= order["total"] and order["total"] > 0:
            rows.append([ui.btn(ui.T(lang, "pay_wallet") + f" ({self.money(user['wallet'], lang)})", f"po:{order['id']}:wallet")])
        rows.append([ui.btn(ui.T(lang, "coupon_btn"), f"cpn:{order['id']}")])
        rows.append(ui.back_row(lang, "shop"))
        self.api.send_message(uid, ui.T(lang, "choose_payment", total=esc(self.money(order["total"], lang))), ui.kb(*rows))

    def create_order(self, uid: int, lang: str, pid: int, qty: int) -> None:
        p = self.db.product(pid)
        if not p or p["stock"] <= 0:
            return self.api.send_message(uid, ui.T(lang, "cat_empty"), ui.kb(ui.back_row(lang, "shop")))
        title = p["title_fa"] if lang == "fa" else (p["title_en"] or p["title_fa"])
        amount = p["price_toman"] * qty
        stars = (p["price_stars"] or 0) * qty
        oid = self.db.create_order(
            code=self.db.new_code(), user_id=uid, product_id=pid, title=title, qty=qty,
            amount=amount, stars=stars, total=amount, method="pending", status="pending",
            note="", coupon=None, discount=0,
        )
        order = self.db.order(oid)
        self.ask_payment(uid, lang, order)

    def pay(self, uid: int, lang: str, oid: int, method: str) -> None:
        order = self.db.order(oid)
        if not order or order["user_id"] != uid:
            return
        if order["status"] not in ("pending",):
            return self.api.send_message(uid, ui.T(lang, "order_created", code=order["code"], title=order["title"],
                                                   qty=order["qty"], total=self.money(order["total"], lang)))
        self.db.x("UPDATE orders SET method=? WHERE id=?", (method, oid))
        order = self.db.order(oid)

        if method == "stars":
            if not order["stars"]:
                return self.api.send_message(uid, ui.T(lang, "error"))
            try:
                self.api.send_invoice_stars(
                    uid, f"{order['title']} × {order['qty']}",
                    f"DigitalXSh · {order['code']}", f"ord:{oid}:{order['code']}", int(order["stars"]),
                )
            except TelegramError as exc:
                log.warning("invoice failed: %s", exc)
                self.api.send_message(uid, ui.T(lang, "error"))
            return

        if method == "wallet":
            user = self.db.user(uid)
            if not user or user["wallet"] < order["total"]:
                return self.api.send_message(uid, ui.T(lang, "error"))
            self.db.x("UPDATE users SET wallet=wallet-? WHERE user_id=?", (order["total"], uid))
            self.db.set_order_status(oid, "approved")
            self.api.send_message(uid, ui.T(lang, "order_approved", code=order["code"],
                                             delivery=(order["title"] + " ✅")))
            self.notify_admins_new_order(self.db.order(oid), approved=True)
            self.reward_referrer(self.db.order(oid))
            return

        if method == "card":
            text = ui.T(lang, "card_instructions", total=esc(self.money(order["total"], lang)),
                        card=esc(self.db.setting("card_number") or "—"),
                        holder=esc(self.db.setting("card_holder") or "—"), code=order["code"])
            self.db.set_state(uid, "pay:receipt", {"order_id": oid})
            return self.api.send_message(uid, text, ui.kb([ui.btn(ui.T(lang, "menu_home"), "m")]))

        if method == "gram":
            ton_price = int(self.db.setting("ton_price_toman", "1200000") or 1200000)
            ton = round(order["total"] / max(ton_price, 1), 4)
            text = ui.T(lang, "gram_instructions", ton=ton, addr=esc(self.db.setting("ton_address") or "—"),
                        code=order["code"])
            self.db.set_state(uid, "pay:ref", {"order_id": oid})
            return self.api.send_message(uid, text, ui.kb([ui.btn(ui.T(lang, "menu_home"), "m")]))

        if method == "usdt":
            text = ui.T(lang, "usdt_instructions", addr=esc(self.db.setting("usdt_trc20") or "—"))
            self.db.set_state(uid, "pay:ref", {"order_id": oid})
            return self.api.send_message(uid, text, ui.kb([ui.btn(ui.T(lang, "menu_home"), "m")]))

        return self.api.send_message(uid, ui.T(lang, "error"))

    def save_receipt(self, uid: int, lang: str, msg: dict, payload: dict) -> None:
        oid = payload.get("order_id")
        order = self.db.order(oid) if oid else None
        if not order:
            self.db.set_state(uid, None)
            return
        photo = msg["photo"][-1]["file_id"]
        self.db.set_payment_ref(oid, "photo", photo)
        self.db.x("UPDATE orders SET status='review' WHERE id=?", (oid,))
        self.db.set_state(uid, None)
        self.api.send_message(uid, ui.T(lang, "order_created", code=order["code"], title=order["title"],
                                       qty=order["qty"], total=self.money(order["total"], lang)))
        self.notify_admins_new_order(self.db.order(oid), receipt=photo)

    def show_orders(self, uid: int, lang: str) -> None:
        rows = self.db.orders(user_id=uid, limit=10)
        if not rows:
            return self.api.send_message(uid, ui.T(lang, "orders_empty"), ui.kb(ui.back_row(lang)))
        lines = [ui.T(lang, "orders_title")]
        for o in rows:
            st = {"pending": "status_pending", "review": "status_pending", "approved": "status_approved",
                  "rejected": "status_rejected"}.get(o["status"], "status_pending")
            lines.append(f"\n<code>{o['code']}</code> · {esc(o['title'])} × {o['qty']}\n"
                         f"💸 {esc(self.money(o['total'], lang))} — {ui.T(lang, st)}")
        self.api.send_message(uid, "\n".join(lines), ui.kb(ui.back_row(lang)))

    def show_profile(self, uid: int, lang: str) -> None:
        u = self.db.user(uid)
        if not u:
            return self.show_home(uid, lang)
        ref = f"https://t.me/{self.bot_username}?start=ref_{uid}" if self.bot_username else "—"
        self.api.send_message(
            uid,
            ui.T(lang, "profile", uid=uid, name=esc(u["first_name"] or "—"), orders=u["orders_count"],
                 spend=esc(self.money(u["spend"], lang)), wallet=esc(self.money(u["wallet"], lang)), ref=ref),
            ui.kb(ui.back_row(lang)),
        )

    def show_invite(self, uid: int, lang: str) -> None:
        link = f"https://t.me/{self.bot_username}?start=ref_{uid}" if self.bot_username else "—"
        self.api.send_message(uid, ui.T(lang, "invite_text", percent=self.db.setting("wallet_reward_percent", "5"),
                                        link=link), ui.kb(ui.back_row(lang)))

    def show_rules(self, uid: int, lang: str) -> None:
        text = self.db.setting("rules_text") or (
            "📜 <b>قوانین</b>\n\n۱) پرداخت فقط از مسیرهای اعلام‌شده در ربات.\n"
            "۲) آیدی اشتباه قابل جبران نیست.\n۳) تحویل معمولاً زیر ۵ دقیقه است.\n"
            "۴) در صورت عدم تحویل، مبلغ بازگردانده می‌شود.\n\n💙 با تشکر از اعتماد شما."
        )
        self.api.send_message(uid, text, ui.kb(ui.back_row(lang)))

    # ═══════════════════════════════════════════════════ notifications
    def order_card(self, order) -> str:
        return ui.T("fa", "adm_order_card", code=order["code"], uid=order["user_id"], title=esc(order["title"]),
                    qty=order["qty"], total=esc(ui.fmt_money(order["total"], "fa")),
                    method=order["method"], ref=esc(order["payment_ref"] or "—"), created=order["created_at"])

    def notify_admins_new_order(self, order, receipt: str = "", approved: bool = False) -> None:
        if not order:
            return
        card = self.order_card(order)
        prefix = "✅ سفارش تأییدشده" if approved else "🔔 سفارش جدید"
        rows = [] if approved else [[ui.btn(ui.T("fa", "adm_approve"), f"adm:ok:{order['id']}"),
                                     ui.btn(ui.T("fa", "adm_reject"), f"adm:no:{order['id']}")]]
        for admin in self.db.admins():
            try:
                if receipt:
                    self.api.call("sendPhoto", chat_id=admin, photo=receipt, caption=f"{prefix}\n\n{card}",
                                  parse_mode="HTML", reply_markup=ui.kb(*rows) if rows else None)
                else:
                    self.api.send_message(admin, f"{prefix}\n\n{card}", ui.kb(*rows) if rows else None)
            except TelegramError as exc:
                log.warning("admin notify failed for %s: %s", admin, exc)

    def notify_ticket(self, uid: int, body: str) -> None:
        text = f"🆘 <b>تیکت جدید</b>\n👤 <code>{uid}</code>\n\n{esc(body)}"
        for admin in self.db.admins():
            try:
                self.api.send_message(admin, text, ui.kb([ui.btn(ui.T("fa", "adm_reply_ticket"), f"adm:t:reply:{uid}")]))
            except TelegramError:
                pass

    def reward_referrer(self, order) -> None:
        u = self.db.user(order["user_id"])
        if not u or not u["referrer"] or u["orders_count"] > 1:
            return
        percent = int(self.db.setting("wallet_reward_percent", "5") or 5)
        reward = int(order["total"] * percent / 100)
        if reward <= 0:
            return
        self.db.add_wallet(u["referrer"], reward)
        try:
            ref = self.db.user(u["referrer"])
            lang = self.lang_of(ref)
            self.api.send_message(u["referrer"],
                                  f"🎁 پاداش دعوت: {esc(ui.fmt_money(reward, lang))} به کیف پول شما اضافه شد.")
        except TelegramError:
            pass

    # ═══════════════════════════════════════════════════════ callbacks
    def on_callback(self, cb: dict[str, Any]) -> None:
        data = cb.get("data") or ""
        msg = cb.get("message") or {}
        chat_id = (msg.get("chat") or {}).get("id")
        user = cb.get("from") or {}
        uid = user.get("id")
        if not uid or not chat_id:
            return
        row = self.db.touch_user(user)
        lang = self.lang_of(row)
        self.api.answer_callback(cb["id"])

        if data == "noop":
            return
        if data == "m":
            return self.show_home(uid, lang, row)
        if data == "shop":
            return self.show_categories(uid, lang)
        if data.startswith("cat:"):
            return self.show_products(uid, lang, int(data.split(":")[1]))
        if data.startswith("p:"):
            return self.show_product(uid, lang, int(data.split(":")[1]))
        if data.startswith("buy:"):
            return self.show_qty(uid, lang, int(data.split(":")[1]), 1)
        if data.startswith("qty:"):
            _, pid, qty = data.split(":")
            return self.show_qty(uid, lang, int(pid), int(qty))
        if data.startswith("pm:"):
            _, pid, qty = data.split(":")
            return self.create_order(uid, lang, int(pid), int(qty))
        if data.startswith("po:"):
            _, oid, method = data.split(":")
            return self.pay(uid, lang, int(oid), method)
        if data.startswith("cpn:"):
            oid = int(data.split(":")[1])
            self.db.set_state(uid, "coupon", {"order_id": oid})
            return self.api.send_message(uid, ui.T(lang, "coupon_prompt"))
        if data == "orders":
            return self.show_orders(uid, lang)
        if data == "profile":
            return self.show_profile(uid, lang)
        if data == "invite":
            return self.show_invite(uid, lang)
        if data == "rules":
            return self.show_rules(uid, lang)
        if data == "support":
            self.db.set_state(uid, "ticket")
            return self.api.send_message(uid, ui.T(lang, "support_prompt"))
        if data == "lang:switch":
            new = "en" if lang == "fa" else "fa"
            self.db.x("UPDATE users SET lang=? WHERE user_id=?", (new, uid))
            self.api.send_message(uid, ui.T(new, "lang_set"), ui.main_menu(new, self.db.is_admin(uid)))
            return
        if data == "join:check":
            if self.is_member(uid):
                return self.show_home(uid, lang, self.db.user(uid))
            return self.api.send_message(uid, ui.T(lang, "not_joined"))
        if data.startswith("adm"):
            return self.handle_admin_callback(uid, lang, data)

    # ═══════════════════════════════════════════════════════ admin panel
    def show_admin(self, uid: int, lang: str) -> None:
        if not self.db.is_admin(uid):
            return self.api.send_message(uid, ui.T(lang, "admin_only"))
        rows = [
            [ui.btn(ui.T(lang, "adm_stats_btn"), "adm:stats"), ui.btn(ui.T(lang, "adm_orders_btn"), "adm:o:pending")],
            [ui.btn(ui.T(lang, "adm_products_btn"), "adm:prod"), ui.btn(ui.T(lang, "adm_cats_btn"), "adm:cat")],
            [ui.btn(ui.T(lang, "adm_coupons_btn"), "adm:cpn"), ui.btn(ui.T(lang, "adm_broadcast_btn"), "adm:bc")],
            [ui.btn(ui.T(lang, "adm_users_btn"), "adm:users"), ui.btn(ui.T(lang, "adm_tickets_btn"), "adm:tickets")],
            [ui.btn(ui.T(lang, "adm_settings_btn"), "adm:set"), ui.btn(ui.T(lang, "adm_export_btn"), "adm:export")],
            [ui.btn(ui.T(lang, "menu_home"), "m")],
        ]
        self.api.send_message(uid, ui.T(lang, "adm_title"), ui.kb(*rows))

    def handle_admin_callback(self, uid: int, lang: str, data: str) -> None:
        if not self.db.is_admin(uid):
            return self.api.send_message(uid, ui.T(lang, "admin_only"))
        parts = data.split(":")
        db = self.db

        if data == "adm":
            return self.show_admin(uid, lang)

        if len(parts) > 1 and parts[1] == "stats":
            s = db.stats()
            return self.api.send_message(uid, ui.T(lang, "adm_stats", **{
                **s, "revenue": esc(ui.fmt_money(s["revenue"], lang)),
                "today_revenue": esc(ui.fmt_money(s["today_revenue"], lang)),
            }), ui.kb([ui.btn(ui.T(lang, "menu_back"), "adm")]))

        if len(parts) > 1 and parts[1] == "o":
            status = parts[2] if len(parts) > 2 else "pending"
            rows = db.orders(status="pending" if status in ("pending", "review") else status, limit=8)
            if not rows:
                return self.api.send_message(uid, ui.T(lang, "adm_no_pending"),
                                             ui.kb([ui.btn(ui.T(lang, "menu_back"), "adm")]))
            for o in rows:
                self.api.send_message(uid, self.order_card(o), ui.kb([[
                    ui.btn(ui.T(lang, "adm_approve"), f"adm:ok:{o['id']}"),
                    ui.btn(ui.T(lang, "adm_reject"), f"adm:no:{o['id']}"),
                ]]))
            return

        if len(parts) > 2 and parts[1] == "ok":
            oid = int(parts[2])
            order = db.set_order_status(oid, "approved", uid)
            if order:
                try:
                    self.api.send_message(order["user_id"], ui.T(self.lang_of(db.user(order["user_id"])), "order_approved",
                                                                code=order["code"],
                                                                delivery="سرویس شما فعال شد ✅" if order["method"] != "stars" else "پرداخت استارز تأیید شد ⭐"))
                except TelegramError:
                    pass
                self.reward_referrer(order)
                self.api.send_message(uid, ui.T(lang, "adm_saved"))
            return

        if len(parts) > 2 and parts[1] == "no":
            oid = int(parts[2])
            order = db.order(oid)
            if order:
                db.set_state(uid, f"adm:reject:{oid}", {})
                return self.api.send_message(uid, ui.T(lang, "adm_reject_reason", code=order["code"]))
            return

        if data == "adm:bc:go":
            row = db.user(uid)
            payload = db.payload(row)
            text = payload.get("text") or ""
            db.set_state(uid, None)
            sent = failed = 0
            for target in db.all_user_ids():
                try:
                    self.api.send_message(target, text)
                    sent += 1
                    time.sleep(0.05)
                except TelegramError:
                    failed += 1
            db.add_broadcast(uid, text)
            return self.api.send_message(uid, ui.T(lang, "adm_broadcast_done", sent=sent, failed=failed),
                                         ui.kb([ui.btn(ui.T(lang, "menu_back"), "adm")]))

        if len(parts) > 2 and parts[1] == "pnew" and parts[2] == "cat":
            row = db.user(uid)
            payload = db.payload(row)
            data = payload.get("data", {})
            db.set_state(uid, None)
            return self.finish_new_product(uid, lang, data, int(parts[3]))

        if data == "adm:prod":
            prods = db.products(active_only=False)
            rows = [[ui.btn(f"{p['emoji']} {p['title_fa']} ({p['stock']})", f"adm:p:{p['id']}")] for p in prods[:20]]
            rows.append([ui.btn(ui.T(lang, "adm_add_product"), "adm:p:add")])
            rows.append([ui.btn(ui.T(lang, "menu_back"), "adm")])
            return self.api.send_message(uid, ui.T(lang, "adm_products", count=len(prods)), ui.kb(*rows))

        if len(parts) > 2 and parts[1] == "p" and parts[2] == "add":
            db.set_state(uid, "adm:p:new", {"step": "title", "data": {}})
            return self.api.send_message(uid, ui.T(lang, "adm_ask_title"))

        if len(parts) > 2 and parts[1] == "p" and parts[2].isdigit():
            p = db.product(int(parts[2]))
            if not p:
                return
            text = (f"{p['emoji']} <b>{esc(p['title_fa'])}</b>\n\n"
                    f"💰 {esc(ui.fmt_money(p['price_toman'], lang))} · ⭐ {p['price_stars']}\n"
                    f"📦 stock: {p['stock']} · 🗂 cat: {p['category_id']} · active: {p['active']}")
            rows = [
                [ui.btn("➕ ۱۰", f"adm:p:stock:{p['id']}:10"), ui.btn("➖ ۱۰", f"adm:p:stock:{p['id']}:-10")],
                [ui.btn(("⏸ غیرفعال" if p["active"] else "▶️ فعال"), f"adm:p:toggle:{p['id']}")],
                [ui.btn(ui.T(lang, "menu_back"), "adm:prod")],
            ]
            return self.api.send_message(uid, text, ui.kb(*rows))

        if len(parts) > 3 and parts[1] == "p" and parts[2] == "stock":
            pid, delta = int(parts[3]), int(parts[4])
            p = db.product(pid)
            if p:
                db.update_product(pid, stock=max(0, p["stock"] + delta))
                self.api.send_message(uid, ui.T(lang, "adm_saved"))
            return

        if len(parts) > 2 and parts[1] == "p" and parts[2] == "toggle":
            pid = int(parts[3])
            p = db.product(pid)
            if p:
                db.update_product(pid, active=0 if p["active"] else 1)
                self.api.send_message(uid, ui.T(lang, "adm_saved"))
            return

        if data == "adm:cat":
            cats = db.categories(active_only=False)
            rows = [[ui.btn(f"{c['emoji']} {c['title_fa']}", f"adm:c:{c['id']}")] for c in cats]
            rows.append([ui.btn(ui.T(lang, "adm_add_cat"), "adm:c:add")])
            rows.append([ui.btn(ui.T(lang, "menu_back"), "adm")])
            return self.api.send_message(uid, f"🗂 <b>دسته‌بندی‌ها</b> ({len(cats)})", ui.kb(*rows))

        if data == "adm:c:add":
            db.set_state(uid, "adm:cat:new", {"step": "title", "data": {}})
            return self.api.send_message(uid, ui.T(lang, "adm_ask_cat_title"))

        if data == "adm:cpn":
            rows = [[ui.btn(c["code"], f"adm:cpn:info:{c['code']}")] for c in db.coupons()[:15]]
            rows.append([ui.btn(ui.T(lang, "adm_add_coupon"), "adm:cpn:add")])
            rows.append([ui.btn(ui.T(lang, "menu_back"), "adm")])
            listing = "\n".join(f"• <code>{c['code']}</code> — {c['percent']}٪ ({c['used']}/{c['max_uses'] or '∞'})"
                                for c in db.coupons()[:15]) or "—"
            return self.api.send_message(uid, ui.T(lang, "adm_coupons_list", list=listing), ui.kb(*rows))

        if data == "adm:cpn:add":
            db.set_state(uid, "adm:cpn:new", {"step": "code", "data": {}})
            return self.api.send_message(uid, ui.T(lang, "adm_ask_cpn_code"))

        if data == "adm:bc":
            db.set_state(uid, "adm:bc", {"step": "text"})
            return self.api.send_message(uid, ui.T(lang, "adm_broadcast_prompt"))

        if data == "adm:users":
            users = db.q("SELECT * FROM users ORDER BY user_id DESC LIMIT 12")
            listing = "\n".join(f"• <code>{u['user_id']}</code> {esc(u['first_name'] or '')} — {u['orders_count']} 🧾"
                                for u in users)
            return self.api.send_message(uid, ui.T(lang, "adm_users_list", count=db.users_count(), list=listing),
                                         ui.kb([ui.btn(ui.T(lang, "menu_back"), "adm")]))

        if data == "adm:tickets":
            tickets = db.open_tickets()
            rows = [[ui.btn(f"#{t['id']} · {t['user_id']}", f"adm:t:{t['id']}")] for t in tickets]
            rows.append([ui.btn(ui.T(lang, "menu_back"), "adm")])
            listing = "\n".join(f"#{t['id']} — {t['user_id']} ({t['status']})" for t in tickets) or "—"
            return self.api.send_message(uid, ui.T(lang, "adm_tickets", list=listing), ui.kb(*rows))

        if len(parts) > 2 and parts[1] == "t":
            if parts[2] == "reply":
                db.set_state(uid, f"adm:reply:{parts[3]}", {})
                return self.api.send_message(uid, ui.T(lang, "adm_ask_reply"))
            tid = int(parts[2])
            ticket = db.ticket(tid)
            if not ticket:
                return
            msgs = db.q("SELECT * FROM ticket_messages WHERE ticket_id=? ORDER BY id", (tid,))
            body = "\n\n".join(f"{'👤' if not m['admin_id'] else '🛡'} {esc(m['body'])}" for m in msgs)
            return self.api.send_message(uid, f"🆘 <b>Ticket #{tid}</b>\n\n{body}",
                                         ui.kb([ui.btn(ui.T(lang, "adm_reply_ticket"), f"adm:t:reply:{tid}")],
                                               [ui.btn(ui.T(lang, "menu_back"), "adm:tickets")]))

        if data == "adm:set":
            s = db.all_settings()
            text = ui.T(lang, "adm_settings", channel=esc(s.get("channel_id") or "—"),
                        join="روشن" if s.get("force_join") == "1" else "خاموش",
                        card=esc(s.get("card_number") or "—"), ton=esc(s.get("ton_address") or "—"),
                        reward=s.get("wallet_reward_percent"))
            rows = [
                [ui.btn(ui.T(lang, "adm_set_channel"), "adm:set:channel_id"), ui.btn(ui.T(lang, "adm_set_join"), "adm:set:force_join")],
                [ui.btn(ui.T(lang, "adm_set_card"), "adm:set:card_number"), ui.btn(ui.T(lang, "adm_set_card_holder"), "adm:set:card_holder")],
                [ui.btn(ui.T(lang, "adm_set_ton"), "adm:set:ton_address"), ui.btn(ui.T(lang, "adm_set_usdt"), "adm:set:usdt_trc20")],
                [ui.btn(ui.T(lang, "adm_set_reward"), "adm:set:wallet_reward_percent")],
                [ui.btn(ui.T(lang, "menu_back"), "adm")],
            ]
            return self.api.send_message(uid, text, ui.kb(*rows))

        if len(parts) > 2 and parts[1] == "set":
            key = parts[2]
            db.set_state(uid, f"adm:set:{key}", {})
            return self.api.send_message(uid, ui.T(lang, "adm_ask_value"))

        if data == "adm:export":
            csv = db.export_orders_csv().encode()
            try:
                self.api.call("sendDocument", chat_id=uid, document=("orders.csv", csv),
                              caption="📤 DigitalXSh orders export")
            except TelegramError:
                self.api.send_message(uid, ui.T(lang, "error"))
            return

    def handle_admin_state(self, uid: int, lang: str, state: str, payload: dict, text: str, msg: dict) -> bool:
        db = self.db
        if not db.is_admin(uid):
            db.set_state(uid, None)
            return False

        # product wizard
        if state == "adm:p:new":
            data = payload.get("data", {})
            step = payload.get("step")
            steps = ["title", "emoji", "price", "stars", "stock", "desc", "delivery", "cat"]
            if step != "cat":
                key = {"title": "title_fa", "emoji": "emoji", "price": "price_toman", "stars": "price_stars",
                       "stock": "stock", "desc": "desc_fa", "delivery": "delivery_fa"}[step]
                if step in ("price", "stars", "stock"):
                    if not text.isdigit():
                        self.api.send_message(uid, ui.T(lang, "adm_ask_price") if step == "price" else "🔢")
                        return True
                    data[key] = int(text)
                else:
                    data[key] = text[:300]
                nxt = steps[steps.index(step) + 1]
                if nxt == "cat":
                    cats = db.categories(active_only=False)
                    rows = [[ui.btn(f"{c['emoji']} {c['title_fa']}", f"adm:pnew:cat:{c['id']}")] for c in cats]
                    db.set_state(uid, "adm:p:new", {"step": "cat", "data": data})
                    self.api.send_message(uid, ui.T(lang, "adm_ask_category"), ui.kb(*rows))
                    return True
                db.set_state(uid, "adm:p:new", {"step": nxt, "data": data})
                prompt = {"emoji": "adm_ask_emoji", "price": "adm_ask_price", "stars": "adm_ask_stars",
                          "stock": "adm_ask_stock", "desc": "adm_ask_desc", "delivery": "adm_ask_delivery"}[nxt]
                self.api.send_message(uid, ui.T(lang, prompt))
                return True
            return True

        if state == "adm:cat:new":
            data = payload.get("data", {})
            if payload.get("step") == "title":
                data["title_fa"] = text[:80]
                db.set_state(uid, "adm:cat:new", {"step": "emoji", "data": data})
                self.api.send_message(uid, ui.T(lang, "adm_ask_cat_emoji"))
                return True
            emoji = (text or "📁")[:4]
            db.add_category(data.get("title_fa", "دسته"), emoji)
            db.set_state(uid, None)
            self.api.send_message(uid, ui.T(lang, "adm_cat_saved"), ui.kb([ui.btn("🗂", "adm:cat"), ui.btn(ui.T(lang, "menu_home"), "m")]))
            return True

        if state == "adm:cpn:new":
            data = payload.get("data", {})
            step = payload.get("step")
            if step == "code":
                data["code"] = text.upper()[:24]
                db.set_state(uid, "adm:cpn:new", {"step": "percent", "data": data})
                self.api.send_message(uid, ui.T(lang, "adm_ask_cpn_percent"))
                return True
            if step == "percent":
                if not text.isdigit():
                    self.api.send_message(uid, ui.T(lang, "adm_ask_cpn_percent"))
                    return True
                data["percent"] = max(1, min(90, int(text)))
                db.set_state(uid, "adm:cpn:new", {"step": "uses", "data": data})
                self.api.send_message(uid, ui.T(lang, "adm_ask_cpn_uses"))
                return True
            uses = int(text) if text.isdigit() else 0
            db.add_coupon(data.get("code", "OFF"), data.get("percent", 10), uses)
            db.set_state(uid, None)
            self.api.send_message(uid, ui.T(lang, "adm_saved"))
            return True

        if state == "adm:bc":
            db.set_state(uid, f"adm:bc:{len(text)}", {"text": text})
            users = db.users_count()
            self.api.send_message(uid, ui.T(lang, "adm_broadcast_confirm", count=users),
                                  ui.kb([[ui.btn("✅ ارسال", "adm:bc:go"), ui.btn("❌ لغو", "m")]]))
            return True

        if state.startswith("adm:bc:"):
            if text == "__go__":
                return True
            return False

        if state.startswith("adm:set:"):
            key = state.split(":", 2)[2]
            value = text.strip()
            if key == "force_join":
                value = "0" if self.db.setting("force_join") == "1" else "1"
            db.set_setting(key, value)
            db.set_state(uid, None)
            self.api.send_message(uid, ui.T(lang, "adm_saved"), ui.kb([ui.btn(ui.T(lang, "menu_back"), "adm")]))
            return True

        if state.startswith("adm:reject:"):
            oid = int(state.split(":")[2])
            order = db.order(oid)
            if order:
                db.set_order_status(oid, "rejected", uid)
                try:
                    u = db.user(order["user_id"])
                    self.api.send_message(order["user_id"],
                                          ui.T(self.lang_of(u), "order_rejected", code=order["code"], reason=esc(text[:200])))
                except TelegramError:
                    pass
            db.set_state(uid, None)
            self.api.send_message(uid, ui.T(lang, "adm_saved"))
            return True

        if state.startswith("adm:reply:"):
            tid = int(state.split(":")[2])
            ticket = db.ticket(tid)
            if ticket:
                db.ticket_reply(tid, text, uid)
                try:
                    self.api.send_message(ticket["user_id"], f"🛡 <b>پاسخ پشتیبانی</b>\n\n{esc(text)}")
                except TelegramError:
                    pass
            db.set_state(uid, None)
            self.api.send_message(uid, ui.T(lang, "adm_reply_sent"))
            return True

        return False

    # ═══════════════════════════════════════════════ payments (Stars)
    def on_successful_payment(self, msg: dict[str, Any]) -> None:
        sp = msg.get("successful_payment") or {}
        payload = sp.get("invoice_payload", "")
        chat_id = (msg.get("chat") or {}).get("id")
        if not payload.startswith("ord:"):
            return
        try:
            _, oid, code = payload.split(":")
            oid = int(oid)
        except Exception:  # noqa: BLE001
            return
        order = self.db.order(oid)
        if not order:
            return
        self.db.set_order_status(oid, "approved")
        self.db.log(order["user_id"], "stars_paid", code)
        lang = self.lang_of(self.db.user(order["user_id"]))
        try:
            self.api.send_message(chat_id, ui.T(lang, "payment_success", code=code))
            self.api.send_message(chat_id, ui.T(lang, "order_approved", code=code, delivery="✅ فعال‌سازی انجام شد"))
        except TelegramError:
            pass
        self.notify_admins_new_order(self.db.order(oid), approved=True)
        self.reward_referrer(self.db.order(oid))

    # ══════════════════════════════════════════════════ new product via cb
    def finish_new_product(self, uid: int, lang: str, data: dict, category_id: int) -> None:
        data["category_id"] = category_id
        self.db.add_product(data)
        self.api.send_message(uid, ui.T(lang, "adm_product_saved", title=esc(data.get("title_fa", ""))),
                              ui.kb([ui.btn("📦", "adm:prod"), ui.btn(ui.T(lang, "menu_home"), "m")]))
