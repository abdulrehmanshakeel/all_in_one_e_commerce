import os
import sqlite3
import hashlib
from typing import Optional, List, Dict, Any

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ebay.db")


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
                CREATE TABLE IF NOT EXISTS listings (
                    id TEXT PRIMARY KEY,
                    item_id TEXT,
                    title TEXT NOT NULL,
                    price TEXT,
                    shipping TEXT,
                    condition TEXT,
                    buying_format TEXT,
                    watchers_or_sold TEXT,
                    seller TEXT,
                    seller_rating TEXT,
                    location TEXT,
                    specs TEXT,
                    promo_or_badges TEXT,
                    sponsored TEXT DEFAULT 'No',
                    category TEXT DEFAULT 'Electronics',
                    query_tag TEXT,
                    url TEXT NOT NULL UNIQUE,
                    image_url TEXT,
                    scraped_at TEXT NOT NULL
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_eb_scraped ON listings (scraped_at DESC)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_eb_category ON listings (category)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_eb_condition ON listings (condition)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_eb_location ON listings (location)")
    finally:
        conn.close()


init_db()


def generate_id(url: str, title: str) -> str:
    norm = ((url or "").strip().lower() or (title or "").strip().lower()).encode("utf-8")
    return hashlib.sha256(norm).hexdigest()[:16]


def save_listing_item(item: Dict[str, Any]) -> bool:
    """Insert an eBay listing if not already present. Returns True if newly inserted."""
    row = dict(item)
    if not row.get("id"):
        row["id"] = generate_id(row.get("url", ""), row.get("title", ""))
    row.setdefault("item_id", "")
    row.setdefault("price", "")
    row.setdefault("shipping", "")
    row.setdefault("condition", "")
    row.setdefault("buying_format", "")
    row.setdefault("watchers_or_sold", "")
    row.setdefault("seller", "")
    row.setdefault("seller_rating", "")
    row.setdefault("location", "")
    row.setdefault("specs", "")
    row.setdefault("promo_or_badges", "")
    row.setdefault("sponsored", "No")
    row.setdefault("category", "Electronics")
    row.setdefault("query_tag", "")
    row.setdefault("image_url", "")

    conn = get_connection()
    try:
        with conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR IGNORE INTO listings (
                    id, item_id, title, price, shipping, condition, buying_format,
                    watchers_or_sold, seller, seller_rating, location, specs,
                    promo_or_badges, sponsored, category, query_tag,
                    url, image_url, scraped_at
                )
                VALUES (
                    :id, :item_id, :title, :price, :shipping, :condition, :buying_format,
                    :watchers_or_sold, :seller, :seller_rating, :location, :specs,
                    :promo_or_badges, :sponsored, :category, :query_tag,
                    :url, :image_url, :scraped_at
                )
            """, row)
            return cursor.rowcount > 0
    except Exception:
        return False
    finally:
        conn.close()


def query_listings(
    limit: int = 50,
    offset: int = 0,
    category: Optional[str] = None,
    condition: Optional[str] = None,
    location: Optional[str] = None,
    buying_format: Optional[str] = None,
    free_shipping: bool = False,
    exclude_sponsored: bool = False,
    search: Optional[str] = None,
    date: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        q = "SELECT * FROM listings WHERE 1=1"
        params: List[Any] = []

        if category and category.lower() != "all":
            q += " AND LOWER(category) = LOWER(?)"
            params.append(category)

        if condition and condition.lower() != "all":
            q += " AND LOWER(condition) LIKE LOWER(?)"
            params.append(f"%{condition}%")

        if location and location.lower() != "all":
            q += " AND LOWER(location) LIKE LOWER(?)"
            params.append(f"%{location}%")

        if buying_format and buying_format.lower() != "all":
            q += " AND LOWER(buying_format) LIKE LOWER(?)"
            params.append(f"%{buying_format}%")

        if free_shipping:
            q += " AND LOWER(shipping) LIKE '%free%'"

        if exclude_sponsored:
            q += " AND LOWER(sponsored) != 'sponsored'"

        if search:
            q += " AND (LOWER(title) LIKE LOWER(?) OR LOWER(seller) LIKE LOWER(?) OR LOWER(specs) LIKE LOWER(?) OR LOWER(query_tag) LIKE LOWER(?))"
            like_val = f"%{search}%"
            params.extend([like_val, like_val, like_val, like_val])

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
        total = conn.execute("SELECT COUNT(*) FROM listings").fetchone()[0]
        categories = dict(conn.execute("SELECT category, COUNT(*) FROM listings GROUP BY category").fetchall())
        conditions = dict(conn.execute("SELECT condition, COUNT(*) FROM listings WHERE condition != '' GROUP BY condition").fetchall())
        locations = dict(conn.execute("SELECT location, COUNT(*) FROM listings WHERE location != '' GROUP BY location").fetchall())
        latest = conn.execute("SELECT MAX(scraped_at) FROM listings").fetchone()[0]
        return {
            "total_listings": total or 0,
            "categories": categories or {},
            "conditions": conditions or {},
            "locations": locations or {},
            "last_scraped_at": latest or "",
        }
    except Exception:
        return {
            "total_listings": 0,
            "categories": {},
            "conditions": {},
            "locations": {},
            "last_scraped_at": "",
        }
    finally:
        conn.close()
