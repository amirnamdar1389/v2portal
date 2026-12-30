"""Offline tests for the AbanGateway (abangateway.ir) client — no network is used.

Docs: https://github.com/AbanGateway/docs
Run:  python3 tests/test_aban.py
"""
import hashlib
import hmac
import io
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bot import aban  # noqa: E402
from bot.store import Store  # noqa: E402

passed, failed = [], []


def ok(cond, label, extra=""):
    if cond:
        passed.append(label)
        print("  ✔", label)
    else:
        failed.append(f"{label} {extra}")
        print("  ✘", label, extra)


class FakeResponse(io.BytesIO):
    def __init__(self, payload, status=200):
        super().__init__(json.dumps(payload).encode())
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Recorder:
    def __init__(self, payload, status=200):
        self.payload = payload
        self.status = status
        self.requests = []

    def __call__(self, req, timeout=None):
        self.requests.append({
            "url": req.full_url,
            "method": req.get_method(),
            "body": req.data.decode() if req.data else "",
            "auth": req.headers.get("Authorization"),
        })
        if self.status >= 400:
            import urllib.error
            raise urllib.error.HTTPError(req.full_url, self.status, "err", {},
                                         io.BytesIO(json.dumps(self.payload).encode()))
        return FakeResponse(self.payload)


print("\n── create invoice ──")
invoice = {
    "invoice_id": "inv_9fk2m4qx7t3p8wzy1a6b", "status": "pending", "amount_rial": 5990000,
    "payable_rial": 5993240, "payable_toman": 599324, "fee_rial": 40000, "order_id": "DX-ABC",
    "card_number": "6037991234567890", "card_holder": "سارا رضایی", "bank": "ملی",
    "payment_url": "https://abangateway.ir/pay/inv_9fk2m4qx7t3p8wzy1a6b",
    "expires_at": "2026-08-17T14:32:11+00:00", "is_test": True,
}
rec = Recorder(invoice, 201)
aban.urllib.request.urlopen = rec
client = aban.Aban("ag_test_abcd")
data = client.create_toman(599000, "DX-ABC", "https://shop.ir/api/pay/aban",
                           return_url="https://shop.ir/pay/result", description="سفارش",
                           metadata={"order_id": 7}, expiry_minutes=30)
sent = json.loads(rec.requests[0]["body"])
ok(rec.requests[0]["url"] == "https://api.abangateway.ir/api/v1/invoices", "create hits /api/v1/invoices")
ok(rec.requests[0]["method"] == "POST", "create uses POST")
ok(rec.requests[0]["auth"] == "Bearer ag_test_abcd", "API key goes in the Authorization header")
ok(sent["amount_rial"] == 5_990_000, "Toman is converted to Rial", sent.get("amount_rial"))
ok(sent["order_id"] == "DX-ABC" and sent["callback_url"].endswith("/api/pay/aban"),
   "order id + callback sent")
ok(sent["metadata"] == {"order_id": 7} and sent["expiry_minutes"] == 30, "metadata/expiry sent")
ok(data["invoice_id"].startswith("inv_"), "invoice id parsed")
ok(aban.Aban.payable_toman(data) == 599324, "exact payable amount in Toman", aban.Aban.payable_toman(data))
ok(aban.Aban.pick_link(data).startswith("https://abangateway.ir/pay/"), "payment page link picked")
ok("599,324" in aban.Aban.summary(data), "summary shows the payable amount")
ok(client.sandbox and not client.live, "ag_test_ keys are sandbox")

print("\n── amount rules ──")
rec = Recorder(invoice, 201)
aban.urllib.request.urlopen = rec
client.create(1_234_567, "X", "https://s.ir/cb")
ok(json.loads(rec.requests[0]["body"])["amount_rial"] == 1_234_560,
   "amount is floored to a whole Toman (multiple of 10 Rial)")
try:
    client.create(0, "X", "https://s.ir/cb")
    ok(False, "zero amount rejected")
except aban.AbanError as exc:
    ok(exc.code == "amount_not_allowed", "zero amount rejected client-side")

print("\n── verify ──")
rec = Recorder({"verified": True, "invoice_id": invoice["invoice_id"], "order_id": "DX-ABC",
                "amount_rial": 5990000, "paid_at": "2026-08-17T13:58:02+00:00"})
aban.urllib.request.urlopen = rec
info = client.verify(invoice["invoice_id"])
ok(rec.requests[0]["url"].endswith(f"/invoices/{invoice['invoice_id']}/verify"), "verify endpoint used")
ok(info["verified"] is True, "verified flag surfaced")

rec = Recorder({"error": {"code": "not_yet_paid", "message": "no payment"}}, 402)
aban.urllib.request.urlopen = rec
try:
    client.verify("inv_x")
    ok(False, "unpaid raises")
except aban.AbanError as exc:
    ok(exc.code == "not_yet_paid" and exc.status == 402, "not_yet_paid raises AbanError", exc.code)
    ok("واریزی" in exc.hint, "Persian hint for unpaid invoices", exc.hint)

rec = Recorder({"error": {"code": "already_verified", "message": "done"}}, 409)
aban.urllib.request.urlopen = rec
try:
    client.verify("inv_x")
except aban.AbanError as exc:
    ok(exc.code == "already_verified", "already_verified is distinguishable")

rec = Recorder({"error": {"code": "insufficient_fee_wallet", "message": "fee wallet",
                          "details": {"required_rial": 40000, "available_rial": 12000}}}, 402)
aban.urllib.request.urlopen = rec
try:
    client.create_toman(1000, "X", "https://s.ir/cb")
except aban.AbanError as exc:
    ok(exc.code == "insufficient_fee_wallet" and exc.details["required_rial"] == 40000,
       "fee wallet details are kept")
    ok("کیف پول" in exc.hint, "fee wallet has a Persian hint")

rec = Recorder({"detail": "Invalid API key"}, 401)
aban.urllib.request.urlopen = rec
try:
    client.get("inv_x")
except aban.AbanError as exc:
    ok(exc.code == "unauthorized" and exc.status == 401, "bad key surfaces as unauthorized")

print("\n── misc endpoints ──")
rec = Recorder({"invoice_id": "inv_x", "status": "paid"}, 200)
aban.urllib.request.urlopen = rec
client.get("inv_x")
ok(rec.requests[0]["method"] == "GET" and rec.requests[0]["url"].endswith("/invoices/inv_x"),
   "invoice fetch by id")
rec = Recorder({"ok": True}, 200)
aban.urllib.request.urlopen = rec
client.cancel("inv_x")
ok(rec.requests[0]["url"].endswith("/cancel"), "cancel endpoint")
client.simulate("inv_x")
ok(rec.requests[-1]["url"].endswith("/simulate-payment"), "sandbox simulate endpoint")
client.crypto_options("inv_x")
ok(rec.requests[-1]["url"].endswith("/crypto/options"), "crypto options endpoint")
client.crypto("inv_x", "usdt_bep20")
ok(json.loads(rec.requests[-1]["body"])["chain"] == "usdt_bep20", "crypto lock sends a chain")

print("\n── ping (key check) ──")
rec = Recorder({"error": {"code": "invoice_not_found", "message": "nope"}}, 404)
aban.urllib.request.urlopen = rec
out = client.ping()
ok(out["ok"] is True and out["sandbox"] is True, "404 invoice_not_found means the key works")
rec = Recorder({"detail": "bad"}, 401)
aban.urllib.request.urlopen = rec
try:
    client.ping()
    ok(False, "ping should raise on a bad key")
except aban.AbanError as exc:
    ok(exc.code == "unauthorized", "ping raises on a bad key")

print("\n── webhook signature ──")
secret = "whsec_example_123"
raw = b'{"event":"invoice.paid","invoice_id":"inv_9fk2m4qx7t3p8wzy1a6b","order_id":"DX-ABC","status":"paid"}'
sig = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
ok(aban.verify_signature(raw, sig, secret), "valid signature accepted")
ok(aban.verify_signature(raw.decode(), sig, secret), "str bodies are supported")
ok(not aban.verify_signature(raw, "0" * 64, secret), "wrong signature rejected")
ok(not aban.verify_signature(raw, sig, ""), "missing secret rejects")
ok(not aban.verify_signature(b"", sig, secret), "empty body rejected")
tampered = raw.replace(b"paid", b"pending")
ok(not aban.verify_signature(tampered, sig, secret), "tampered body rejected")

print("\n── invoice id helper ──")
ok(aban.is_invoice_id("inv_9fk2m4qx7t3p8wzy1a6b"), "real invoice ids pass")
ok(not aban.is_invoice_id("9fk2m4qx"), "ids without prefix fail")

print("\n── settings-driven client ──")
db = Store(os.path.join(tempfile.mkdtemp(prefix="dxsaban-"), "bot.db"))
ok(aban.client_from(db) is None, "no key → no client")
db.set_setting("aban_api_key", "ag_live_key")
ok(aban.client_from(db).api_key == "ag_live_key", "client reads the stored key")
ok(aban.client_from(db).sandbox is False, "ag_live_ is not sandbox")
db.set_setting("site_url", "https://shop.example/")
ok(aban.callback_base(db) == "https://shop.example/api/pay/aban", "callback derived from site_url",
   aban.callback_base(db))
db.set_setting("aban_callback_url", "https://pay.example/cb")
ok(aban.callback_base(db) == "https://pay.example/cb", "explicit callback wins")
ok(aban.return_url(db) == "https://shop.example/pay/result", "return URL points at the result page")
db.set_setting("aban_enabled", "1")
ok(aban.ready(db)[0] is True, "ready() is True with key + callback")
db.set_setting("aban_enabled", "0")
ok(aban.ready(db)[1] == "gateway_off", "ready() reports a disabled gateway")
db.set_setting("aban_enabled", "1")
db.set_setting("aban_api_key", "")
ok(aban.ready(db)[1] == "gateway_no_key", "ready() reports a missing key")

print("\n" + "═" * 56)
if failed:
    print(f"  PASSED {len(passed)} / {len(passed) + len(failed)}")
    print("  FAILURES:")
    for f in failed:
        print("   -", f)
    sys.exit(1)
print(f"  PASSED {len(passed)} / {len(passed)}")
print("  ALL ABANGATEWAY TESTS PASSED ✅")
