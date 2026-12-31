"""DigitalXSh bot — SQLite storage layer (no ORM, stdlib only)."""
from __future__ import annotations

import json
import os
import random
import secrets
import sqlite3
import string
import time
from typing import Any, Iterable

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);

CREATE TABLE IF NOT EXISTS users (
  user_id     INTEGER PRIMARY KEY,
  username    TEXT,
  first_name  TEXT,
  lang        TEXT DEFAULT 'fa',
  blocked     INTEGER DEFAULT 0,
  referrer    INTEGER,
  wallet      INTEGER DEFAULT 0,
  spend       INTEGER DEFAULT 0,
  orders_count INTEGER DEFAULT 0,
  state       TEXT,
  payload     TEXT,
  created_at  TEXT,
  last_seen   TEXT
);

CREATE TABLE IF NOT EXISTS categories (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  slug     TEXT UNIQUE,
  emoji    TEXT DEFAULT '📁',
  title_fa TEXT NOT NULL,
  title_en TEXT,
  sort     INTEGER DEFAULT 100,
  active   INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS products (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  category_id INTEGER,
  emoji       TEXT DEFAULT '🛍',
  title_fa    TEXT NOT NULL,
  title_en    TEXT,
  desc_fa     TEXT,
  desc_en     TEXT,
  price_toman INTEGER DEFAULT 0,
  price_stars INTEGER DEFAULT 0,
  stock       INTEGER DEFAULT 999,
  delivery_fa TEXT,
  delivery_en TEXT,
  active      INTEGER DEFAULT 1,
  sort        INTEGER DEFAULT 100,
  price_mode  TEXT DEFAULT 'fixed',
  price_value REAL DEFAULT 0,
  created_at  TEXT
);

CREATE TABLE IF NOT EXISTS order_events (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id   INTEGER NOT NULL,
  status     TEXT,
  note       TEXT,
  by_user    INTEGER,
  created_at TEXT
);

CREATE TABLE IF NOT EXISTS web_codes (
  code       TEXT PRIMARY KEY,
  user_id    INTEGER NOT NULL,
  expires_at INTEGER NOT NULL,
  used       INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS payments (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id     INTEGER NOT NULL,
  provider     TEXT DEFAULT 'aban',
  payment_id   TEXT UNIQUE,
  amount       INTEGER DEFAULT 0,
  payable      INTEGER DEFAULT 0,
  status       TEXT DEFAULT 'pending',
  payload      TEXT,
  created_at   TEXT,
  verified_at  TEXT
);

CREATE TABLE IF NOT EXISTS web_accounts (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  email       TEXT UNIQUE,
  pass_hash   TEXT,
  salt        TEXT,
  name        TEXT,
  telegram_id INTEGER,
  created_at  TEXT,
  last_login  TEXT
);

CREATE TABLE IF NOT EXISTS web_sessions (
  token      TEXT PRIMARY KEY,
  account_id INTEGER NOT NULL,
  created_at TEXT,
  expires_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS favorites (
  user_id    INTEGER NOT NULL,
  product_id INTEGER NOT NULL,
  created_at TEXT,
  PRIMARY KEY (user_id, product_id)
);

CREATE TABLE IF NOT EXISTS product_alerts (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id    INTEGER NOT NULL,
  product_id INTEGER NOT NULL,
  price      INTEGER DEFAULT 0,
  created_at TEXT,
  notified   INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS price_alerts (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id      INTEGER NOT NULL,
  target_toman INTEGER NOT NULL,
  direction    TEXT DEFAULT 'below',
  asset        TEXT DEFAULT 'ton',
  created_at   TEXT,
  notified     INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS orders (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  code        TEXT UNIQUE,
  user_id     INTEGER NOT NULL,
  product_id  INTEGER,
  title       TEXT,
  qty         INTEGER DEFAULT 1,
  amount      INTEGER DEFAULT 0,
  stars       INTEGER DEFAULT 0,
  coupon      TEXT,
  discount    INTEGER DEFAULT 0,
  total       INTEGER DEFAULT 0,
  method      TEXT DEFAULT 'card',
  status      TEXT DEFAULT 'pending',
  payment_ref TEXT,
  receipt     TEXT,
  note        TEXT,
  admin_id    INTEGER,
  gift        INTEGER DEFAULT 0,
  recipient   TEXT,
  buyer_username TEXT,
  source      TEXT DEFAULT 'bot',
  account_id  INTEGER DEFAULT 0,
  created_at  TEXT,
  updated_at  TEXT
);

CREATE TABLE IF NOT EXISTS coupons (
  code      TEXT PRIMARY KEY,
  percent   INTEGER DEFAULT 10,
  max_uses  INTEGER DEFAULT 0,
  used      INTEGER DEFAULT 0,
  active    INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS tickets (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id    INTEGER NOT NULL,
  status     TEXT DEFAULT 'open',
  created_at TEXT
);

CREATE TABLE IF NOT EXISTS ticket_messages (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  ticket_id  INTEGER NOT NULL,
  admin_id   INTEGER,
  body       TEXT,
  created_at TEXT
);

CREATE TABLE IF NOT EXISTS logs (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id    INTEGER,
  action     TEXT,
  meta       TEXT,
  created_at TEXT
);

CREATE TABLE IF NOT EXISTS gift_cards (
  code       TEXT PRIMARY KEY,
  amount     INTEGER NOT NULL,
  created_by INTEGER,
  used_by    INTEGER,
  created_at TEXT,
  used_at    TEXT
);

CREATE TABLE IF NOT EXISTS survey (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id   INTEGER UNIQUE,
  user_id    INTEGER NOT NULL,
  score      INTEGER DEFAULT 5,
  comment    TEXT,
  created_at TEXT
);

CREATE TABLE IF NOT EXISTS audit (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  admin_id   INTEGER,
  action     TEXT,
  detail     TEXT,
  created_at TEXT
);

CREATE TABLE IF NOT EXISTS subs (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id     INTEGER NOT NULL,
  order_id    INTEGER DEFAULT 0,
  product_id  INTEGER DEFAULT 0,
  target      TEXT DEFAULT '',
  seats       INTEGER DEFAULT 1,
  expires_at  TEXT,
  status      TEXT DEFAULT 'active',
  reminded_at TEXT,
  created_at  TEXT
);

CREATE TABLE IF NOT EXISTS broadcasts (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  admin_id   INTEGER,
  body       TEXT,
  sent       INTEGER DEFAULT 0,
  failed     INTEGER DEFAULT 0,
  created_at TEXT
);
"""

DEFAULT_SETTINGS = {
    "panel_bot_name": "DigitalXSh",
    "support_id": "",
    "channel_id": "",
    "force_join": "0",
    "card_number": "",
    "card_holder": "",
    "ton_address": "",
    "ton_rate": "7.0",
    "usdt_trc20": "",
    "wallet_reward_percent": "5",
    "welcome_text": "",
    "rules_text": "",
    "min_topup": "50000",
    # ── v1.4.0 ── live pricing
    "rate_ttl": "300",
    "rates_json": "{}",
    "rate_usd_toman": "0",
    "rate_ton_usd": "0",
    "rate_updated_at": "0",
    "rate_source": "",
    "rate_error": "",
    "usd_toman_manual": "0",
    "stars_usd": "0.0175",
    "stars_markup_percent": "12",
    "ton_markup_percent": "3",
    # ── v1.4.0 ── payments / emoji / extras
    "stars_pay_enabled": "0",
    "emoji_premium": "1",
    "emoji_overrides": "{}",
    "emoji_strip_plain": "1",
    # ── v1.7.0 ── AbanGateway auto-verify gateway + membership + catalog
    "aban_enabled": "0",
    "aban_api_key": "",
    "aban_webhook_secret": "",
    "aban_callback_url": "",
    "aban_return_to_bot": "1",
    "aban_show_card": "1",
    "aban_min_toman": "1000",
    "aban_expiry_min": "30",
    "channel_link": "",
    "force_join_cache": "120",
    "force_join_broken": "0",
    "order_ttl_min": "45",
    "auto_backup_hours": "0",
    "track_enabled": "1",
    "alerts_enabled": "1",
    "effect_enabled": "1",
    # ── v1.5.0 ── orders / reports / site
    "report_chat_id": "",
    "gift_enabled": "1",
    "maintenance": "0",
    "maintenance_text": "",
    "low_stock_threshold": "3",
    "welcome_bonus": "0",
    "site_secret": "",
    "site_url": "",
    "search_enabled": "1",
    "web_login_ttl": "600",
    "quick_amounts": "50000,100000,200000,500000",
    "admin_ping_on_order": "1",
    # ── v1.7.0 ── 30 امکانات اختصاصی (هر کدام قابل خاموش/روشن شدن)
    "feat_qty_tiers": "1",
    "feat_golden_hour": "1",
    "feat_first_order": "1",
    "feat_cashback": "1",
    "feat_wallet_bonus": "1",
    "feat_coupon_bulk": "1",
    "feat_gift_cards": "1",
    "feat_gift_purchase": "1",
    "feat_referral_pro": "1",
    "feat_order_track": "1",
    "feat_status_push": "1",
    "feat_resend_delivery": "1",
    "feat_refund_request": "1",
    "feat_split_delivery": "1",
    "feat_priority_queue": "1",
    "feat_tickets": "1",
    "feat_survey": "1",
    "feat_stock_alert": "1",
    "feat_daily_digest": "1",
    "feat_rate_limit": "1",
    "feat_audit_log": "1",
    "feat_fraud_guard": "1",
    "feat_backup_restore": "1",
    "feat_quick_buy": "1",
    "feat_search": "1",
    "feat_member_guard": "1",
    # feature tuning
    "qty_tier_rules": "3:2,5:4,10:7",
    "golden_hour": "22-23",
    "golden_hour_pct": "5",
    "first_order_pct": "5",
    "cashback_pct": "2",
    "wallet_bonus_rules": "500000:3,1000000:6",
    "fraud_daily_limit": "20",
    "rate_limit_per_min": "40",
    "digest_hour": "9",
    "digest_last": "0",
    "member_remind_days": "3",
    "member_check_last": "0",
}

SEED_CATEGORIES = [
    ("premium", "💎", "تلگرام پریمیوم", "Telegram Premium", 10),
    ("stars", "⭐", "استارز تلگرام", "Telegram Stars", 20),
    ("gram", "🎁", "گرام و هدیه", "Gram & Gifts", 30),
]

# (cat, emoji, fa, en, desc_fa, desc_en, price_toman, price_stars, stock, delivery_fa, delivery_en,
#  price_mode, price_value)  →  price_mode "stars"/"ton" = live pricing from the rates API
SEED_PRODUCTS = [
    ("premium", "💎", "پریمیوم ۳ ماهه", "Premium 3 months", "فعال‌سازی روی اکانت خودتان، بدون نیاز به رمز و کد.",
     "Activated on your account, no password needed.", 3800000, 950, 50, "۱ تا ۵ دقیقه", "1–5 minutes",
     "fixed", 0),
    ("premium", "👑", "پریمیوم ۶ ماهه", "Premium 6 months", "بهترین ارزش — ۶ ماه پریمیوم با تحویل فوری.",
     "Best value — 6 months with instant delivery.", 4950000, 1250, 50, "۱ تا ۵ دقیقه", "1–5 minutes",
     "fixed", 0),
    ("premium", "🏆", "پریمیوم ۱۲ ماهه", "Premium 12 months", "یک سال کامل پریمیوم با بیشترین تخفیف.",
     "A full year of Premium at the biggest discount.", 9000000, 2200, 30, "۱ تا ۵ دقیقه", "1–5 minutes",
     "fixed", 0),
    ("stars", "⭐", "۱۰۰ استارز", "100 Stars", "قیمت بر اساس نرخ لحظه‌ای استارز محاسبه می‌شود.",
     "Price is computed from the live Stars rate.", 200000, 55, 200, "زیر ۱ دقیقه", "under 1 minute",
     "stars", 100),
    ("stars", "🌟", "۲۰۰ استارز", "200 Stars", "اقتصادی‌ترین بسته استارز با نرخ زنده.",
     "The most economical Stars pack, live priced.", 400000, 105, 200, "زیر ۱ دقیقه", "under 1 minute",
     "stars", 200),
    ("stars", "✨", "۵۰۰ استارز", "500 Stars", "بسته حرفه‌ای استارز برای هدیه‌های سنگین.",
     "Pro Stars pack for bigger gifts.", 1000000, 255, 100, "زیر ۱ دقیقه", "under 1 minute",
     "stars", 500),
    ("gram", "🎁", "هدیه گرام", "Gram gift", "قیمت بر اساس نرخ لحظه‌ای گرام — بدون قیمت دستی.",
     "Priced live from the Gram rate — never hand-typed.", 0, 0, 999, "۵ تا ۳۰ دقیقه", "5–30 minutes",
     "ton", 2.5),
    ("gram", "💎", "گرام ۵ عددی", "5 Gram", "بسته گرام با محاسبه لحظه‌ای نرخ TON.",
     "Gram pack priced from the live TON rate.", 0, 0, 200, "۵ تا ۳۰ دقیقه", "5–30 minutes",
     "ton", 5.0),
    ("members", "🚀", "بوست کانال (هر عدد)", "Channel boost (each)", "بوست قانونی و ماندگار برای بالا بردن سطح کانال — هر عدد جدا.",
     "Legit, lasting boosts to level up your channel — priced per unit.", 9500, 0, 999,
     "۱۰ دقیقه تا ۲۴ ساعت", "10 min – 24h", "fixed", 0),
]


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class Store:
    def __init__(self, path: str):
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        self.path = path
        self.conn = sqlite3.connect(path, check_same_thread=False, timeout=10)
        self.conn.row_factory = sqlite3.Row
        self._tune()
        self.conn.executescript(SCHEMA)
        self._migrate()
        self.seed()

    def _tune(self) -> None:
        """v2.1.0 — جلوگیری از «database is locked» وقتی ربات، پنل و سایت هم‌زمان می‌نویسند."""
        for pragma in (
            "PRAGMA journal_mode=WAL",
            "PRAGMA synchronous=NORMAL",
            "PRAGMA busy_timeout=8000",
            "PRAGMA temp_store=MEMORY",
        ):
            try:
                self.conn.execute(pragma)
            except sqlite3.DatabaseError:
                continue  # برخی فایل‌سیستم‌ها WAL را پشتیبانی نمی‌کنند

    def quick_check(self) -> dict[str, Any]:
        """PRAGMA quick_check با سقف زمانی کوتاه؛ برای صفحهٔ عیب‌یابی."""
        try:
            row = self.conn.execute("PRAGMA quick_check(1)").fetchone()
            result = (row[0] if row else "") or ""
            return {"ok": result.lower() == "ok", "detail": result or "—"}
        except sqlite3.DatabaseError as exc:
            return {"ok": False, "detail": f"{type(exc).__name__}: {exc}"}

    # ------------------------------------------------------------------ basics
    def _migrate(self) -> None:
        cols = {r["name"] for r in self.q("PRAGMA table_info(products)")}
        for name, decl in (("delivery_fa", "TEXT"), ("delivery_en", "TEXT"), ("emoji", "TEXT DEFAULT '🛍'"),
                           ("price_mode", "TEXT DEFAULT 'fixed'"), ("price_value", "REAL DEFAULT 0"),
                           ("requires_target", "INTEGER DEFAULT 0"),
                           ("target_kind", "TEXT DEFAULT ''")):
            if name not in cols:
                self.conn.execute(f"ALTER TABLE products ADD COLUMN {name} {decl}")
        ocols = {r["name"] for r in self.q("PRAGMA table_info(orders)")}
        for name, decl in (("gift", "INTEGER DEFAULT 0"), ("recipient", "TEXT"),
                           ("buyer_username", "TEXT"), ("source", "TEXT DEFAULT 'bot'"),
                           ("account_id", "INTEGER DEFAULT 0"), ("target", "TEXT DEFAULT ''"),
                           ("priority", "INTEGER DEFAULT 0"), ("parts", "INTEGER DEFAULT 1"),
                           ("parts_done", "INTEGER DEFAULT 0")):
            if name not in ocols:
                self.conn.execute(f"ALTER TABLE orders ADD COLUMN {name} {decl}")
        self.conn.execute("DELETE FROM settings WHERE key LIKE 'pexn_%'")
        # v2.0.0 — وفاداری و لیست‌ها (انتظار/سیاه/علاقه‌مندی) حذف شدند
        for gone in ("feat_loyalty", "feat_waitlist", "feat_blacklist", "feat_wishlist",
                     "loyalty_enabled"):
            self.conn.execute("DELETE FROM settings WHERE key=?", (gone,))
        self.conn.execute("DROP TABLE IF EXISTS waitlist")  # نصب‌های v1.6
        self.conn.commit()

    def q(self, sql: str, params: Iterable[Any] = ()) -> list[sqlite3.Row]:
        cur = self.conn.execute(sql, tuple(params))
        rows = cur.fetchall()
        return rows

    def one(self, sql: str, params: Iterable[Any] = ()) -> sqlite3.Row | None:
        rows = self.q(sql, params)
        return rows[0] if rows else None

    def x(self, sql: str, params: Iterable[Any] = ()) -> int:
        last: Exception | None = None
        for attempt in range(3):
            try:
                cur = self.conn.execute(sql, tuple(params))
                self.conn.commit()
                return cur.lastrowid or cur.rowcount
            except sqlite3.OperationalError as exc:  # «database is locked/busy»
                last = exc
                if "lock" not in str(exc).lower() and "busy" not in str(exc).lower():
                    raise
                time.sleep(0.15 * (attempt + 1))
                try:
                    self.conn.rollback()
                except sqlite3.Error:
                    pass
        raise last if last else sqlite3.OperationalError("write failed")

    # --------------------------------------------------------------- settings
    def setting(self, key: str, default: str = "") -> str:
        row = self.one("SELECT value FROM settings WHERE key=?", (key,))
        if row is None:
            return DEFAULT_SETTINGS.get(key, default)
        return row["value"]

    def set_setting(self, key: str, value: Any) -> None:
        self.x("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
               (key, str(value)))

    def set_settings(self, values: dict[str, Any]) -> None:
        """Write many settings in one transaction."""
        self.conn.executemany(
            "INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            [(k, str(v)) for k, v in values.items()],
        )
        self.conn.commit()

    # ────────────────────────────────────── v1.5.0: events, favorites, web codes
    def add_event(self, order_id: int, status: str, note: str = "", by_user: int | None = None) -> int:
        return self.x(
            "INSERT INTO order_events(order_id,status,note,by_user,created_at) VALUES(?,?,?,?,?)",
            (order_id, status, note, by_user, now()),
        )

    def events(self, order_id: int) -> list[sqlite3.Row]:
        return self.q("SELECT * FROM order_events WHERE order_id=? ORDER BY id", (order_id,))

    def add_favorite(self, user_id: int, product_id: int) -> None:
        self.x("INSERT OR IGNORE INTO favorites(user_id,product_id,created_at) VALUES(?,?,?)",
               (user_id, product_id, now()))

    def del_favorite(self, user_id: int, product_id: int) -> None:
        self.x("DELETE FROM favorites WHERE user_id=? AND product_id=?", (user_id, product_id))

    def is_favorite(self, user_id: int, product_id: int) -> bool:
        return self.one("SELECT 1 FROM favorites WHERE user_id=? AND product_id=?",
                        (user_id, product_id)) is not None

    def favorites(self, user_id: int) -> list[sqlite3.Row]:
        return self.q(
            "SELECT p.* FROM favorites f JOIN products p ON p.id=f.product_id "
            "WHERE f.user_id=? ORDER BY f.created_at DESC", (user_id,))

    def issue_web_code(self, user_id: int, ttl: int = 600) -> str:
        code = "".join(random.choice(string.digits) for _ in range(6))
        self.x("DELETE FROM web_codes WHERE user_id=? OR expires_at<?",
               (user_id, int(time.time())))
        self.x("INSERT INTO web_codes(code,user_id,expires_at,used) VALUES(?,?,?,0)",
               (code, user_id, int(time.time()) + ttl))
        return code

    def consume_web_code(self, code: str) -> int | None:
        row = self.one("SELECT * FROM web_codes WHERE code=? AND used=0", (str(code).strip(),))
        if not row or int(row["expires_at"]) < int(time.time()):
            return None
        self.x("UPDATE web_codes SET used=1 WHERE code=?", (row["code"],))
        return int(row["user_id"])

    # ─────────────────────────────────────────────── v1.6.0 PAYEXA payments
    def add_payment(self, order_id: int, payment_id: str, amount: int, payable: int = 0,
                    payload: dict[str, Any] | str = "", provider: str = "aban") -> int:
        raw = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
        return self.x(
            """INSERT INTO payments(order_id,provider,payment_id,amount,payable,status,payload,created_at)
               VALUES(?,?,?,?,?,?,?,?)
               ON CONFLICT(payment_id) DO UPDATE SET
                 amount=excluded.amount, payable=excluded.payable,
                 payload=excluded.payload, order_id=excluded.order_id""",
            (order_id, provider, payment_id, int(amount), int(payable or 0), "pending", raw, now()),
        )

    def payment(self, payment_id: str) -> sqlite3.Row | None:
        return self.one("SELECT * FROM payments WHERE payment_id=?", (payment_id,))

    def payment_for_order(self, order_id: int) -> sqlite3.Row | None:
        return self.one("SELECT * FROM payments WHERE order_id=? ORDER BY id DESC LIMIT 1", (order_id,))

    def payments(self, limit: int = 40) -> list[sqlite3.Row]:
        return self.q("SELECT * FROM payments ORDER BY id DESC LIMIT ?", (limit,))

    def set_payment_status(self, payment_id: str, status: str, payable: int | None = None) -> None:
        if payable is None:
            self.x("UPDATE payments SET status=?, verified_at=? WHERE payment_id=?",
                   (status, now(), payment_id))
        else:
            self.x("UPDATE payments SET status=?, payable=?, verified_at=? WHERE payment_id=?",
                   (status, int(payable), now(), payment_id))

    def payment_stats(self) -> dict[str, Any]:
        rows = self.q("SELECT status, COUNT(*) c, COALESCE(SUM(amount),0) s FROM payments GROUP BY status")
        out = {r["status"]: {"count": r["c"], "amount": r["s"]} for r in rows}
        out["all"] = sum(v["count"] for v in out.values()) if out else 0
        return out

    def order_by_code(self, code: str) -> sqlite3.Row | None:
        return self.one("SELECT * FROM orders WHERE code=? COLLATE NOCASE", ((code or "").strip(),))

    def stale_pending_orders(self, minutes: int) -> list[sqlite3.Row]:
        cutoff = time.strftime("%Y-%m-%dT%H:%M", time.gmtime(time.time() - max(5, minutes) * 60))
        return self.q(
            """SELECT * FROM orders WHERE status='pending' AND COALESCE(created_at,'') <> ''
               AND created_at < ? ORDER BY id LIMIT 50""", (cutoff,))

    # ─────────────────────────────────────────────── v1.5.0 website accounts
    def web_account(self, account_id: int) -> sqlite3.Row | None:
        return self.one("SELECT * FROM web_accounts WHERE id=?", (account_id,))

    def web_account_by_email(self, email: str) -> sqlite3.Row | None:
        return self.one("SELECT * FROM web_accounts WHERE email=? COLLATE NOCASE",
                        ((email or "").strip().lower(),))

    def web_account_by_tg(self, telegram_id: int) -> sqlite3.Row | None:
        return self.one("SELECT * FROM web_accounts WHERE telegram_id=?", (telegram_id,))

    def create_web_account(self, email: str, pass_hash: str, salt: str, name: str = "",
                           telegram_id: int | None = None) -> int:
        return self.x(
            """INSERT INTO web_accounts(email,pass_hash,salt,name,telegram_id,created_at)
               VALUES(?,?,?,?,?,?)""",
            ((email or "").strip().lower(), pass_hash, salt, (name or "")[:60], telegram_id, now()),
        )

    def update_web_account(self, account_id: int, **fields: Any) -> None:
        allowed = {"email", "pass_hash", "salt", "name", "telegram_id"}
        sets = {k: v for k, v in fields.items() if k in allowed}
        if not sets:
            return
        sql = "UPDATE web_accounts SET " + ", ".join(f"{k}=?" for k in sets) + " WHERE id=?"
        self.x(sql, (*sets.values(), account_id))

    def touch_web_login(self, account_id: int) -> None:
        self.x("UPDATE web_accounts SET last_login=? WHERE id=?", (now(), account_id))

    def create_web_session(self, account_id: int, ttl: int = 2592000) -> str:
        token = secrets.token_urlsafe(32)
        self.x("DELETE FROM web_sessions WHERE expires_at < ?", (int(time.time()),))
        self.x("INSERT INTO web_sessions(token,account_id,created_at,expires_at) VALUES(?,?,?,?)",
               (token, account_id, now(), int(time.time()) + max(60, ttl)))
        return token

    def web_session(self, token: str) -> sqlite3.Row | None:
        if not token:
            return None
        row = self.one("SELECT * FROM web_sessions WHERE token=?", (token,))
        if not row or int(row["expires_at"] or 0) < int(time.time()):
            return None
        return row

    def delete_web_session(self, token: str) -> None:
        self.x("DELETE FROM web_sessions WHERE token=?", (token,))

    def web_accounts(self, limit: int = 50) -> list[sqlite3.Row]:
        return self.q("SELECT * FROM web_accounts ORDER BY id DESC LIMIT ?", (limit,))

    def web_count(self) -> int:
        return int(self.one("SELECT COUNT(*) c FROM web_accounts")["c"])

    def find_user(self, query: str) -> sqlite3.Row | None:
        q = str(query or "").strip().lstrip("@")
        if not q:
            return None
        if q.isdigit():
            row = self.user(int(q))
            if row:
                return row
        return self.one("SELECT * FROM users WHERE username=? COLLATE NOCASE", (q,))

    def user_orders(self, user_id: int, limit: int = 5) -> list[sqlite3.Row]:
        return self.orders(user_id=user_id, limit=limit)

    def low_stock(self, threshold: int = 3) -> list[sqlite3.Row]:
        return self.q("SELECT * FROM products WHERE active=1 AND stock<=? ORDER BY stock", (threshold,))

    def adjust_wallet(self, user_id: int, delta: int) -> int:
        self.x("UPDATE users SET wallet=MAX(0, wallet+?) WHERE user_id=?", (int(delta), user_id))
        row = self.user(user_id)
        return int(row["wallet"]) if row else 0

    def search_products(self, term: str, limit: int = 8) -> list[sqlite3.Row]:
        like = f"%{str(term or '').strip()}%"
        return self.q(
            "SELECT * FROM products WHERE active=1 AND (title_fa LIKE ? OR title_en LIKE ? "
            "OR desc_fa LIKE ? OR desc_en LIKE ?) ORDER BY sort LIMIT ?",
            (like, like, like, like, limit),
        )

    def set_order_status_many(self, oids: list[int], status: str, admin_id: int | None = None) -> int:
        n = 0
        for oid in oids:
            if self.set_order_status(oid, status, admin_id):
                n += 1
        return n

    # ---------------------------------------------------------- price alerts
    def add_alert(self, user_id: int, target_toman: int, direction: str = "below",
                  asset: str = "ton") -> int:
        return self.x(
            "INSERT INTO price_alerts(user_id,target_toman,direction,asset,created_at) VALUES(?,?,?,?,?)",
            (user_id, target_toman, direction, asset, now()),
        )

    def alerts(self, only_active: bool = True) -> list[sqlite3.Row]:
        sql = "SELECT * FROM price_alerts"
        if only_active:
            sql += " WHERE notified=0"
        return self.q(sql + " ORDER BY id DESC LIMIT 500")

    def user_alerts(self, user_id: int) -> list[sqlite3.Row]:
        return self.q("SELECT * FROM price_alerts WHERE user_id=? AND notified=0 ORDER BY id DESC",
                      (user_id,))

    def mark_alert(self, alert_id: int) -> None:
        self.x("UPDATE price_alerts SET notified=1 WHERE id=?", (alert_id,))

    def del_alerts(self, user_id: int) -> None:
        self.x("UPDATE price_alerts SET notified=1 WHERE user_id=? AND notified=0", (user_id,))

    # -------------------------------------------------------- leaderboard
    def top_inviters(self, limit: int = 5) -> list[sqlite3.Row]:
        return self.q(
            "SELECT referrer AS id, COUNT(*) AS invites FROM users "
            "WHERE referrer IS NOT NULL GROUP BY referrer ORDER BY invites DESC LIMIT ?",
            (limit,),
        )

    def track_order(self, code: str) -> sqlite3.Row | None:
        return self.one("SELECT * FROM orders WHERE code=? COLLATE NOCASE", (code.strip(),))

    def all_settings(self) -> dict[str, str]:
        data = dict(DEFAULT_SETTINGS)
        try:  # v2.0.0 — ۱۰۰ امکان تازه همیشه در فهرست تنظیمات دیده می‌شوند
            from . import features100

            data.update(features100.default_settings())
        except Exception:  # noqa: BLE001
            pass
        for row in self.q("SELECT key,value FROM settings"):
            data[row["key"]] = row["value"]
        return data

    # ----------------------------------------------------------------- resets
    def seed(self) -> None:
        if not self.q("SELECT 1 FROM categories LIMIT 1"):
            for slug, emoji, fa, en, sort in SEED_CATEGORIES:
                self.x("INSERT OR IGNORE INTO categories(slug,emoji,title_fa,title_en,sort) VALUES(?,?,?,?,?)",
                       (slug, emoji, fa, en, sort))
        if not self.q("SELECT 1 FROM products LIMIT 1"):
            cats = {r["slug"]: r["id"] for r in self.q("SELECT id,slug FROM categories")}
            for row in SEED_PRODUCTS:
                (cat, emoji, fa, en, dfa, den, price, stars, stock, d1, d2,
                 mode, value) = row
                self.x(
                    """INSERT INTO products(category_id,emoji,title_fa,title_en,desc_fa,desc_en,
                       price_toman,price_stars,stock,delivery_fa,delivery_en,price_mode,price_value,created_at)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (cats.get(cat), emoji, fa, en, dfa, den, price, stars, stock, d1, d2,
                     mode, value, now()),
                )
        # v1.6.0 — member / Gram-card catalog is added to fresh *and* upgraded DBs
        self.ensure_catalog()

    # ------------------------------------------------- v1.6.0 catalog extras
    def ensure_catalog(self) -> dict[str, int]:
        """کاتالوگ «ممبر و بوست» — idempotent و سازگار با نصب‌های قبلی (v2.0.0)."""
        added = {"categories": 0, "products": 0}
        for slug, emoji, fa, en, sort in (
            ("members", "👥", "ممبر و بوست", "Members & Boosts", 15),
            ("gramcard", "💳", "کارت گرام", "Gram card", 16),
        ):
            row = self.one("SELECT * FROM categories WHERE slug=?", (slug,))
            if not row:
                self.x("INSERT OR IGNORE INTO categories(slug,emoji,title_fa,title_en,sort) VALUES(?,?,?,?,?)",
                       (slug, emoji, fa, en, sort))
                added["categories"] += 1
            elif slug == "members" and (row["title_fa"] or "") != fa:
                self.x("UPDATE categories SET title_fa=?, title_en=?, emoji=? WHERE id=?",
                       (fa, en, emoji, row["id"]))
        cats = {r["slug"]: r["id"] for r in self.q("SELECT id,slug FROM categories")}

        # (cat, emoji, title_fa, title_en, desc_fa, desc_en, price, stock, target_kind, delivery_fa, delivery_en)
        catalog = [
            ("members", "👥", "ممبر ۳ ماهه بدون ریزش", "3-month no-drop members",
             "ممبر واقعی و فعال برای کانال شما — هر عدد فقط ۲۰۰ تومان، ماندگاری ۳ ماه با تضمین بدون ریزش.",
             "Real, active members for your channel — only 200 Toman each, 3 months without drops.",
             200, 5000, "channel",
             "آیدی یا لینک کانال شما ثبت شده و ممبریج در بازهٔ کاری انجام می‌شود.",
             "Your channel id/link was recorded; members are added in business hours."),
            ("members", "🗣", "ممبر گروه (۳ ماهه)", "Group members (3 months)",
             "عضو واقعی برای گروه/سوپرگروه شما — هر عدد ۲۰۰ تومان، تحویل تدریجی و بدون ریزش.",
             "Real members for your group — 200 Toman each, gradual delivery, no drops.",
             200, 5000, "group",
             "لینک گروه یا آیدی عددی (‎-100…) را بفرستید؛ ربات باید در گروه ادمین باشد.",
             "Send the group link or numeric id (-100…); the bot must be an admin there."),
            ("members", "🚀", "بوست کانال (هر عدد)", "Channel boost (each)",
             "بوست قانونی و ماندگار برای بالا بردن سطح کانال — هر عدد ۹٬۵۰۰ تومان.",
             "Legit lasting boosts to level up your channel — 9,500 Toman per unit.",
             9500, 999, "boost",
             "بوست از حساب‌های واقعی ارسال می‌شود؛ سطح کانال تا ۲۴ ساعت بالا می‌رود.",
             "Boosts come from real accounts; the channel level rises within 24h."),
            ("gramcard", "💳", "کارت گرام", "Gram card",
             "کارت گرام فعال با موجودی — هر اکانت ۳۷٬۰۰۰ تومان. تحویل همراه با راهنمای استفاده و پشتیبانی.",
             "Active Gram card — 37,000 Toman per account, delivered with a short guide.",
             37000, 200, "",
             "بعد از پرداخت، اکانت/کارت گرام همراه راهنمای اتصال برای شما ارسال می‌شود.",
             "After payment the Gram card details and a short guide are sent to you."),
        ]
        for (cat_slug, emoji, title_fa, title_en, dfa, den, price, stock, kind,
             delivery_fa, delivery_en) in catalog:
            existing = self.one("SELECT * FROM products WHERE title_fa=?", (title_fa,))
            if existing:
                fixes: dict = {}
                if int(existing["price_toman"] or 0) != price:
                    fixes["price_toman"] = price
                if int(existing["requires_target"] or 0) != 1:
                    fixes["requires_target"] = 1 if kind else 0
                if (existing["target_kind"] or "") != kind:
                    fixes["target_kind"] = kind
                if cats.get(cat_slug) and existing["category_id"] != cats[cat_slug]:
                    fixes["category_id"] = cats[cat_slug]
                if int(existing["stock"] or 0) < 1:
                    fixes["stock"] = stock
                if fixes:
                    self.update_product(existing["id"], **fixes)
                    added["products"] += 1
                continue
            self.add_product({
                "category_id": cats.get(cat_slug), "emoji": emoji, "title_fa": title_fa,
                "title_en": title_en, "desc_fa": dfa, "desc_en": den, "price_toman": price,
                "price_stars": 0, "stock": stock, "delivery_fa": delivery_fa,
                "delivery_en": delivery_en, "requires_target": 1 if kind else 0,
                "target_kind": kind,
            })
            added["products"] += 1

        # یکسان‌سازی دستهٔ قدیمی «بوست و ممبر» با دستهٔ تازه «ممبر و بوست»
        growth = self.one("SELECT id FROM categories WHERE slug='growth'")
        if growth and cats.get("members"):
            self.x("UPDATE products SET category_id=? WHERE category_id=?", (cats["members"], growth["id"]))
            self.x("UPDATE price_alerts SET product_id=product_id")
            if not self.one("SELECT 1 FROM products WHERE category_id=?", (growth["id"],)):
                self.x("DELETE FROM categories WHERE id=?", (growth["id"],))
        # نصب‌های قبلی: محصول بوست با قیمت صفر ساخته شده بود
        for row in self.q("SELECT id,price_toman FROM products WHERE title_fa LIKE '%بوست%'"):
            if int(row["price_toman"] or 0) <= 0:
                self.update_product(row["id"], price_toman=9500, requires_target=1, target_kind="boost")
                added["products"] += 1
        return added

    # ------------------------------------------------------------------ users
    def touch_user(self, user: dict, referrer: int | None = None) -> sqlite3.Row:
        uid = user["id"]
        existing = self.one("SELECT * FROM users WHERE user_id=?", (uid,))
        if existing:
            # keep the last known handle when an update object carries no username
            username = user.get("username") or existing["username"]
            self.x("UPDATE users SET username=?, first_name=?, last_seen=?, blocked=0 WHERE user_id=?",
                   (username, user.get("first_name") or existing["first_name"], now(), uid))
        else:
            self.x(
                """INSERT INTO users(user_id,username,first_name,lang,referrer,created_at,last_seen)
                   VALUES(?,?,?,?,?,?,?)""",
                (uid, user.get("username"), user.get("first_name"),
                 user.get("language_code", "fa") if user.get("language_code") in ("fa", "en", "ar") else "fa",
                 referrer, now(), now()),
            )
        return self.one("SELECT * FROM users WHERE user_id=?", (uid,))

    def user(self, uid: int) -> sqlite3.Row | None:
        return self.one("SELECT * FROM users WHERE user_id=?", (uid,))

    def set_state(self, uid: int, state: str | None, payload: dict | None = None) -> None:
        self.x("UPDATE users SET state=?, payload=? WHERE user_id=?",
               (state, json.dumps(payload or {}, ensure_ascii=False) if state else None, uid))

    def payload(self, row: sqlite3.Row | None) -> dict:
        if not row or not row["payload"]:
            return {}
        try:
            return json.loads(row["payload"])
        except Exception:  # noqa: BLE001
            return {}

    def users_count(self) -> int:
        return self.one("SELECT COUNT(*) c FROM users")["c"]

    def all_user_ids(self) -> list[int]:
        return [r["user_id"] for r in self.q("SELECT user_id FROM users WHERE blocked=0")]

    def add_wallet(self, uid: int, amount: int) -> None:
        self.x("UPDATE users SET wallet=wallet+? WHERE user_id=?", (amount, uid))

    # ----------------------------------------------------------------- admins
    def admins(self) -> list[int]:
        raw = self.setting("admins", "")
        return [int(x) for x in raw.split(",") if x.strip().isdigit()]

    def is_admin(self, uid: int) -> bool:
        return uid in self.admins()

    def add_admin(self, uid: int) -> None:
        current = self.admins()
        if uid not in current:
            current.append(uid)
            self.set_setting("admins", ",".join(str(x) for x in current))

    # ----------------------------------------------------------------- catalog
    def categories(self, active_only: bool = True) -> list[sqlite3.Row]:
        sql = "SELECT * FROM categories" + (" WHERE active=1" if active_only else "") + " ORDER BY sort,id"
        return self.q(sql)

    def category(self, cid: int) -> sqlite3.Row | None:
        return self.one("SELECT * FROM categories WHERE id=?", (cid,))

    def add_category(self, title_fa: str, emoji: str = "📁", title_en: str = "", slug: str = "") -> int:
        slug = slug or "c" + str(int(time.time()))[-6:]
        return self.x("INSERT INTO categories(slug,emoji,title_fa,title_en) VALUES(?,?,?,?)",
                      (slug, emoji, title_fa, title_en))

    def products(self, category_id: int | None = None, active_only: bool = True) -> list[sqlite3.Row]:
        sql = "SELECT * FROM products WHERE 1=1"
        params: list[Any] = []
        if active_only:
            sql += " AND active=1"
        if category_id:
            sql += " AND category_id=?"
            params.append(category_id)
        sql += " ORDER BY sort,id"
        return self.q(sql, params)

    def product(self, pid: int) -> sqlite3.Row | None:
        return self.one("SELECT * FROM products WHERE id=?", (pid,))

    def add_product(self, data: dict) -> int:
        return self.x(
            """INSERT INTO products(category_id,emoji,title_fa,title_en,desc_fa,desc_en,
               price_toman,price_stars,stock,delivery_fa,delivery_en,requires_target,target_kind,created_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (data.get("category_id"), data.get("emoji", "🛍"), data.get("title_fa"), data.get("title_en", ""),
             data.get("desc_fa", ""), data.get("desc_en", ""), int(data.get("price_toman") or 0),
             int(data.get("price_stars") or 0), int(data.get("stock") or 0),
             data.get("delivery_fa", ""), data.get("delivery_en", ""),
             int(data.get("requires_target") or 0), data.get("target_kind") or "", now()),
        )

    def update_product(self, pid: int, **fields: Any) -> None:
        if not fields:
            return
        keys = ", ".join(f"{k}=?" for k in fields)
        self.x(f"UPDATE products SET {keys} WHERE id=?", list(fields.values()) + [pid])

    def dec_stock(self, pid: int, qty: int) -> None:
        self.x("UPDATE products SET stock=MAX(0, stock-?) WHERE id=?", (qty, pid))

    # ------------------------------------------------------------------ orders
    def new_code(self) -> str:
        alphabet = string.ascii_uppercase + string.digits
        return "DX-" + "".join(random.choice(alphabet) for _ in range(6))

    def create_order(self, **data: Any) -> int:
        oid = self.x(
            """INSERT INTO orders(code,user_id,product_id,title,qty,amount,stars,coupon,discount,total,
               method,status,note,gift,recipient,buyer_username,source,account_id,target,priority,
               parts,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (data["code"], data["user_id"], data["product_id"], data["title"], data["qty"], data["amount"],
             data["stars"], data.get("coupon"), data.get("discount", 0), data["total"], data["method"],
             data.get("status", "pending"), data.get("note", ""), int(data.get("gift") or 0),
             data.get("recipient") or "", data.get("buyer_username") or "",
             data.get("source") or "bot", int(data.get("account_id") or 0),
             data.get("target") or "", int(data.get("priority") or 0),
             int(data.get("parts") or 1), now(), now()),
        )
        self.add_event(oid, data.get("status", "pending"), "order created")
        return oid

    def order(self, oid: int) -> sqlite3.Row | None:
        return self.one("SELECT * FROM orders WHERE id=?", (oid,))

    def order_by_code(self, code: str) -> sqlite3.Row | None:
        return self.one("SELECT * FROM orders WHERE code=?", (code.upper(),))

    def orders(self, status: str | None = None, user_id: int | None = None, limit: int = 20) -> list[sqlite3.Row]:
        sql = "SELECT * FROM orders WHERE 1=1"
        params: list[Any] = []
        if status:
            sql += " AND status=?"
            params.append(status)
        if user_id:
            sql += " AND user_id=?"
            params.append(user_id)
        sql += " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        return self.q(sql, params)

    def set_order_status(self, oid: int, status: str, admin_id: int | None = None) -> sqlite3.Row | None:
        self.x("UPDATE orders SET status=?, admin_id=?, updated_at=? WHERE id=?", (status, admin_id, now(), oid))
        row = self.order(oid)
        if row and status == "approved":
            self.x("UPDATE users SET spend=spend+?, orders_count=orders_count+1 WHERE user_id=?",
                   (row["total"], row["user_id"]))
            if row["product_id"]:
                self.dec_stock(row["product_id"], row["qty"])
        return row

    def set_payment_ref(self, oid: int, ref: str, receipt: str = "") -> None:
        self.x("UPDATE orders SET payment_ref=?, receipt=?, updated_at=? WHERE id=?", (ref, receipt, now(), oid))

    def stats(self) -> dict[str, Any]:
        g = lambda sql: (self.one(sql) or {"c": 0})[0] if False else (self.one(sql)[0] if self.one(sql) else 0)
        approved = self.q("SELECT COUNT(*) c, COALESCE(SUM(total),0) s FROM orders WHERE status='approved'")
        today = self.q("SELECT COUNT(*) c, COALESCE(SUM(total),0) s FROM orders WHERE status='approved' AND substr(updated_at,1,10)=substr(?,1,10)", (now(),))
        return {
            "users": self.one("SELECT COUNT(*) c FROM users")["c"],
            "orders_all": self.one("SELECT COUNT(*) c FROM orders")["c"],
            "pending": self.one("SELECT COUNT(*) c FROM orders WHERE status='pending'")["c"],
            "approved": approved[0]["c"],
            "revenue": approved[0]["s"],
            "today_orders": today[0]["c"],
            "today_revenue": today[0]["s"],
            "products": self.one("SELECT COUNT(*) c FROM products WHERE active=1")["c"],
            "categories": self.one("SELECT COUNT(*) c FROM categories WHERE active=1")["c"],
            "web": self.one("SELECT COUNT(*) c FROM web_accounts")["c"],
            "site_orders": self.one("SELECT COUNT(*) c FROM orders WHERE source='site'")["c"],
        }

    # ------------------------------------------------------------------ coupons
    def coupons(self) -> list[sqlite3.Row]:
        return self.q("SELECT * FROM coupons ORDER BY used DESC")

    def coupon(self, code: str) -> sqlite3.Row | None:
        return self.one("SELECT * FROM coupons WHERE code=?", (code.upper(),))

    def add_coupon(self, code: str, percent: int, max_uses: int = 0) -> None:
        self.x("INSERT OR REPLACE INTO coupons(code,percent,max_uses,active) VALUES(?,?,?,1)",
               (code.upper(), percent, max_uses))

    def use_coupon(self, code: str) -> None:
        self.x("UPDATE coupons SET used=used+1 WHERE code=?", (code.upper(),))

    # ----------------------------------------------------------------- tickets
    def open_ticket(self, uid: int, body: str) -> int:
        tid = self.x("INSERT INTO tickets(user_id,created_at) VALUES(?,?)", (uid, now()))
        self.x("INSERT INTO ticket_messages(ticket_id,body,created_at) VALUES(?,?,?)", (tid, body, now()))
        return tid

    def ticket(self, tid: int) -> sqlite3.Row | None:
        return self.one("SELECT * FROM tickets WHERE id=?", (tid,))

    def ticket_reply(self, tid: int, body: str, admin_id: int | None = None) -> None:
        self.x("INSERT INTO ticket_messages(ticket_id,admin_id,body,created_at) VALUES(?,?,?,?)",
               (tid, admin_id, body, now()))
        self.x("UPDATE tickets SET status='answered' WHERE id=?", (tid,))

    def open_tickets(self, limit: int = 10) -> list[sqlite3.Row]:
        return self.q("SELECT * FROM tickets WHERE status!='closed' ORDER BY id DESC LIMIT ?", (limit,))

    # -------------------------------------------------------------------- logs
    def log(self, uid: int | None, action: str, meta: str = "") -> None:
        self.x("INSERT INTO logs(user_id,action,meta,created_at) VALUES(?,?,?,?)", (uid, action, meta, now()))

    def recent_logs(self, limit: int = 20) -> list[sqlite3.Row]:
        return self.q("SELECT * FROM logs ORDER BY id DESC LIMIT ?", (limit,))

    def add_broadcast(self, admin_id: int, body: str) -> int:
        return self.x("INSERT INTO broadcasts(admin_id,body,created_at) VALUES(?,?,?)", (admin_id, body, now()))

    def finish_broadcast(self, bid: int, sent: int, failed: int) -> None:
        self.x("UPDATE broadcasts SET sent=?, failed=? WHERE id=?", (sent, failed, bid))

    def export_orders_csv(self) -> str:
        rows = self.q("SELECT * FROM orders ORDER BY id DESC")
        head = "code,user_id,title,qty,total,method,status,created_at"
        lines = [head]
        for r in rows:
            lines.append(",".join(str(r[k]).replace(",", " ") for k in
                                  ("code", "user_id", "title", "qty", "total", "method", "status", "created_at")))
        return "\n".join(lines)
