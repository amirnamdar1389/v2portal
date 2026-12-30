"""DigitalXSh — PAYEXA (pexn.ir) auto-verify payment gateway client.

Implements the v2 API exactly as documented at https://pexn.ir/doc:

    POST {base}/payments                  → create a payment (amount in RIAL)
    POST {base}/payments/{id}/verify      → verify (first_verification ⇒ deliver)
    GET  {base}/payments/{id}             → inquiry (does NOT verify)
    GET  {base}/fees?amount=…             → wallet fee preview

Only the API key must stay server-side. Callbacks are *hints*: an order is
delivered **only** when `verify()` reports ``first_verification: true``.

stdlib only (urllib) — same rule as the rest of the bot.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

log = logging.getLogger("dxs.pexn")

PROD_BASE = "https://pay.pexn.ir/v2"
SANDBOX_BASE = "https://sandbox.pexn.ir/v2"
SANDBOX_KEY = "PAYEXA"

# error codes from the docs → short Persian hints used by the bot/panel
ERROR_HINTS: dict[str, str] = {
    "UNAUTHORIZED": "کلید API پی‌اکسا نادرست است.",
    "VALIDATION_ERROR": "اطلاعات پرداخت نامعتبر است (مبلغ یا شماره سفارش).",
    "CALLBACK_NOT_ALLOWED": "نشانی کال‌بک روی سایت/ربات تأییدشدهٔ پنل پی‌اکسا نیست.",
    "ORDER_ID_CONFLICT": "برای این سفارش پرداختی با مبلغ دیگر باز است.",
    "MERCHANT_INACTIVE": "درگاه پی‌اکسا هنوز تأیید نشده است.",
    "CONTRACT_NOT_SIGNED": "قرارداد درگاه در پنل پی‌اکسا امضا نشده است.",
    "INSUFFICIENT_WALLET_BALANCE": "موجودی کیف پول پی‌اکسا کم است.",
    "NO_ACTIVE_CARD": "کارت فعالی برای دریافت وجه در پی‌اکسا ثبت نشده است.",
    "MERCHANT_TEMPORARILY_INACTIVE": "گوشی Payexa Uploader به سامانه وصل نیست.",
    "PAYMENT_NOT_PAID": "هنوز واریزی برای این پرداخت ثبت نشده است.",
    "PAYMENT_EXPIRED": "مهلت این پرداخت تمام شده است.",
    "AMOUNT_MISMATCH": "مبلغ واریزی با مبلغ سفارش هم‌خوانی ندارد.",
}


class PexnError(Exception):
    """Raised for every non-ok answer from PAYEXA."""

    def __init__(self, code: str, message: str = "", status: int = 0, fields: Any = None):
        self.code = code or "UNKNOWN"
        self.message = message or ERROR_HINTS.get(self.code, "خطای درگاه پرداخت")
        self.status = status
        self.fields = fields
        super().__init__(f"{self.code}: {self.message}")

    @property
    def hint(self) -> str:
        return ERROR_HINTS.get(self.code, self.message)


def is_payment_id(value: str) -> bool:
    value = (value or "").strip()
    return 16 <= len(value) <= 64 and all(c in "0123456789abcdefABCDEF" for c in value)


def verify_signature(raw_body: bytes, header: str, api_key: str, tolerance: int = 300) -> bool:
    """Validate the ``X-Payexa-Signature`` header (optional extra hardening)."""
    try:
        parts = dict(item.split("=", 1) for item in (header or "").split(","))
        stamp = int(parts["t"])
        given = parts["v1"]
    except (KeyError, ValueError):
        return False
    if abs(time.time() - stamp) > tolerance:
        return False
    expected = hmac.new(api_key.encode(), f"{stamp}.".encode() + raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, given)


class Pexn:
    """Thin, dependency-free client for the PAYEXA v2 API."""

    def __init__(self, api_key: str, sandbox: bool = False, timeout: int = 20):
        self.api_key = (api_key or "").strip()
        self.sandbox = bool(sandbox)
        self.base = SANDBOX_BASE if sandbox else PROD_BASE
        self.timeout = timeout

    # ------------------------------------------------------------------ http
    def _call(self, path: str, payload: dict[str, Any] | None = None, method: str = "POST") -> dict[str, Any]:
        url = self.base + path
        data = None
        headers = {"Authorization": f"Bearer {self.api_key}", "Accept": "application/json"}
        if payload is not None or method == "POST":
            data = json.dumps(payload or {}).encode()
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = resp.read().decode("utf-8", "replace")
                status = resp.status
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            status = exc.code
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise PexnError("NETWORK", f"ارتباط با پی‌اکسا برقرار نشد: {exc}") from exc
        try:
            answer = json.loads(body or "{}")
        except json.JSONDecodeError:
            raise PexnError("BAD_RESPONSE", "پاسخ پی‌اکسا قابل خواندن نبود", status) from None
        if not answer.get("ok"):
            err = answer.get("error") or {}
            raise PexnError(err.get("code") or "UNKNOWN", err.get("message") or "",
                            status, err.get("fields"))
        return answer.get("data") or {}

    # --------------------------------------------------------------- actions
    def create(self, amount_rial: int, order_id: str, callback_url: str,
               description: str = "", return_url: str = "",
               metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {
            "amount": int(amount_rial),
            "order_id": str(order_id)[:100],
            "callback_url": callback_url,
        }
        if description:
            body["description"] = description[:255]
        if return_url:
            body["return_url"] = return_url
        if metadata:
            body["metadata"] = metadata
        return self._call("/payments", body)

    def create_toman(self, amount_toman: int, order_id: str, callback_url: str,
                     description: str = "", return_url: str = "",
                     metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.create(int(amount_toman) * 10, order_id, callback_url, description,
                           return_url, metadata)

    def verify(self, payment_id: str, amount_rial: int | None = None) -> dict[str, Any]:
        body = {"amount": int(amount_rial)} if amount_rial else {}
        return self._call(f"/payments/{urllib.parse.quote(payment_id)}/verify", body)

    def inquiry(self, payment_id: str = "", order_id: str = "") -> dict[str, Any]:
        if payment_id:
            return self._call(f"/payments/{urllib.parse.quote(payment_id)}", None, "GET")
        query = urllib.parse.urlencode({"order_id": order_id})
        return self._call(f"/payments?{query}", None, "GET")

    def fees(self, amount_rial: int) -> dict[str, Any]:
        return self._call(f"/fees?amount={int(amount_rial)}", None, "GET")

    def ping(self) -> dict[str, Any]:
        """Cheap connectivity/credentials test: the fees endpoint needs a valid key."""
        return self.fees(1_000_000)

    # -------------------------------------------------------------- helpers
    @staticmethod
    def pick_link(data: dict[str, Any], prefer_bot: bool = True) -> str:
        """Best URL for the buyer: Telegram bot link first, then the web page."""
        if prefer_bot:
            for key in ("telegram_url", "bale_url"):
                if data.get(key):
                    return str(data[key])
        return str(data.get("payment_url") or data.get("telegram_url") or "")

    @staticmethod
    def summary(data: dict[str, Any]) -> str:
        card = data.get("card") or {}
        parts = []
        if data.get("payable_amount_toman"):
            parts.append(f"مبلغ دقیق واریز: {int(data['payable_amount_toman']):,} تومان")
        if card.get("number"):
            parts.append(f"کارت: {card['number']}")
        if card.get("holder_name"):
            parts.append(card["holder_name"])
        if data.get("expires_at"):
            parts.append(f"مهلت: {str(data['expires_at'])[:16].replace('T', ' ')} UTC")
        return " · ".join(parts)


def client_from(store: Any, cfg: dict[str, Any] | None = None) -> Pexn | None:
    """Build a client from the bot settings (the panel writes the same keys)."""
    if store is None:
        return None
    key = (store.setting("pexn_api_key", "") or "").strip()
    sandbox = store.setting("pexn_sandbox", "0") == "1"
    if sandbox and not key:
        key = SANDBOX_KEY
    if not key:
        return None
    return Pexn(key, sandbox=sandbox)


def callback_base(store: Any, cfg: dict[str, Any] | None = None) -> str:
    """Public base URL used for the callback (falls back to the site URL)."""
    explicit = (store.setting("pexn_callback_url", "") or "").strip()
    if explicit:
        return explicit
    site = (store.setting("site_url", "") or (cfg or {}).get("site_url") or "").strip().rstrip("/")
    return f"{site}/api/pay/pexn" if site else ""
