"""پراکسی زنده: پنل پایتون + `node server.js` → ۱۰۰ امکان، عملیات و خروجی CSV.

اجرا: python3 tests/test_proxy.py   (به node نیاز دارد؛ بدون node رد می‌شود)
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import http.cookiejar

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

if not shutil.which("node"):
    print("  node در دسترس نیست — تست پراکسی رد شد")
    sys.exit(0)

DATA = tempfile.mkdtemp(prefix="dxs_probe_")
os.makedirs(os.path.join(DATA, "bot"), exist_ok=True)
os.environ["BOT_DATA_DIR"] = DATA
os.environ["BOT_DB"] = os.path.join(DATA, "bot.db")
os.environ["BOT_CONFIG"] = os.path.join(DATA, "bot", "config.json")

import bot.panel as panel  # noqa: E402

panel.service_state = lambda: ("active", True)


class FakeApi:
    def __init__(self, *a, **k):
        pass

    def get_me(self):
        return {"username": "dxs_probe_bot", "first_name": "DigitalXSh"}


panel.Api = FakeApi

salt, pw = panel.hash_password("ProbePass!9")
json.dump({"bot_token": "123:good", "admin_ids": [1], "password": pw, "salt": salt,
           "session_secret": "probe-secret", "bot_username": "dxs_probe_bot"},
          open(os.environ["BOT_CONFIG"], "w"))

BOT_PORT = 3021
NODE_PORT = 3111
httpd = panel.serve("127.0.0.1", BOT_PORT)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
time.sleep(0.4)

env = dict(os.environ, PORT=str(NODE_PORT), BOT_PORT=str(BOT_PORT), ADMIN_TOKEN="probetoken")
node = subprocess.Popen(["node", "server.js"], cwd=ROOT, env=env,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

BASE = f"http://127.0.0.1:{NODE_PORT}"
for _ in range(60):
    try:
        urllib.request.urlopen(BASE + "/healthz", timeout=1)
        break
    except Exception:
        time.sleep(0.25)

jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
passed, failed = [], []


def ok(cond, label, info=""):
    (passed if cond else failed).append(label)
    print(("  ✔ " if cond else "  ✘ ") + label + ("" if cond else f"  {info}"))


def req(path, payload=None, raw=False):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    r = urllib.request.Request(BASE + path, data=data, headers=headers,
                               method="POST" if payload is not None else "GET")
    try:
        with opener.open(r, timeout=15) as resp:
            body = resp.read().decode()
            return resp.status, (body if raw else json.loads(body or "{}")), dict(resp.headers)
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        try:
            return e.code, json.loads(body or "{}"), dict(e.headers)
        except json.JSONDecodeError:
            return e.code, body, dict(e.headers)


status, out, _ = req("/api/shop/admin/features100")
ok(status == 401, "features100 needs the admin session", f"{status} {out}")

status, out, _ = req("/api/shop/admin/login", {"password": "ProbePass!9"})
ok(status == 200 and out.get("ok") is True, "admin login through the proxy", str(out)[:80])

status, out, _ = req("/api/shop/admin/features100")
feats = out.get("features") or []
ok(status == 200 and len(feats) == 100, "GET /api/shop/admin/features100 returns 100 features",
   f"{status} {len(feats)}")
ok(len(out.get("groups") or []) == 8, "eight groups come back", str(out.get("groups"))[:80])
ok(all("enabled" in f for f in feats), "each feature carries its live state")
first = feats[0]["key"]
status, out2, _ = req("/api/shop/admin/features100", {"key": first,
                                                     "value": "0" if feats[0]["enabled"] else "1"})
ok(status == 200 and out2.get("ok") is True, "POST toggles a feature through the proxy", str(out2)[:80])
status, out3, _ = req("/api/shop/admin/features100")
ok(out3["features"][0]["enabled"] != feats[0]["enabled"], "the toggle persisted")

status, out, _ = req("/api/shop/admin/ops")
ok(status == 200 and "health" in out, "GET /api/shop/admin/ops reports health", str(out)[:90])
status, out, _ = req("/api/shop/admin/ops?action=integrity", raw=False)
ok(status == 200 and out.get("integrity", {}).get("ok") is True, "integrity via query string")

# سفارش بساز تا CSV پر شود
status, out, _ = req("/api/shop/register", {"email": "probe@example.com", "password": "ProbePass!9", "name": "پروب"})
print("   register:", status, str(out)[:90])
status, login, _ = req("/api/shop/login", {"email": "probe@example.com", "password": "ProbePass!9", "name": "پروب"})
print("   login:", status, str(login)[:90])
ok(status == 200 and login.get("ok") is True, "storefront user login works", str(login)[:100])
status, me, _ = req("/api/shop/me")
ok(status == 200 and me.get("ok"), "account area answers after login", f"{status} {str(me)[:80]}")
status, cat, _ = req("/api/shop/catalog")
items = [p for c in cat.get("categories", []) for p in c.get("products", [])]
member = next((p for p in items if "ممبر" in (p.get("title_fa") or "")), items[0])
status, chk, _ = req("/api/shop/checkout", {"items": [{"id": member["id"], "qty": 2,
                                                      "target": "@probe_chan"}],
                                            "method": "card", "terms": True,
                                            "phone": "09120000000"})
ok(chk.get("ok") is True, "member checkout works through the proxy", str(chk)[:120])

status, csv_body, headers = req("/api/shop/admin/ops?action=export", raw=True)
ok(status == 200 and csv_body.startswith("id,code,user_id"), "CSV export streams real orders",
   f"{status} {csv_body[:40]}")
ok("attachment" in headers.get("Content-Disposition", ""), "CSV arrives as a download")
codes = [o.get("code") for o in (chk.get("orders") or [])]
ok(bool(codes) and any(c and c in csv_body for c in codes),
   "the created order shows up in the CSV", str(codes))

# فایل تأیید مالکیت سایت (باید از ریشه در دسترس باشد)
status, verify_body, verify_h = req("/78485136.txt", raw=True)
ok(status == 200, "ownership file /78485136.txt is served from the root", f"{status}")
ok("text/plain" in (verify_h.get("Content-Type") or ""), "ownership file is text/plain",
   verify_h.get("Content-Type"))
ok(verify_body == "", "ownership file is empty as requested", repr(verify_body[:20]))

status, app_cfg, _ = req("/api/shop/app-config")
ok(status == 200 and len(app_cfg["config"]["flags"]) == 100, "app config exposes 100 flags")

node.terminate()
try:
    node.wait(timeout=5)
except Exception:
    node.kill()
httpd.shutdown()
shutil.rmtree(DATA, ignore_errors=True)

print("\n" + "═" * 56)
print(f"  PASSED {len(passed)} / {len(passed) + len(failed)}")
if failed:
    print("  FAILURES:")
    for f in failed:
        print("   -", f)
    sys.exit(1)
print("  ALL PROXY TESTS PASSED ✅")
