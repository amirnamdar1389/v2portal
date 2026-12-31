#!/usr/bin/env python3
"""DigitalXSh bot — entrypoint.

One process does two things:

  1. serves the web panel (default 127.0.0.1:3010) used by the Node proxy at /bot
  2. runs Telegram long polling **as soon as a config exists**

The second point is why the service no longer needs `systemctl restart` after the
setup wizard: the supervisor below re-reads the config file every couple of seconds
and starts (or restarts) polling in-place. That fixes the "bot installs but stays
completely silent" failure, which happened when the panel process could not restart
its own unit (polkit denies it for a non-root service user).
"""
from __future__ import annotations

import logging
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bot.api import Api, TelegramError  # noqa: E402
from bot.app import BotApp  # noqa: E402
from bot.panel import DB_PATH, config_target, find_config_path, load_config, serve  # noqa: E402
from bot.store import Store  # noqa: E402

logging.basicConfig(
    level=os.environ.get("BOT_LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("dxs.run")

WATCH_INTERVAL = float(os.environ.get("BOT_WATCH_INTERVAL", "2"))


def fingerprint(cfg: dict | None) -> tuple:
    """Changes when the wizard stores a new token/admin list."""
    if not cfg:
        return ()
    return (
        cfg.get("bot_token", ""),
        tuple(cfg.get("admins", [])),
        cfg.get("bot_username", ""),
        cfg.get("created_at", 0),
    )


WATCHDOG_EVERY = float(os.environ.get("BOT_WATCHDOG_EVERY", "45"))
WATCHDOG_STALE = float(os.environ.get("BOT_WATCHDOG_STALE", "180"))


def watchdog(state: dict) -> None:
    """v2.1.0 — اگر polling بی‌صدا بخوابد (heartbeat کهنه)، خودش احیا می‌کند.

    هیچ‌گاه raise نمی‌کند و هیچ‌گاه سرویس را نمی‌کشد؛ فقط لاگ و تلاش دوباره.
    """
    while True:
        time.sleep(WATCHDOG_EVERY)
        try:
            store = state.get("store")
            app = state.get("app")
            if store is None:
                continue
            hb = int(store.setting("heartbeat", "0") or 0)
            age = int(time.time()) - hb if hb else None
            state["age"] = age
            stale = (age is None and app is not None) or (age is not None and age > WATCHDOG_STALE)
            if stale and app is not None:
                log.warning("heartbeat is %ss old — re-bootstrapping polling", age)
                try:
                    store.set_setting("bot_ready", "0")
                    store.set_setting("watchdog_restarts",
                                      int(store.setting("watchdog_restarts", "0") or 0) + 1)
                    app.bootstrap()
                    log.info("watchdog finished re-bootstrap")
                except Exception:  # noqa: BLE001
                    log.exception("watchdog could not re-bootstrap (continuing)")
        except Exception:  # noqa: BLE001
            log.exception("watchdog tick failed (continuing)")


def main() -> int:
    host = os.environ.get("BOT_HOST", "127.0.0.1")
    port = int(os.environ.get("BOT_PORT", "3010"))

    data_dir = os.path.dirname(DB_PATH) or "."
    try:
        os.makedirs(data_dir, exist_ok=True)
    except OSError as exc:
        log.warning("cannot create %s: %s", data_dir, exc)

    try:
        httpd = serve(host, port)
        threading.Thread(target=httpd.serve_forever, daemon=True, name="panel").start()
        log.info("panel listening on http://%s:%s/bot", host, port)
    except OSError as exc:
        log.error("panel cannot bind %s:%s (%s) — is another instance running?", host, port, exc)
        return 1

    cfg = load_config()
    log.info("config: %s | db: %s", find_config_path() or config_target(), DB_PATH)

    store: Store | None = None
    try:
        store = Store(DB_PATH)
    except Exception:  # noqa: BLE001
        log.exception("cannot open the database at %s — polling disabled until it is fixed", DB_PATH)

    app: BotApp | None = None
    applied: tuple = ()
    backoff = 2

    state: dict = {"store": store, "app": None, "age": None}
    threading.Thread(target=watchdog, args=(state,), name="watchdog", daemon=True).start()

    while True:
        try:
            cfg = load_config()
            if not cfg:
                app = None
                applied = ()
                state["app"] = None
                log.debug("no config yet — open /bot to finish the setup wizard")
                time.sleep(WATCH_INTERVAL)
                continue

            stamp = fingerprint(cfg)
            if app is None or stamp != applied:
                if store is None:
                    try:
                        store = Store(DB_PATH)
                    except Exception:  # noqa: BLE001
                        log.exception("cannot open the database")
                        time.sleep(5)
                        continue
                    state["store"] = store
                admins = cfg.get("admins") or []
                if admins and not store.admins():
                    store.set_setting("admins", ",".join(str(a) for a in admins))
                if cfg.get("bot_username"):
                    store.set_setting("bot_username", cfg["bot_username"])
                api = Api(cfg["bot_token"])
                app = BotApp(api, store, cfg)
                state["app"] = app
                applied = stamp
                log.info("starting polling for @%s (admins: %s)",
                         cfg.get("bot_username") or "?", ", ".join(map(str, admins)) or "—")
                ready = app.bootstrap()
                offset = int(store.setting("update_offset", "0") or 0)
                if not ready:
                    log.error("Telegram rejected the token — fix it in /bot; retrying in %ss", backoff)
                    app = None
                    applied = ()
                    time.sleep(backoff)
                    backoff = min(backoff * 2, 30)
                    continue
                backoff = 2

            offset = app.poll_once(offset)
            if store.setting("bot_ready", "0") != "1":
                time.sleep(backoff)
                backoff = min(backoff * 2, 30)
            else:
                backoff = 2
        except KeyboardInterrupt:
            log.info("bye")
            return 0
        except Exception:  # noqa: BLE001  سرویس هرگز نباید به‌خاطر یک خطای ناشناخته بمیرد
            log.exception("supervisor loop error — retrying in 3s")
            try:
                if store is not None:
                    store.set_setting("last_error", "supervisor: unexpected error (retrying)")
            except Exception:  # noqa: BLE001
                pass
            time.sleep(3)
            continue


if __name__ == "__main__":
    raise SystemExit(main())
