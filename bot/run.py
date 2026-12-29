#!/usr/bin/env python3
"""DigitalXSh bot — entrypoint.

Behaviour:
  • always serves the web panel (default 127.0.0.1:3010) used by /bot
  • if /etc/digitalxsh-bot/config.json exists → starts Telegram long polling
  • otherwise stays in wizard mode (panel only) until configured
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
from bot.panel import DB_PATH, load_config, serve  # noqa: E402
from bot.store import Store  # noqa: E402

logging.basicConfig(
    level=os.environ.get("BOT_LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("dxs.run")


def main() -> int:
    host = os.environ.get("BOT_HOST", "127.0.0.1")
    port = int(os.environ.get("BOT_PORT", "3010"))
    httpd = serve(host, port)
    threading.Thread(target=httpd.serve_forever, daemon=True, name="panel").start()
    log.info("panel listening on http://%s:%s/bot", host, port)

    cfg = load_config()
    if not cfg:
        log.warning("bot is not configured yet — open the web panel at /bot to finish setup")
        try:
            while True:
                time.sleep(30)
        except KeyboardInterrupt:
            pass
        return 0

    store = Store(DB_PATH)
    if not store.admins():
        store.set_setting("admins", ",".join(str(a) for a in cfg.get("admins", [])))
    if cfg.get("bot_username"):
        store.set_setting("bot_username", cfg["bot_username"])

    api = Api(cfg["bot_token"])
    app = BotApp(api, store, cfg)
    log.info("starting Telegram polling (admins: %s)", ", ".join(map(str, cfg.get("admins", []))))
    try:
        app.run_forever()
    except TelegramError as exc:
        log.error("fatal telegram error: %s", exc)
        return 1
    except KeyboardInterrupt:
        log.info("bye")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
