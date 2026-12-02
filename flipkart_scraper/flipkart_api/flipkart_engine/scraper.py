import os
import re
import html as html_lib
import urllib.parse
from datetime import datetime
from typing import List, Dict, Any, Tuple

from bs4 import BeautifulSoup
from flipkart_engine.database import generate_id, save_product_item

CATEGORY_KEYWORDS = {
    "Electronics": "laptops",
    "Smartphones": "5g smartphones",
    "Audio & Earbuds": "bluetooth earbuds",
    "Home Appliances": "washing machine",
    "Fashion & Footwear": "running shoes",
    "Smartwatches": "smart watch",
    "Tablets & Accessories": "android tablet",
}

ROTATING_CATEGORIES = list(CATEGORY_KEYWORDS.keys())


def clean_text(val: Any) -> str:
    if val is None:
        return ""
    cleaned = re.sub(r"<[^>]+>", " ", str(val))
    cleaned = html_lib.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def clean_flipkart_url(raw_href: str) -> str:
    if not raw_href:
        return "N/A"
    u = raw_href.strip()
    if u.startswith("//"):
        u = "https:" + u
    elif u.startswith("/"):
        u = "https://www.flipkart.com" + u
    base = u.split("?")[0]
    pid_m = re.search(r"[?&]pid=([A-Z0-9]+)", u)
    if pid_m:
        return f"{base}?pid={pid_m.group(1)}"
    return base


def parse_flipkart_html(html_text: str, category: str = "Electronics", query_tag: str = "") -> Tuple[List[Dict[str, Any]], bool]:
    """Parse Flipkart HTML cards across both List View (laptops/mobiles) and Grid View (fashion/home)."""
    soup = BeautifulSoup(html_text, "html.parser")
    cards = soup.select("div[data-id]")

    price_re = re.compile(r"^₹[\d,]+$")
    offer_keywords = ("deal", "offer", "only ", "left", "exchange", "coming soon", "bank", "lowest", "saver", "best seller", "bestseller")

    seen = set()
    extracted: List[Dict[str, Any]] = []
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for c in cards:
        pid = (c.get("data-id") or "").strip()
        link_el = c.select_one("a[href*='/p/']")
        if not link_el:
            continue
        url = clean_flipkart_url(link_el.get("href") or "")
        key = pid or url
        if not key or key in seen:
            continue
        seen.add(key)

        lines = [clean_text(x) for x in (c.get_text("\n") or "").splitlines() if clean_text(x)]
        lis = [clean_text(li.get_text(" ", strip=True)) for li in c.select("ul li") if clean_text(li.get_text())]

        prices = []
        disc_nodes = []
        for el in c.select("div, span"):
            if el.find(True) is not None:
                continue
            txt = clean_text(el.get_text(strip=True))
            if price_re.match(txt) and txt not in prices:
                prices.append(txt)
            elif re.search(r"%\s*off", txt, re.IGNORECASE):
                disc_nodes.append(txt)

        price = prices[0] if len(prices) >= 1 else "N/A"
        orig_price = prices[1] if len(prices) >= 2 else "N/A"
        discount = disc_nodes[0] if disc_nodes else "N/A"

        rating_el = c.select_one("[id*='productRating'], div[class*='XQDdHH'], span[id*='productRating']")
        rating = clean_text(rating_el.get_text(strip=True)) if rating_el else "N/A"
        if not rating:
            rating = "N/A"

        ratings_count = "0"
        reviews_count = "0"
        for ln in lines:
            if "ratings" in ln.lower() or "reviews" in ln.lower():
                clean_ln = ln[len(rating):].strip() if rating != "N/A" and ln.startswith(rating) else ln
                m_rat = re.search(r"([\d,]+)\s*Ratings?", clean_ln, re.IGNORECASE)
                m_rev = re.search(r"([\d,]+)\s*Reviews?", clean_ln, re.IGNORECASE)
                if m_rat:
                    ratings_count = m_rat.group(1)
                if m_rev:
                    reviews_count = m_rev.group(1)
                break

        anchor_with_title = c.select_one("a[title]")
        img_el = c.select_one("img")
        title = clean_text(anchor_with_title.get("title")) if anchor_with_title else ""
        if not title and img_el:
            title = clean_text(img_el.get("alt"))
        if not title:
            for ln in lines:
                low = ln.lower()
                if low in ("add to compare", "coming soon", "sponsored") or "₹" in ln or "ratings" in low or "% off" in low:
                    continue
                if len(ln) >= 6:
                    title = ln
                    break
        else:
            if lines and lines[0] != title and len(lines[0]) <= 30 and "₹" not in lines[0] and lines[0].lower() not in ("add to compare", "coming soon", "sponsored"):
                if not title.lower().startswith(lines[0].lower()):
                    title = f"{lines[0]} {title}"

        if not title or len(title) < 3:
            continue

        badges = []
        for ln in lines:
            low = ln.lower()
            if ln == title or ln in lis or "₹" in ln or "ratings" in low or low == "add to compare":
                continue
            if any(k in low for k in offer_keywords) and ln not in badges:
                badges.append(ln)

        image_url = ""
        if img_el:
            image_url = (img_el.get("src") or img_el.get("data-src") or "").strip()

        item = {
            "id": generate_id(url, title),
            "pid": pid or url,
            "title": title,
            "price": price,
            "original_price": orig_price,
            "discount": discount,
            "rating": rating,
            "ratings_count": ratings_count,
            "reviews_count": reviews_count,
            "highlights": " | ".join(lis[:6]) if lis else "N/A",
            "badges": " | ".join(badges[:4]) if badges else "None",
            "category": category or "Electronics",
            "query_tag": query_tag or "",
            "url": url,
            "image_url": image_url,
            "scraped_at": now_str,
        }
        save_product_item(item)
        extracted.append(item)

    next_el = soup.find("a", string=re.compile(r"^\s*Next\s*$", re.IGNORECASE))
    return extracted, bool(next_el)


def fetch_live_flipkart(
    keyword: str = "laptops",
    category: str = "Electronics",
    limit: int = 20,
    max_pages: int = 1,
    headless: bool = False,
) -> List[Dict[str, Any]]:
    """
    Live Playwright fetch from Flipkart.com supporting List & Grid views.
    Stops cleanly without bypassing CAPTCHAs/reCAPTCHA if encountered.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return []

    kw = (keyword or "laptops").strip()
    encoded_kw = urllib.parse.quote_plus(kw)
    session_dir = os.path.join(os.path.expanduser("~"), ".flipkart_api_session")
    os.makedirs(session_dir, exist_ok=True)

    collected: List[Dict[str, Any]] = []
    seen = set()

    try:
        with sync_playwright() as p:
            launch_kwargs = {
                "user_data_dir": session_dir,
                "headless": headless,
                "args": ["--disable-blink-features=AutomationControlled", "--start-maximized"],
                "viewport": None,
            }
            try:
                context = p.chromium.launch_persistent_context(channel="chrome", **launch_kwargs)
            except Exception:
                context = p.chromium.launch_persistent_context(**launch_kwargs)

            page = context.pages[0] if context.pages else context.new_page()
            try:
                for page_idx in range(1, max(1, max_pages) + 1):
                    url = f"https://www.flipkart.com/search?q={encoded_kw}" + (f"&page={page_idx}" if page_idx > 1 else "")
                    page.goto(url, wait_until="domcontentloaded", timeout=40000)
                    page.wait_for_timeout(3200)

                    # Dismiss optional login modal
                    try:
                        close_btn = page.locator("button:has-text('✕'), span[role='button']:has-text('✕'), button._2KpZ6l._2doB4z").first
                        if close_btn.count() > 0 and close_btn.is_visible():
                            close_btn.click(timeout=1500)
                    except Exception:
                        pass

                    title_low = (page.title() or "").lower()
                    if any(w in title_low for w in ("recaptcha", "captcha", "access denied")):
                        break

                    try:
                        for frac in (0.4, 0.8, 1.0):
                            page.evaluate(f"window.scrollTo(0, document.body.scrollHeight * {frac});")
                            page.wait_for_timeout(700)
                    except Exception:
                        pass

                    items, has_next = parse_flipkart_html(page.content(), category=category, query_tag=kw)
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
