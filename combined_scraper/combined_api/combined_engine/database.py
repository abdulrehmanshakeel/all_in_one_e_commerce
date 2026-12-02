import hashlib
import os
import sqlite3
from typing import Any, Dict, List, Optional

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "combined.db")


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
                    platform TEXT NOT NULL,
                    item_id TEXT DEFAULT 'N/A',
                    title TEXT NOT NULL,
                    price TEXT DEFAULT 'N/A',
                    original_price TEXT DEFAULT 'N/A',
                    discount TEXT DEFAULT 'N/A',
                    rating TEXT DEFAULT 'N/A',
                    reviews TEXT DEFAULT '0',
                    sales_or_moq TEXT DEFAULT 'N/A',
                    seller_or_brand TEXT DEFAULT 'N/A',
                    location TEXT DEFAULT 'N/A',
                    badges_or_specs TEXT DEFAULT 'None',
                    category TEXT DEFAULT 'Electronics',
                    query_tag TEXT DEFAULT '',
                    url TEXT NOT NULL UNIQUE,
                    image_url TEXT DEFAULT '',
                    scraped_at TEXT NOT NULL
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_cmb_scraped ON products (scraped_at DESC)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_cmb_platform ON products (platform)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_cmb_category ON products (category)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_cmb_seller ON products (seller_or_brand)")
    finally:
        conn.close()


init_db()


def generate_id(platform: str, url: str, title: str) -> str:
    raw_key = (url or "").strip().lower() or f"{platform}|{(title or '').strip().lower()}"
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:16]


def save_product_item(item: Dict[str, Any]) -> bool:
    """Insert a unified multi-platform product record if not already present."""
    row = dict(item)
    platform = row.get("platform") or "Amazon"
    if not row.get("id"):
        row["id"] = generate_id(platform, row.get("url", ""), row.get("title", ""))
    row.setdefault("platform", platform)
    row.setdefault("item_id", "N/A")
    row.setdefault("price", "N/A")
    row.setdefault("original_price", "N/A")
    row.setdefault("discount", "N/A")
    row.setdefault("rating", "N/A")
    row.setdefault("reviews", "0")
    row.setdefault("sales_or_moq", "N/A")
    row.setdefault("seller_or_brand", "N/A")
    row.setdefault("location", "N/A")
    row.setdefault("badges_or_specs", "None")
    row.setdefault("category", "Electronics")
    row.setdefault("query_tag", "")
    row.setdefault("image_url", row.pop("image", "") if "image" in row else "")

    conn = get_connection()
    try:
        with conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR IGNORE INTO products (
                    id, platform, item_id, title, price, original_price, discount,
                    rating, reviews, sales_or_moq, seller_or_brand, location,
                    badges_or_specs, category, query_tag, url, image_url, scraped_at
                )
                VALUES (
                    :id, :platform, :item_id, :title, :price, :original_price, :discount,
                    :rating, :reviews, :sales_or_moq, :seller_or_brand, :location,
                    :badges_or_specs, :category, :query_tag, :url, :image_url, :scraped_at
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
    platform: Optional[str] = None,
    category: Optional[str] = None,
    seller: Optional[str] = None,
    location: Optional[str] = None,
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

        if platform and platform.lower() not in ("all", "all platforms"):
            q += " AND LOWER(platform) = LOWER(?)"
            params.append(platform.strip())

        if category and category.lower() not in ("all", "all categories"):
            q += " AND LOWER(category) = LOWER(?)"
            params.append(category.strip())

        if seller and seller.lower() != "all":
            q += " AND LOWER(seller_or_brand) LIKE LOWER(?)"
            params.append(f"%{seller.strip()}%")

        if location and location.lower() != "all":
            q += " AND LOWER(location) LIKE LOWER(?)"
            params.append(f"%{location.strip()}%")

        if min_rating is not None:
            q += " AND CAST(NULLIF(rating, 'N/A') AS REAL) >= ?"
            params.append(float(min_rating))

        if search:
            q += (
                " AND (LOWER(title) LIKE LOWER(?) OR LOWER(platform) LIKE LOWER(?) "
                "OR LOWER(seller_or_brand) LIKE LOWER(?) OR LOWER(badges_or_specs) LIKE LOWER(?) "
                "OR LOWER(query_tag) LIKE LOWER(?))"
            )
            like_val = f"%{search.strip()}%"
            params.extend([like_val, like_val, like_val, like_val, like_val])

        if date:
            q += " AND scraped_at LIKE ?"
            params.append(f"{date.strip()}%")

        if date_from:
            q += " AND scraped_at >= ?"
            params.append(f"{date_from.strip()}")

        if date_to:
            q += " AND scraped_at <= ?"
            params.append(f"{date_to.strip()} 23:59:59")

        q += " ORDER BY scraped_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        rows = conn.execute(q, params).fetchall()
        return [dict(r) for r in rows]
    except Exception:
        return []
    finally:
        conn.close()


def get_stats() -> Dict[str, Any]:
    conn = get_connection()
    try:
        total = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        platforms = dict(conn.execute("SELECT platform, COUNT(*) FROM products GROUP BY platform").fetchall())
        categories = dict(conn.execute("SELECT category, COUNT(*) FROM products GROUP BY category").fetchall())
        latest = conn.execute("SELECT MAX(scraped_at) FROM products").fetchone()[0]
        return {
            "total_products": total or 0,
            "platforms": platforms or {},
            "categories": categories or {},
            "platform_count": len(platforms),
            "last_scraped_at": latest or "",
        }
    except Exception:
        return {
            "total_products": 0,
            "platforms": {},
            "categories": {},
            "platform_count": 0,
            "last_scraped_at": "",
        }
    finally:
        conn.close()
