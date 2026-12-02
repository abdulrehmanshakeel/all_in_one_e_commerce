import os
import sqlite3
import hashlib
from typing import Optional, List, Dict, Any

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "olx.db")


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
                CREATE TABLE IF NOT EXISTS ads (
                    id TEXT PRIMARY KEY,
                    ad_id TEXT,
                    title TEXT NOT NULL,
                    price TEXT,
                    location TEXT,
                    posted_at TEXT,
                    featured TEXT DEFAULT 'No',
                    seller TEXT,
                    condition TEXT,
                    brand TEXT,
                    verified TEXT,
                    specs TEXT,
                    category TEXT DEFAULT 'Electronics & Computers',
                    query_tag TEXT,
                    url TEXT NOT NULL UNIQUE,
                    image_url TEXT,
                    scraped_at TEXT NOT NULL
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_olx_scraped ON ads (scraped_at DESC)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_olx_category ON ads (category)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_olx_location ON ads (location)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_olx_featured ON ads (featured)")
    finally:
        conn.close()


init_db()


def generate_id(url: str, title: str) -> str:
    norm = ((url or "").strip().lower() or (title or "").strip().lower()).encode("utf-8")
    return hashlib.sha256(norm).hexdigest()[:16]


def save_ad_item(item: Dict[str, Any]) -> bool:
    """Insert an OLX ad record if not already present. Returns True if newly inserted."""
    row = dict(item)
    if not row.get("id"):
        row["id"] = generate_id(row.get("url", ""), row.get("title", ""))
    row.setdefault("ad_id", "")
    row.setdefault("price", "Contact Seller")
    row.setdefault("location", "N/A")
    row.setdefault("posted_at", "N/A")
    row.setdefault("featured", "No")
    row.setdefault("seller", "N/A")
    row.setdefault("condition", "N/A")
    row.setdefault("brand", "N/A")
    row.setdefault("verified", "N/A")
    row.setdefault("specs", "N/A")
    row.setdefault("category", "Electronics & Computers")
    row.setdefault("query_tag", "")
    row.setdefault("image_url", "")

    conn = get_connection()
    try:
        with conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR IGNORE INTO ads (
                    id, ad_id, title, price, location, posted_at, featured,
                    seller, condition, brand, verified, specs, category,
                    query_tag, url, image_url, scraped_at
                )
                VALUES (
                    :id, :ad_id, :title, :price, :location, :posted_at, :featured,
                    :seller, :condition, :brand, :verified, :specs, :category,
                    :query_tag, :url, :image_url, :scraped_at
                )
            """, row)
            return cursor.rowcount > 0
    except Exception:
        return False
    finally:
        conn.close()


def query_ads(
    limit: int = 50,
    offset: int = 0,
    category: Optional[str] = None,
    city: Optional[str] = None,
    condition: Optional[str] = None,
    featured_only: bool = False,
    search: Optional[str] = None,
    date: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        q = "SELECT * FROM ads WHERE 1=1"
        params: List[Any] = []

        if category and category.lower() != "all":
            q += " AND LOWER(category) = LOWER(?)"
            params.append(category)

        if city and city.lower() != "all":
            q += " AND LOWER(location) LIKE LOWER(?)"
            params.append(f"%{city}%")

        if condition and condition.lower() != "all":
            q += " AND LOWER(condition) LIKE LOWER(?)"
            params.append(f"%{condition}%")

        if featured_only:
            q += " AND LOWER(featured) = 'yes'"

        if search:
            q += " AND (LOWER(title) LIKE LOWER(?) OR LOWER(location) LIKE LOWER(?) OR LOWER(specs) LIKE LOWER(?) OR LOWER(query_tag) LIKE LOWER(?))"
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
        total = conn.execute("SELECT COUNT(*) FROM ads").fetchone()[0]
        categories = dict(conn.execute("SELECT category, COUNT(*) FROM ads GROUP BY category").fetchall())
        featured_count = conn.execute("SELECT COUNT(*) FROM ads WHERE LOWER(featured) = 'yes'").fetchone()[0]
        locations_sample = dict(conn.execute("SELECT location, COUNT(*) FROM ads WHERE location != 'N/A' GROUP BY location ORDER BY COUNT(*) DESC LIMIT 10").fetchall())
        latest = conn.execute("SELECT MAX(scraped_at) FROM ads").fetchone()[0]
        return {
            "total_ads": total or 0,
            "categories": categories or {},
            "featured_ads_count": featured_count or 0,
            "top_locations": locations_sample or {},
            "last_scraped_at": latest or "",
        }
    except Exception:
        return {
            "total_ads": 0,
            "categories": {},
            "featured_ads_count": 0,
            "top_locations": {},
            "last_scraped_at": "",
        }
    finally:
        conn.close()
