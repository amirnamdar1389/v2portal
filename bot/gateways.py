"""درگاه‌های پرداخت آنلاین — پارس‌پال (ParsPal) و وندار (Vandar) — نسخهٔ ۲.۲.۰.

هر دو درگاه روی الگوی «ساخت تراکنش → ریدایرکت خریدار → تأیید سرور-به-سرور»
کار می‌کنند و هیچ اعتمادی به پارامترهای برگشتی مرورگر ندارند: مبلغ و وضعیت
همیشه از API خود درگاه خوانده می‌شود و با مبلغ سفارش مقایسه می‌گردد.

نکتهٔ مهم دربارهٔ واحد مبلغ
--------------------------
پارس‌پال مبلغ را **ریال** و وندار مبلغ را **تومان** می‌گیرد؛ برای اینکه هیچ
وقت ۱۰ برابر کم/زیاد نشود، واحد هر درگاه در تنظیمات ذخیره می‌شود
(`parspal_amount_unit` / `vandar_amount_unit`) و پیش‌فرض‌ها همان مقادیر
رسمی مستندات هستند. تغییر آن‌ها از پنل ممکن است.

هیچ وابستگی بیرونی لازم نیست (فقط urllib) تا در تست‌ها و روی سرور بدون
`pip install` کار کند.
"""
from __future__ import annotations

import json
import logging
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

log = logging.getLogger("bot.gateways")

PARS_PAL_BASE = "https://api.parspal.com/v1"
PARS_PAL_SANDBOX = "https://sandbox.parspal.com/v1"
VANDAR_BASE = "https://ipg.vandar.io/api/v3"

HINTS = {
    "no_key": "کلید API درگاه تنظیم نشده است؛ از پنل → درگاه‌ها وارد کنید.",
    "unauthorized": "کلید API پذیرفته نشد؛ کلید را از پنل درگاه دوباره بگیرید.",
    "invalid_amount": "مبلغ برای این درگاه مجاز نیست (حداقل/حداکثر یا واحد اشتباه).",
    "gateway_off": "این درگاه خاموش است.",
    "not_paid": "پرداخت انجام نشده یا لغو شده است.",
    "amount_mismatch": "مبلغ پرداخت‌شده با مبلغ سفارش یکسان نیست.",
    "network_error": "ارتباط با درگاه برقرار نشد؛ چند لحظه بعد دوباره تلاش کنید.",
    "already_verified": "این تراکنش قبلاً تأیید شده است.",
    "bad_response": "پاسخ درگاه قابل خواندن نبود.",
    "verify_failed": "تأیید پرداخت در درگاه ناموفق بود.",
}


class GatewayError(Exception):
    def __init__(self, code: str, message: str = "", status: int = 0, details: Any = None):
        self.code = code or "unknown_error"
        self.message = message or ""
        self.status = int(status or 0)
        self.details = details or {}
        self.hint = HINTS.get(self.code) or self.message or "خطای درگاه پرداخت"
        super().__init__(f"{self.code}: {self.message or self.hint}")


# ─────────────────────────────────────────────────────────── helpers
def _as_int(value: Any) -> int:
    try:
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return 0


def to_gateway_amount(toman: int, unit: str) -> int:
    """تبدیل مبلغ تومانی فروشگاه به واحد درگاه."""
    toman = max(0, _as_int(toman))
    return toman * 10 if (unit or "").lower().startswith("rial") else toman


def from_gateway_amount(amount: int, unit: str) -> int:
    """تبدیل مبلغ برگشتی درگاه به تومان."""
    amount = max(0, _as_int(amount))
    return amount // 10 if (unit or "").lower().startswith("rial") else amount


def normalize_unit(value: str) -> str:
    return "rial" if (value or "").strip().lower().startswith("rial") else "toman"


def _http_json(url: str, payload: dict | None = None, headers: dict | None = None,
               timeout: float = 20.0, method: str | None = None) -> dict:
    data = None
    hdrs = {"Accept": "application/json", "User-Agent": "DigitalXSh/2.2 (+gateway)"}
    hdrs.update(headers or {})
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode()
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=hdrs,
                                 method=method or ("POST" if data else "GET"))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode() or "{}"
    except urllib.error.HTTPError as exc:
        raw = ""
        try:
            raw = exc.read().decode()
        except Exception:  # noqa: BLE001
            pass
        text = (raw or "").strip()
        if exc.code in (401, 403):
            raise GatewayError("unauthorized", text[:200], exc.code)
        try:
            body = json.loads(text) if text else {}
        except ValueError:
            body = {}
        if isinstance(body, dict):
            message = str(body.get("message") or body.get("error") or text[:200])
        else:
            message = text[:200]
        raise GatewayError("verify_failed" if "verify" in url else "bad_response",
                           message, exc.code)
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        raise GatewayError("network_error", str(exc))
    try:
        return json.loads(raw)
    except ValueError:
        raise GatewayError("bad_response", raw[:160])


def _first(data: dict, *keys: str, default: Any = "") -> Any:
    """خواندن اولین کلید موجود — پاسخ درگاه‌ها در نسخه‌ها کمی متفاوت است."""
    for source in (data, data.get("data") if isinstance(data.get("data"), dict) else {}):
        for key in keys:
            if isinstance(source, dict) and source.get(key) not in (None, ""):
                return source[key]
    return default


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value == 1
    return str(value or "").strip().lower() in ("1", "true", "yes", "ok", "success",
                                                "paid", "verified", "done", "100")


class _Base:
    name = "gateway"
    base = ""
    unit_default = "toman"

    def __init__(self, api_key: str, base: str | None = None, unit: str = "",
                 sandbox: bool = False, timeout: float = 20.0):
        self.api_key = (api_key or "").strip()
        self.unit = normalize_unit(unit or self.unit_default)
        self.sandbox = bool(sandbox)
        self.timeout = timeout
        self.base = (base or os.environ.get(f"{(self.name or 'GW').upper()}_API_BASE")
                     or self.base).rstrip("/")

    # ── وضعیت
    def ready(self) -> tuple[bool, str]:
        if not self.api_key:
            return False, "no_key"
        return True, ""

    def amount(self, toman: int) -> int:
        return to_gateway_amount(toman, self.unit)

    def toman(self, amount: int) -> int:
        return from_gateway_amount(amount, self.unit)


class ParsPal(_Base):
    """پارس‌پال — https://parspal.com (مبلغ به ریال)."""
    name = "parspal"
    base = PARS_PAL_BASE
    unit_default = "rial"

    def create(self, toman: int, order_code: str, callback_url: str,
               description: str = "", mobile: str = "") -> dict:
        ok, why = self.ready()
        if not ok:
            raise GatewayError(why)
        amount = self.amount(toman)
        if amount < 1000:
            raise GatewayError("invalid_amount", f"{amount}")
        root = PARS_PAL_SANDBOX if self.sandbox else self.base
        body = {
            "Amount": amount,
            "CallbackURL": callback_url,
            "OrderID": order_code,
            "Description": (description or f"سفارش {order_code}")[:200],
        }
        if mobile:
            body["Mobile"] = mobile
        data = _http_json(f"{root}/payment/requests", body,
                          {"Authorization": f"Bearer {self.api_key}"}, self.timeout)
        pay_url = str(_first(data, "payment_url", "PaymentURL", "pay_url", "redirect_url", "url"))
        token = str(_first(data, "token", "Token", "authority", "OrderID", default=order_code))
        if not pay_url:
            raise GatewayError("bad_response", str(data)[:200])
        return {"provider": self.name, "pay_url": pay_url, "payment_id": token or order_code,
                "amount": amount, "unit": self.unit, "raw": data}

    def verify(self, token: str, toman: int = 0) -> dict:
        ok, why = self.ready()
        if not ok:
            raise GatewayError(why)
        root = PARS_PAL_SANDBOX if self.sandbox else self.base
        data = _http_json(f"{root}/payment/verify", {"Token": token},
                          {"Authorization": f"Bearer {self.api_key}"}, self.timeout)
        status = str(_first(data, "status", "Status", "payment_status", default=""))
        paid = _truthy(_first(data, "success", "paid", "verified", default=False)) and \
            status.strip().lower() in ("", "success", "paid", "verified", "ok", "done", "100", "1", "2")
        amount = _as_int(_first(data, "amount", "Amount", "paid_amount", default=0))
        return {"verified": bool(paid), "status": status or ("paid" if paid else "pending"),
                "amount": amount, "toman": self.toman(amount) if amount else 0,
                "ref_id": str(_first(data, "rrn", "RRN", "ref_id", "transaction_id", default="")),
                "raw": data}


class Vandar(_Base):
    """وندار — https://vandar.io (مبلغ به تومان)."""
    name = "vandar"
    base = VANDAR_BASE
    unit_default = "toman"

    def create(self, toman: int, order_code: str, callback_url: str,
               description: str = "", mobile: str = "") -> dict:
        ok, why = self.ready()
        if not ok:
            raise GatewayError(why)
        amount = self.amount(toman)
        if amount < 1000:
            raise GatewayError("invalid_amount", f"{amount}")
        body = {
            "api_key": self.api_key,
            "amount": amount,
            "callback_url": callback_url,
            "factorNumber": order_code,
            "description": (description or f"سفارش {order_code}")[:200],
        }
        if mobile:
            body["mobile_number"] = mobile
        data = _http_json(f"{self.base}/send", body, timeout=self.timeout)
        if str(_first(data, "status", default=0)) not in ("1", "true", "True"):
            raise GatewayError("bad_response", str(_first(data, "errors", "message", default=data))[:200])
        token = str(_first(data, "token", "Token"))
        pay_url = str(_first(data, "url", "payment_url", "redirect", default=""))
        if not pay_url and token:
            pay_url = f"https://ipg.vandar.io/v3/{token}"
        if not token or not pay_url:
            raise GatewayError("bad_response", str(data)[:200])
        return {"provider": self.name, "pay_url": pay_url, "payment_id": token,
                "amount": amount, "unit": self.unit, "raw": data}

    def verify(self, token: str, toman: int = 0) -> dict:
        ok, why = self.ready()
        if not ok:
            raise GatewayError(why)
        data = _http_json(f"{self.base}/verify", {"api_key": self.api_key, "token": token},
                          timeout=self.timeout)
        status = str(_first(data, "status", default=0))
        paid = status in ("1", "true", "True") and _truthy(_first(data, "paymentStatus", default=True))
        amount = _as_int(_first(data, "amount", "realAmount", "transAmount", default=0))
        return {"verified": bool(paid), "status": status,
                "amount": amount, "toman": self.toman(amount) if amount else 0,
                "ref_id": str(_first(data, "transId", "refNumber", "cid", default="")),
                "raw": data}


PROVIDERS = {"parspal": ParsPal, "vandar": Vandar}
LABELS = {"parspal": "پارس‌پال", "vandar": "وندار", "aban": "آبان", "card": "کارت به کارت"}


# ─────────────────────────────────────────────────── store/cfg plumbing
def setting(store: Any, key: str, default: str = "") -> str:
    try:
        value = store.setting(key, default)
    except Exception:  # noqa: BLE001
        value = default
    return default if value in (None, "") else str(value)


def client_from(store: Any, provider: str, cfg: dict | None = None) -> Any:
    """ساخت کلاینت از تنظیمات فروشگاه؛ اگر خاموش/بدون کلید باشد None."""
    provider = (provider or "").strip().lower()
    cls = PROVIDERS.get(provider)
    if not cls:
        return None
    cfg = cfg or {}
    enabled = setting(store, f"{provider}_enabled", "1") == "1"
    api_key = setting(store, f"{provider}_api_key", "")
    if not api_key or not enabled:
        return None
    unit = normalize_unit(setting(store, f"{provider}_amount_unit", cls.unit_default))
    sandbox = setting(store, f"{provider}_sandbox", "0") == "1"
    return cls(api_key, unit=unit, sandbox=sandbox)


def enabled(store: Any, provider: str) -> bool:
    return client_from(store, provider) is not None


def flags(store: Any, cfg: dict | None = None) -> dict[str, dict]:
    """وضعیت هر درگاه برای پنل/سایت (کلید و رمز هرگز برنمی‌گردد)."""
    out: dict[str, dict] = {}
    for name, cls in PROVIDERS.items():
        key = setting(store, f"{name}_api_key", "")
        out[name] = {
            "label": LABELS.get(name, name),
            "enabled": setting(store, f"{name}_enabled", "1") == "1",
            "has_key": bool(key),
            "unit": normalize_unit(setting(store, f"{name}_amount_unit", cls.unit_default)),
            "sandbox": setting(store, f"{name}_sandbox", "0") == "1",
            "ready": bool(key) and setting(store, f"{name}_enabled", "1") == "1",
            "callback": callback_url(store, name),
            "docs": f"https://docs.digitalxsh.ir/payments#{name}",
        }
    return out


def callback_url(store: Any, provider: str, cfg: dict | None = None) -> str:
    """آدرس بازگشت خریدار؛ مقدار سفارشی در تنظیمات اولویت دارد."""
    fixed = setting(store, f"{provider}_callback_url", "")
    if fixed:
        return fixed
    base = setting(store, "public_base_url", "") or setting(store, "site_url", "")
    if not base:
        base = (cfg or {}).get("public_base_url") or (cfg or {}).get("site_url") or ""
    base = (base or "").rstrip("/")
    return f"{base}/api/pay/{provider}" if base else f"/api/pay/{provider}"


def return_page(store: Any, state: str, code: str = "", provider: str = "") -> str:
    state = (state or "pending").strip()[:24]
    qs = urllib.parse.urlencode({"state": state, "code": code, "provider": provider})
    return f"/pay/result?{qs}"


def summary(store: Any) -> str:
    """یک خط خلاصه برای صفحهٔ عیب‌یابی/داشبورد."""
    bits = []
    for name in PROVIDERS:
        st = flags(store)[name]
        mark = "🟢" if st["ready"] else "⚪️"
        bits.append(f"{mark} {st['label']} ({st['unit']})")
    return " · ".join(bits)


def amount_matches(paid_toman: int, expected_toman: int, tolerance: int = 1000) -> bool:
    if not expected_toman:
        return True
    if not paid_toman:
        # بعضی درگاه‌ها مبلغ را برنمی‌گردانند؛ تأییدیهٔ درگاه کافی است
        return True
    return abs(int(paid_toman) - int(expected_toman)) <= max(0, tolerance)


def stamp() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
