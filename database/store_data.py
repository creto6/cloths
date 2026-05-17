import re
import sqlite3
from datetime import datetime

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    product_name TEXT NOT NULL,
    category TEXT,
    units_sold INTEGER,
    avg_price REAL,
    sellers INTEGER,
    demand_velocity TEXT,
    demand_velocity_rate REAL,
    image_url TEXT,
    first_seen TEXT,
    last_seen TEXT,
    UNIQUE(source, product_name)
);
"""

INSERT_UPDATE_SQL = """
INSERT INTO products (
    source, product_name, category, units_sold, avg_price, sellers,
    demand_velocity, demand_velocity_rate, image_url, first_seen, last_seen
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(source, product_name) DO UPDATE SET
    category = excluded.category,
    units_sold = excluded.units_sold,
    avg_price = excluded.avg_price,
    sellers = excluded.sellers,
    demand_velocity = excluded.demand_velocity,
    demand_velocity_rate = excluded.demand_velocity_rate,
    image_url = excluded.image_url,
    last_seen = excluded.last_seen;
"""

SELECT_TOP_SQL = """
SELECT source, product_name, category, units_sold, avg_price, sellers,
       demand_velocity, demand_velocity_rate, image_url, last_seen
FROM products
ORDER BY demand_velocity_rate DESC, units_sold DESC, avg_price ASC
LIMIT ?;
"""


class StoreData:
    def __init__(self, db_path="clothing_data.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._ensure_tables()

    def _ensure_tables(self):
        with self.conn:
            self.conn.execute(CREATE_TABLE_SQL)
        self._ensure_columns()

    def _ensure_columns(self):
        with self.conn:
            cursor = self.conn.execute("PRAGMA table_info(products)")
            columns = [row[1] for row in cursor.fetchall()]
            if "image_url" not in columns:
                self.conn.execute("ALTER TABLE products ADD COLUMN image_url TEXT")

    def _normalize_price(self, avg_price):
        try:
            if avg_price is None:
                return None
            if isinstance(avg_price, str):
                digits = re.findall(r"[\d.]+", avg_price.replace(",", ""))
                return float(digits[0]) if digits else None
            return float(avg_price)
        except Exception:
            return None

    def _normalize_integer(self, value):
        try:
            if value is None:
                return None
            return int(value)
        except Exception:
            return None

    def _velocity_rate(self, demand_velocity):
        if not demand_velocity:
            return 0.0
        match = re.search(r"([\d\.]+)\s*units\s*/\s*week", demand_velocity.lower())
        if match:
            return float(match.group(1))
        match = re.search(r"([\d\.]+)\s*units\s*/\s*day", demand_velocity.lower())
        if match:
            return float(match.group(1)) * 7
        return 0.0

    def save_products(self, source, products):
        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        with self.conn:
            for product in products:
                avg_price = self._normalize_price(product.get("avg_price"))
                units_sold = self._normalize_integer(product.get("units_sold"))
                sellers = self._normalize_integer(product.get("sellers"))
                demand_velocity = product.get("demand_velocity") or "Unknown"
                demand_velocity_rate = self._velocity_rate(demand_velocity)
                image_url = product.get("image_url")
                self.conn.execute(
                    INSERT_UPDATE_SQL,
                    [
                        source,
                        product.get("product"),
                        product.get("category"),
                        units_sold,
                        avg_price,
                        sellers,
                        demand_velocity,
                        demand_velocity_rate,
                        image_url,
                        now,
                        now,
                    ],
                )

    def query_top_products(self, limit=10):
        with self.conn:
            result = self.conn.execute(SELECT_TOP_SQL, (limit,)).fetchall()
            return [dict(row) for row in result]

    def delete_old_records(self, older_than_days=3):
        with self.conn:
            self.conn.execute(
                "DELETE FROM products WHERE last_seen < datetime('now', ?)",
                (f"-{older_than_days} days",),
            )

    def delete_all_records(self):
        with self.conn:
            self.conn.execute("DELETE FROM products")

    def close(self):
        if self.conn:
            self.conn.close()
