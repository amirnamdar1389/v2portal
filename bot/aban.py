"""آبان گیت وی (AbanGateway) — کلاینت رسمی v1 برای فروشگاه کارت‌به‌کارت خودکار.

مستندات: https://github.com/AbanGateway/docs · https://abangateway.ir/docs
- همهٔ مبلغ‌ها **ریال** و عدد صحیح‌اند؛ مبلغ فاکتور باید مضرب ۱۰ باشد (تومان کامل).
- تأیید پرداخت (`POST /invoices/{id}/verify`) فقط **یک بار** موفق می‌شود؛ پاسخ تکراری
  `409 already_verified` است و باید مثل موفقیت رفتار شود (یعنی سفارش قبلاً تحویل شده).
- امضای وبهوک: `X-Signature` = HMAC-SHA256(secret, بدنهٔ خام) به صورت hex.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import time
import urllib.error
import urllib.parse
import urllib.request

log = logging.getLogger("bot.aban")

API_BASE = "https://api.abangateway.ir/api/v1"
TEST_PREFIX = "ag_test_"
LIVE_PREFIX = "ag_live_"

# پیام‌های فارسی برای کدهای خطای رسمی درگاه
ERROR_HINTS = {
    "insufficient_fee_wallet": "موجودی کیف پول کارمزد آبان تمام شده؛ از پنل آبان شارژ کنید.",
    "not_yet_paid": "هنوز واریزی برای این فاکتور ثبت نشده است.",
    "already_verified": "این پرداخت قبلاً تأیید شده است.",
    "invoice_not_found": "فاکتور در آبان پیدا نشد.",
    "invoice_expired": "مهلت پرداخت این فاکتور تمام شده است.",
    "invoice_not_payable": "این فاکتور دیگر قابل پرداخت نیست.",
    "no_card_registered": "در پنل آبان هیچ کارتی ثبت نشده است.",
    "cards_at_ceiling": "سقف کارت‌های شما پر شده؛ کارت دیگری اضافه کنید.",
    "cards_reserved_for_agents": "همهٔ کارت‌ها برای نمایندگان رزرو شده‌اند.",
    "unsafe_callback_url": "آدرس کال‌بک/بازگشت باید HTTPS و از اینترنت در دسترس باشد.",
    "amount_not_allowed": "مبلغ خارج از بازهٔ مجاز درگاه است.",
    "invalid_request": "درخواست نامعتبر است (فیلدهای اجباری یا مبلغ نامناسب).",
    "rate_limited": "تعداد درخواست‌ها زیاد شد؛ چند لحظه بعد دوباره تلاش کنید.",
    "capacity_full": "درگاه فعلاً ظرفیت ندارد؛ مهلت فاکتورها را کوتاه‌تر کنید یا کارت اضافه کنید.",
    "sandbox_only": "این عملیات فقط با توکن تست (ag_test_) کار می‌کند.",
    "unauthorized": "کلید API پذیرفته نشد؛ کلید را از پنل آبان دوباره بگیرید.",
}


class AbanError(Exception):
    def __init__(self, code: str, status: int = 0, message: str = "", details=None):
        self.code = code or "unknown_error"
        self.status = int(status or 0)
        self.message = message or ""
        self.details = details or {}
        self.hint = ERROR_HINTS.get(self.code) or self.message or "خطای درگاه پرداخت"
        super().__init__(f"{self.code} ({self.status}): {self.message}")


def _as_int(value) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


class Aban:
    """کلاینت کوچک و بدون وابستگی برای API نسخهٔ ۱ آبان گیت وی."""

    def __init__(self, api_key: str, base: str | None = None, timeout: float = 20.0):
        self.api_key = (api_key or "").strip()
        self.base = (base or os.environ.get("ABAN_API_BASE") or API_BASE).rstrip("/")
        self.timeout = timeout

    # ── حالت ───────────────────────────────────────────────────────────
    @property
    def sandbox(self) -> bool:
        return self.api_key.startswith(TEST_PREFIX)

    @property
    def live(self) -> bool:
        return self.api_key.startswith(LIVE_PREFIX)

    def _guard(self) -> None:
        if not self.api_key:
            raise AbanError("unauthorized", 401, "کلید API تنظیم نشده است")

    # ── HTTP ───────────────────────────────────────────────────────────
    def _request(self, method: str, path: str, body: dict | None = None) -> dict:
        self._guard()
        url = f"{self.base}{path}"
        data = None
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "User-Agent": "DigitalXSh/1.7 (+abangateway)",
        }
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode()
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode() or "{}"
                return json.loads(raw)
        except urllib.error.HTTPError as exc:
            raw = ""
            try:
                raw = exc.read().decode()
            except Exception:  # noqa: BLE001
                pass
            payload: dict = {}
            try:
                payload = json.loads(raw) if raw else {}
            except ValueError:
                payload = {}
            err = payload.get("error") if isinstance(payload.get("error"), dict) else {}
            if not err and payload.get("detail"):
                err = {"code": "unauthorized" if exc.code in (401, 403) else "invalid_request",
                       "message": str(payload.get("detail"))}
            code = str(err.get("code") or f"http_{exc.code}")
            raise AbanError(code, exc.code, str(err.get("message") or ""),
                            err.get("details") or {}) from None
        except urllib.error.URLError as exc:
            raise AbanError("network_error", 0, str(getattr(exc, "reason", exc)),
                            {"url": url}) from None
        except (TimeoutError, OSError) as exc:
            raise AbanError("network_error", 0, str(exc), {"url": url}) from None

    # ── فاکتور ─────────────────────────────────────────────────────────
    def create(self, amount_rial: int, order_id: str = "", callback_url: str = "",
               return_url: str = "", description: str = "", metadata: dict | None = None,
               expiry_minutes: int | None = None) -> dict:
        amount = _as_int(amount_rial)
        if amount <= 0:
            raise AbanError("amount_not_allowed", 422, "مبلغ باید بزرگ‌تر از صفر باشد")
        amount -= amount % 10  # مبلغ باید تومان کامل باشد
        payload: dict = {"amount_rial": amount}
        if order_id:
            payload["order_id"] = str(order_id)[:128]
        if callback_url:
            payload["callback_url"] = callback_url
        if return_url:
            payload["return_url"] = return_url
        if description:
            payload["description"] = description[:1000]
        if metadata:
            payload["metadata"] = metadata
        if expiry_minutes:
            payload["expiry_minutes"] = max(1, min(1440, int(expiry_minutes)))
        return self._request("POST", "/invoices", payload)

    def create_toman(self, amount_toman: int, order_id: str = "", callback_url: str = "",
                     **kw) -> dict:
        return self.create(_as_int(amount_toman) * 10, order_id, callback_url, **kw)

    def get(self, invoice_id: str) -> dict:
        return self._request("GET", f"/invoices/{urllib.parse.quote(str(invoice_id))}")

    def by_order(self, order_id: str) -> dict:
        """ساخت دوبارهٔ فاکتور همان سفارش، فاکتور قبلی را برمی‌گرداند."""
        return self.create(10, str(order_id))

    def verify(self, invoice_id: str) -> dict:
        """تأیید یک‌بارمصرف؛ پاسخ شامل verified/invoice_id/order_id/paid_at است."""
        return self._request("POST", f"/invoices/{urllib.parse.quote(str(invoice_id))}/verify")

    def cancel(self, invoice_id: str) -> dict:
        return self._request("POST", f"/invoices/{urllib.parse.quote(str(invoice_id))}/cancel")

    def simulate(self, invoice_id: str) -> dict:
        """شبیه‌سازی پرداخت — فقط با توکن تست."""
        return self._request("POST", f"/invoices/{urllib.parse.quote(str(invoice_id))}/simulate-payment")

    def crypto_options(self, invoice_id: str) -> dict:
        return self._request("GET", f"/invoices/{urllib.parse.quote(str(invoice_id))}/crypto/options")

    def crypto(self, invoice_id: str, chain: str) -> dict:
        return self._request("POST", f"/invoices/{urllib.parse.quote(str(invoice_id))}/crypto",
                             {"chain": chain})

    def ping(self) -> dict:
        """تست کلید: ۴۰۴ «فاکتور نیست» یعنی کلید سالم است، ۴۰۱ یعنی کلید خراب."""
        try:
            self.get("inv_ping000000000000000000")
        except AbanError as exc:
            if exc.code in ("invoice_not_found", "invoice_not_payable"):
                return {"ok": True, "sandbox": self.sandbox, "live": self.live,
                        "issued_at": None, "message": "کلید API سالم است"}
            raise
        return {"ok": True, "sandbox": self.sandbox, "live": self.live,
                "message": "کلید API سالم است"}

    # ── کمکی‌های نمایش ─────────────────────────────────────────────────
    @staticmethod
    def payable_toman(invoice: dict) -> int:
        """مبلغ دقیقی که خریدار باید واریز کند (تومان)."""
        if invoice.get("payable_toman"):
            return _as_int(invoice["payable_toman"])
        return _as_int(invoice.get("payable_rial")) // 10

    @staticmethod
    def pick_link(invoice: dict) -> str:
        return str(invoice.get("payment_url") or "")

    @staticmethod
    def card_of(invoice: dict) -> tuple[str, str, str]:
        return (str(invoice.get("card_number") or ""),
                str(invoice.get("card_holder") or ""),
                str(invoice.get("bank") or ""))

    @staticmethod
    def summary(invoice: dict) -> str:
        card, holder, bank = Aban.pick_link, None, None  # noqa: F841  (kept readable)
        number, holder, bank = Aban.card_of(invoice)
        return (f"فاکتور {invoice.get('invoice_id', '—')} · وضعیت {invoice.get('status', '—')}\n"
                f"مبلغ دقیق: {Aban.payable_toman(invoice):,} تومان\n"
                f"کارت: {number or '—'} ({holder or '—'} · {bank or '—'})")


def verify_signature(raw_body: bytes | str, sent: str, secret: str) -> bool:
    """امضای وبهوک: HMAC-SHA256 روی بایت‌های خام بدنه با کلید امضای فروشگاه."""
    secret = (secret or "").strip()
    sent = (sent or "").strip().lower()
    if not secret or not sent or raw_body is None:
        return False
    raw = raw_body.encode() if isinstance(raw_body, str) else bytes(raw_body)
    if not raw:
        return False
    mine = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(mine, sent)


def is_invoice_id(value: str) -> bool:
    value = (value or "").strip()
    return value.startswith("inv_") and 8 <= len(value) <= 64 and all(
        c.isalnum() or c in "_" for c in value[4:])


def client_from(store, cfg=None) -> "Aban | None":
    key = (store.setting("aban_api_key", "") or "").strip()
    if not key:
        return None
    return Aban(key)


def callback_base(store, cfg=None) -> str:
    """نشانی وبهوک: تنظیم دستی، وگرنه site_url + /api/pay/aban."""
    explicit = (store.setting("aban_callback_url", "") or "").strip()
    if explicit:
        return explicit
    base = (store.setting("site_url", "") or "").strip().rstrip("/")
    if not base:
        return ""
    return f"{base}/api/pay/aban"


def return_url(store, cfg=None) -> str:
    base = (store.setting("site_url", "") or "").strip().rstrip("/")
    return f"{base}/pay/result" if base else ""


def ready(store, cfg=None) -> tuple[bool, str, str]:
    """(آماده است؟، پیام خطا، کلاینت) — همهٔ شرط‌های لازم برای نمایش درگاه."""
    if (store.setting("aban_enabled", "0") or "0") != "1":
        return False, "gateway_off", ""
    if not (store.setting("aban_api_key", "") or "").strip():
        return False, "gateway_no_key", ""
    if not callback_base(store, cfg):
        return False, "gateway_no_callback", ""
    return True, "", "ok"


def wait_seconds(err: AbanError) -> int:
    if err.code == "rate_limited":
        return _as_int((err.details or {}).get("retry_after_seconds")) or 30
    return 0


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")
