"""Offline tests for the PAYEXA (pexn.ir) client — no network is used.

Run:  python3 tests/test_pexn.py
"""
import io
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bot import pexn  # noqa: E402
from bot.store import Store  # noqa: E402
import tempfile  # noqa: E402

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
            raise urllib.error.HTTPError(req.full_url, self.status, "err", {}, io.BytesIO(
                json.dumps(self.payload).encode()))
        return FakeResponse(self.payload)


print("\n── create payment ──")
rec = Recorder({"ok": True, "data": {"payment_id": "A" * 32, "payment_url": "https://pay.pexn.ir/x",
                                     "telegram_url": "https://t.me/payexa_bot?start=pay_A",
                                     "payable_amount_toman": 499944, "created": True,
                                     "card": {"number": "6219-86**-****-0000", "holder_name": "shop"}}})
pexn.urllib.request.urlopen = rec
client = pexn.Pexn("test-key")
data = client.create_toman(500_000, "DX-ABC", "https://shop.ir/api/pay/pexn",
                           description="سفارش", return_url="https://t.me/bot", metadata={"order_id": 7})
sent = json.loads(rec.requests[0]["body"])
ok(rec.requests[0]["url"].endswith("/v2/payments"), "create hits the v2 payments endpoint")
ok(rec.requests[0]["method"] == "POST", "create uses POST")
ok(rec.requests[0]["auth"] == "Bearer test-key", "API key goes in the Authorization header")
ok(sent["amount"] == 5_000_000, "Toman amount is converted to Rial", sent.get("amount"))
ok(sent["order_id"] == "DX-ABC" and sent["callback_url"].endswith("/api/pay/pexn"), "order id + callback sent")
ok(sent["metadata"] == {"order_id": 7} and sent["return_url"] == "https://t.me/bot", "metadata/return_url sent")
ok(data["payment_id"] == "A" * 32, "payment_id parsed from the answer")
ok(pexn.Pexn.pick_link(data).startswith("https://t.me/payexa_bot"), "telegram_url is preferred for bots")
ok("499,944" in pexn.Pexn.summary(data) or "499944" in pexn.Pexn.summary(data),
   "summary shows the exact payable amount", pexn.Pexn.summary(data))

print("\n── verify payment ──")
rec = Recorder({"ok": True, "data": {"status": "paid", "first_verification": True, "order_id": "DX-ABC",
                                     "payable_amount_toman": 499944}})
pexn.urllib.request.urlopen = rec
info = client.verify("A" * 32)
ok(rec.requests[0]["url"].endswith(f"/v2/payments/{'A' * 32}/verify"), "verify endpoint is correct")
ok(info["first_verification"] is True, "first_verification is surfaced")

rec = Recorder({"ok": False, "error": {"code": "PAYMENT_NOT_PAID", "message": "هنوز پرداخت نشده"}}, 409)
pexn.urllib.request.urlopen = rec
try:
    client.verify("B" * 32)
    ok(False, "unpaid verify raises")
except pexn.PexnError as exc:
    ok(exc.code == "PAYMENT_NOT_PAID" and exc.status == 409, "PAYMENT_NOT_PAID raises PexnError", exc.code)
    ok("واریزی" in exc.hint, "error hint is Persian", exc.hint)

rec = Recorder({"ok": False, "error": {"code": "UNAUTHORIZED", "message": "bad key"}}, 401)
pexn.urllib.request.urlopen = rec
try:
    client.create_toman(1000, "X", "https://shop.ir/cb")
except pexn.PexnError as exc:
    ok(exc.code == "UNAUTHORIZED", "bad API key surfaces as UNAUTHORIZED")

print("\n── inquiry / fees / sandbox ──")
rec = Recorder({"ok": True, "data": {"status": "pending"}})
pexn.urllib.request.urlopen = rec
client.inquiry(order_id="DX-ABC")
ok("/payments?order_id=DX-ABC" in rec.requests[0]["url"], "inquiry by order_id works")
rec = Recorder({"ok": True, "data": {"wallet_fee_toman": 1000, "merchant_type": "personal", "testnet": False}})
pexn.urllib.request.urlopen = rec
fees = client.fees(1_000_000)
ok(rec.requests[0]["url"].endswith("/fees?amount=1000000"), "fee endpoint takes an amount")
ok(fees["wallet_fee_toman"] == 1000, "fee answer parsed")
sb = pexn.Pexn(pexn.SANDBOX_KEY, sandbox=True)
ok(sb.base == pexn.SANDBOX_BASE and "sandbox" in sb.base, "sandbox base URL is used when enabled")

print("\n── webhook signature ──")
raw = b'{"event":"payment.paid","payment_id":"A7F3C9E1B5D2468A0C1E3F5B7D9A2C4E6","order_id":"INV-1024"}'
stamp = int(time.time())
import hashlib  # noqa: E402
import hmac  # noqa: E402
sig = hmac.new(b"example_api_key_for_docs", f"{stamp}.".encode() + raw, hashlib.sha256).hexdigest()
ok(pexn.verify_signature(raw, f"t={stamp},v1={sig}", "example_api_key_for_docs"), "valid signature accepted")
ok(not pexn.verify_signature(raw, f"t={stamp},v1={'0' * 64}", "example_api_key_for_docs"), "wrong signature rejected")
ok(not pexn.verify_signature(raw, f"t={stamp - 999},v1={sig}", "example_api_key_for_docs"), "stale signature rejected")
ok(not pexn.verify_signature(raw, "garbage", "example_api_key_for_docs"), "malformed header rejected")

print("\n── settings-driven client ──")
db = Store(os.path.join(tempfile.mkdtemp(prefix="dxspexn-"), "bot.db"))
ok(pexn.client_from(db) is None, "no key → no client")
db.set_setting("pexn_api_key", "px_live_key")
ok(pexn.client_from(db).api_key == "px_live_key", "client reads the stored key")
db.set_setting("pexn_sandbox", "1")
ok(pexn.client_from(db).sandbox is True, "sandbox flag is honoured")
db.set_setting("pexn_sandbox", "0")
db.set_setting("site_url", "https://shop.example/")
ok(pexn.callback_base(db) == "https://shop.example/api/pay/pexn", "callback URL is derived from the site URL",
   pexn.callback_base(db))
db.set_setting("pexn_callback_url", "https://pay.example/cb")
ok(pexn.callback_base(db) == "https://pay.example/cb", "explicit callback wins")
ok(pexn.is_payment_id("A" * 32) and not pexn.is_payment_id("nope!"), "payment id validation")

print("\n" + "═" * 56)
if failed:
    print(f"  PASSED {len(passed)} / {len(passed) + len(failed)}")
    print("  FAILURES:")
    for f in failed:
        print("   -", f)
    sys.exit(1)
print(f"  PASSED {len(passed)} / {len(passed)}")
print("  ALL PAYEXA TESTS PASSED ✅")
