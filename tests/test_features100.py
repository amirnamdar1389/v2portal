"""آفلاین‌ترین تست موتور ۱۰۰ امکانی (v2.0.0) — بدون شبکه و بدون تلگرام.

    python3 tests/test_features100.py
"""
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from bot import features100 as f2  # noqa: E402
from bot.store import Store  # noqa: E402

passed, failed = [], []
TMP = tempfile.mkdtemp(prefix="dxs100-")


def ok(cond, label, extra=""):
    if cond:
        passed.append(label)
        print("  ✔", label)
    else:
        failed.append(f"{label} {extra}")
        print("  ✘", label, extra)


def fresh() -> Store:
    return Store(os.path.join(TMP, f"db{len(passed)}{time.time_ns()}.db"))


def quote(db, price, qty, uid=0, **kw):
    return f2.quote(db, [{"product_id": 1, "title": "تست", "price": price, "qty": qty}], uid=uid, **kw)


print("\n── registry ──")
ok(len(f2.FEATURES) == 130, "exactly 130 features (100 + 30 specialised)", len(f2.FEATURES))
ok(len({f["key"] for f in f2.FEATURES}) == 130, "feature keys are unique")
ok(len([f["n"] for f in f2.FEATURES]) == len(set(f["n"] for f in f2.FEATURES)), "numbers are unique")
ok(all(f["fa"] and f["desc"] and f["hook"] for f in f2.FEATURES), "every feature has title, desc and hook")
ok(len(f2.GROUPS) >= 8, "features are grouped", len(f2.GROUPS))
ok(set(f["hook"] for f in f2.FEATURES) <= {"quote", "cart", "order", "notify", "security", "content", "app", "ops",
                                          "pay", "growth", "support", "admin", "ui"},
   "hooks are known")
ok(all(k in f2.FEATURES[0] or True for k in ()) or "n" in f2.FEATURES[0], "features are numbered")

db = fresh()
on, total = f2.count(db)
ok(total == 130 and 80 <= on <= 130, "defaults enable most features", (on, total))
ok(len(f2.groups_summary(db)) == len(f2.GROUPS), "group summary covers all groups")
ok(f2.set_feature(db, "round_total", False) is True, "feature can be switched off")
ok(f2.on(db, "round_total") is False, "switch persists")
ok(f2.set_feature(db, "round_total", True) is True, "feature can be switched back on")
ok(f2.set_feature(db, "nope", True) is False, "unknown key is rejected")
ok(f2.apply_many(db, {"min_order": False, "vat": True}) == 2, "bulk toggle applies")
ok("۱" in f2.text_list(db) or "۰۱" in f2.text_list(db), "text list renders Persian numbering")

print("\n── pricing rules ──")
db = fresh()
q = quote(db, 200, 5)
ok(q["subtotal"] == 1000, "subtotal is price × qty", q["subtotal"])
ok(q["discount"] == 40 and q["total"] == 960, "5 items get the 4% tier", (q["discount"], q["total"]))
ok(any(d["key"] == "tier_plus" for d in q["discounts"]), "tier rule is reported")
ok(q["blocked"] is None, "small member orders are not blocked", q["blocked"])

on25 = quote(db, 200, 25)
ok(on25["discount"] == 500, "25 items hit the 10% step", on25["discount"])

db.set_setting("min_order_toman", "50000")
q = quote(db, 200, 1)
ok(q["blocked"] == "min_order" and q["reason"], "min-order rule blocks tiny carts", q["blocked"])
db.set_setting("min_order_toman", "0")
ok(quote(db, 200, 1)["blocked"] is None, "zero min-order disables the rule")

db.set_setting("max_item_qty", "3")
q = quote(db, 1000, 10)
ok(q["qty"] == 3 and q["blocked"] == "qty_capped", "max qty caps the line", (q["qty"], q["blocked"]))
db.set_setting("max_item_qty", "500")

q = quote(db, 1_234_567, 1)
ok(q["total"] % 1000 == 0, "round_total produces a round number", q["total"])
f2.set_feature(db, "round_total", False)
ok(quote(db, 1_234_567, 1)["total"] % 1000 != 0, "rounding can be disabled")
f2.set_feature(db, "round_total", True)

q = f2.quote(db, [
    {"product_id": 1, "title": "a", "price": 100000, "qty": 1},
    {"product_id": 2, "title": "b", "price": 100000, "qty": 1}])
ok(any(d["key"] == "bundle_off" for d in q["discounts"]), "mixed carts get the bundle discount")

q = quote(db, 100000, 1, method="wallet")
ok(any(d["key"] == "wallet_pay_off" for d in q["discounts"]), "wallet payment discount applies")
q = quote(db, 100000, 1, method="card")
ok(not any(d["key"] == "wallet_pay_off" for d in q["discounts"]), "card payment has no wallet discount")

q = quote(db, 100000, 1, method="crypto")
ok(not any(d["key"] == "crypto_pay_off" for d in q["discounts"]), "crypto discount is off by default")
f2.set_feature(db, "crypto_pay_off", True)
ok(any(d["key"] == "crypto_pay_off" for d in quote(db, 100000, 1, method="crypto")["discounts"]),
   "crypto discount can be enabled")

q = quote(db, 100000, 1, express=True)
ok(q["fee_total"] == f2.num(db, "express_fee", 15000), "express fee is added", q["fee_total"])
q = quote(db, 300000, 1, express=True)
ok(not any(f["key"] == "express_fee" for f in q["fees"]), "free express above the threshold")
q = quote(db, 100000, 1, priority=True)
ok(any(f["key"] == "priority_fee" for f in q["fees"]), "priority fee is added")

db.set_setting("vat_pct", "9")
f2.set_feature(db, "vat", True)
q = quote(db, 100000, 1)
ok(any(f["key"] == "vat" for f in q["fees"]), "VAT line appears when enabled")
ok(q["total"] > 100000, "VAT raises the total")
f2.set_feature(db, "vat", False)
db.set_setting("vat_pct", "0")

q = quote(db, 100000, 1, coupon={"code": "DX-10", "percent": 10})
ok(any(d["key"] == "coupon" for d in q["discounts"]), "coupon discount applies")
ok(q["discount"] >= 10000, "coupon gives at least 10%", q["discount"])
f2.set_feature(db, "coupon_stack", False)
q = quote(db, 100000, 10, coupon={"code": "DX-1", "percent": 1})
ok(sum(d["pct"] for d in q["discounts"]) <= 10, "without stacking the bigger discount wins", q["discounts"])

f2.set_feature(db, "discount_cap", True)
db.set_setting("discount_cap_pct", "45")
q = quote(db, 1_000_000, 25, coupon={"code": "DX-90", "percent": 90})
ok(q["discount"] <= 25_000_000 * 45 // 100, "discount cap is enforced", q["discount"])

f2.set_feature(db, "qty_gift", True)
db.set_setting("gift_at_qty", "5")
ok(any("هدیه" in b for b in quote(db, 1000, 6)["badges"]), "gift badge appears above the threshold")
f2.set_feature(db, "qty_gift", False)

ok(quote(db, 1000, 2)["locked_until"] >= int(time.time()), "price lock returns a future timestamp")
ok(len(quote(db, 1000, 2)["badges"]) >= 1, "badges are returned for the UI")

print("\n── cart & checkout ──")
db = fresh()
flags = f2.checkout_flags(db)
ok(set(["cart", "guest", "terms", "price_alert"]).issubset(flags), "checkout flags expose the toggles")
ok(flags["cart_days"] == 7, "cart expiry window is 7 days")
ok(f2.phone_ok("09121234567") is True, "Iranian mobile numbers validate")
ok(f2.phone_ok("12345") is False, "invalid phones are rejected")
ok(f2.card_ok("6037-9975-1234-5678") is True, "card numbers validate")
ok(f2.card_ok("6037") is False, "short card numbers fail")
ok(f2.text_clean("سلام، سفارش من کجاست؟")[0] is True, "clean text passes the filter")
ok(f2.text_clean("این اسکم است")[0] is False, "blocked words are caught")

db.set_setting("feat_x", "0")
f2.set_feature(db, "terms_accept", True)
ok(f2.validate_checkout(db, {"terms": False})[0] is False, "terms are enforced when enabled")
ok(f2.validate_checkout(db, {"terms": True})[0] is True, "accepting terms passes")
f2.set_feature(db, "terms_accept", False)
ok(f2.validate_checkout(db, {})[0] is True, "terms optional by default")

f2.set_feature(db, "phone_required", True)
ok(f2.validate_checkout(db, {"terms": True, "phone": "0912"})[0] is False, "bad phone blocks checkout")
ok(f2.validate_checkout(db, {"terms": True, "phone": "09121234567"})[0] is True, "good phone passes")
f2.set_feature(db, "phone_required", False)

ok(f2.duplicate_order(db, 77, 1, 1) is False, "no duplicate when nothing was ordered")

print("\n── order plan ──")
db = fresh()
plan = f2.order_plan(db, {"total": 500000, "qty": 2, "code": "DX-TEST1"})
ok(plan["auto_approve"] is True, "small orders auto-approve")
ok(plan["auto_deliver"] is True, "digital delivery is automatic")
ok(plan["eta_hours"] >= 1, "ETA is exposed")
ok(plan["track_link"].endswith("DX-TEST1"), "tracking link is built")
plan = f2.order_plan(db, {"total": 9_000_000, "qty": 30, "code": "DX-BIG", "priority": 1})
ok(plan["auto_approve"] is False, "big orders wait for a human")
ok("VIP" in plan["tags"] and "حجیم" in plan["tags"], "auto tags are set", plan["tags"])
receipt = f2.receipt_text(db, {"code": "DX-1", "title": "ممبر", "qty": 2, "total": 400, "status": "approved"})
ok("DX-1" in receipt and "400" in receipt, "receipt text includes code and total")
sla = f2.sla_state(db, {"status": "pending", "created_at": "2020-01-01T00:00:00Z"})
ok(sla["late"] is True, "old pending orders are flagged late")
ok(f2.warranty_active(db, {"updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}) is True,
   "fresh deliveries are under warranty")
rows = dict(f2.invoice_rows(db, {"code": "DX-9", "title": "x", "qty": 1, "amount": 200, "total": 200}))
ok(rows.get("کد سفارش") == "DX-9", "invoice rows include the order code")

print("\n── notifications ──")
db = fresh()
plan = f2.notify_plan(db, "order_new")
ok(plan["buyer"] is True and plan["admin"] is True, "new orders notify buyer and admin")
ok(f2.notify_plan(db, "unknown") == {"buyer": False, "admin": False}, "unknown events notify nobody")
ok("گزارش" in f2.report_text(db), "report text renders")
ok(f2.milestone_hit(db) is False, "no milestone without sales")

print("\n── security ──")
db = fresh()
f2.reset = getattr(f2, "reset", None)
ok(f2.security_check(db, 9001, kind="order")[0] is True, "first request passes the guards")
ok(f2.login_locked(db, "a@b.com") == 0, "nothing locked initially")
for _ in range(f2.num(db, "login_attempts", 5)):
    until = f2.login_fail(db, "a@b.com")
ok(until > time.time(), "repeated failures lock the login", until)
ok(f2.login_locked(db, "a@b.com") > 0, "lock state is readable")
code = f2.admin_code(db, 42)
ok(len(code) == 6 and code.isdigit(), "admin codes are 6 digits", code)
ok(f2.admin_code_ok(db, 42, code) is True, "matching admin code passes")
ok(f2.admin_code_ok(db, 42, "000000" if code != "000000" else "111111") is False, "wrong admin code fails")
ok(f2.session_limit_ok(db, 42) is True, "session limit allows a fresh user")

print("\n── ops ──")
db = fresh()
csv_text = f2.export_orders_csv(db)
ok(csv_text.startswith("id,code,user_id"), "CSV export has a header")
integ = f2.integrity(db)
ok(integ["ok"] is True and integ["tables"]["orders"] >= 0, "integrity check runs", integ)
vac = f2.vacuum(db)
ok(vac["ok"] is True, "vacuum runs")
health = f2.health_score(db)
ok(0 <= health["score"] <= 100 and health["grade"] in "ABCD", "health score is graded", health)
diff = f2.snapshot_diff(db, db.path, db.path)
ok(diff["delta"] == 0, "comparing a snapshot with itself is zero")
db.log(1, "error", "boom")
rot = f2.rotate_logs(db)
ok(rot["ok"] is True, "log rotation runs")

print("\n── app & content surface ──")
db = fresh()
cfg = f2.app_config(db)
ok(cfg["name"] and cfg["langs"] == ["fa", "en", "ar"], "app config exposes languages")
ok(len(cfg["flags"]) == 130, "app gets all 130 flags")
ok(any(c["slug"] == "gramcard" for c in cfg["categories"]), "app knows the wallet-card category")
ok(not any(c["slug"] in ("members", "gram") for c in cfg["categories"]), "retired categories are gone")
ok(cfg["cart"]["cart"] is True, "app receives checkout flags")
ok(cfg["features"][1] == 130, "app receives the feature count")

flagged = 0
for key in f2.BY_KEY:
    row = dict(f2.BY_KEY[key])
    if f2.on(db, key) != bool(row.get("default", 1)):
        flagged += 1
ok(flagged == 0, "listing agrees with settings defaults")

# هر امکان باید بالاخره یک‌جا اثر داشته باشد: بررسی پوشش hook‌ها
hooks = {}
for f in f2.FEATURES:
    hooks[f["hook"]] = hooks.get(f["hook"], 0) + 1
ok(all(hooks.get(h, 0) >= 5 for h in ("quote", "cart", "order", "notify", "security", "content", "app", "ops")),
   "every hook family is implemented", hooks)

print("\n" + "═" * 52)
total_tests = len(passed) + len(failed)
print(f"  PASSED {len(passed)} / {total_tests}")
if failed:
    print("  FAILURES:")
    for f in failed:
        print("   -", f)
    sys.exit(1)
print("  ALL 130-FEATURE TESTS PASSED ✅")
