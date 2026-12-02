import os
import sqlite3
import hashlib
from typing import Optional, List, Dict, Any

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "alibaba.db")


def get_connection() -> sqlite3.Connection:
    try:
        conn = sqlite3.connect(DB_PATH, timeout=5, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL")
        except Exception:
            pass
        return conn
    except Exception:
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn


def init_db() -> None:
    conn = get_connection()
    try:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS products (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    price TEXT,
                    moq TEXT,
                    supplier TEXT,
                    years TEXT,
                    country TEXT,
                    verified TEXT DEFAULT 'No',
                    trade_assurance TEXT DEFAULT 'No',
                    rating TEXT,
                    category TEXT DEFAULT 'Electronics',
                    query_tag TEXT,
                    url TEXT NOT NULL UNIQUE,
                    image_url TEXT,
                    scraped_at TEXT NOT NULL
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_products_scraped ON products (scraped_at DESC)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_products_category ON products (category)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_products_country ON products (country)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_products_verified ON products (verified)")
    finally:
        conn.close()


init_db()


def generate_id(url: str, title: str) -> str:
    norm = ((url or "").strip().lower() or (title or "").strip().lower()).encode("utf-8")
    return hashlib.sha256(norm).hexdigest()[:16]


def save_product_item(item: Dict[str, Any]) -> bool:
    """Insert a product record if not already present. Returns True if newly inserted."""
    row = dict(item)
    if not row.get("id"):
        row["id"] = generate_id(row.get("url", ""), row.get("title", ""))
    row.setdefault("price", "Contact Supplier")
    row.setdefault("moq", "N/A")
    row.setdefault("supplier", "N/A")
    row.setdefault("years", "N/A")
    row.setdefault("country", "N/A")
    row.setdefault("verified", "No")
    row.setdefault("trade_assurance", "No")
    row.setdefault("rating", "N/A")
    row.setdefault("category", "General")
    row.setdefault("query_tag", "")
    row.setdefault("image_url", "")

    conn = get_connection()
    try:
        with conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR IGNORE INTO products (
                    id, title, price, moq, supplier, years, country,
                    verified, trade_assurance, rating, category, query_tag,
                    url, image_url, scraped_at
                )
                VALUES (
                    :id, :title, :price, :moq, :supplier, :years, :country,
                    :verified, :trade_assurance, :rating, :category, :query_tag,
                    :url, :image_url, :scraped_at
                )
            """, row)
            return cursor.rowcount > 0
    except Exception:
        return False
    finally:
        conn.close()


def query_products(
    limit: int = 50,
    offset: int = 0,
    category: Optional[str] = None,
    country: Optional[str] = None,
    verified_only: bool = False,
    trade_assurance: bool = False,
    search: Optional[str] = None,
    date: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        q = "SELECT * FROM products WHERE 1=1"
        params: List[Any] = []

        if category and category.lower() != "all":
            q += " AND LOWER(category) = LOWER(?)"
            params.append(category)

        if country and country.lower() != "all":
            q += " AND UPPER(country) LIKE UPPER(?)"
            params.append(f"%{country}%")

        if verified_only:
            q += " AND LOWER(verified) = 'yes'"

        if trade_assurance:
            q += " AND LOWER(trade_assurance) = 'yes'"

        if search:
            q += " AND (LOWER(title) LIKE LOWER(?) OR LOWER(supplier) LIKE LOWER(?) OR LOWER(query_tag) LIKE LOWER(?))"
            like_val = f"%{search}%"
            params.extend([like_val, like_val, like_val])

        if date:
            q += " AND scraped_at LIKE ?"
            params.append(f"{date}%")

        if date_from:
            q += " AND scraped_at >= ?"
            params.append(f"{date_from}")

        if date_to:
            q += " AND scraped_at <= ?"
            params.append(f"{date_to} 23:59:59")

        q += " ORDER BY scraped_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        cursor = conn.execute(q, params)
        return [dict(r) for r in cursor.fetchall()]
    except Exception:
        return []
    finally:
        conn.close()


def get_stats() -> Dict[str, Any]:
    conn = get_connection()
    try:
        total = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        categories = dict(conn.execute("SELECT category, COUNT(*) FROM products GROUP BY category").fetchall())
        countries = dict(conn.execute("SELECT country, COUNT(*) FROM products GROUP BY country").fetchall())
        verified_count = conn.execute("SELECT COUNT(*) FROM products WHERE LOWER(verified) = 'yes'").fetchone()[0]
        ta_count = conn.execute("SELECT COUNT(*) FROM products WHERE LOWER(trade_assurance) = 'yes'").fetchone()[0]
        latest = conn.execute("SELECT MAX(scraped_at) FROM products").fetchone()[0]
        return {
            "total_products": total or 0,
            "categories": categories or {},
            "countries": countries or {},
            "verified_suppliers_count": verified_count or 0,
            "trade_assurance_count": ta_count or 0,
            "last_scraped_at": latest or "",
        }
    except Exception:
        return {
            "total_products": 0,
            "categories": {},
            "countries": {},
            "verified_suppliers_count": 0,
            "trade_assurance_count": 0,
            "last_scraped_at": "",
        }
    finally:
        conn.close()
