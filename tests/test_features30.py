"""Offline regression test for the 30 specialised capabilities (v2.2.0).

Run:  python3 tests/test_features30.py
"""
import json
import os
import sqlite3
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from bot import features100 as f2  # noqa: E402
from bot import features30 as f30  # noqa: E402
from bot.store import Store  # noqa: E402

TMP = tempfile.mkdtemp(prefix="dxs30-")
passed, failed = [], []


def ok(cond, label, extra=""):
    if cond:
        passed.append(label)
        print("  ✔", label)
    else:
        failed.append(f"{label} {extra}")
        print("  ✘", label, extra)


def fresh():
    return Store(os.path.join(TMP, f"db{len(passed)}{time.time_ns()}.db"))


def make_order(db, pid=None, qty=1, total=None, status="pending"):
    product = db.product(pid) if pid else db.products()[0]
    amount = int(product["price_toman"] or 0) * qty
    oid = db.create_order(code=db.new_code(), user_id=0, product_id=product["id"],
                          title=product["title_fa"], qty=qty, amount=amount, stars=0,
                          total=total if total is not None else amount, method="card",
                          status=status)
    return db.order(oid)


print("\n── registry: 130 features, 30 of them new ──")
ok(len(f2.FEATURES) == 130, "registry holds 130 features", len(f2.FEATURES))
ok(f2.F30_ADDED == 30, "exactly 30 new capabilities were registered", f2.F30_ADDED)
ok(all(f["n"] >= 101 for f in f30.FEATURES), "new features are numbered 101–130")
ok({f["group"] for f in f30.FEATURES} == {"پرداخت هوشمند", "سفارش و تحویل", "مشتری و بازاریابی",
                                          "عملیات", "امنیت", "تجربهٔ سایت"},
   "new features cover six specialist groups")
db = fresh()
ok(all(f2.on(db, f["key"]) for f in f30.FEATURES if f["default"] == 1),
   "default-on capabilities are enabled on a fresh install")
ok(len(f30.overview(db)) == 30, "overview lists all thirty")

print("\n── 101 split payment ──")
sp = f30.split_payment(300000, 120000)
ok(sp["wallet"] == 120000 and sp["gateway"] == 180000, "wallet part is capped by the total", sp)
ok(f30.split_payment(50000, 90000)["fully_wallet"] is True, "a full wallet payment leaves nothing for the gateway")
ok(f30.split_payment(-5, -5)["total"] == 0, "negative amounts are clamped")

print("\n── 102 price lock ──")
lock = f30.lock_quote(db, 37000, ttl_min=5)
ok(f30.check_quote(db, lock["token"])["valid"] is True, "a fresh lock is valid")
ok(f30.check_quote(db, lock["token"])["total"] == 37000, "the locked total is returned")
ok(f30.check_quote(db, "missing")["reason"] == "not_found", "an unknown token is reported")
db.set_setting("quote_oldtoken", json.dumps({"total": 1000, "exp": int(time.time()) - 5}))
ok(f30.check_quote(db, "oldtoken")["reason"] == "expired", "an old lock expires")

print("\n── 103 installments ──")
plan = f30.installment_plan(db, 5000000, 3)
ok(len(plan["schedule"]) == 3, "three installments")
ok(sum(p["amount"] for p in plan["schedule"]) == plan["grand"], "installments add up exactly")
ok(plan["grand"] > plan["total"], "the fee is included")
ok(f30.installment_plan(db, 100000, 3)["eligible"] is False, "small orders are not eligible")

print("\n── 104 refunds ──")
order = make_order(db)
rf = f30.refund_request(db, order, "تست")
ok(rf["ok"] and rf["ref"].startswith("RF-"), "refund request issues a reference")
ok(f30.refund_state(db, rf["ref"])["status"] == "open", "the request is stored as open")
old = make_order(db)
db.x("UPDATE orders SET created_at=? WHERE id=?", ("2020-01-01T00:00:00Z", old["id"]))
old = db.order(old["id"])
ok(f30.refund_request(db, old)["error"] == "window_closed", "the refund window is enforced")

print("\n── 105 gateway routing ──")
db.set_setting("x", "1")
db.add_payment(order["id"], "p-paid-1", 1000, 1000, {}, provider="vandar")
db.x("UPDATE payments SET status='paid' WHERE payment_id='p-paid-1'")
db.add_payment(order["id"], "p-fail-1", 1000, 1000, {}, provider="parspal")
db.x("UPDATE payments SET status='failed' WHERE payment_id='p-fail-1'")
ok(f30.pick_gateway(db, ["parspal", "vandar"]) == "vandar", "the healthier gateway is picked")
ok(f30.pick_gateway(db, []) == "card", "an empty list falls back to card")

print("\n── 106–107 timeline, SLA, queue ──")
db.add_event(order["id"], "created", "سفارش ثبت شد")
db.add_event(order["id"], "paid", "پرداخت تأیید شد")
tl = f30.timeline(db, order["id"])
ok(len(tl) >= 2, "timeline returns the events", str(tl)[:120])
ok([e["at"] for e in tl] == sorted(e["at"] for e in tl), "timeline is ordered oldest → newest")
ok(any(e["note"].startswith("پرداخت") for e in tl), "timeline keeps custom notes")
badge = f30.sla_badge(db, order)
ok(badge["level"] in ("ok", "warn", "late") and badge["label"], "SLA badge is produced")
q = f30.queue_position(db, order)
ok(q["position"] >= 1 and q["eta_hours"] >= 1, "queue position and ETA are positive")

print("\n── 108 reorder ──")
row = f30.reorder_payload(db, order)
ok(row["ok"] and row["id"] == order["product_id"], "reorder points at the same product")
ok(row["total"] == row["price"] * row["qty"], "reorder total uses today's price")
gone = make_order(db)
db.x("UPDATE orders SET product_id=999999 WHERE id=?", (gone["id"],))
ok(f30.reorder_payload(db, db.order(gone["id"]))["error"] == "product_gone",
   "a removed product cannot be reordered")

print("\n── 109 warranty ──")
w = f30.warranty_claim(db, order, "خرابی")
ok(w["ok"] and w["ref"].startswith("WR-"), "warranty claim issues a reference")
db.x("UPDATE orders SET created_at=? WHERE id=?", ("2020-01-01T00:00:00Z", order["id"]))
ok(f30.warranty_claim(db, db.order(order["id"]))["error"] == "warranty_over",
   "expired warranty is refused")

print("\n── 111 bulk CSV import ──")
product = db.products()[0]
csv_text = f"id,qty,target\n{product['id']},2,@chan\n{product['id']},1\n999,1\nabc,1\n"
parsed = f30.parse_bulk_csv(db, csv_text)
ok(parsed["count"] == 2, "two valid rows are parsed", parsed)
ok(len(parsed["errors"]) == 2, "invalid rows are reported", parsed["errors"])
ok(parsed["rows"][0]["target"] == "@chan", "the target column is kept")
ok(parsed["total"] == int(product["price_toman"]) * 3, "totals are summed")

print("\n── 112 referral tiers ──")
ok(f30.referral_tier(db, 0)["tier"] == "starter", "no invites → starter")
ok(f30.referral_tier(db, 4)["tier"] == "bronze", "four invites → bronze")
ok(f30.referral_tier(db, 12)["tier"] == "silver" and f30.referral_tier(db, 12)["to_next"] == 8,
   "twelve invites → silver, eight to gold")
ok(f30.referral_tier(db, 30)["pct"] > f30.referral_tier(db, 0)["pct"], "gold pays more than starter")

print("\n── 113 birthday ──")
ok(f30.set_birthday(db, 777, "3-25")["error"] == "bad_format", "bad birthday format is refused")
ok(f30.set_birthday(db, 777, "13-25")["error"] == "bad_date", "an impossible month is refused")
ok(f30.set_birthday(db, 777, "03-25")["ok"] is True, "a valid birthday is stored")
ok(f30.set_birthday(db, 778, "13-40")["error"] == "bad_date", "invalid month/day is refused")
ok(any(b["user_id"] == 777 for b in f30.birthday_today(db, "03-25")), "today's birthdays are found")
ok(f30.birthday_today(db, "01-01") == [], "other days are empty")

print("\n── 114 winback ──")
db.touch_user({"id": 5150, "first_name": "Old", "username": "old"})
db.x("UPDATE users SET last_seen='2020-01-01T00:00:00Z' WHERE user_id=5150")
ok(any(u["user_id"] == 5150 for u in f30.winback_list(db, days=30)), "dormant buyers are listed")

print("\n── 115 support macros ──")
text = f30.macro_reply("welcome", name="سارا")
ok("سارا" in text, "the macro renders the name")
ok(f30.macro_reply("delivery", code="DX-1", title="پریمیوم") .count("DX-1") == 1, "code is substituted")
ok(f30.macro_reply("nope") == "", "unknown macros return an empty string")
ok(f30.macro_reply("thanks") != "", "macros with defaults render without arguments")

print("\n── 116 coupon analytics ──")
db.x("INSERT INTO coupons(code,percent,max_uses,used,active) VALUES(?,?,?,?,?)",
     ("TEST10", 10, 100, 0, 1))
db.x("UPDATE orders SET coupon='TEST10', discount=5000 WHERE id=?", (order["id"],))
stats = f30.coupon_stats(db)
row = next((c for c in stats if c["code"] == "TEST10"), None)
ok(row is not None and row["orders"] == 1 and row["discount_given"] == 5000,
   "coupon usage is aggregated", str(row))

print("\n── 117 gift note ──")
gift = f30.gift_card_text(db, order, "  تولدت   مبارک  ", "علی")
ok("تولدت مبارک" in gift["text"] and "کارت" not in gift["note"], "the note is normalised", gift["note"])
ok("علی" in gift["text"], "the sender is included")

print("\n── 118 KPIs ──")
k = f30.kpis(db, days=7)
ok(k["orders"] >= 1 and k["revenue"] >= 0, "KPIs are computed", str(k)[:100])
ok(0 <= k["approve_rate"] <= 100, "approve rate is a percentage")
ok(f30.kpis(db, days=30)["orders"] >= k["orders"], "a longer window never has fewer orders")

print("\n── 119 stock forecast ──")
fresh_order = make_order(db, pid=product["id"], qty=2)
forecast = f30.stock_forecast(db)
ok(isinstance(forecast, list) and forecast, "forecast lists products")
ok(all("days_left" in row and "urgent" in row for row in forecast), "each row carries a forecast")
sold = next(r for r in forecast if r["id"] == product["id"])
ok(sold["sold_7d"] >= 1, "recent sales are counted")

print("\n── 120 bulk pricing ──")
preview = f30.bulk_price_preview(db, 10)
ok(preview["total_after"] > preview["total_before"], "+10% raises the totals")
before = int(db.product(product["id"])["price_toman"])
applied = f30.bulk_price_apply(db, 10)
after = int(db.product(product["id"])["price_toman"])
ok(applied["applied"] >= 1 and after > before, "prices are really updated", f"{before}→{after}")
ok(after % 1000 == 0, "prices stay rounded to 1,000")

print("\n── 121 audit search ──")
db.log(0, "unit_test_event", "target-x")
ok(any(r["action"] == "unit_test_event" for r in f30.audit_search(db, "unit_test")),
   "audit search filters by action")
ok(len(f30.audit_search(db, "")) >= 1, "an empty query lists recent logs")

print("\n── 122 backup verify ──")
report = f30.verify_backup(db.path)
ok(report["ok"] is True and report["tables"] > 0, "a healthy database verifies", str(report)[:100])
broken = os.path.join(TMP, "broken.db")
with open(broken, "wb") as fh:
    fh.write(b"not a database at all")
ok(f30.verify_backup(broken)["ok"] is False, "a corrupt file is detected")
ok(f30.verify_backup(os.path.join(TMP, "missing.db"))["error"] == "missing", "a missing file is reported")

print("\n── 123 flags export / import ──")
dump = f30.export_flags(db)
payload = json.loads(dump)
ok(len(payload["flags"]) == 130, "the export contains every flag", len(payload["flags"]))
f2.set_feature(db, "kpi_board", False)
res = f30.import_flags(db, dump)
ok(res["ok"] and res["changed"] >= 1, "import restores the previous state", str(res))
ok(f2.on(db, "kpi_board") is True, "the flag is enabled again")
ok(f30.import_flags(db, "not json")["error"] == "bad_json", "broken JSON is rejected")
ok(f30.import_flags(db, json.dumps({"flags": {"nope": True}}))["unknown"] == 1,
   "unknown keys are ignored")

print("\n── 124 TOTP 2FA ──")
secret = f30.new_totp_secret()
ok(len(secret) == 32 and all(c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567" for c in secret),
   "the secret is base32")
now = f30.totp_now(secret, at=1_700_000_000)
ok(len(now) == 6 and now.isdigit(), "a six digit code is produced", now)
ok(f30.totp_now(secret, at=1_700_000_000) == now, "the code is deterministic")
ok(f30.totp_now(secret, at=1_700_000_030) != now, "the code rotates every 30 seconds")
ok(f30.totp_verify(secret, now, at=1_700_000_000) is True, "a fresh code verifies")
ok(f30.totp_verify(secret, "000000", at=1_700_000_000) is False or now == "000000",
   "a wrong code is refused")
ok(f30.totp_verify(secret, "12345", at=1_700_000_000) is False, "short codes are refused")
ok("otpauth://totp/" in f30.totp_uri(secret), "an otpauth URI is available")
ok(f30.totp_now("") == "", "an empty secret yields no code")

print("\n── 125 IP allowlist ──")
ok(f30.ip_allowed(db, "1.2.3.4") is True, "an empty allowlist allows everybody")
db.set_setting("ip_allowlist", "5.6.7.*, 9.9.9.9")
ok(f30.ip_allowed(db, "5.6.7.100") is True, "wildcard entries match")
ok(f30.ip_allowed(db, "9.9.9.9") is True, "exact entries match")
ok(f30.ip_allowed(db, "8.8.8.8") is False, "other addresses are blocked")
db.set_setting("ip_allowlist", "")

print("\n── 126 rotation warnings ──")
warnings = f30.rotation_warnings(db)
ok(any(w["key"] == "secret_rotated_at" for w in warnings), "a missing rotation date warns")
db.set_setting("secret_rotated_at", "2020-01-01T00:00:00Z")
ok(any(w["level"] == "danger" for w in f30.rotation_warnings(db)), "an old rotation date is critical")
db.set_setting("secret_rotated_at", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
ok(not any(w["level"] == "danger" for w in f30.rotation_warnings(db)), "a fresh rotation clears the alarm")
db.set_setting("parspal_api_key", "pp_x")
ok(any(w["key"] == "parspal_api_key" for w in f30.rotation_warnings(db)), "configured gateway keys are listed")

print("\n── 127 login alerts ──")
first = f30.record_login(db, "1.1.1.1", "Mozilla")
ok(first["new_ip"] is False, "the very first login is not suspicious")
second = f30.record_login(db, "2.2.2.2", "Mozilla")
ok(second["new_ip"] is True and "IP" in second["text"], "a new IP is flagged")

print("\n── 128 recently viewed ──")
recent = f30.merge_recent([3, 2, 1], 2)
ok(recent == [2, 3, 1], "a repeat view moves to the front", recent)
ok(f30.merge_recent([], 5, limit=2) == [5], "the limit is honoured")
ok(len(f30.merge_recent(list(range(20)), 99, limit=8)) == 8, "the list never grows past the limit")

print("\n── 129 palette ──")
items = f30.palette_items(db)
ok(any(i["type"] == "product" for i in items), "products are searchable")
ok(any(i["type"] == "page" for i in items), "pages are searchable")
ok(all({"type", "title", "url"} <= set(i) for i in items), "every entry has a url")

print("\n── 130 offline catalog ──")
off = f30.offline_payload(db)
ok(len(off["products"]) == len([p for p in db.products(active_only=False) if int(p["active"] or 1)]),
   "every active product is included")
ok(len(off["checksum"]) == 16, "a checksum is attached")
ok(f30.offline_payload(db)["checksum"] == off["checksum"], "the checksum is stable")

print("\n" + "═" * 56)
print(f"  PASSED {len(passed)} / {len(passed) + len(failed)}")
if failed:
    print("  FAILED:")
    for item in failed:
        print("   -", item)
    sys.exit(1)
print("  ALL 30-CAPABILITY TESTS PASSED ✅")
