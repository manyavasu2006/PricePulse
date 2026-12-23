import os
import sqlite3
from contextlib import contextmanager

# Always resolve relative to this file, so the DB is the same no matter where Streamlit is launched from.
DB_NAME = os.environ.get("PRICEPULSE_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "pricepulse.db"))


@contextmanager
def get_connection():
    """Yields a SQLite connection that is always committed/closed."""
    conn = sqlite3.connect(DB_NAME, timeout=10)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    """Creates the schema.

    search_logs        : one row per user search (audit trail / CSV export).
    price_observations : one row per (product, store, time) with the STICKER price of an
                         exact-match listing. This is what the fake-sale audit uses, so
                         each store is compared only with its own past prices.
    price_history      : legacy table from v1 (mixed stores, landing costs). Kept only so
                         old databases still open; it is no longer read or written.
    """
    with get_connection() as conn:
        c = conn.cursor()
        c.execute("""
            CREATE TABLE IF NOT EXISTS search_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query TEXT NOT NULL,
                pincode TEXT,
                lowest_store TEXT,
                lowest_price REAL,
                arbitrage_savings REAL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS price_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query TEXT NOT NULL,
                price REAL NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS price_observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_key TEXT NOT NULL,
                store TEXT NOT NULL,
                sticker_price REAL NOT NULL,
                landing_cost REAL,
                mrp REAL,
                listing_title TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        c.execute("""
            CREATE INDEX IF NOT EXISTS idx_obs_lookup
            ON price_observations (product_key, store, timestamp)
        """)


def log_search(query, pincode, lowest_store, lowest_price, arbitrage_savings):
    """Logs one search event (audit trail only; does not touch price history)."""
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO search_logs (query, pincode, lowest_store, lowest_price, arbitrage_savings) "
            "VALUES (?, ?, ?, ?, ?)",
            (query, pincode, lowest_store, lowest_price, arbitrage_savings),
        )


def log_observation(product_key, store, sticker_price, landing_cost=None, mrp=None,
                    listing_title=None, min_gap_minutes=30):
    """Stores one price observation. Returns True if a row was written.

    Repeated searches within `min_gap_minutes` that see the same price are skipped, so
    refreshing the page cannot flood the history and skew the median.
    """
    if not product_key or sticker_price is None or sticker_price <= 0:
        return False
    with get_connection() as conn:
        last = conn.execute(
            "SELECT sticker_price, (julianday('now') - julianday(timestamp)) * 1440.0 "
            "FROM price_observations WHERE product_key = ? AND store = ? "
            "ORDER BY id DESC LIMIT 1",
            (product_key, store),
        ).fetchone()
        if last and abs(last[0] - sticker_price) < 0.01 and last[1] < min_gap_minutes:
            return False
        conn.execute(
            "INSERT INTO price_observations (product_key, store, sticker_price, landing_cost, mrp, listing_title) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (product_key, store, float(sticker_price),
             None if landing_cost is None else float(landing_cost),
             None if not mrp else float(mrp), listing_title),
        )
    return True


def get_price_observations(product_key, store, days=30):
    """Returns [(timestamp, sticker_price), ...] for ONE store and product over the last `days` days."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT timestamp, sticker_price FROM price_observations "
            "WHERE product_key = ? AND store = ? AND timestamp >= datetime('now', ?) "
            "ORDER BY timestamp ASC, id ASC",
            (product_key, store, f"-{int(days)} days"),
        ).fetchall()
    return rows


def get_all_search_logs(limit=30):
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, query, pincode, lowest_store, lowest_price, arbitrage_savings, timestamp "
            "FROM search_logs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()


def clear_search_logs():
    """Clears search logs and all stored price history."""
    with get_connection() as conn:
        conn.execute("DELETE FROM search_logs")
        conn.execute("DELETE FROM price_history")
        conn.execute("DELETE FROM price_observations")
