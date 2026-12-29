"""Offline tests for the live-pricing layer (bot/rates.py).

The network is never touched: providers are stubbed through `_http_json`, and
the Rates service gets fake fetchers. What is verified here is the parsing of
each provider, the TTL cache, the fallback chain, the markup maths and the
"never show 0 / never lose the last good price" guarantees.

Run:  python3 tests/test_rates.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bot import rates as rates_mod  # noqa: E402
from bot.rates import Rates, RateError, fetch_ton_usd, fetch_usd_toman  # noqa: E402
from bot.store import Store  # noqa: E402

rates_mod.ENABLE_P2P = False      # keep the test suite 100% offline
passed, failed = [], []


def ok(cond, label, extra=""):
    if cond:
        passed.append(label)
        print("  ✔", label)
    else:
        failed.append(f"{label} {extra}")
        print("  ✘", label, extra)


def store():
    return Store(os.path.join(tempfile.mkdtemp(prefix="dxsrates-"), "bot.db"))


def fake_http(mapping):
    """Patch rates_mod._http_json with a URL→payload table (or exception)."""
    calls = []

    def _http_json(url, timeout=8):
        calls.append(url)
        for key, value in mapping.items():
            if key in url:
                if isinstance(value, Exception):
                    raise value
                return value
        raise RuntimeError(f"no stub for {url}")

    rates_mod._http_json = _http_json
    return calls


print("\n── provider parsing ──")
calls = fake_http({
    "wallex": {"result": {"USDTTMN": {"stats": {"lastPrice": "96,500"}}}},
    "binance": {"price": "7.1234"},
})
ok(abs(fetch_usd_toman() - 96500) < 1, "wallex USDTTMN parsed (toman)")
ok(abs(fetch_ton_usd() - 7.1234) < 1e-6, "binance TONUSDT parsed")

fake_http({"wallex": RuntimeError("blocked"),
           "nobitex": {"lastTradePrice": "9650000"},
           "binance": RuntimeError("blocked"),
           "okx": {"data": [{"last": "7.2"}]}})
ok(abs(fetch_usd_toman() - 965000) < 1, "nobitex rial → toman conversion")
ok(abs(fetch_ton_usd() - 7.2) < 1e-6, "okx fallback for TON")

fake_http({"coingecko": {"the-open-network": {"usd": 6.9}}})
ok(abs(fetch_ton_usd() - 6.9) < 1e-6, "coingecko fallback for TON")

fake_http({"wallex": RuntimeError("x"), "nobitex": RuntimeError("x")})
try:
    fetch_usd_toman()
    ok(False, "all USD providers down → RateError")
except RateError as exc:
    ok("usd/toman unavailable" in str(exc), "all USD providers down → RateError")

print("\n── cache, TTL and markup ──")
db = store()
r = Rates(db, {"usd_toman": lambda: 100000.0, "ton_usd": lambda: 5.0})
snap = r.refresh()
ok(snap["usd_toman"] == 100000 and snap["ton_usd"] == 5.0, "snapshot stores both rates")
ok(snap["ton_toman"] == 515000, "TON price = ton_usd × usd_toman × 3% markup", snap["ton_toman"])
ok(snap["stars_toman"] == 2000, "Stars price rounded up to the nearest 1,000 T", snap["stars_toman"])
ok(snap["age"] == 0 and not snap["stale"], "fresh snapshot is not stale")
ok(r.decorate(r.snapshot())["ton_toman"] == 515000, "decorate() is idempotent")

hits = {"n": 0}


def counting():
    hits["n"] += 1
    return 100000.0


r2 = Rates(db, {"usd_toman": counting, "ton_usd": lambda: 5.0})
r2.refresh(force=True)
before = hits["n"]
r2.refresh()          # inside TTL → no fetch
ok(hits["n"] == before, "cache avoids duplicate provider calls")
r2.refresh(force=True)
ok(hits["n"] == before + 1, "force refresh hits the provider")

db.set_setting("stars_usd", "0.02")
db.set_setting("stars_markup_percent", "0")
snap = r.decorate(r.snapshot())
ok(snap["stars_toman"] == 2000, "stars_usd/stars_markup drive the Star price", snap["stars_toman"])
db.set_setting("stars_usd", "0.0175")
db.set_setting("stars_markup_percent", "12")

print("\n── manual rate & outages ──")
db.set_setting("usd_toman_manual", "110000")
snap = r.refresh(force=True)
ok(snap["usd_toman"] == 110000, "manual USD rate wins over the API")
ok(snap["ton_toman"] == 566500, "manual rate flows into the TON price", snap["ton_toman"])
db.set_setting("usd_toman_manual", "0")
r.refresh(force=True)

good = r.decorate(r.snapshot())


def boom():
    raise RuntimeError("network down")


r.fetchers = {"usd_toman": boom, "ton_usd": boom}
snap = r.refresh(force=True)
ok(snap["ton_toman"] == good["ton_toman"], "an outage keeps the last good prices")
ok(r.price_for("stars", 100, 450000)[0] == 200000, "prices still work from cache during an outage")

print("\n── product pricing ──")
db2 = store()
r3 = Rates(db2, {"usd_toman": lambda: 100000.0, "ton_usd": lambda: 5.0})
r3.refresh(force=True)
ok(r3.price_for("stars", 100, 450000) == (200000, True), "Stars product priced live")
ok(r3.price_for("ton", 2.5, 0) == (1287500, True), "Gram product priced live")
ok(r3.price_for("fixed", 0, 3800000) == (3800000, False), "fixed products are untouched")
ok(r3.price_for("stars", 0, 450000) == (450000, False), "missing value falls back to the fixed price")

empty = Rates(store(), {"usd_toman": boom, "ton_usd": boom})
ok(empty.price_for("stars", 100, 450000) == (450000, False),
   "no rates at all → the shop shows the fixed price, never 0")
ok("در دسترس نیست" in empty.line(), "ticker degrades to a friendly message")
ok("GRAM" in r3.line(fetch=False), "ticker renders from the cache without I/O")

print("\n" + "═" * 56)
print(f"  PASSED {len(passed)} / {len(passed) + len(failed)}")
if failed:
    print("  FAILURES:")
    for f in failed:
        print("   -", f)
    sys.exit(1)
print("  ALL RATE TESTS PASSED ✅")
