"""v2.1.0 — عیب‌یابی محلی ربات (بدون شبکه).

همان چک‌لیستی که صفحهٔ `/bot/selfcheck`، دکمهٔ «🩺 عیب‌یابی» و دستور `/doctor`
در ربات نشان می‌دهند. هیچ درخواستی به تلگرام نمی‌زند تا حتی وقتی اینترنت سرور
یا دسترسی به api.telegram.org قطع است هم قابل استفاده باشد.

فقط به `Store` و اختیاری `cfg` نیاز دارد؛ در تست‌ها بدون شبکه اجرا می‌شود.
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import time
from typing import Any, Callable

_CACHE: dict[str, Any] = {"at": 0.0, "data": None}
CACHE_TTL = 20.0


def _check_db_file(path: str) -> tuple[bool, str]:
    if not path:
        return False, "مسیر دیتابیس مشخص نیست"
    if not os.path.isfile(path):
        return False, f"فایل ساخته نشده: {path}"
    size = os.path.getsize(path)
    return True, f"{path} · {size / 1024:.0f} KB"


def _check_disk(data_dir: str) -> tuple[bool, str]:
    try:
        usage = shutil.disk_usage(data_dir or ".")
        free_gb = usage.free / (1024 ** 3)
        return free_gb >= 0.25, f"{free_gb:.1f} GB آزاد"
    except OSError as exc:
        return False, f"خواندن فضای دیسک ناموفق: {exc}"


def _status(store) -> dict[str, Any]:
    try:
        hb = int(store.setting("heartbeat", "0") or 0)
    except (sqlite3.Error, TypeError, ValueError):
        hb = 0
    age = int(time.time()) - hb if hb else None
    try:
        ready = store.setting("bot_ready", "0") == "1"
        last_error = store.setting("last_error", "") or ""
        username = store.setting("bot_username", "") or ""
        watchdog = int(store.setting("watchdog_restarts", "0") or 0)
    except sqlite3.Error:
        ready, last_error, username, watchdog = False, "دیتابیس پاسخ نداد", "", 0
    return {
        "ready": ready,
        "heartbeat": hb,
        "age": age,
        "last_error": last_error,
        "username": username,
        "watchdog_restarts": watchdog,
    }


def run(
    store,
    cfg: dict[str, Any] | None,
    *,
    db_path: str = "",
    data_dir: str = "",
    use_cache: bool = True,
    version: str = "",
) -> dict[str, Any]:
    """چک‌لیست کامل؛ همیشه دیکشنری برمی‌گرداند و هیچ‌گاه raise نمی‌کند."""
    if use_cache and _CACHE["data"] and time.time() - _CACHE["at"] < CACHE_TTL:
        return _CACHE["data"]

    items: list[dict[str, Any]] = []

    def add(label: str, ok: bool, detail: str = "") -> None:
        items.append({"label": label, "ok": bool(ok), "detail": str(detail)[:200]})

    # ۱) پیکربندی
    token = str(((cfg or {}).get("bot_token") or "")).strip()
    admins = [str(a) for a in ((cfg or {}).get("admins") or []) if str(a).strip()]
    add("فایل تنظیمات", bool(cfg), "ذخیره شده" if cfg else "هنوز ساخته نشده — /bot را باز کنید")
    add("توکن ربات", bool(token), "ثبت شده" if token else "خالی است")
    add("مدیران", bool(admins), "، ".join(admins) if admins else "هیچ آیدی مدیری ثبت نشده")

    # ۲) دیتابیس
    if db_path:
        ok, detail = _check_db_file(db_path)
        add("فایل دیتابیس", ok, detail)
    if store is not None:
        try:
            quick = store.quick_check()
            add("سلامت دیتابیس", quick["ok"], quick["detail"])
        except Exception as exc:  # noqa: BLE001
            add("سلامت دیتابیس", False, f"{type(exc).__name__}: {exc}")
        try:
            add("فضای دیسک", *_check_disk(data_dir or db_path))
        except Exception as exc:  # noqa: BLE001
            add("فضای دیسک", False, str(exc))
        try:
            on = 0
            from . import features100  # noqa: PLC0415

            on = int(features100.count(store)[0])
            add("۱۰۰ امکان تازه", True, f"{on} فعال از ۱۰۰")
        except Exception as exc:  # noqa: BLE001
            add("۱۰۰ امکان تازه", False, f"{type(exc).__name__}: {exc}")
    else:
        add("دیتابیس", False, "باز نشد — سرویس را ری‌استارت کنید")

    # ۳) polling
    status = _status(store) if store is not None else {
        "ready": False, "heartbeat": 0, "age": None, "last_error": "دیتابیس باز نشد",
        "username": "", "watchdog_restarts": 0,
    }
    if not token:
        add("polling", False, "بدون توکن شروع نمی‌شود")
    elif status["age"] is None:
        add("polling", False, "هنوز هیچ به‌روزرسانی‌ای دریافت نشده")
    else:
        fresh = status["age"] < 180
        add("polling", fresh, f"آخرین فعالیت {status['age']} ثانیه پیش")
    add("آخرین خطا", status["last_error"] == "", status["last_error"] or "بدون خطا")
    add("نگهبان خودکار", True,
        f"{status['watchdog_restarts']} بار احیای خودکار" if status["watchdog_restarts"]
        else "فعال — تا حالا لازم نشده")

    ok_all = all(i["ok"] for i in items)
    data = {
        "ok": ok_all,
        "items": items,
        "status": status,
        "version": version,
        "checked_at": int(time.time()),
        "failing": [i["label"] for i in items if not i["ok"]],
    }
    _CACHE["at"] = time.time()
    _CACHE["data"] = data
    return data


def text_report(data: dict[str, Any]) -> str:
    """گزارش متنی برای ربات (HTML تلگرام)."""
    lines = ["🩺 <b>عیب‌یابی ربات DigitalXSh</b>"]
    if data.get("version"):
        lines.append(f"نسخه: <code>{data['version']}</code>")
    for item in data.get("items", []):
        mark = "✅" if item["ok"] else "⛔️"
        detail = f" — {item['detail']}" if item.get("detail") else ""
        lines.append(f"{mark} {item['label']}{detail}")
    if data.get("ok"):
        lines.append("\nهمه‌چیز سالم است؛ ربات آماده است. 🚀")
    else:
        failing = "، ".join(data.get("failing") or [])
        lines.append(f"\nموارد نیازمند رسیدگی: <b>{failing}</b>")
        lines.append("راهنما: /bot را باز کنید یا <code>bash doctor.sh</code> را روی سرور اجرا کنید.")
    return "\n".join(lines)


def invalidate() -> None:
    """پاک‌کردن کش چک‌لیست (بعد از تغییر تنظیمات)."""
    _CACHE["at"] = 0.0
    _CACHE["data"] = None


__all__ = ["run", "text_report", "invalidate", "CACHE_TTL"]
