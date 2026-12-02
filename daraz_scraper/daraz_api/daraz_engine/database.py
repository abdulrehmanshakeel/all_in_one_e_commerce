import os
import sqlite3
import hashlib
from typing import Optional, List, Dict, Any

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "daraz.db")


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
                    item_id TEXT,
                    title TEXT NOT NULL,
                    price TEXT,
                    original_price TEXT,
                    discount TEXT,
                    sold TEXT,
                    rating TEXT,
                    reviews TEXT,
                    seller TEXT,
                    brand TEXT,
                    location TEXT,
                    in_stock TEXT DEFAULT 'Yes',
                    category TEXT DEFAULT 'Electronics',
                    query_tag TEXT,
                    url TEXT NOT NULL UNIQUE,
                    image_url TEXT,
                    scraped_at TEXT NOT NULL
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_dz_scraped ON products (scraped_at DESC)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_dz_category ON products (category)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_dz_location ON products (location)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_dz_brand ON products (brand)")
    finally:
        conn.close()


init_db()


def generate_id(url: str, title: str) -> str:
    norm = ((url or "").strip().lower() or (title or "").strip().lower()).encode("utf-8")
    return hashlib.sha256(norm).hexdigest()[:16]


def save_product_item(item: Dict[str, Any]) -> bool:
    """Insert a Daraz product record if not already present. Returns True if newly inserted."""
    row = dict(item)
    if not row.get("id"):
        row["id"] = generate_id(row.get("url", ""), row.get("title", ""))
    row.setdefault("item_id", "")
    row.setdefault("price", "N/A")
    row.setdefault("original_price", "N/A")
    row.setdefault("discount", "N/A")
    row.setdefault("sold", "N/A")
    row.setdefault("rating", "N/A")
    row.setdefault("reviews", "0")
    row.setdefault("seller", "N/A")
    row.setdefault("brand", "N/A")
    row.setdefault("location", "N/A")
    row.setdefault("in_stock", "Yes")
    row.setdefault("category", "Electronics")
    row.setdefault("query_tag", "")
    row.setdefault("image_url", "")

    conn = get_connection()
    try:
        with conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR IGNORE INTO products (
                    id, item_id, title, price, original_price, discount,
                    sold, rating, reviews, seller, brand, location,
                    in_stock, category, query_tag, url, image_url, scraped_at
                )
                VALUES (
                    :id, :item_id, :title, :price, :original_price, :discount,
                    :sold, :rating, :reviews, :seller, :brand, :location,
                    :in_stock, :category, :query_tag, :url, :image_url, :scraped_at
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
    location: Optional[str] = None,
    brand: Optional[str] = None,
    in_stock_only: bool = False,
    min_rating: Optional[float] = None,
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

        if location and location.lower() != "all":
            q += " AND LOWER(location) LIKE LOWER(?)"
            params.append(f"%{location}%")

        if brand and brand.lower() != "all":
            q += " AND LOWER(brand) LIKE LOWER(?)"
            params.append(f"%{brand}%")

        if in_stock_only:
            q += " AND LOWER(in_stock) = 'yes'"

        if min_rating is not None:
            q += " AND CAST(NULLIF(rating, 'N/A') AS REAL) >= ?"
            params.append(float(min_rating))

        if search:
            q += " AND (LOWER(title) LIKE LOWER(?) OR LOWER(seller) LIKE LOWER(?) OR LOWER(brand) LIKE LOWER(?) OR LOWER(query_tag) LIKE LOWER(?))"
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
        total = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        categories = dict(conn.execute("SELECT category, COUNT(*) FROM products GROUP BY category").fetchall())
        locations = dict(conn.execute("SELECT location, COUNT(*) FROM products GROUP BY location").fetchall())
        in_stock_count = conn.execute("SELECT COUNT(*) FROM products WHERE LOWER(in_stock) = 'yes'").fetchone()[0]
        latest = conn.execute("SELECT MAX(scraped_at) FROM products").fetchone()[0]
        return {
            "total_products": total or 0,
            "categories": categories or {},
            "locations": locations or {},
            "in_stock_count": in_stock_count or 0,
            "last_scraped_at": latest or "",
        }
    except Exception:
        return {
            "total_products": 0,
            "categories": {},
            "locations": {},
            "in_stock_count": 0,
            "last_scraped_at": "",
        }
    finally:
        conn.close()
