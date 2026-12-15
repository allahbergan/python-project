
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "nexus.db"


class Database:
    def __init__(self):
        DATA_DIR.mkdir(exist_ok=True)
        self.initialize()

    def connect(self):
        connection = sqlite3.connect(DB_PATH)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def initialize(self):
        with self.connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    amount REAL NOT NULL CHECK(amount > 0),
                    category TEXT NOT NULL,
                    kind TEXT NOT NULL CHECK(kind IN ('income', 'expense')),
                    date TEXT NOT NULL,
                    note TEXT DEFAULT ''
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)

            conn.execute("""
                INSERT OR IGNORE INTO settings (key, value)
                VALUES ('currency', '$')
            """)

            conn.execute("""
                INSERT OR IGNORE INTO settings (key, value)
                VALUES ('budget', '2000')
            """)

    def add_transaction(self, title, amount, category,
                        kind, date, note=""):
        with self.connect() as conn:
            cursor = conn.execute("""
                INSERT INTO transactions
                (title, amount, category, kind, date, note)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (title, amount, category, kind, date, note))
            return cursor.lastrowid

    def update_transaction(self, transaction_id, title,
                           amount, category, kind, date, note):
        with self.connect() as conn:
            conn.execute("""
                UPDATE transactions
                SET title=?, amount=?, category=?,
                    kind=?, date=?, note=?
                WHERE id=?
            """, (
                title, amount, category, kind,
                date, note, transaction_id
            ))

    def delete_transaction(self, transaction_id):
        with self.connect() as conn:
            conn.execute(
                "DELETE FROM transactions WHERE id=?",
                (transaction_id,)
            )

    def get_transactions(self, search=""):
        with self.connect() as conn:
            if search:
                pattern = f"%{search}%"
                rows = conn.execute("""
                    SELECT * FROM transactions
                    WHERE title LIKE ?
                       OR category LIKE ?
                       OR note LIKE ?
                    ORDER BY date DESC, id DESC
                """, (pattern, pattern, pattern)).fetchall()
            else:
                rows = conn.execute("""
                    SELECT * FROM transactions
                    ORDER BY date DESC, id DESC
                """).fetchall()

            return [dict(row) for row in rows]

    def get_summary(self):
        with self.connect() as conn:
            income = conn.execute("""
                SELECT COALESCE(SUM(amount), 0)
                FROM transactions WHERE kind='income'
            """).fetchone()[0]

            expenses = conn.execute("""
                SELECT COALESCE(SUM(amount), 0)
                FROM transactions WHERE kind='expense'
            """).fetchone()[0]

            count = conn.execute("""
                SELECT COUNT(*) FROM transactions
            """).fetchone()[0]

            return {
                "income": income,
                "expenses": expenses,
                "balance": income - expenses,
                "count": count
            }

    def get_expenses_by_category(self):
        with self.connect() as conn:
            rows = conn.execute("""
                SELECT category, SUM(amount) AS total
                FROM transactions
                WHERE kind='expense'
                GROUP BY category
                ORDER BY total DESC
            """).fetchall()

            return [dict(row) for row in rows]

    def get_monthly_summary(self):
        with self.connect() as conn:
            rows = conn.execute("""
                SELECT
                    strftime('%Y-%m', date) AS month,
                    SUM(CASE WHEN kind='income'
                        THEN amount ELSE 0 END) AS income,
                    SUM(CASE WHEN kind='expense'
                        THEN amount ELSE 0 END) AS expenses
                FROM transactions
                GROUP BY month
                ORDER BY month DESC
                LIMIT 6
            """).fetchall()

            return [dict(row) for row in reversed(rows)]

    def get_setting(self, key, default=""):
        with self.connect() as conn:
            row = conn.execute(
                "SELECT value FROM settings WHERE key=?",
                (key,)
            ).fetchone()

            return row["value"] if row else default

    def set_setting(self, key, value):
        with self.connect() as conn:
            conn.execute("""
                INSERT INTO settings (key, value)
                VALUES (?, ?)
                ON CONFLICT(key)
                DO UPDATE SET value=excluded.value
            """, (key, str(value)))
