"""Offline regression test for v2.2.0 payment gateways (ParsPal + Vandar).

Run:  python3 tests/test_gateways.py

A tiny local HTTP server plays the role of the two gateways, so the whole
create → pay → verify → deliver loop is exercised without any real money.
"""
import json
import os
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

TMP = tempfile.mkdtemp(prefix="dxsgw-")
os.environ["BOT_DATA_DIR"] = TMP
os.environ["BOT_CONFIG"] = os.path.join(TMP, "config.json")
os.environ["BOT_DB"] = os.path.join(TMP, "bot.db")

from bot import gateways as gw  # noqa: E402
from bot import site as site_lib  # noqa: E402
from bot.store import Store  # noqa: E402

passed, failed = [], []


def ok(cond, label, extra=""):
    if cond:
        passed.append(label)
        print("  ✔", label)
    else:
        failed.append(f"{label} {extra}")
        print("  ✘", label, extra)


# ─────────────────────────────────────────────── fake gateway
STATE = {"paid": True, "pay_amount": 0, "creates": 0, "verifies": 0}


class FakeGateway(BaseHTTPRequestHandler):
    def log_message(self, *a):  # silence
        return

    def _json(self, payload, status=200):
        raw = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self._json({"ok": True})

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        path = self.path
        if path.endswith("/payment/requests"):
            STATE["creates"] += 1
            if self.headers.get("Authorization") != "Bearer pp_key":
                return self._json({"message": "bad key"}, 401)
            if int(body.get("Amount") or 0) < 1000:
                return self._json({"message": "amount"}, 422)
            STATE["pay_amount"] = int(body["Amount"])
            return self._json({"success": True, "data": {
                "payment_url": "https://parspal.test/pay/PP-1",
                "token": "PP-1", "order_id": body.get("OrderID")}})
        if path.endswith("/payment/verify"):
            STATE["verifies"] += 1
            if not STATE["paid"]:
                return self._json({"success": False, "data": {"status": "failed"}})
            return self._json({"success": True, "data": {
                "status": "success", "amount": STATE["pay_amount"], "RRN": "RRN-77"}})
        if path.endswith("/send"):
            STATE["creates"] += 1
            if body.get("api_key") != "vd_key":
                return self._json({"status": 0, "errors": ["auth"]})
            STATE["pay_amount"] = int(body.get("amount") or 0)
            return self._json({"status": 1, "token": "VD-9",
                               "url": "https://vandar.test/v3/VD-9"})
        if path.endswith("/verify"):
            STATE["verifies"] += 1
            if not STATE["paid"]:
                return self._json({"status": 0})
            return self._json({"status": 1, "amount": STATE["pay_amount"],
                               "transId": "T-55", "realAmount": STATE["pay_amount"]})
        return self._json({"error": "not_found"}, 404)


srv = HTTPServer(("127.0.0.1", 0), FakeGateway)
PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{PORT}"

print("── v2.2.0: پارس‌پال و وندار ──")

# ── unit conversion
ok(gw.to_gateway_amount(37000, "rial") == 370000, "Rial conversion ×10")
ok(gw.to_gateway_amount(37000, "toman") == 37000, "Toman conversion keeps the amount")
ok(gw.from_gateway_amount(370000, "rial") == 37000, "Rial paid amount is normalised to Toman")
ok(gw.normalize_unit("Rial") == "rial" and gw.normalize_unit("") == "toman", "amount unit parsing")

# ── ParsPal create / verify
pp = gw.ParsPal("pp_key", base=BASE, unit="rial")
started = pp.create(37000, "DXS-1", "https://digitalxsh.ir/api/pay/parspal", "سفارش تست")
ok(started["pay_url"] == "https://parspal.test/pay/PP-1", "ParsPal returns the hosted payment URL")
ok(started["payment_id"] == "PP-1", "ParsPal returns a token")
ok(STATE["pay_amount"] == 370000, "ParsPal is charged in Rial (×10)", STATE["pay_amount"])
verified = pp.verify("PP-1")
ok(verified["verified"] is True and verified["toman"] == 37000,
   "ParsPal verify returns the paid amount in Toman", str(verified)[:120])
ok(verified["ref_id"] == "RRN-77", "ParsPal reference id is captured")

STATE["paid"] = False
ok(pp.verify("PP-1")["verified"] is False, "an unpaid ParsPal transaction is not verified")
STATE["paid"] = True

# ── Vandar create / verify
vd = gw.Vandar("vd_key", base=BASE, unit="toman")
started = vd.create(37000, "DXS-2", "https://digitalxsh.ir/api/pay/vandar")
ok(started["pay_url"] == "https://vandar.test/v3/VD-9", "Vandar returns the hosted payment URL")
ok(STATE["pay_amount"] == 37000, "Vandar is charged in Toman", STATE["pay_amount"])
v = vd.verify("VD-9")
ok(v["verified"] is True and v["toman"] == 37000, "Vandar verify returns the paid amount")
ok(v["ref_id"] == "T-55", "Vandar transaction id is captured")

# ── errors
try:
    gw.ParsPal("").create(10000, "X", "https://x")
    ok(False, "missing key is rejected")
except gw.GatewayError as exc:
    ok(exc.code == "no_key" and "کلید" in exc.hint, "missing key is rejected with a Persian hint")
try:
    gw.Vandar("vd_key", base=BASE).create(100, "X", "https://x")
    ok(False, "tiny amounts are rejected")
except gw.GatewayError as exc:
    ok(exc.code == "invalid_amount", "tiny amounts are rejected before the network call")
try:
    gw.ParsPal("wrong", base=BASE).create(37000, "X", "https://x")
    ok(False, "bad key raises GatewayError")
except gw.GatewayError as exc:
    ok(exc.code == "unauthorized", "a rejected API key becomes GatewayError(unauthorized)")

# ── store plumbing + full delivery loop
db = Store(os.path.join(TMP, "bot.db"))
db.set_setting("parspal_api_key", "pp_key")
db.set_setting("parspal_amount_unit", "rial")
db.set_setting("vandar_api_key", "vd_key")
db.set_setting("vandar_amount_unit", "toman")
db.set_setting("public_base_url", "https://digitalxsh.ir")

flags = gw.flags(db)
ok(flags["parspal"]["ready"] and flags["parspal"]["unit"] == "rial", "ParsPal is ready from store settings")
ok(flags["vandar"]["ready"] and flags["vandar"]["unit"] == "toman", "Vandar is ready from store settings")
ok(flags["parspal"]["callback"].endswith("/api/pay/parspal"), "callback URL is built from the site base")
ok("پارس‌پال" in gw.summary(db), "gateway summary lists the providers")

gws = site_lib.gateways(db)
ok(gws["parspal"] is True and gws["vandar"] is True, "storefront offers both new gateways")
db.set_setting("vandar_enabled", "0")
ok(site_lib.gateways(db)["vandar"] is False, "a disabled gateway disappears from checkout")
db.set_setting("vandar_enabled", "1")

# buy the wallet card through Vandar (base override via env)
os.environ["VANDAR_API_BASE"] = BASE
os.environ["PARSPAL_API_BASE"] = BASE
card = [p for p in db.products(active_only=False) if "ولت" in (p["title_fa"] or "")][0]
acc_id = db.create_web_account("gw@example.com", *site_lib.hash_password("secret123"), "GW")
acc = db.web_account(acc_id)
res = site_lib.checkout(db, {"bot_username": "digitalxshagent"}, acc,
                        [{"id": card["id"], "qty": 1}], method="vandar", terms=True,
                        phone="09120000000")
ok(res.get("ok") and res.get("redirect") is True, "checkout returns a redirect for Vandar", str(res)[:160])
ok(str(res.get("pay_url", "")).startswith("https://vandar.test/"), "checkout hands back the gateway URL")
order = db.order_by_code(res["orders"][0]["code"])
ok(order["method"] == "vandar", "the order remembers the gateway method")
payment = db.payment_for_order(order["id"])
ok(payment is not None and payment["status"] == "pending", "a pending payment row is stored")

STATE["pay_amount"] = int(order["total"])
out = site_lib.deliver_gateway_payment(db, {}, "vandar", token=payment["payment_id"])
ok(out.get("ok") and out.get("state") == "paid", "callback verification delivers the order", str(out)[:120])
ok(db.order(order["id"])["status"] == "approved", "the order is approved after verification")
ok(db.payment(payment["payment_id"])["status"] == "paid", "the payment row is marked paid")
again = site_lib.deliver_gateway_payment(db, {}, "vandar", token=payment["payment_id"])
ok(again.get("duplicate") is True, "a repeated callback is idempotent")

# amount mismatch must never deliver
res2 = site_lib.checkout(db, {"bot_username": "digitalxshagent"}, acc,
                         [{"id": card["id"], "qty": 1}], method="parspal", terms=True,
                         phone="09120000000")
order2 = db.order_by_code(res2["orders"][0]["code"])
pay2 = db.payment_for_order(order2["id"])
STATE["pay_amount"] = 1000 * 10  # only 1,000 Toman paid for a 37,000 Toman order
mismatch = site_lib.deliver_gateway_payment(db, {}, "parspal", token=pay2["payment_id"])
ok(mismatch.get("error") == "amount_mismatch", "a short payment is refused", str(mismatch)[:120])
ok(db.order(order2["id"])["status"] == "pending", "a mismatched order stays pending")
ok(db.payment(pay2["payment_id"])["status"] == "mismatch", "the mismatch is recorded on the payment")

# unknown token / disabled gateway
ok(site_lib.deliver_gateway_payment(db, {}, "parspal", token="NOPE")["error"] == "payment_not_found",
   "an unknown token is a 404")
db.set_setting("parspal_enabled", "0")
ok(site_lib.deliver_gateway_payment(db, {}, "parspal", token=pay2["payment_id"])["error"] == "gateway_off",
   "a disabled gateway refuses the callback")
db.set_setting("parspal_enabled", "1")

# order_ref fallback: gateway returns the order code instead of the token
res3 = site_lib.checkout(db, {"bot_username": "digitalxshagent"}, acc,
                         [{"id": card["id"], "qty": 1}], method="vandar", terms=True,
                         phone="09120000000")
order3 = db.order_by_code(res3["orders"][0]["code"])
STATE["pay_amount"] = int(order3["total"])
out3 = site_lib.deliver_gateway_payment(db, {}, "vandar", order_ref=order3["code"])
ok(out3.get("state") == "paid", "the order code alone is enough to find the payment", str(out3)[:120])

srv.shutdown()
print("\n" + "═" * 56)
print(f"  PASSED {len(passed)} / {len(passed) + len(failed)}")
if failed:
    print("  FAILED:")
    for f in failed:
        print("   -", f)
    sys.exit(1)
print("  ALL GATEWAY TESTS PASSED ✅")
