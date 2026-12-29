"""Runtime test: does the service actually start polling after the /bot wizard?

This reproduces the real-world failure: the panel process cannot restart its own
systemd unit (polkit), so in v1.3.1 the bot stayed in "wizard mode" forever and the
bot looked *installed but silent*. v1.3.2 watches the config file and starts polling
in-place.

Run:  python3 tests/test_runtime.py
"""
import json
import os
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

TMP = tempfile.mkdtemp(prefix="dxsrun-")
PORT = 3398
os.environ["BOT_DATA_DIR"] = TMP
os.environ["BOT_CONFIG"] = os.path.join(TMP, "config.json")
os.environ["BOT_DB"] = os.path.join(TMP, "bot.db")
os.environ["BOT_PORT"] = str(PORT)
os.environ["BOT_WATCH_INTERVAL"] = "0.3"
os.environ["BOT_SERVICE"] = "digitalxsh-bot"

import bot.panel as panel  # noqa: E402
import bot.run as runner  # noqa: E402

passed, failed = [], []


def ok(cond, label, extra=""):
    if cond:
        passed.append(label)
        print("  ✔", label)
    else:
        failed.append(f"{label} {extra}")
        print("  ✘", label, extra)


class FakeApi:
    """Records calls; serves one fake /start update on the first getUpdates."""
    calls = []
    served = False

    def __init__(self, token, timeout=40):
        self.token = token
        FakeApi.calls.append(("init", token))

    def get_me(self):
        FakeApi.calls.append(("getMe", None))
        return {"id": 42, "username": "dxs_runtime_bot", "first_name": "DigitalXSh"}

    def get_webhook_info(self):
        FakeApi.calls.append(("getWebhookInfo", None))
        return {"url": "https://old.example.com/hook"}  # leftover webhook!

    def delete_webhook(self, drop_pending_updates=False):
        FakeApi.calls.append(("deleteWebhook", None))
        return True

    def set_my_commands(self, commands):
        FakeApi.calls.append(("setMyCommands", len(commands)))
        return True

    def get_updates(self, offset=None, timeout=25):
        FakeApi.calls.append(("getUpdates", offset))
        if not FakeApi.served:
            FakeApi.served = True
            return [{
                "update_id": 900,
                "message": {"message_id": 1, "date": int(time.time()),
                            "from": {"id": 777, "first_name": "Admin"},
                            "chat": {"id": 777, "type": "private"}, "text": "/start"},
            }]
        time.sleep(0.2)
        return []

    def send_message(self, chat_id, text, keyboard=None, **kw):
        FakeApi.calls.append(("sendMessage", chat_id))
        return {"message_id": 1}

    def set_setting(self, *a):  # never used on the api
        raise AssertionError

    def __getattr__(self, name):
        def rec(*a, **k):
            FakeApi.calls.append((name, a))
            return True
        return rec


def names():
    return [c[0] for c in FakeApi.calls]


def post_setup():
    body = urllib.parse.urlencode({
        "token": "123456:runtime", "admins": "777", "password": "secret123",
        "channel": "@dxs_test", "card": "6037", "card_holder": "T",
        "ton": "UQ_x", "usdt": "T_x", "support": "@dxsagent",
    }).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/bot/setup", data=body, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    opener = urllib.request.build_opener(urllib.request.HTTPRedirectHandler)
    try:
        with opener.open(req, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:  # redirect disabled? not expected
        return e.code


print("\n── service without config (wizard mode) ──")
panel.Api = FakeApi
panel.service_action = lambda action: (True, "active (stub)")
runner.Api = FakeApi  # supervisor uses the same fake

thread = threading.Thread(target=runner.main, daemon=True)
thread.start()

up = False
for _ in range(40):
    time.sleep(0.25)
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/bot/health", timeout=2) as r:
            health = json.loads(r.read().decode())
            up = True
            break
    except Exception:  # noqa: BLE001
        continue
ok(up, "panel came up without a config")
ok(health.get("configured") is False, "panel reports 'not configured'")
ok("getMe" not in names(), "no Telegram call before setup")

print("\n── wizard completes at runtime ──")
status = post_setup()
ok(status in (200, 303), "setup POST accepted", status)
ok(os.path.isfile(os.environ["BOT_CONFIG"]), "config written by the wizard")

started = False
for _ in range(60):
    time.sleep(0.25)
    if "getUpdates" in names():
        started = True
        break
ok(started, "polling started WITHOUT a service restart (the actual bug fix)")

# give the loop a couple of cycles to dispatch the fake /start
for _ in range(40):
    time.sleep(0.25)
    if "sendMessage" in names():
        break
ok("sendMessage" in names(), "bot answered the first /start")
ok("deleteWebhook" in names(), "leftover webhook removed before polling")
ok(names().index("deleteWebhook") < names().index("getUpdates"),
   "deleteWebhook happens before getUpdates")
ok("setMyCommands" in names(), "command menu published")

from bot.store import Store  # noqa: E402

store = Store(os.environ["BOT_DB"])
ok(store.setting("bot_ready", "0") == "1", "bot_ready flag set")
hb = int(store.setting("heartbeat", "0") or 0)
ok(abs(time.time() - hb) < 60, "heartbeat is fresh", hb)
ok(int(store.setting("update_offset", "0") or 0) == 901, "update offset advanced",
   store.setting("update_offset", "?"))
ok(store.setting("bot_username") == "dxs_runtime_bot", "username persisted")

print("\n── webhook conflict recovery (409) ──")


class ConflictApi(FakeApi):
    first = True

    def get_updates(self, offset=None, timeout=25):
        FakeApi.calls.append(("getUpdates", offset))
        if ConflictApi.first:
            ConflictApi.first = False
            from bot.api import TelegramError
            raise TelegramError("getUpdates", {"error_code": 409,
                                               "description": "Conflict: can't use getUpdates "
                                                              "while webhook is active"})
        time.sleep(0.1)
        return []


from bot.app import BotApp  # noqa: E402

store2 = Store(os.path.join(TMP, "bot2.db"))
app2 = BotApp(ConflictApi("123:abc"), store2, {"admins": [777]})
before = names().count("deleteWebhook")
off = app2.poll_once(5)
ok(names().count("deleteWebhook") > before, "409 triggers deleteWebhook + retry")
ok(store2.setting("bot_ready", "0") in ("0", "1"), "conflict handled without crashing")

print("\n" + "═" * 56)
print(f"  PASSED {len(passed)} / {len(passed) + len(failed)}")
if failed:
    print("  FAILURES:")
    for f in failed:
        print("   -", f)
    sys.exit(1)
print("  ALL RUNTIME TESTS PASSED ✅")
