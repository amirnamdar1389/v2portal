"""v1.7.0 — درگاه آبان گیت وی + ۳۰ امکان اختصاصی (mixin برای BotApp).

خارج از `app.py` نگه داشته شده تا فایل اصلی کوتاه بماند؛ همهٔ متدها به
`self.api` / `self.db` / `ui` نیاز دارند دقیقاً مثل BotApp.
"""
from __future__ import annotations

import json
import logging
import os
import random
import time

from . import aban as aban_lib
from . import features as feat
from . import features100 as f2
from . import selfcheck as selfcheck_lib
from . import features30 as f30
from . import ui
from .api import TelegramError, esc

log = logging.getLogger("dxs.feat")


def f30_overview_gateways(db) -> str:
    """خط خلاصهٔ درگاه‌ها برای گزارش چت."""
    from . import gateways as gw

    try:
        return gw.summary(db)
    except Exception:  # noqa: BLE001
        return "—"


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class FeatureMixin:
    """آبان گیت وی + امکانات اختصاصی — به BotApp ارث می‌رسد."""

    # ══════════════════════════════════════════════ آبان گیت وی (پرداخت)
    def aban_client(self):
        return aban_lib.client_from(self.db, self.cfg)

    def aban_ready(self) -> tuple[bool, str]:
        ok, why, _ = aban_lib.ready(self.db, self.cfg)
        if ok and not self.aban_client():
            return False, "برای فعال‌سازی درگاه، کلید API آبان را در پنل بگذارید."
        if not ok:
            if why == "gateway_no_key":
                return False, "کلید API آبان تنظیم نشده است."
            if why == "gateway_no_callback":
                return False, "نشانی سایت (site_url) یا کال‌بک آبان را در پنل تنظیم کنید."
            return False, "درگاه تأیید خودکار خاموش است."
        return True, ""

    def start_aban(self, uid: int, lang: str, order) -> None:
        """فاکتور آبان می‌سازد و مبلغ/کارت دقیق را با دکمهٔ کپی می‌دهد."""
        ok, why = self.aban_ready()
        if not ok:
            return self.api.send_message(uid, why, ui.kb(ui.back_row(lang, "shop")))
        client = self.aban_client()
        callback = aban_lib.callback_base(self.db, self.cfg)
        ru = aban_lib.return_url(self.db, self.cfg) if self.db.setting("aban_return_to_bot", "1") == "1" else ""
        minutes = max(5, int(self.db.setting("aban_expiry_min", "30") or 30))
        try:
            data = client.create_toman(
                int(order["total"]), order["code"], callback,
                return_url=ru, description=f"سفارش {order['code']} · {order['title']}",
                metadata={"order_id": order["id"], "code": order["code"], "user_id": uid},
                expiry_minutes=minutes,
            )
        except aban_lib.AbanError as exc:
            log.warning("aban create failed: %s", exc)
            return self.api.send_message(uid, f"⚠️ درگاه پرداخت: {esc(exc.hint)}",
                                         ui.kb(ui.back_row(lang, "shop")))
        invoice_id = str(data.get("invoice_id") or "")
        if not invoice_id:
            return self.api.send_message(uid, "⚠️ پاسخ درگاه ناقص بود؛ دوباره تلاش کنید.",
                                         ui.kb(ui.back_row(lang, "shop")))
        payable = aban_lib.Aban.payable_toman(data)
        self.db.add_payment(order["id"], invoice_id, int(order["total"]), payable, data, provider="aban")
        self.db.x("UPDATE orders SET method='aban' WHERE id=?", (order["id"],))
        self.db.add_event(order["id"], "pending", f"aban invoice {invoice_id}")
        card, holder, bank = aban_lib.Aban.card_of(data)
        link = aban_lib.Aban.pick_link(data)
        text = (f"💳 <b>پرداخت با تأیید خودکار</b>\n"
                f"سفارش <code>{esc(order['code'])}</code> · مبلغ: {self.money(order['total'], lang)}\n\n"
                f"مبلغی که باید واریز کنید <b>دقیقاً</b>:\n"
                f"<code>{payable:,}</code> تومان\n")
        if self.db.setting("aban_show_card", "1") == "1" and card:
            text += f"\nکارت: <code>{esc(card)}</code>\nبه نام: {esc(holder or '—')} · {esc(bank or '—')}\n"
        text += (f"\n⏳ مهلت: {minutes} دقیقه\n"
                 "بعد از واریز، دکمهٔ «بررسی پرداخت» را بزنید؛ تأیید خودکار است.")
        rows = []
        if card:
            rows.append([ui.copy_btn("📋 کپی شماره کارت", card),
                         ui.copy_btn("💵 کپی مبلغ", f"{payable}")])
        if link:
            rows.append([ui.url_btn("🌐 صفحهٔ پرداخت آبان", link, style="primary")])
        rows.append([ui.btn("🔄 بررسی پرداخت", f"pay:check:{order['id']}", style="success")])
        rows.append(ui.back_row(lang, "shop"))
        self.api.send_message(uid, text, ui.kb(*rows))

    def check_aban(self, uid: int, lang: str, oid: int, silent: bool = False) -> bool:
        """تأیید یک‌بارمصرف فاکتور آبان و تحویل امن سفارش."""
        order = self.db.order(oid)
        if not order or order["user_id"] not in (uid, 0):
            return False
        payment = self.db.payment_for_order(oid)
        client = self.aban_client()
        if not payment or not client:
            if not silent:
                self.api.send_message(uid, "پرداختی برای این سفارش ثبت نشده است.",
                                      ui.kb(ui.back_row(lang)))
            return False
        invoice_id = payment["payment_id"]
        try:
            data = client.verify(invoice_id)
        except aban_lib.AbanError as exc:
            if exc.code in ("not_yet_paid", "invoice_expired", "invoice_not_payable"):
                self.db.set_payment_status(invoice_id, "expired" if exc.code != "not_yet_paid" else "pending")
                if not silent:
                    msg = ("⏳ هنوز واریزی برای این فاکتور ثبت نشده.\n"
                           "مبلغ دقیق را واریز کنید و چند لحظه بعد دوباره «بررسی پرداخت» را بزنید."
                           if exc.code == "not_yet_paid" else
                           "⌛️ مهلت این فاکتور تمام شد؛ سفارش تازه بسازید.")
                    self.api.send_message(uid, msg, ui.kb(
                        [ui.btn("🔄 بررسی دوباره", f"pay:check:{oid}", style="primary")],
                        ui.back_row(lang, "shop")))
                return False
            if exc.code == "already_verified":
                # یعنی قبلاً تأیید شده؛ اگر سفارش هنوز تحویل نشده، همین حالا تحویل بده
                return self.mark_paid(order, invoice_id, None)
            log.warning("aban verify failed: %s", exc)
            if not silent:
                self.api.send_message(uid, f"⚠️ {esc(exc.hint)}")
            return False
        except Exception as exc:  # noqa: BLE001
            log.warning("aban verify crashed: %s", exc)
            if not silent:
                self.api.send_message(uid, "⚠️ ارتباط با درگاه برقرار نشد؛ دوباره تلاش کنید.")
            return False
        if not data.get("verified"):
            if not silent:
                self.api.send_message(uid, "⏳ پرداخت هنوز تأیید نشده است.",
                                      ui.kb([ui.btn("🔄 بررسی دوباره", f"pay:check:{oid}")],
                                            ui.back_row(lang, "shop")))
            return False
        return self.mark_paid(order, invoice_id, data)

    def mark_paid(self, order, invoice_id: str, data: dict | None = None) -> bool:
        """تحویل فقط یک‌بار؛ امن در برابر وب‌هوک تکراری و کلیک دوباره."""
        if not order:
            return False
        fresh = self.db.order(order["id"])
        if not fresh:
            return False
        if fresh["status"] == "approved":
            self.db.set_payment_status(invoice_id, "paid")
            return True
        self.db.set_payment_status(invoice_id, "paid",
                                   int((data or {}).get("payable_rial") or 0) // 10 or None)
        self.db.set_order_status(fresh["id"], "approved", 0)
        order = self.db.order(fresh["id"])
        user = self.db.user(order["user_id"])
        lang = self.lang_of(user)
        delivery = feat.delivery_of(self.db, order)
        if order["user_id"]:
            try:
                self.api.send_message(order["user_id"],
                                      ui.T(lang, "order_approved", code=order["code"],
                                           delivery=esc(delivery)))
            except TelegramError:
                pass
        self.db.add_event(order["id"], "approved", f"aban {invoice_id[:12]}")
        self.notify_admins_new_order(order, approved=True)
        self.after_order_approved(order)
        return True

    def aban_return(self, uid: int, invoice_id: str) -> None:
        payment = self.db.payment(invoice_id)
        lang = self.lang_of(self.db.user(uid))
        if not payment:
            return self.api.send_message(uid, "این پرداخت در سامانه پیدا نشد.", ui.kb(ui.back_row(lang)))
        order = self.db.order(payment["order_id"])
        if not order or order["user_id"] != uid:
            return self.api.send_message(uid, ui.T(lang, "error"), ui.kb(ui.back_row(lang)))
        if self.check_aban(uid, lang, order["id"]):
            return
        self.api.send_message(
            uid, f"اگر واریز کرده‌اید، چند لحظه بعد تأیید می‌شود.\nسفارش <code>{esc(order['code'])}</code>",
            ui.kb([ui.btn("🔄 بررسی پرداخت", f"pay:check:{order['id']}", style="primary")],
                  ui.back_row(lang)))

    def admin_aban(self, uid: int, lang: str, arg: str = "") -> None:
        if not self.db.is_admin(uid):
            return
        arg = (arg or "").strip().lower()
        if arg in ("on", "off"):
            self.db.set_setting("aban_enabled", "1" if arg == "on" else "0")
            feat.audit(self.db, uid, "aban_toggle", arg)
            return self.api.send_message(uid, f"درگاه آبان: {'روشن ✅' if arg == 'on' else 'خاموش ⛔️'}")
        if arg == "test":
            client = self.aban_client()
            if not client:
                return self.api.send_message(uid, "اول کلید API آبان را در پنل تنظیم کنید.")
            try:
                info = client.ping()
            except aban_lib.AbanError as exc:
                return self.api.send_message(uid, f"❌ {esc(exc.hint)}")
            mode = "آزمایشی (ag_test_)" if info.get("sandbox") else "واقعی (ag_live_)"
            return self.api.send_message(
                uid, f"✅ اتصال آبان سالم است.\nحالت کلید: {mode}\n"
                     f"کال‌بک: <code>{esc(aban_lib.callback_base(self.db, self.cfg) or '—')}</code>")
        stats = self.db.payment_stats()
        paid = stats.get("paid", {}).get("count", 0)
        on = self.db.setting("aban_enabled", "0") == "1"
        has_key = bool(self.db.setting("aban_api_key", ""))
        mode = "sandbox" if (self.db.setting("aban_api_key", "") or "").startswith("ag_test_") else "live"
        self.api.send_message(
            uid,
            f"💳 <b>درگاه آبان گیت وی</b>\n"
            f"وضعیت: {'روشن ✅' if on else 'خاموش ⛔️'}\n"
            f"کلید API: {'✅' if has_key else '—'} ({mode})\n"
            f"کلید امضا: {'✅' if self.db.setting('aban_webhook_secret', '') else '—'}\n"
            f"کال‌بک: <code>{esc(aban_lib.callback_base(self.db, self.cfg) or '—')}</code>\n"
            f"پرداخت موفق: {paid} از {stats.get('all') or 0}",
            ui.kb([ui.btn("🔌 تست اتصال", "adm:aban:test", style="primary")],
                  [ui.btn("روشن", "adm:aban:on", style="success"),
                   ui.btn("خاموش", "adm:aban:off", style="danger")],
                  [ui.btn("امکانات اختصاصی", "f:feat")],
                  [ui.btn(ui.T(lang, "menu_back"), "adm")]))

    # ══════════════════════════════════════════════ چرخه‌های پس‌زمینه
    def expire_orders(self) -> None:
        minutes = int(self.db.setting("order_ttl_min", "45") or 45)
        for order in self.db.stale_pending_orders(minutes):
            payment = self.db.payment_for_order(order["id"])
            if payment and payment["status"] == "pending" and order["method"] == "aban":
                continue  # فاکتور آبان خودش منقضی می‌شود؛ کارمزد رزرو را نسوزان
            self.db.set_order_status(order["id"], "rejected", 0)
            self.db.add_event(order["id"], "rejected", "auto expired")
            user = self.db.user(order["user_id"]) if order["user_id"] else None
            if user:
                try:
                    self.api.send_message(order["user_id"],
                                          ui.T(self.lang_of(user), "order_expired", code=order["code"]))
                except TelegramError:
                    pass

    def auto_backup(self) -> None:
        hours = int(self.db.setting("auto_backup_hours", "0") or 0)
        if hours <= 0:
            return
        last = int(self.db.setting("auto_backup_last", "0") or 0)
        if time.time() - last < hours * 3600:
            return
        self.db.set_setting("auto_backup_last", str(int(time.time())))
        path = getattr(self.db, "path", "")
        if not path or not os.path.exists(path):
            return
        if feat.enabled(self.db, "backup_restore"):
            snap = feat.snapshot(self.db)
            if snap:
                log.info("snapshot saved: %s", snap)
        with open(path, "rb") as fh:
            raw = fh.read()
        for admin in self.db.admins():
            try:
                self.api.call("sendDocument", files={"document": (os.path.basename(path), raw)},
                              chat_id=admin,
                              caption=f"💾 پشتیبان خودکار · {time.strftime('%Y-%m-%d %H:%M')}")
            except TelegramError as exc:
                log.warning("auto backup failed for %s: %s", admin, exc)

    def orders_loop(self) -> None:
        while True:
            try:
                self.expire_orders()
                self.auto_backup()
                self.digest_tick()
                self.member_reminder_tick()
            except Exception as exc:  # noqa: BLE001
                log.warning("orders loop: %s", exc)
            time.sleep(300)

    # ══════════════════════════════════════════════ hooks از app.py
    def feat_price(self, uid: int, subtotal: int, qty: int) -> dict:
        return feat.price_breakdown(self.db, uid, subtotal, qty)

    def feat_target_required(self, product) -> bool:
        return bool(product and int(product["requires_target"] or 0) and
                    not self.db.setting("_no_target_hook", ""))

    def after_order_approved(self, order) -> None:
        """بعد از تحویل: کش‌بک، ثبت اشتراک، نظرسنجی، اعلان وضعیت، پاداش دعوت."""
        try:
            cash = feat.cashback_amount(self.db, int(order["total"] or 0))
            if cash:
                self.db.add_wallet(int(order["user_id"]), cash)
                try:
                    self.api.send_message(order["user_id"],
                                          f"🎁 بازگشت نقدی: {cash:,} تومان به کیف پول شما اضافه شد.")
                except TelegramError:
                    pass
            feat.register_sub(self.db, order)
            self.reward_referrer(order)
            if feat.enabled(self.db, "survey"):
                self.ask_survey(order)
            self.notify_status(order, "approved")
            if order["gift"] and feat.enabled(self.db, "gift_purchase"):
                try:
                    self.api.send_message(int(order["user_id"]),
                                          f"🎁 هدیهٔ شما آماده است. کد تحویل: <code>{order['code']}</code>\n"
                                          "این کد را به دوستتان بدهید تا با /claim آن را دریافت کند.")
                except TelegramError:
                    pass
        except Exception as exc:  # noqa: BLE001
            log.warning("after_order_approved: %s", exc)

    def notify_status(self, order, status: str) -> None:
        if not feat.enabled(self.db, "status_push") or not order:
            return
        if status == "approved":
            return  # پیام تحویل جداگانه می‌رود
        try:
            self.api.send_message(int(order["user_id"]), feat.status_message(order, status))
        except TelegramError:
            pass

    def order_priority(self, uid: int, total: int) -> int:
        return feat.priority_of(self.db, uid, total)

    def feat_guard_order(self, uid: int, lang: str) -> bool:
        """True = اجازهٔ ثبت سفارش داده شد."""
        ok, count, cap = feat.fraud_ok(self.db, uid)
        if not ok:
            self.api.send_message(uid, f"⚠️ سقف سفارش روزانه شما ({cap}) پر شده است. فردا دوباره تلاش کنید.")
            return False
        return True

    def feat_hook_message(self, uid: int, lang: str, text: str) -> bool:
        """دستورهای v1.7.0 — True یعنی پیام مصرف شد."""
        db = self.db
        low = text.lower()
        if low.startswith("/features") or low.startswith("/امکانات"):
            return self.features_menu(uid, lang), True
        if low.startswith("/feature "):
            if not db.is_admin(uid):
                return True
            parts = text.split()
            if len(parts) >= 3:
                self.feature_toggle(uid, lang, parts[1], parts[2])
            else:
                self.features_menu(uid, lang)
            return True
        if low.startswith("/resend"):
            code = text[7:].strip()
            if not code:
                self.api.send_message(uid, "کد سفارش را بفرستید: <code>/resend DX-ABC123</code>")
            else:
                self.resend_delivery(uid, lang, code)
            return True
        if low.startswith("/gift "):
            self.redeem_gift_card(uid, lang, text[6:].strip())
            return True
        if low.startswith("/claim"):
            self.claim_gift(uid, lang, text[6:].strip())
            return True
        if low.startswith("/buy"):
            self.quick_buy(uid, lang, text)
            return True
        if low.startswith("/subs"):
            self.show_subs(uid, lang)
            return True
        if low.startswith("/tickets"):
            self.show_my_tickets(uid, lang)
            return True
        if low.startswith("/bulkcoupon"):
            if db.is_admin(uid):
                parts = text.split()
                count = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 10
                pct = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 10
                self.make_bulk_coupons(uid, lang, count, pct)
            return True
        if low.startswith("/features100") or low.startswith("/f100") or low.startswith("/امکانات100"):
            return self.features100_menu(uid, lang), True
        if low.startswith("/f2 "):
            if db.is_admin(uid):
                parts = text.split()
                if len(parts) >= 3:
                    self.features100_toggle(uid, lang, parts[1], parts[2])
                else:
                    self.features100_menu(uid, lang)
            return True
        if low.startswith("/tools") or low.startswith("/ابزار") or low.startswith("/گزارش"):
            if not db.is_admin(uid):
                self.api.send_message(uid, "این دستور فقط برای مدیر است.")
                return True
            self.tools_report(uid)
            return True
        if low.startswith("/doctor") or low.startswith("/دکتر"):
            if not db.is_admin(uid):
                self.api.send_message(uid, "این دستور فقط برای مدیر است.")
                return True
            self.doctor_report(uid)
            return True
        if low.startswith("/report") and db.is_admin(uid):
            self.api.send_message(uid, f2.report_text(db))
            return True
        if low.startswith("/pricealert ") or low.startswith("/هشدار "):
            word = text.split(maxsplit=1)[1].strip()
            found = feat.find_product(db, word)
            if found:
                self.api.send_message(uid, self.price_alert_toggle(uid, int(found["id"])))
            else:
                self.api.send_message(uid, "محصول پیدا نشد.")
            return True
        if low.startswith("/audit"):
            if db.is_admin(uid):
                self.show_audit(uid, lang)
            return True
        if low.startswith("/digest"):
            if db.is_admin(uid):
                self.api.send_message(uid, feat.digest_text(db))
                feat.mark_digest(db)
            return True
        if low.startswith("/survey"):
            if db.is_admin(uid):
                st = feat.survey_stats(db)
                self.api.send_message(uid, f"⭐️ میانگین رضایت: {st['avg']} از ۵ ({st['count']} نظر)")
            return True
        if low.startswith("/aban"):
            self.admin_aban(uid, lang, text[5:].strip())
            return True
        if low.startswith("/snapshot"):
            if db.is_admin(uid):
                path = feat.snapshot(db)
                self.api.send_message(uid, f"💾 نسخهٔ پشتیبان ساخته شد: <code>{esc(os.path.basename(path or '—'))}</code>")
            return True
        return False

    def feat_hook_callback(self, uid: int, lang: str, data: str) -> bool:
        db = self.db
        parts = data.split(":")
        if data == "f:feat":
            self.features_menu(uid, lang)
            return True
        if parts[0] == "f" and len(parts) > 1 and parts[1] == "feat" and len(parts) > 2:
            if db.is_admin(uid):
                self.feature_toggle(uid, lang, parts[2], "toggle")
            return True
        if parts[0] == "f" and len(parts) > 2 and parts[1] == "alert":
            pid = int(parts[2])
            msg = self.price_alert_toggle(uid, pid)
            self.api.send_message(uid, msg)
            return True
        if parts[0] == "f" and parts[1] == "survey" and len(parts) > 3:
            oid, score = int(parts[2]), int(parts[3])
            if feat.survey_save(db, oid, uid, score):
                self.api.send_message(uid, "🙏 ممنون از امتیاز شما!")
                for admin in db.admins():
                    try:
                        self.api.send_message(admin, f"⭐️ نظر جدید: {score}/5 برای سفارش #{oid}")
                    except TelegramError:
                        pass
            else:
                self.api.send_message(uid, "نظر شما قبلاً ثبت شده است.")
            return True
        if parts[0] == "f" and parts[1] == "refund" and len(parts) > 2:
            oid = int(parts[2])
            ok, msg = feat.refund_request(db, oid, uid)
            self.api.send_message(uid, msg)
            if ok:
                for admin in db.admins():
                    try:
                        self.api.send_message(
                            admin, f"↩️ درخواست مرجوعی برای سفارش #{oid}",
                            ui.kb([ui.btn("✅ تأیید و بازگشت وجه", f"f:refundok:{oid}", style="success"),
                                   ui.btn("❌ رد", f"f:refundno:{oid}", style="danger")]))
                    except TelegramError:
                        pass
            return True
        if parts[0] == "f" and parts[1] in ("refundok", "refundno") and len(parts) > 2:
            if db.is_admin(uid):
                ok, msg, credit = feat.refund_decide(db, int(parts[2]), parts[1] == "refundok", uid)
                feat.audit(db, uid, "refund", f"order {parts[2]} -> {parts[1]}")
                self.api.send_message(uid, f"{msg} ({credit:,} تومان)" if credit else msg)
            return True
        if parts[0] == "f" and parts[1] == "resend" and len(parts) > 2:
            self.resend_delivery(uid, lang, code=None, oid=int(parts[2]))
            return True
        if data == "f:subs":
            self.show_subs(uid, lang)
            return True
        if data == "f:rules":
            self.api.send_message(uid, "🎯 تخفیف‌های فعال:\n" + feat.price_rules_text(db))
            return True
        if data == "f:tickets":
            self.show_my_tickets(uid, lang)
            return True
        return False

    def feat_hook_state(self, uid: int, lang: str, state: str, payload: dict, text: str) -> bool:
        if state == "feat:target":
            return self.target_answer(uid, lang, text, payload)
        if state == "feat:refund":
            oid = int(payload.get("oid") or 0)
            ok, msg = feat.refund_request(self.db, oid, uid, text[:200])
            self.db.set_state(uid, None)
            self.api.send_message(uid, msg)
            return True
        return False

    def product_extra_rows(self, uid: int, product) -> list:
        """جای لیست‌ها: هشدار کاهش قیمت (بدون نیاز به آیدی مقصد)."""
        rows = []
        if f2.on(self.db, "price_alert"):
            watching = self.db.one("SELECT 1 FROM product_alerts WHERE user_id=? AND product_id=?",
                                   (uid, int(product["id"])))
            label = "🔕 قطع هشدار قیمت" if watching else "🔔 هشدار کاهش قیمت"
            rows.append([ui.btn(label, f"f:alert:{product['id']}")])
        kind = (product["target_kind"] or "") if "target_kind" in product.keys() else ""
        if kind:
            rows.append([ui.btn("این محصول روی اکانت خودتان فعال می‌شود", "noop")])
        return rows

    # ══════════════════════════════════════════════ منو و مدیریت امکانات
    def features_menu(self, uid: int, lang: str, toggle: bool = False) -> None:
        db = self.db
        on, total = feat.enabled_count(db)
        lines = [f"🧩 <b>امکانات اختصاصی</b> — {on} از {total} فعال", ""]
        rows, row = [], []
        for item in feat.listing(db):
            mark = "🟢" if item["enabled"] else "⚪️"
            if db.is_admin(uid):
                rows_shown = f"{item['n']}. {mark} {item['title']}"
                row.append(ui.btn(rows_shown[:34], f"f:feat:{item['key']}"))
                if len(row) == 2:
                    rows.append(row)
                    row = []
            else:
                lines.append(f"{mark} {item['n']}. {item['title']}")
        if row:
            rows.append(row)
        if db.is_admin(uid):
            lines.append("برای روشن/خاموش کردن، روی هر امکان بزنید.")
            rows.append([ui.btn("📋 جزئیات", "f:rules"), ui.btn("💾 بکاپ", "adm:backup")])
            rows.append([ui.btn(ui.T(lang, "menu_back"), "adm")])
        else:
            lines.append("\n" + feat.price_rules_text(db))
            rows.append([ui.btn(ui.T(lang, "menu_back"), "m")])
        self.api.send_message(uid, "\n".join(lines), ui.kb(*rows))

    def feature_toggle(self, uid: int, lang: str, key: str, state: str = "") -> None:
        db = self.db
        if key not in feat.BY_KEY:
            return self.api.send_message(uid, "این امکان شناخته نشد.")
        on = state.lower() in ("on", "1", "روشن")
        if state.lower() == "toggle" or not state:
            on = not feat.enabled(db, key)
        feat.set_feature(db, key, on)
        feat.audit(db, uid, "feature_toggle", f"{key}={int(on)}")
        item = feat.BY_KEY[key]
        self.api.send_message(uid, f"{'🟢 روشن' if on else '⚪️ خاموش'} · {item['title']}", ui.kb(
            [ui.btn("بازگشت به امکانات", "f:feat")], [ui.btn(ui.T(lang, "menu_back"), "adm")]))

    # ══════════════════════════════════════════════ v2.0.0 — ۱۰۰ امکان
    def tools_report(self, uid: int) -> None:
        """v2.2.0 — داشبورد عملیاتی در چت: KPI، موجودی، صف و درگاه‌ها."""
        db = self.db
        try:
            week = f30.kpis(db, days=7)
            stock = [r for r in f30.stock_forecast(db) if r["urgent"]][:4]
            queue = db.one("SELECT COUNT(*) n FROM orders WHERE status='pending'")
            pending = int(queue["n"] if queue else 0)
            gateways = f30_overview_gateways(db)
            lines = [
                "🧰 <b>ابزارهای فروش</b>",
                "",
                f"💰 درآمد ۷ روز: <b>{week['revenue']:,}</b> تومان",
                f"🧾 سفارش ۷ روز: <b>{week['orders']}</b> · تأییدشده: <b>{week['approved']}</b>",
                f"📊 میانگین سبد: <b>{week['aov']:,}</b> تومان",
                f"⏳ در انتظار پرداخت: <b>{pending}</b>",
                "",
                ("⛔️ <b>موجودی بحرانی:</b> " + "، ".join(str(r["title"]) for r in stock))
                if stock else "✅ موجودی همهٔ محصولات امن است.",
                f"💳 درگاه‌ها: {gateways}",
                "",
                "دستورهای مرتبط: /doctor · /report · /features",
            ]
            self.api.send_message(uid, "\n".join(lines),
                                  reply_markup=ui.kb([ui.btn("📊 بینش فروش", "home"),
                                                      ui.btn("🩺 عیب‌یابی", "f2:doctor")]))
        except Exception:  # noqa: BLE001
            log.exception("tools report failed")
            self.api.send_message(uid, "گزارش ساخته نشد؛ لاگ سرویس را ببینید.")

    def doctor_report(self, uid: int) -> None:
        """v2.1.0 — گزارش عیب‌یابی محلی در چت (بدون تماس با تلگرام)."""
        db = self.db
        cfg = getattr(self, "cfg", None) or {}
        try:
            data = selfcheck_lib.run(
                db, cfg,
                db_path=getattr(db, "path", ""),
                data_dir=os.path.dirname(getattr(db, "path", "") or ""),
                use_cache=False,
                version=__import__("bot", fromlist=["__version__"]).__version__,
            )
            text = selfcheck_lib.text_report(data)
        except Exception:  # noqa: BLE001
            log.exception("doctor report failed")
            text = "🩺 گزارش عیب‌یابی ساخته نشد؛ لاگ سرویس را ببینید: journalctl -u digitalxsh-bot -n 40"
        kb = ui.kb([ui.btn("🔄 بررسی دوباره", "f2:doctor"), ui.btn("بازگشت", "home")])
        try:
            self.api.send_message(uid, text, reply_markup=kb)
        except Exception:  # noqa: BLE001
            self.api.send_message(uid, text)

    def features100_menu(self, uid: int, lang: str, group: str | None = None) -> None:
        db = self.db
        if not db.is_admin(uid):
            on, total = f2.count(db)
            lines = [f"✨ <b>امکانات فروشگاه</b> — {on} از {total} فعال", ""]
            for g in f2.groups_summary(db):
                lines.append(f"• {g['group']}: {g['on']} از {g['total']}")
            lines += ["", feat.price_rules_text(db)]
            return self.api.send_message(uid, "\n".join([x for x in lines if x != ""]),
                                         ui.kb([ui.btn(ui.T(lang, "menu_shop"), "shop", style="primary")],
                                               ui.back_row(lang, "m")))
        on, total = f2.count(db)
        groups = f2.groups_summary(db)
        rows: list[list] = []
        chunk: list = []
        for g in groups:
            chunk.append(ui.btn(f"{g['group']} {g['on']}/{g['total']}", f"f2g:{g['group']}"))
            if len(chunk) == 2:
                rows.append(chunk)
                chunk = []
        if chunk:
            rows.append(chunk)
        items = f2.listing(db, group)
        lines = [f"✨ <b>۱۰۰ امکان تازه</b> — {on} از {total} فعال",
                 "" if not group else f"گروه: <b>{group}</b>", ""]
        for item in items:
            mark = "🟢" if item["enabled"] else "⚪️"
            lines.append(f"{mark} {item['n']:03d}. {item['fa']}")
        if group:
            for item in items:
                chunk_row = ui.btn(("🟢 " if item["enabled"] else "⚪️ ") + item["fa"][:22],
                                   f"f2t:{item['key']}")
                if len(rows) and len(rows[-1]) < 2 and rows[-1][0]["callback_data"].startswith("f2t:"):
                    rows[-1].append(chunk_row)
                else:
                    rows.append([chunk_row])
        lines.append("")
        lines.append("برای روشن/خاموش، روی هر امکان بزنید.")
        rows.append([ui.btn("🔎 جستجو", "f2s"), ui.btn("💚 سلامت", "f2h")])
        rows.append([ui.btn(ui.T(lang, "menu_back"), "adm")])
        self.api.send_message(uid, "\n".join(lines), ui.kb(*rows))

    def features100_toggle(self, uid: int, lang: str, key: str, state: str = "") -> None:
        db = self.db
        if key not in f2.BY_KEY:
            return self.api.send_message(uid, "این امکان شناخته نشد.")
        if state.lower() == "toggle" or not state:
            val = not f2.on(db, key)
        else:
            val = state.lower() in ("on", "1", "روشن")
        f2.set_feature(db, key, val)
        feat.audit(db, uid, "f2_toggle", f"{key}={int(val)}")
        item = f2.BY_KEY[key]
        self.api.send_message(
            uid, f"{'🟢 روشن' if val else '⚪️ خاموش'} · {item['n']:03d}. {item['fa']}\n<i>{item['desc']}</i>",
            ui.kb([ui.btn("بازگشت", f"f2g:{item['group']}")], [ui.btn(ui.T(lang, "menu_back"), "adm")]))

    def price_alert_toggle(self, uid: int, pid: int) -> str:
        db = self.db
        if not f2.on(db, "price_alert"):
            return "هشدار قیمت فعال نیست."
        row = db.one("SELECT 1 FROM product_alerts WHERE user_id=? AND product_id=?", (uid, pid))
        if row:
            db.x("DELETE FROM product_alerts WHERE user_id=? AND product_id=?", (uid, pid))
            return "🔕 هشدار قیمت این محصول خاموش شد."
        price = db.one("SELECT price_toman FROM products WHERE id=?", (pid,))
        db.x("INSERT INTO product_alerts(user_id,product_id,price,created_at) VALUES(?,?,?,?)",
             (uid, pid, int(price["price_toman"] if price else 0), now_iso()))
        return "🔔 وقتی قیمت این محصول پایین بیاید خبرتان می‌کنیم."

    def features100_callback(self, uid: int, lang: str, data: str) -> bool:
        db = self.db
        if data == "f2s":
            self.api.send_message(uid, "برای جستجو بنویسید: <code>/f2 &lt;کلید&gt; on</code>\n"
                                       "یا از پنل سایت → تب «۱۰۰ امکانات» استفاده کنید.")
            return True
        if data == "f2h":
            h = f2.health_score(db)
            self.api.send_message(uid, f"💚 امتیاز سلامت: <b>{h['score']}</b> ({h['grade']})\n" +
                                  ("\n".join("• " + n for n in h["notes"]) or "همه‌چیز مرتب است."))
            return True
        if data.startswith("f2g:"):
            self.features100_menu(uid, lang, data.split(":", 1)[1])
            return True
        if data.startswith("f2t:"):
            if db.is_admin(uid):
                self.features100_toggle(uid, lang, data.split(":", 1)[1], "toggle")
            return True
        if data in ("f2:doctor", "doctor"):
            self.doctor_report(uid)
            return True
        return False

    # ══════════════════════════════════════════════ کاربر: سفارش
    def ask_target(self, uid: int, lang: str, pid: int, qty: int,
                   gift: int = 0, recipient: str = "") -> None:
        product = self.db.product(pid)
        if not product:
            return self.show_categories(uid, lang)
        self.db.set_state(uid, "feat:target",
                          {"pid": pid, "qty": qty, "gift": gift, "recipient": recipient})
        title = product["title_fa"] if lang == "fa" else (product["title_en"] or product["title_fa"])
        self.api.send_message(
            uid,
            f"🎯 برای <b>{esc(title)}</b> لازم است مقصد را مشخص کنیم.\n\n"
            "آیدی یا لینک کانال/گروه را بفرستید؛ یکی از این‌ها قبول است:\n"
            "• <code>@mychannel</code>\n"
            "• <code>-1001234567890</code>\n"
            "• <code>https://t.me/mychannel</code>\n"
            "• لینک دعوت <code>https://t.me/+AbCdEf</code>\n\n"
            "ربات باید در آن کانال/گروه <b>ادمین</b> باشد.",
            ui.kb(ui.back_row(lang, "shop")))

    def target_answer(self, uid: int, lang: str, text: str, payload: dict) -> bool:
        import re as _re
        raw = (text or "").strip()
        chat_id, link = self.normalize_channel(raw)
        valid = bool(_re.match(r"^@?[A-Za-z][A-Za-z0-9_]{3,31}$", raw)
                     or _re.match(r"^-100\d{6,}$", raw)
                     or _re.match(r"^(https?://)?t\.me/(\+[A-Za-z0-9_-]+|[A-Za-z0-9_]{4,32})/?$", raw))
        if not valid:
            self.api.send_message(
                uid, "❌ این مقدار شناسایی نشد.\nآیدی مثل <code>@mychannel</code> یا آیدی عددی "
                     "<code>-100…</code> یا لینک <code>t.me/…</code> بفرستید.")
            return True
        target = chat_id or link
        self.db.set_state(uid, None)
        self.create_order(uid, lang, int(payload["pid"]), int(payload["qty"]),
                          gift=int(payload.get("gift") or 0),
                          recipient=payload.get("recipient") or "", target=target)
        return True

    def resend_delivery(self, uid: int, lang: str, code: str | None = None, oid: int | None = None) -> None:
        if not feat.enabled(self.db, "resend_delivery"):
            return self.api.send_message(uid, "ارسال مجدد تحویل فعال نیست.")
        order = self.db.order(oid) if oid else self.db.order_by_code((code or "").upper())
        if not order or int(order["user_id"]) != uid:
            return self.api.send_message(uid, "سفارش پیدا نشد.")
        if order["status"] != "approved":
            return self.api.send_message(uid, "این سفارش هنوز تحویل نشده است.")
        self.api.send_message(uid, ui.T(lang, "order_approved", code=order["code"],
                                        delivery=esc(feat.delivery_of(self.db, order))))
        self.db.add_event(order["id"], "approved", "delivery resent", by_user=uid)

    def ask_survey(self, order) -> None:
        rows = [[ui.btn(f"{n} ⭐️", f"f:survey:{order['id']}:{n}") for n in range(1, 6)]]
        try:
            self.api.send_message(int(order["user_id"]),
                                  f"⭐️ از خریدتان راضی بودید؟ (سفارش {order['code']})", ui.kb(*rows))
        except TelegramError:
            pass

    def quick_buy(self, uid: int, lang: str, text: str) -> None:
        if not feat.enabled(self.db, "quick_buy"):
            return self.show_categories(uid, lang)
        token, qty = feat.parse_buy(text)
        if not token:
            return self.api.send_message(uid, "مثال: <code>/buy 12 2</code> (شماره یا نام محصول، تعداد)")
        product = feat.find_product(self.db, token)
        if not product:
            return self.api.send_message(uid, "محصولی با این مشخصات پیدا نشد.", ui.kb(ui.back_row(lang, "shop")))
        if product["stock"] <= 0:
            return self.api.send_message(uid, "این محصول موجود نیست.", ui.kb(ui.back_row(lang, "shop")))
        return self.show_qty(uid, lang, product["id"], qty)

    def show_subs(self, uid: int, lang: str) -> None:
        rows = feat.subs_of(self.db, uid)
        if not rows:
            return self.api.send_message(uid, "اشتراک فعالی برای شما ثبت نشده است.", ui.kb(ui.back_row(lang)))
        lines = ["👥 <b>اشتراک‌های شما</b>"]
        for s in rows:
            lines.append(f"• {s['target'] or '—'} · {s['seats']} عدد · تا {str(s['expires_at'])[:10]}")
        self.api.send_message(uid, "\n".join(lines), ui.kb(ui.back_row(lang)))

    # ══════════════════════════════════════════════ کارت هدیه و کوپن
    def redeem_gift_card(self, uid: int, lang: str, code: str) -> None:
        ok, amount, msg = feat.gift_redeem(self.db, code, uid)
        self.api.send_message(uid, (f"🎁 {amount:,} تومان {msg}" if ok else f"❌ {msg}"))

    def claim_gift(self, uid: int, lang: str, code: str) -> None:
        ok, info = feat.gift_claim(self.db, code, uid)
        if not ok:
            return self.api.send_message(uid, f"❌ {info}")
        self.api.send_message(uid, f"🎉 هدیه دریافت شد: {info['title']} × {info['qty']}\n"
                                   f"{feat.delivery_of(self.db, info)}")

    def make_bulk_coupons(self, uid: int, lang: str, count: int, pct: int) -> None:
        codes = feat.bulk_coupons(self.db, count, pct)
        if not codes:
            return self.api.send_message(uid, "ساخت کوپن انبوه فعال نیست.")
        feat.audit(self.db, uid, "bulk_coupons", f"{len(codes)}x{pct}%")
        self.api.send_message(uid, f"🎟 {len(codes)} کوپن {pct}٪ ساخته شد:\n<code>" + "</code>\n<code>".join(codes[:40]) + "</code>")

    # ══════════════════════════════════════════════ ادمین: امنیت و گزارش
    def show_audit(self, uid: int, lang: str) -> None:
        rows = feat.audit_log(self.db, 20)
        if not rows:
            return self.api.send_message(uid, "لاگی ثبت نشده است.")
        lines = ["🧾 <b>آخرین عملیات ادمین</b>"]
        for r in rows:
            lines.append(f"• {r['created_at'][:16]} · <code>{r['admin_id']}</code> · {r['action']} {r['detail'] or ''}")
        self.api.send_message(uid, "\n".join(lines))

    def show_my_tickets(self, uid: int, lang: str) -> None:
        rows = self.db.q("SELECT * FROM tickets WHERE user_id=? ORDER BY id DESC LIMIT 10", (uid,))
        if not rows:
            return self.api.send_message(uid, "تیکتی ندارید.", ui.kb(
                [ui.btn("🆘 تیکت جدید", "ticket:new")], ui.back_row(lang)))
        lines = ["🎫 <b>تیکت‌های شما</b>"]
        for t in rows:
            lines.append(f"• #{t['id']} · {t['status']} · {t['created_at'][:10]}")
        self.api.send_message(uid, "\n".join(lines), ui.kb(
            [ui.btn("🆘 تیکت جدید", "ticket:new")], ui.back_row(lang)))

    # ══════════════════════════════════════════════ چرخه‌های سبک
    def digest_tick(self) -> None:
        if not feat.should_digest(self.db):
            return
        text = feat.digest_text(self.db)
        for admin in self.db.admins():
            try:
                self.api.send_message(admin, text)
            except TelegramError:
                pass
        feat.mark_digest(self.db)

    def member_reminder_tick(self) -> None:
        """یادآوری پایان اشتراک پریمیوم (نام تابع برای سازگاری حفظ شده است)."""
        for sub in feat.due_subs(self.db):
            try:
                self.api.send_message(
                    int(sub["user_id"]),
                    f"⏳ اشتراک پریمیوم شما تا {str(sub['expires_at'])[:10]} اعتبار دارد.\n"
                    "برای تمدید، یکی از بسته‌های پریمیوم ۳ / ۶ / ۱۲ ماهه را از فروشگاه بخرید.")
            except TelegramError:
                pass
            feat.mark_sub_reminded(self.db, int(sub["id"]))

