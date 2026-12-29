"""Live pricing for Gram (TON), Telegram Stars and USD → Toman.

Everything is fetched over plain HTTPS (stdlib `urllib`), cached in SQLite and
degraded gracefully: if a provider is unreachable the last good value is reused,
and an admin can always pin a manual rate from the panel or the bot.

Providers (tried in order, first success wins):

  USD → Toman   Wallex      https://api.wallex.ir/v1/markets          (USDTTMN)
                Nobitex     https://api.nobitex.ir/v2/orderbook/USDTIRT
                Binance P2P https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search
  TON → USD     Binance     https://api.binance.com/api/v3/ticker/price?symbol=TONUSDT
                OKX         https://www.okx.com/api/v5/market/ticker?instId=TON-USDT
                CoinGecko   https://api.coingecko.com/api/v3/simple/price?ids=the-open-network

Derived:
  ton_toman   = ton_usd * usd_toman
  stars_toman = stars_usd * usd_toman           (Telegram's own ~$0.0175/star)
  price       = value * ton_toman / stars_toman  for products with a live price mode
"""
from __future__ import annotations

import json
import logging
import math
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Callable

log = logging.getLogger("dxs.rates")

UA = "DigitalXShBot/1.4 (+https://github.com/amirnamdar1389/v2portal)"
DEFAULT_TTL = 300  # seconds
ENABLE_P2P = True   # Binance P2P is the last-resort USD source (tests turn it off)


def _num(value: Any) -> float:
    """Parse "96,500" / "96 500" / 96500.0 into a float (providers are messy)."""
    try:
        return float(str(value).replace(",", "").replace("٬", "").replace(" ", ""))
    except (TypeError, ValueError):
        return 0.0


class RateError(Exception):
    pass


def _http_json(url: str, timeout: float = 8) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


# ─────────────────────────────────────────────────────────────── providers
def fetch_usd_toman() -> float:
    """Free-market USD price in Toman."""
    errors: list[str] = []

    # 1) Wallex — quotes in Toman
    try:
        data = _http_json("https://api.wallex.ir/v1/markets")
        price = _num(data["result"]["USDTTMN"]["stats"]["lastPrice"])
        if price > 1000:
            return price
        errors.append(f"wallex: implausible {price}")
    except Exception as exc:  # noqa: BLE001
        errors.append(f"wallex: {exc}")

    # 2) Nobitex — USDTIRT is quoted in Rial on some deployments
    try:
        data = _http_json("https://api.nobitex.ir/v2/orderbook/USDTIRT")
        raw = _num(data.get("lastTradePrice") or data.get("lastUpdate", {}).get("price") or 0)
        if raw:
            toman = raw / 10 if raw > 1_000_000 else raw
            if toman > 1000:
                return toman
        errors.append(f"nobitex: implausible {raw}")
    except Exception as exc:  # noqa: BLE001
        errors.append(f"nobitex: {exc}")

    # 3) Binance P2P (median of the first page)
    if not ENABLE_P2P:
        errors.append("binance-p2p: disabled")
        raise RateError("usd/toman unavailable → " + " | ".join(errors))
    try:
        payload = json.dumps({
            "page": 1, "rows": 10, "payTypes": [], "asset": "USDT", "fiat": "IRT",
            "tradeType": "SELL",
        }).encode()
        req = urllib.request.Request(
            "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search",
            data=payload, headers={"Content-Type": "application/json", "User-Agent": UA},
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode())
        prices = sorted(_num(a["adv"]["price"]) for a in data.get("data") or [])
        if prices:
            mid = prices[len(prices) // 2]
            if mid > 1000:
                return mid
    except Exception as exc:  # noqa: BLE001
        errors.append(f"binance-p2p: {exc}")

    raise RateError("usd/toman unavailable → " + " | ".join(errors))


def fetch_ton_usd() -> float:
    """TON price in USD."""
    errors: list[str] = []
    try:
        data = _http_json("https://api.binance.com/api/v3/ticker/price?symbol=TONUSDT")
        price = _num(data["price"])
        if price > 0:
            return price
    except Exception as exc:  # noqa: BLE001
        errors.append(f"binance: {exc}")

    try:
        data = _http_json("https://www.okx.com/api/v5/market/ticker?instId=TON-USDT")
        price = _num(data["data"][0]["last"])
        if price > 0:
            return price
    except Exception as exc:  # noqa: BLE001
        errors.append(f"okx: {exc}")

    try:
        data = _http_json(
            "https://api.coingecko.com/api/v3/simple/price?ids=the-open-network&vs_currencies=usd")
        price = _num(data["the-open-network"]["usd"])
        if price > 0:
            return price
    except Exception as exc:  # noqa: BLE001
        errors.append(f"coingecko: {exc}")

    raise RateError("ton/usd unavailable → " + " | ".join(errors))


# ─────────────────────────────────────────────────────────────── service
class Rates:
    """Cache + compute layer used by the bot and the panel."""

    def __init__(self, store, fetchers: dict[str, Callable[[], float]] | None = None):
        self.db = store
        self.fetchers = {
            "usd_toman": fetch_usd_toman,
            "ton_usd": fetch_ton_usd,
            **(fetchers or {}),
        }
        self._lock = threading.Lock()
        self._last_attempt = 0.0

    # ---------------------------------------------------------------- config
    def setting(self, key: str, default: str = "") -> str:
        try:
            return self.db.setting(key, default)
        except Exception:  # noqa: BLE001
            return default

    @property
    def ttl(self) -> int:
        try:
            return max(60, int(self.setting("rate_ttl", str(DEFAULT_TTL))))
        except (TypeError, ValueError):
            return DEFAULT_TTL

    @property
    def stars_usd(self) -> float:
        try:
            return float(self.setting("stars_usd", "0.0175"))
        except (TypeError, ValueError):
            return 0.0175

    def _pct(self, key: str, default: str) -> float:
        try:
            return float(self.setting(key, default))
        except (TypeError, ValueError):
            return float(default)

    # ------------------------------------------------------------------ cache
    def snapshot(self) -> dict[str, Any]:
        raw = self.setting("rates_json", "{}")
        try:
            data = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            data = {}
        if not isinstance(data, dict):
            data = {}
        now = int(time.time())
        data.setdefault("usd_toman", float(self.setting("rate_usd_toman", "0") or 0))
        data.setdefault("ton_usd", float(self.setting("rate_ton_usd", "0") or 0))
        data.setdefault("updated_at", int(self.setting("rate_updated_at", "0") or 0))
        data["age"] = now - int(data.get("updated_at") or 0) if data.get("updated_at") else None
        data["stale"] = data["age"] is None or data["age"] > self.ttl * 3
        return data

    def _save(self, data: dict[str, Any]) -> None:
        now = int(time.time())
        data["updated_at"] = now
        data["age"] = 0
        data["stale"] = False
        self.db.set_settings({
            "rates_json": json.dumps(data, ensure_ascii=False),
            "rate_usd_toman": str(data.get("usd_toman") or 0),
            "rate_ton_usd": str(data.get("ton_usd") or 0),
            "rate_updated_at": str(now),
            "rate_source": str(data.get("source") or ""),
        })

    # ----------------------------------------------------------------- fetch
    def refresh(self, force: bool = False) -> dict[str, Any]:
        with self._lock:
            current = self.snapshot()
            fresh = current.get("age") is not None and current["age"] <= self.ttl
            if fresh and not force:
                return self.decorate(current)

            now = time.time()
            if not force and now - self._last_attempt < 20:
                return self.decorate(current)
            self._last_attempt = now

            usd_toman = ton_usd = 0.0
            source: list[str] = []

            manual = self._pct("usd_toman_manual", "0")
            if manual > 1000:
                usd_toman = manual
                source.append("manual")
            else:
                try:
                    usd_toman = self.fetchers["usd_toman"]()
                    source.append("live")
                except Exception as exc:  # noqa: BLE001
                    log.warning("usd/toman fetch failed: %s", exc)
                    usd_toman = float(current.get("usd_toman") or 0)

            try:
                ton_usd = self.fetchers["ton_usd"]()
            except Exception as exc:  # noqa: BLE001
                log.warning("ton/usd fetch failed: %s", exc)
                ton_usd = float(current.get("ton_usd") or 0)

            if not usd_toman and not ton_usd:
                current["error"] = "نرخ‌ها در دسترس نیستند (اینترنت سرور یا API)"
                self.db.set_setting("rate_error", current["error"])
                return self.decorate(current)

            data = {
                "usd_toman": usd_toman,
                "ton_usd": ton_usd,
                "source": "+".join(source) or "cache",
            }
            self._save(data)
            self.db.set_setting("rate_error", "")
            log.info("rates refreshed: $1=%.0fT ton=$%.3f", usd_toman, ton_usd)
            return self.decorate(self.snapshot())

    def ensure(self) -> dict[str, Any]:
        """Refresh only when the cache is stale (safe to call on every request)."""
        snap = self.snapshot()
        if snap.get("age") is None or snap["age"] > self.ttl:
            return self.refresh()
        return self.decorate(snap)

    # -------------------------------------------------------------- decorate
    def decorate(self, data: dict[str, Any]) -> dict[str, Any]:
        usd_toman = float(data.get("usd_toman") or 0)
        ton_usd = float(data.get("ton_usd") or 0)
        ton_markup = 1 + self._pct("ton_markup_percent", "3") / 100
        stars_markup = 1 + self._pct("stars_markup_percent", "12") / 100

        data["usd_toman"] = round(usd_toman)
        data["ton_usd"] = round(ton_usd, 4)
        data["ton_toman"] = round(ton_usd * usd_toman * ton_markup) if ton_usd and usd_toman else 0
        stars_raw = self.stars_usd * usd_toman * stars_markup if usd_toman else 0
        data["stars_toman"] = int(math.ceil(stars_raw / 1000) * 1000) if stars_raw else 0
        data["stars_usd"] = self.stars_usd
        data["ton_markup_percent"] = round((ton_markup - 1) * 100, 2)
        data["stars_markup_percent"] = round((stars_markup - 1) * 100, 2)
        data["ages"] = data.get("age")
        return data

    def price_for(self, mode: str, value: float, fallback: int = 0) -> tuple[int, bool]:
        """Toman price for a product priced in TON ('ton') or Stars ('stars').

        Returns (price, is_live). Falls back to the stored fixed price when the
        rates are unknown so the shop never shows 0.
        """
        if not value:
            return fallback, False
        snap = self.ensure()
        if mode == "ton" and snap.get("ton_toman"):
            return int(round(float(value) * snap["ton_toman"])), True
        if mode == "stars" and snap.get("stars_toman"):
            return int(round(float(value) * snap["stars_toman"])), True
        return fallback, False

    # ------------------------------------------------------------- formatting
    def line(self, fetch: bool = True) -> str:
        """One-line ticker used in messages (``fetch=False`` never hits the network)."""
        snap = self.ensure() if fetch else self.decorate(self.snapshot())
        if not snap.get("ton_toman") and not snap.get("stars_toman"):
            return "نرخ لحظه‌ای در دسترس نیست"
        parts = []
        if snap.get("ton_toman"):
            parts.append(f"GRAM = {snap['ton_toman']:,} تومان")
        if snap.get("stars_toman"):
            parts.append(f"STAR = {snap['stars_toman']:,} تومان")
        age = snap.get("age")
        when = "همین حالا" if age is None or age < 60 else f"{age // 60} دقیقه پیش"
        return " · ".join(parts) + f"  ⟳ {when}"
