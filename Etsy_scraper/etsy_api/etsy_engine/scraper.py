import os
import re
import html as html_lib
import urllib.parse
from datetime import datetime
from typing import List, Dict, Any, Tuple

from bs4 import BeautifulSoup
from etsy_engine.database import generate_id, save_listing_item

CATEGORY_KEYWORDS = {
    "Handmade & Tech": "laptops",
    "Jewelry & Rings": "handmade silver ring",
    "Home Decor": "wall art",
    "Vintage Finds": "vintage camera",
    "Custom Gifts": "personalized mug",
    "Digital Downloads": "printable planner",
    "Apparel & Bags": "leather tote bag",
}

ROTATING_CATEGORIES = list(CATEGORY_KEYWORDS.keys())

BADGE_TYPES = ["Bestseller", "Star Seller", "Free shipping", "Popular now", "Etsy's Pick"]


def clean_text(val: Any) -> str:
    if val is None:
        return ""
    cleaned = re.sub(r"<[^>]+>", " ", str(val))
    cleaned = html_lib.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def extract_listing_id(url: str) -> str:
    m = re.search(r"/listing/(\d+)", url or "")
    return m.group(1) if m else ""


def parse_etsy_html(html_text: str, category: str = "Handmade & Tech", query_tag: str = "") -> Tuple[List[Dict[str, Any]], bool]:
    soup = BeautifulSoup(html_text, "html.parser")
    card_selectors = [
        "div.wt-listing-card",
        "div.v2-listing-card",
        "div[data-component='listing-card']",
        "div[data-palette-listing-id]",
        "li.wt-list-unstyled",
        "[data-search-results-container] li",
    ]

    cards = []
    for sel in card_selectors:
        found = soup.select(sel)
        if len(found) >= 1:
            cards = found
            break

    if not cards:
        cards = soup.find_all(
            lambda tag: tag.name in ("div", "li")
            and any(c in tag.get("class", []) for c in ("wt-listing-card", "v2-listing-card", "listing-card"))
        )

    extracted: List[Dict[str, Any]] = []
    seen_urls = set()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for c in cards:
        link_el = c.select_one("a.listing-link") or c.select_one("a[href*='/listing/']") or c.select_one("a[data-listing-id]")
        url = ""
        if link_el and link_el.get("href"):
            raw_url = link_el["href"].strip()
            if raw_url.startswith("/"):
                raw_url = "https://www.etsy.com" + raw_url
            url = raw_url.split("?")[0]

        if url in seen_urls and url:
            continue

        title_el = (
            c.select_one("h2")
            or c.select_one("h3")
            or c.select_one(".v2-listing-card__title")
            or c.select_one("[class*='listing-card__title']")
            or c.select_one("a.listing-link")
        )
        title = clean_text(title_el.get_text(" ", strip=True) if title_el else "")
        if not title or len(title) < 3 or "Shop on Etsy" in title:
            continue

        if not url:
            url = f"https://www.etsy.com/search?q={urllib.parse.quote_plus(title[:40])}"
        seen_urls.add(url)

        listing_id = (c.get("data-palette-listing-id") or c.get("data-listing-id") or "").strip() or extract_listing_id(url)

        price_val_el = c.select_one(".currency-value, [class*='currency-value']")
        price_sym_el = c.select_one(".currency-symbol, [class*='currency-symbol']")
        raw_price_el = c.select_one("p.wt-text-title-01, span.wt-text-title-01")
        if price_val_el:
            sym = clean_text(price_sym_el.get_text(strip=True) if price_sym_el else "$")
            val = clean_text(price_val_el.get_text(strip=True))
            price = f"{sym}{val}"
        elif raw_price_el:
            price = clean_text(raw_price_el.get_text(" ", strip=True))
        else:
            price = "N/A"

        orig_el = c.select_one(".wt-text-strikethrough, [class*='strike'], del")
        original_price = clean_text(orig_el.get_text(strip=True)) if orig_el else "N/A"

        shop_el = (
            c.select_one("p.wt-text-caption")
            or c.select_one("span.shop-name")
            or c.select_one("[class*='shop-name']")
            or c.select_one("p[class*='seller']")
        )
        shop_name = "N/A"
        if shop_el:
            stxt = re.sub(r"Ad by\s*", "", clean_text(shop_el.get_text(" ", strip=True)), flags=re.IGNORECASE).strip()
            if stxt:
                shop_name = stxt

        rating_el = c.select_one("[class*='rating'], input[name='rating'], [class*='stars']")
        review_el = c.select_one("span.wt-text-body-smaller, [class*='review-count']")
        rating = "N/A"
        if rating_el:
            if rating_el.name == "input" and rating_el.get("value"):
                rating = rating_el["value"]
            else:
                m = re.search(r"([\d\.]+)", rating_el.get_text(strip=True))
                if m:
                    rating = m.group(1)
        if review_el and rating != "N/A":
            rc = clean_text(review_el.get_text(strip=True))
            if rc:
                rating = f"{rating} {rc}"

        badges = []
        for b in c.select("span.wt-badge, [class*='badge'], span[class*='wt-text-caption--bold']"):
            btxt = clean_text(b.get_text(strip=True))
            if any(w in btxt.lower() for w in ("bestseller", "star seller", "free shipping", "popular", "sale", "etsy's pick")):
                if btxt not in badges:
                    badges.append(btxt)
        badge_str = " | ".join(badges) if badges else "None"

        img_el = c.select_one("img.wt-width-full") or c.select_one("img[class*='listing']") or c.select_one("img")
        image_url = ""
        if img_el:
            raw_img = (img_el.get("src") or img_el.get("data-src") or "").strip()
            if raw_img.startswith("//"):
                raw_img = "https:" + raw_img
            image_url = raw_img.split("?")[0] if "?" in raw_img else raw_img

        item = {
            "id": generate_id(url, title),
            "listing_id": listing_id,
            "title": title,
            "price": price,
            "original_price": original_price,
            "shop_name": shop_name,
            "rating": rating,
            "badges": badge_str,
            "category": category or "Handmade & Tech",
            "query_tag": query_tag or "",
            "url": url,
            "image_url": image_url,
            "scraped_at": now_str,
        }
        save_listing_item(item)
        extracted.append(item)

    next_btn = soup.select_one("a[data-direction='next'], nav.wt-pagination a[aria-label*='next'], a.wt-pagination__btn--next")
    has_next = bool(
        next_btn
        and "is-disabled" not in " ".join(next_btn.get("class", []))
        and next_btn.get("aria-disabled") != "true"
    )
    return extracted, has_next


def fetch_live_etsy(
    keyword: str = "laptops",
    category: str = "Handmade & Tech",
    limit: int = 20,
    max_pages: int = 1,
    headless: bool = False,
) -> List[Dict[str, Any]]:
    """
    Live Playwright fetch from Etsy search using persistent Chrome profile.
    Stops cleanly without bypassing DataDome/CAPTCHA if verification appears.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return []

    kw = (keyword or "laptops").strip()
    encoded_kw = urllib.parse.quote_plus(kw)
    session_dir = os.path.join(os.path.expanduser("~"), ".etsy_api_session")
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
                        url = f"https://www.etsy.com/search?q={encoded_kw}&ref=search_bar"
                    else:
                        url = f"https://www.etsy.com/search?q={encoded_kw}&ref=pagination&page={page_idx}"

                    page.goto(url, wait_until="domcontentloaded", timeout=45000)
                    page.wait_for_timeout(3000)

                    html_text = page.content()
                    low = html_text.lower()
                    if any(m in low for m in ("captcha-delivery.com", "geo.captcha-delivery.com", "access is temporarily restricted", "please enable js and disable any ad blocker")):
                        # Never bypass DataDome / CAPTCHA challenges; stop cleanly
                        break

                    try:
                        for frac in (0.35, 0.70, 1.0):
                            page.evaluate(f"window.scrollTo(0, document.body.scrollHeight * {frac});")
                            page.wait_for_timeout(700)
                    except Exception:
                        pass

                    items, has_next = parse_etsy_html(page.content(), category=category, query_tag=kw)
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
