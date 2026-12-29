"""DigitalXSh bot — minimal Telegram Bot API client (stdlib only).

Supports the modern Bot API surface used by this bot: messaging, editing,
callback queries, invoices with XTR (Telegram Stars), photos, media groups,
chat member checks, ChatMember subscription checks and getMe.
"""
from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from typing import Any

log = logging.getLogger("dxs.api")

API_BASE = "https://api.telegram.org/bot{token}/{method}"
FILE_BASE = "https://api.telegram.org/file/bot{token}/{path}"


class TelegramError(Exception):
    def __init__(self, method: str, data: dict[str, Any]):
        self.method = method
        self.data = data
        self.code = data.get("error_code", 0)
        self.description = data.get("description", "unknown error")
        super().__init__(f"{method}: {self.code} {self.description}")


class Api:
    """Thin wrapper around https://api.telegram.org/bot<token>/<method>."""

    def __init__(self, token: str, timeout: int = 40):
        self.token = token
        self.timeout = timeout

    # ------------------------------------------------------------------ core
    def call(self, method: str, files: dict[str, Any] | None = None, **params: Any) -> Any:
        url = API_BASE.format(token=self.token, method=method)
        for attempt in range(3):
            try:
                if files:
                    body, headers = self._multipart(params, files)
                else:
                    body = json.dumps({k: v for k, v in params.items() if v is not None}).encode()
                    headers = {"Content-Type": "application/json"}
                req = urllib.request.Request(url, data=body, headers=headers, method="POST")
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    payload = json.loads(resp.read().decode())
                if payload.get("ok"):
                    return payload.get("result")
                data = payload
                # flood control → wait and retry once
                if data.get("error_code") == 429:
                    wait = int(data.get("parameters", {}).get("retry_after", 2))
                    log.warning("flood control on %s, sleeping %ss", method, wait)
                    time.sleep(min(wait, 10))
                    continue
                raise TelegramError(method, data)
            except urllib.error.HTTPError as exc:
                try:
                    data = json.loads(exc.read().decode())
                except Exception:  # noqa: BLE001
                    data = {"error_code": exc.code, "description": str(exc)}
                if data.get("error_code") == 429 and attempt < 2:
                    time.sleep(int(data.get("parameters", {}).get("retry_after", 2)))
                    continue
                raise TelegramError(method, data) from exc
            except (urllib.error.URLError, TimeoutError) as exc:
                if attempt == 2:
                    raise TelegramError(method, {"description": f"network: {exc}"}) from exc
                time.sleep(1.5 * (attempt + 1))
        raise TelegramError(method, {"description": "unreachable"})

    @staticmethod
    def _multipart(params: dict[str, Any], files: dict[str, Any]) -> tuple[bytes, dict[str, str]]:
        boundary = "----dxs" + str(int(time.time() * 1000))
        chunks: list[bytes] = []
        for key, value in params.items():
            if value is None:
                continue
            if isinstance(value, (dict, list)):
                value = json.dumps(value)
            chunks.append(
                f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode()
            )
        for key, value in files.items():
            filename = value[0] if isinstance(value, tuple) else f"{key}.jpg"
            raw = value[1] if isinstance(value, tuple) else value
            chunks.append(
                f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"; filename="{filename}"\r\n'
                f"Content-Type: application/octet-stream\r\n\r\n".encode()
                + raw
                + b"\r\n"
            )
        chunks.append(f"--{boundary}--\r\n".encode())
        return b"".join(chunks), {"Content-Type": f"multipart/form-data; boundary={boundary}"}

    # ------------------------------------------------------------ convenience
    def get_me(self) -> dict[str, Any]:
        return self.call("getMe")

    def get_updates(self, offset: int | None = None, timeout: int = 25) -> list[dict[str, Any]]:
        return self.call(
            "getUpdates",
            offset=offset,
            timeout=timeout,
            allowed_updates=["message", "callback_query", "pre_checkout_query", "my_chat_member"],
        )

    def send_message(self, chat_id: int, text: str, keyboard: dict | None = None, **kw: Any) -> dict:
        return self.call(
            "sendMessage",
            chat_id=chat_id,
            text=text,
            parse_mode=kw.pop("parse_mode", "HTML"),
            disable_web_page_preview=True,
            reply_markup=keyboard,
            **kw,
        )

    def edit_message(self, chat_id: int, message_id: int, text: str, keyboard: dict | None = None) -> Any:
        try:
            return self.call(
                "editMessageText",
                chat_id=chat_id,
                message_id=message_id,
                text=text,
                parse_mode="HTML",
                disable_web_page_preview=True,
                reply_markup=keyboard,
            )
        except TelegramError as exc:
            if "not modified" in exc.description:
                return None
            raise

    def answer_callback(self, callback_id: str, text: str = "", alert: bool = False) -> Any:
        return self.call("answerCallbackQuery", callback_query_id=callback_id, text=text, show_alert=alert)

    def delete_message(self, chat_id: int, message_id: int) -> Any:
        return self.call("deleteMessage", chat_id=chat_id, message_id=message_id)

    def get_chat_member(self, chat_id: str | int, user_id: int) -> dict:
        return self.call("getChatMember", chat_id=chat_id, user_id=user_id)

    def send_invoice_stars(self, chat_id: int, title: str, description: str, payload: str, stars: int) -> dict:
        """Telegram Stars invoice: currency XTR and an empty provider token."""
        return self.call(
            "sendInvoice",
            chat_id=chat_id,
            title=title[:32],
            description=description[:255],
            payload=payload,
            provider_token="",
            currency="XTR",
            prices=[{"label": title[:32], "amount": int(stars)}],
            start_parameter="dxs",
        )

    def set_my_commands(self, commands: list[dict[str, str]]) -> Any:
        return self.call("setMyCommands", commands=commands)

    # --------------------------------------------------- webhook / polling state
    def delete_webhook(self, drop_pending_updates: bool = False) -> Any:
        """Polling and webhooks are mutually exclusive: a leftover webhook makes
        getUpdates fail with 409 Conflict and the bot looks 'installed but dead'."""
        return self.call("deleteWebhook", drop_pending_updates=drop_pending_updates)

    def get_webhook_info(self) -> dict[str, Any]:
        return self.call("getWebhookInfo")

    def get_me_safe(self) -> dict[str, Any] | None:
        try:
            return self.get_me()
        except TelegramError as exc:
            log.warning("getMe failed: %s", exc)
            return None

    def get_file(self, file_id: str) -> dict:
        return self.call("getFile", file_id=file_id)

    def download(self, file_path: str) -> bytes:
        url = FILE_BASE.format(token=self.token, path=file_path)
        with urllib.request.urlopen(url, timeout=self.timeout) as resp:
            return resp.read()


def esc(text: Any) -> str:
    """Escape for HTML parse mode."""
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
