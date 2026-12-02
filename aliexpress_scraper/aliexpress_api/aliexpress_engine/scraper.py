import os
import re
import html as html_lib
import urllib.parse
from datetime import datetime
from typing import List, Dict, Any, Tuple

from bs4 import BeautifulSoup
from aliexpress_engine.database import generate_id, save_product_item

CATEGORY_KEYWORDS = {
    "Electronics": "laptops",
    "Mobile Accessories": "phone charger",
    "Smart Home": "smart watch",
    "Gaming & Peripherals": "mechanical keyboard",
    "Audio & Earbuds": "wireless earbuds",
    "Fashion & Apparel": "mens jacket",
    "Tools & Hardware": "cordless drill",
}

ROTATING_CATEGORIES = list(CATEGORY_KEYWORDS.keys())


def clean_text(val: Any) -> str:
    if val is None:
        return ""
    cleaned = re.sub(r"<[^>]+>", " ", str(val))
    cleaned = html_lib.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def extract_item_id(url: str) -> str:
    m = re.search(r"/item/(\d+)\.html", url or "")
    return m.group(1) if m else ""


def parse_aliexpress_html(html_text: str, category: str = "Electronics", query_tag: str = "") -> Tuple[List[Dict[str, Any]], bool]:
    """Parse AliExpress search result HTML cards cleanly into normalized records."""
    soup = BeautifulSoup(html_text, "html.parser")
    links = soup.select("a[href*='/item/']")

    price_re = re.compile(r"^(?:Rs\.?|PKR|US\s*\$|\$|EUR|GBP|AED|SAR|USD)\s*[\d,]+(?:\.\d+)?$", re.IGNORECASE)
    discount_re = re.compile(r"^-\d{1,2}%$")
    rating_re = re.compile(r"^[1-5]\.\d$")

    seen_ids = set()
    extracted: List[Dict[str, Any]] = []
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for a in links:
        raw_href = (a.get("href") or "").strip()
        item_id = extract_item_id(raw_href) or raw_href.split("?")[0]
        if not item_id or item_id in seen_ids:
            continue
        seen_ids.add(item_id)

        # Walk up to product card container
        box = a
        for _ in range(6):
            parent = box.parent
            if parent is None:
                break
            p_links = parent.select("a[href*='/item/']")
            uniq = {extract_item_id(pl.get("href") or "") or (pl.get("href") or "").split("?")[0] for pl in p_links}
            if len(uniq) > 1:
                break
            box = parent

        title_el = box.select_one("h3, h2, h1, [class*='title']")
        title = clean_text(title_el.get_text(" ", strip=True) if title_el else "")
        if not title:
            title = clean_text(a.get("title") or a.get_text(" ", strip=True))

        lines = [clean_text(ln) for ln in (box.get_text("\n") or "").splitlines() if clean_text(ln)]
        prices: List[str] = []
        discount = "N/A"
        rating = "N/A"
        sold = "N/A"
        promos: List[str] = []

        for ln in lines:
            low = ln.lower()
            if ln == title or low == "ad":
                continue
            if price_re.match(ln):
                if ln not in prices:
                    prices.append(ln)
                continue
            if discount_re.match(ln):
                discount = ln
                continue
            if rating_re.match(ln) and rating == "N/A":
                rating = ln
                continue
            if "sold" in low and len(ln) <= 25:
                sold = ln
                continue
            if not title and len(ln) >= 15:
                title = ln
                continue
            if len(ln) <= 45 and ln not in promos:
                promos.append(ln)

        if not title or len(title) < 4:
            continue

        if raw_href.startswith("//"):
            raw_href = "https:" + raw_href
        elif raw_href.startswith("/"):
            raw_href = "https://www.aliexpress.com" + raw_href

        clean_url = f"https://www.aliexpress.com/item/{item_id}.html" if item_id.isdigit() else raw_href.split("?")[0]

        store_el = box.select_one("a[href*='/store/'], [class*='store']")
        store = clean_text(store_el.get_text(" ", strip=True) if store_el else "") or "N/A"

        img_el = box.select_one("img")
        img_url = ""
        if img_el:
            raw_img = (img_el.get("src") or img_el.get("data-src") or "").strip()
            if raw_img.startswith("//"):
                raw_img = "https:" + raw_img
            img_url = raw_img

        item = {
            "id": generate_id(clean_url, title),
            "item_id": item_id if item_id.isdigit() else "",
            "title": title,
            "price": prices[0] if len(prices) >= 1 else "N/A",
            "original_price": prices[1] if len(prices) >= 2 else "N/A",
            "discount": discount,
            "sold": sold,
            "rating": rating,
            "shipping_promo": " | ".join(promos[:3]) if promos else "Standard",
            "store": store,
            "category": category or "Electronics",
            "query_tag": query_tag or "",
            "url": clean_url,
            "image_url": img_url,
            "scraped_at": now_str,
        }
        extracted.append(item)
        save_product_item(item)

    next_btn = soup.select_one(".comet-pagination-next, li.comet-pagination-next, button[aria-label*='next' i]")
    has_next = bool(
        next_btn
        and "disabled" not in " ".join(next_btn.get("class", []))
        and next_btn.get("aria-disabled") != "true"
    ) or len(extracted) >= 20

    return extracted, has_next


def fetch_live_aliexpress(
    keyword: str = "laptops",
    category: str = "Electronics",
    limit: int = 20,
    max_pages: int = 1,
    headless: bool = False,
) -> List[Dict[str, Any]]:
    """
    Live Playwright fetch from AliExpress search using Chrome persistent context.
    Stops cleanly without bypassing CAPTCHAs if verification appears.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return []

    kw = (keyword or "laptops").strip()
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", kw).strip("-").lower() or "products"
    encoded_kw = urllib.parse.quote_plus(kw)

    session_dir = os.path.join(os.path.expanduser("~"), ".aliexpress_api_session")
    os.makedirs(session_dir, exist_ok=True)

    collected: List[Dict[str, Any]] = []
    seen = set()

    try:
        with sync_playwright() as p:
            launch_kwargs = {
                "user_data_dir": session_dir,
                "headless": headless,
                "args": ["--disable-blink-features=AutomationControlled", "--start-maximized"],
                "no_viewport": True,
                "locale": "en-US",
            }
            try:
                context = p.chromium.launch_persistent_context(channel="chrome", **launch_kwargs)
            except Exception:
                context = p.chromium.launch_persistent_context(**launch_kwargs)

            page = context.pages[0] if context.pages else context.new_page()
            try:
                for page_idx in range(1, max(1, max_pages) + 1):
                    if page_idx == 1:
                        target_url = f"https://www.aliexpress.com/w/wholesale-{slug}.html?SearchText={encoded_kw}"
                    else:
                        target_url = f"https://www.aliexpress.com/w/wholesale-{slug}.html?page={page_idx}&g=y&SearchText={encoded_kw}"

                    page.goto(target_url, wait_until="domcontentloaded", timeout=45000)
                    page.wait_for_timeout(3000)

                    curr_url = page.url.lower()
                    title_low = (page.title() or "").lower()
                    if any(w in curr_url or w in title_low for w in ("punish", "captcha", "verify", "_____tmd_____")):
                        break

                    try:
                        for frac in (0.35, 0.70, 1.0):
                            page.evaluate(f"window.scrollTo(0, document.body.scrollHeight * {frac});")
                            page.wait_for_timeout(800)
                    except Exception:
                        pass

                    items, has_next = parse_aliexpress_html(page.content(), category=category, query_tag=kw)
                    for it in items:
                        if it["id"] not in seen:
                            seen.add(it["id"])
                            collected.append(it)
                            if len(collected) >= limit:
                                break

                    if len(collected) >= limit or not has_next:
                        break
            finally:
                try:
                    context.close()
                except Exception:
                    pass
    except Exception:
        return collected[:limit]

    return collected[:limit]
