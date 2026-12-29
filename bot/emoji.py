"""Telegram Premium (custom) emoji library for the DigitalXSh bot.

Bot API 9.4+ lets a bot send custom emoji in two ways:

  • in message text      →  ``<tg-emoji emoji-id="5874948844935974490">⭐️</tg-emoji>``
  • as a button icon     →  ``{"icon_custom_emoji_id": "5874948844935974490"}``

Both only render for users when the **bot owner has Telegram Premium** (Bot API 9.4)
— otherwise Telegram shows the plain fallback character, which is why every entry
keeps its Unicode fallback. Button colours (`style`) are `primary` / `success` /
`danger` (also Bot API 9.4).

IDs below are taken from public catalogues of Telegram's own icon packs
(TgAndroidIcons, tgmacicons, business_emojis, NewsEmoji, GiftNews_icons, IconsInTg…).
Administrators can override or extend any of them at runtime:

  • in the panel:  /bot → «ایموجی‌های پرمیوم» (JSON)
  • in the bot:    send a premium emoji to the bot after ``/emoji`` and it replies
                   with the ``custom_emoji_id`` so you can paste it in the panel.
"""
from __future__ import annotations

import html
import json
import logging
import re
from typing import Any

log = logging.getLogger("dxs.emoji")

# key -> (fallback unicode, custom_emoji_id)
CATALOG: dict[str, tuple[str, str]] = {
    # navigation / control
    "back": ("⬅️", "5877536313623711363"),
    "home": ("🏠", "5807868868886009920"),
    "ok": ("✅", "5920052658743283381"),
    "no": ("❌", "5258226313285607065"),
    "settings": ("⚙️", "5258420634785947640"),
    "refresh": ("🔄", "5260687119092817530"),
    "trash": ("🗑", "5258130763148172425"),
    "edit": ("✏️", "5839380464116175529"),
    "search": ("🔍", "5260341314095947411"),
    "help": ("❓", "5258503720928288433"),
    "warn": ("⚠️", "5258474669769497337"),
    "plus": ("➕", "5397916757333654639"),
    "new": ("🆕", "5303156782212885664"),
    "alert": ("🚨", "5305479118274470494"),
    "lock": ("🔒", "5258476306152038031"),
    "unlock": ("🔓", "5258514780469075716"),
    "doc": ("📄", "5258477770735885832"),
    "download": ("⬇️", "5258336354642697821"),
    "upload": ("⬆️", "5260652420052032852"),
    "book": ("📖", "5258328383183396223"),
    "calendar": ("🗓", "5258105663359294787"),
    "attach": ("📎", "5260730055880876557"),
    "shield": ("🛡", "6048537430036844009"),
    "clock": ("⏰", "5213349767672769194"),
    # shop / money
    "cart": ("🛒", "5321437417155075640"),
    "gift": ("🎁", "5852833323889464844"),
    "star": ("⭐️", "5874948844935974490"),
    "diamond": ("💎", "5807465992363710697"),
    "coin": ("🪙", "5258368777350816286"),
    "card": ("💳", "5258260149037965799"),
    "wallet": ("👛", "5852806433099225341"),
    "money": ("💰", "5213094908608392768"),
    "chart": ("📊", "5231200819986047254"),
    "up": ("📈", "5992200296770574364"),
    "rocket": ("🚀", "5321351139852032814"),
    "crown": ("👑", "5807868868886009920"),
    "trophy": ("🏆", "5294442254914578054"),
    "bolt": ("⚡️", "5843553939672274145"),
    "bell": ("🔔", "5458603043203327669"),
    "sparkle": ("✨", "5877318502947229960"),
    # people / support
    "user": ("👤", "5258362837411045098"),
    "users": ("👥", "5258513401784573443"),
    "headset": ("🎧", "5321100459790838211"),
    "robot": ("🤖", "5258093637450866522"),
    "chat": ("💬", "5409313122341120180"),
    "folder": ("📁", "5875206779196935950"),
    # ── v1.5.0 additions (all verified against public Telegram icon packs) ──
    "fire": ("🔥", "5424972470023104089"),
    "party": ("🎉", "5193018401810822951"),
    "thumbs": ("👍", "5321068316255591981"),
    "handshake": ("🤝", "5319135336159256541"),
    "eyes": ("👀", "5440530555261179472"),
    "key": ("🔑", "5773798959206108871"),
    "bulb": ("💡", "5318867192761035476"),
    "heart": ("❤️", "5379645687283589357"),
    "hearts": ("💞", "5913508056297115807"),
    "loveletter": ("💌", "5257980374868311346"),
    "megaphone": ("📢", "5321483832866655091"),
    "mail": ("✉", "5775973900580031963"),
    "phone": ("📞", "5974141084572323558"),
    "camera": ("📷", "5321052386221890541"),
    "music": ("🎵", "5463107823946717464"),
    "globe": ("🌐", "5447410659077661506"),
    "map": ("🗺", "5321279349473680063"),
    "truck": ("🚛", "5319264966862185379"),
    "calc2": ("🔣", "6003585735381225018"),
    "bookmark": ("🔖", "5222444124698853913"),
    "tools": ("🛠", "5213214428958306222"),
    "usd": ("💵", "5409048419211682843"),
    "hourglass": ("⏳", "5325583469344989152"),
    "plane": ("✈️", "5857240471436266815"),
    "thanks": ("🙏", "5213309687037964344"),
    "thinking": ("🤔", "6244324038211016475"),
    "percent": ("➗", "5321506952675597305"),
    "medal": ("🏅", "5321235094130662506"),
    "gift2": ("🎁", "5854691867907593714"),
    "hundred": ("💯", "5303156782212885664"),
}

# Persian aliases so the panel/bot admin can use whatever feels natural
ALIASES = {
    "بازگشت": "back", "خانه": "home", "تایید": "ok", "لغو": "no", "تنظیمات": "settings",
    "بروزرسانی": "refresh", "حذف": "trash", "ویرایش": "edit", "جستجو": "search",
    "راهنما": "help", "هشدار": "warn", "افزودن": "plus", "جدید": "new", "قفل": "lock",
    "فروشگاه": "cart", "هدیه": "gift", "ستاره": "star", "الماس": "diamond", "سکه": "coin",
    "کارت": "card", "کیف": "wallet", "پول": "money", "نمودار": "chart", "رشد": "up",
    "موشک": "rocket", "تاج": "crown", "جام": "trophy", "زنگ": "bell", "کاربر": "user",
    "کاربران": "users", "پشتیبانی": "headset", "ربات": "robot", "گفتگو": "chat",
    "آتش": "fire", "جشن": "party", "قلب": "heart", "چشم": "eyes", "کلید": "key",
    "ایده": "bulb", "اعلان": "megaphone", "ایمیل": "mail", "تلفن": "phone",
    "دوربین": "camera", "موسیقی": "music", "جهان": "globe", "نقشه": "map",
    "ارسال": "truck", "تقویم": "calendar", "ساعت": "hourglass", "تشکر": "thanks",
    "درصد": "percent", "مدال": "medal", "هدیه۲": "gift2",
}

# callback-data → emoji key, so every menu/action button gets a premium icon even
# when its caption has no emoji in it. (exact match first, then prefix)
BUTTON_ICONS: list[tuple[str, str]] = [
    ("m", "home"), ("shop", "cart"), ("orders", "doc"), ("profile", "user"),
    ("invite", "users"), ("support", "headset"), ("rules", "book"),
    ("lang:switch", "chat"), ("rates", "chart"), ("calc", "coin"),
    ("alert:add", "bell"), ("alert:list", "bell"), ("alert:clear", "trash"),
    ("track", "search"), ("top", "trophy"), ("noop", "clock"),
    ("adm:rates", "chart"), ("adm:emoji", "sparkle"), ("adm:prod", "cart"),
    ("adm:cat", "folder"), ("adm:cpn", "gift"), ("adm:bc", "chat"),
    ("adm:users", "users"), ("adm:tickets", "headset"), ("adm:set", "settings"),
    ("adm:export", "download"), ("adm:o:", "doc"), ("adm:stats", "chart"),
    ("adm:ok:", "ok"), ("adm:no:", "no"),
    ("cat:", "cart"), ("p:", "cart"), ("buy:", "cart"), ("qty:", "plus"),
    ("pm:", "card"), ("po:", "card"), ("cpn:", "gift"), ("adm", "settings"),
]

# Bot API 9.4 button colours. Every button gets one, so the whole bot looks
# like a single glass surface with coloured accents instead of a grey grid.
STYLE_MAP: list[tuple[str, str]] = [
    ("adm:no:", "danger"), ("adm:rej", "danger"), ("alert:clear", "danger"),
    ("del", "danger"), ("cancel", "danger"), ("trash", "danger"), ("ban:", "danger"),
    ("buy:", "success"), ("pm:", "success"), ("gf:", "success"), ("confirm", "success"),
    ("adm:ok:", "success"), ("adm:approve", "success"), ("qty:", "success"),
    ("po:", "primary"), ("rates:refresh", "primary"), ("adm:rates:refresh", "primary"),
]

# Unicode ranges that Telegram renders as plain emoji (and that we strip when
# premium emoji is on, because the owner asked for "no simple emoji").
EMOJI_RANGES = (
    "\U0001F000-\U0001FAFF"   # pictographs, symbols, supplemental
    "\u2600-\u27BF"           # misc symbols & dingbats
    "\u2B00-\u2BFF"           # arrows/stars
    "\uFE0F"                   # variation selector-16
    "\u200D"                   # zero-width joiner
)
PLAIN_EMOJI_RE = re.compile(f"[{EMOJI_RANGES}]+")

EMOJI_RE_CACHE: dict[str, re.Pattern] = {}


class EmojiSet:
    """Renders premium emoji with graceful, configurable fallbacks."""

    def __init__(self, enabled: bool = True, overrides: dict[str, str] | None = None,
                 strip: bool = True):
        self.enabled = enabled
        self.strip = strip
        self.ids: dict[str, str] = {k: v[1] for k, v in CATALOG.items()}
        self.chars: dict[str, str] = {k: v[0] for k, v in CATALOG.items()}
        for key, value in (overrides or {}).items():
            key = ALIASES.get(key, key)
            if isinstance(value, str) and value.isdigit() and len(value) >= 8:
                self.ids[key] = value
            elif isinstance(value, (list, tuple)) and value and str(value[0]).isdigit():
                # ["id", "fallback"] form
                self.ids[key] = str(value[0])
                if len(value) > 1:
                    self.chars[key] = str(value[1])
        self._build_regex()

    # ------------------------------------------------------------- internals
    def _build_regex(self) -> None:
        pairs = [(self.chars[k], self.ids[k]) for k in self.ids if k in self.chars]
        self._map: dict[str, str] = {}
        for ch, eid in pairs:
            self._map[ch] = eid
            base = ch.replace("\ufe0f", "")
            if base != ch:
                self._map.setdefault(base, eid)
        if not self._map:
            self._re = re.compile(r"(?!x)x")
            return
        keys = sorted(self._map, key=len, reverse=True)
        self._re = re.compile("|".join(re.escape(k) for k in keys))

    # ----------------------------------------------------------------- api
    def html(self, key: str) -> str:
        """`<tg-emoji …>⭐️</tg-emoji>` (or the plain fallback when disabled)."""
        key = ALIASES.get(key, key)
        ch = self.chars.get(key, "•")
        eid = self.ids.get(key)
        if not self.enabled or not eid:
            return ch
        return f'<tg-emoji emoji-id="{eid}">{ch}</tg-emoji>'

    def icon(self, key: str) -> str | None:
        """custom_emoji_id for `icon_custom_emoji_id` (None when unavailable)."""
        if not self.enabled:
            return None
        return self.ids.get(ALIASES.get(key, key))

    @staticmethod
    def infer_style(data: str) -> str:
        """Colour for a button that has no explicit style yet."""
        if not data:
            return "primary"
        for token, style in STYLE_MAP:
            if data.startswith(token):
                return style
        return "primary"

    def strip_plain(self, text: str) -> str:
        """Remove leftover plain emoji (premium ones are already tagged)."""
        if not self.enabled or not text:
            return text
        parts = re.split(r"(<tg-emoji\b.*?</tg-emoji>)", text, flags=re.S)
        out = []
        for part in parts:
            if part.startswith("<tg-emoji"):
                out.append(part)
            else:
                out.append(PLAIN_EMOJI_RE.sub("", part))
        cleaned = re.sub(r"[ \t]{2,}", " ", "".join(out))
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
        return cleaned.strip() or text

    def premiumize(self, text: str) -> str:
        """Replace every known plain emoji in *text* with its premium version."""
        if not self.enabled or not text:
            return text
        # never touch text that already contains premium markup
        parts = re.split(r"(<tg-emoji\b.*?</tg-emoji>)", text, flags=re.S)
        out = []
        for part in parts:
            if part.startswith("<tg-emoji"):
                out.append(part)
            else:
                out.append(self._re.sub(lambda m: self._wrap(m.group(0)), part))
        text = "".join(out)
        if self.strip:
            text = self.strip_plain(text)
        return text

    def _wrap(self, ch: str) -> str:
        eid = self._map.get(ch)
        return f'<tg-emoji emoji-id="{eid}">{ch}</tg-emoji>' if eid else ch

    def markup(self, markup: dict[str, Any] | None) -> dict[str, Any] | None:
        """Move a leading emoji from button captions into `icon_custom_emoji_id`.

        Telegram renders button icons as premium emoji, but *not* `<tg-emoji>` tags
        inside the caption — so the emoji has to be lifted out of the text.
        """
        if not self.enabled or not markup:
            return markup
        rows = markup.get("inline_keyboard")
        if not rows:
            return markup
        for row in rows:
            for button in row:
                text = button.get("text") or ""
                stripped, icon_key = self._split_leading_emoji(text)
                if icon_key and "icon_custom_emoji_id" not in button:
                    eid = self.icon(icon_key)
                    if eid:
                        button["icon_custom_emoji_id"] = eid
                        button["text"] = stripped or text
                else:
                    button["text"] = text.replace("<tg-emoji", "").strip()
                if "icon_custom_emoji_id" not in button:
                    inferred = self.icon(self.infer_icon(button.get("callback_data") or ""))
                    if inferred:
                        button["icon_custom_emoji_id"] = inferred
                if not button.get("style") and not button.get("url"):
                    button["style"] = self.infer_style(button.get("callback_data") or "")
        return markup

    @staticmethod
    def infer_icon(data: str) -> str:
        """Best premium emoji for a callback payload (used when the caption has none)."""
        if not data:
            return "sparkle"
        for token, key in BUTTON_ICONS:
            if data == token:
                return key
        for token, key in BUTTON_ICONS:
            if len(token) > 1 and data.startswith(token):
                return key
        return "sparkle"

    def _split_leading_emoji(self, text: str) -> tuple[str, str | None]:
        stripped = text.lstrip()
        for ch, eid in sorted(self._map.items(), key=lambda kv: len(kv[0]), reverse=True):
            if stripped.startswith(ch):
                for key, e in self.ids.items():
                    if e == eid and stripped.startswith(self.chars.get(key, "")):
                        return stripped[len(self.chars.get(key, ch)):].strip(), key
                return stripped[len(ch):].strip(), None
        return text, None

    def catalog(self) -> list[dict[str, str]]:
        return [
            {"key": k, "emoji": self.chars[k], "id": self.ids[k], "html": self.html(k)}
            for k in sorted(self.ids)
            if k in self.chars
        ]


# module-level default (configured at startup; tests can swap it)
_default = EmojiSet()


def configure(enabled: bool = True, overrides: dict[str, str] | None = None,
              strip: bool = True) -> EmojiSet:
    global _default
    _default = EmojiSet(enabled, overrides, strip)
    log.info("premium emoji: %s (%d ids)", "on" if enabled else "off", len(_default.ids))
    return _default


def current() -> EmojiSet:
    return _default


def parse_overrides(raw: str | dict | None) -> dict[str, str]:
    if isinstance(raw, dict):
        return raw
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, TypeError):
        log.warning("emoji overrides are not valid JSON")
        return {}


def extract_custom_emoji(message: dict[str, Any]) -> list[str]:
    """IDs of premium emoji the admin sent (works for text and captions)."""
    found: list[str] = []
    for field in ("entities", "caption_entities"):
        for ent in message.get(field) or []:
            if ent.get("type") == "custom_emoji" and ent.get("custom_emoji_id"):
                found.append(str(ent["custom_emoji_id"]))
    return found


def html_escape(text: Any) -> str:
    return html.escape(str(text))
