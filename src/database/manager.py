import aiosqlite
import logging
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)


class DatabaseManager:
    def __init__(self, db_path: str):
        self.db_path = db_path

    async def initialize(self):
        async with aiosqlite.connect(self.db_path) as db:
            await db.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    country TEXT DEFAULT 'US',
                    currency TEXT DEFAULT 'USD',
                    karat TEXT DEFAULT '24',
                    weight_unit TEXT DEFAULT 'gram',
                    subscribed INTEGER DEFAULT 0,
                    timezone TEXT DEFAULT 'UTC',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS price_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    currency TEXT NOT NULL,
                    price_per_gram_24k REAL NOT NULL,
                    price_per_gram_22k REAL NOT NULL,
                    price_per_gram_21k REAL NOT NULL,
                    price_per_gram_18k REAL NOT NULL,
                    price_per_gram_14k REAL NOT NULL,
                    price_per_oz REAL NOT NULL,
                    change_pct REAL DEFAULT 0,
                    fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    currency TEXT NOT NULL,
                    karat TEXT NOT NULL,
                    direction TEXT NOT NULL,
                    target_price REAL NOT NULL,
                    unit TEXT DEFAULT 'gram',
                    triggered INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(user_id)
                );

                CREATE TABLE IF NOT EXISTS portfolio (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    karat TEXT NOT NULL,
                    weight_grams REAL NOT NULL,
                    purchase_price_per_gram REAL NOT NULL,
                    purchase_currency TEXT NOT NULL,
                    purchase_date DATE NOT NULL,
                    notes TEXT DEFAULT '',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(user_id)
                );

                CREATE INDEX IF NOT EXISTS idx_price_history_currency
                    ON price_history(currency, fetched_at);
                CREATE INDEX IF NOT EXISTS idx_alerts_user
                    ON alerts(user_id, triggered);
                CREATE INDEX IF NOT EXISTS idx_portfolio_user
                    ON portfolio(user_id);
            """)
            await db.commit()
        logger.info("Database initialized")

    # --- User operations ---

    async def get_user(self, user_id: int) -> dict | None:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM users WHERE user_id = ?", (user_id,)
            )
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def upsert_user(self, user_id: int, username: str = "", first_name: str = "") -> dict:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """INSERT INTO users (user_id, username, first_name)
                   VALUES (?, ?, ?)
                   ON CONFLICT(user_id) DO UPDATE SET
                       username = excluded.username,
                       first_name = excluded.first_name,
                       updated_at = CURRENT_TIMESTAMP""",
                (user_id, username, first_name),
            )
            await db.commit()
        return await self.get_user(user_id)

    async def update_user(self, user_id: int, **kwargs):
        allowed = {"country", "currency", "karat", "weight_unit", "subscribed", "timezone"}
        fields = {k: v for k, v in kwargs.items() if k in allowed}
        if not fields:
            return
        sets = ", ".join(f"{k} = ?" for k in fields)
        values = list(fields.values()) + [user_id]
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                f"UPDATE users SET {sets}, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?",
                values,
            )
            await db.commit()

    async def get_subscribed_users(self) -> list[dict]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM users WHERE subscribed = 1")
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    # --- Price history ---

    async def save_price(self, currency: str, prices: dict, change_pct: float = 0):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """INSERT INTO price_history
                   (currency, price_per_gram_24k, price_per_gram_22k,
                    price_per_gram_21k, price_per_gram_18k, price_per_gram_14k,
                    price_per_oz, change_pct)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    currency,
                    prices["24k"], prices["22k"], prices["21k"],
                    prices["18k"], prices["14k"], prices["oz"],
                    change_pct,
                ),
            )
            await db.commit()

    async def get_latest_price(self, currency: str) -> dict | None:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """SELECT * FROM price_history
                   WHERE currency = ?
                   ORDER BY fetched_at DESC LIMIT 1""",
                (currency,),
            )
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def get_price_history(self, currency: str, days: int = 365) -> list[dict]:
        since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """SELECT * FROM price_history
                   WHERE currency = ? AND fetched_at >= ?
                   ORDER BY fetched_at ASC""",
                (currency, since),
            )
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def get_year_average(self, currency: str, karat: str = "24") -> float | None:
        col = f"price_per_gram_{karat}k"
        since = (datetime.now(timezone.utc) - timedelta(days=365)).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                f"SELECT AVG({col}) FROM price_history WHERE currency = ? AND fetched_at >= ?",
                (currency, since),
            )
            row = await cursor.fetchone()
            return row[0] if row and row[0] else None

    async def get_year_high_low(self, currency: str, karat: str = "24") -> dict | None:
        col = f"price_per_gram_{karat}k"
        since = (datetime.now(timezone.utc) - timedelta(days=365)).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                f"""SELECT MAX({col}) as high, MIN({col}) as low,
                    MAX(fetched_at) as latest_at
                    FROM price_history
                    WHERE currency = ? AND fetched_at >= ?""",
                (currency, since),
            )
            row = await cursor.fetchone()
            if row and row[0]:
                return {"high": row[0], "low": row[1]}
            return None

    async def get_price_at_days_ago(self, currency: str, karat: str, days: int) -> float | None:
        col = f"price_per_gram_{karat}k"
        target = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                f"""SELECT {col} FROM price_history
                    WHERE currency = ? AND fetched_at <= ?
                    ORDER BY fetched_at DESC LIMIT 1""",
                (currency, target),
            )
            row = await cursor.fetchone()
            return row[0] if row and row[0] else None

    # --- Alerts ---

    async def create_alert(self, user_id: int, currency: str, karat: str,
                           direction: str, target_price: float, unit: str = "gram") -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """INSERT INTO alerts (user_id, currency, karat, direction, target_price, unit)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (user_id, currency, karat, direction, target_price, unit),
            )
            await db.commit()
            return cursor.lastrowid

    async def get_user_alerts(self, user_id: int) -> list[dict]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM alerts WHERE user_id = ? AND triggered = 0",
                (user_id,),
            )
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def delete_alert(self, alert_id: int, user_id: int) -> bool:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "DELETE FROM alerts WHERE id = ? AND user_id = ?",
                (alert_id, user_id),
            )
            await db.commit()
            return cursor.rowcount > 0

    async def get_pending_alerts(self) -> list[dict]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """SELECT a.*, u.first_name FROM alerts a
                   JOIN users u ON a.user_id = u.user_id
                   WHERE a.triggered = 0"""
            )
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def mark_alert_triggered(self, alert_id: int):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE alerts SET triggered = 1 WHERE id = ?", (alert_id,)
            )
            await db.commit()

    # --- Portfolio ---

    async def add_holding(self, user_id: int, karat: str, weight_grams: float,
                          price_per_gram: float, currency: str,
                          purchase_date: str, notes: str = "") -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """INSERT INTO portfolio
                   (user_id, karat, weight_grams, purchase_price_per_gram,
                    purchase_currency, purchase_date, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (user_id, karat, weight_grams, price_per_gram, currency, purchase_date, notes),
            )
            await db.commit()
            return cursor.lastrowid

    async def get_holdings(self, user_id: int) -> list[dict]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM portfolio WHERE user_id = ? ORDER BY purchase_date DESC",
                (user_id,),
            )
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def remove_holding(self, holding_id: int, user_id: int) -> bool:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "DELETE FROM portfolio WHERE id = ? AND user_id = ?",
                (holding_id, user_id),
            )
            await db.commit()
            return cursor.rowcount > 0

    async def get_total_users(self) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT COUNT(*) FROM users")
            row = await cursor.fetchone()
            return row[0]

    async def get_total_subscribers(self) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT COUNT(*) FROM users WHERE subscribed = 1")
            row = await cursor.fetchone()
            return row[0]
