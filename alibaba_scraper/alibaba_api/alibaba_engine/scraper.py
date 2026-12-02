import os
import re
import html as html_lib
import time
import urllib.parse
from datetime import datetime
from typing import List, Dict, Any, Tuple

from bs4 import BeautifulSoup
from alibaba_engine.database import generate_id, save_product_item

CATEGORY_KEYWORDS = {
    "Electronics": "laptops",
    "Consumer Tech": "smart watch",
    "Solar & Energy": "solar panel",
    "Apparel & Fashion": "leather jacket",
    "Machinery & Industrial": "cnc machine",
    "Packaging & Printing": "custom packaging box",
    "Home & Garden": "led lamp",
}

ROTATING_CATEGORIES = list(CATEGORY_KEYWORDS.keys())

SUPPLIER_REGIONS = ["CN", "US", "PK", "IN", "TR", "VN", "TW", "HK", "KR", "DE"]


def clean_text(val: Any) -> str:
    if val is None:
        return ""
    cleaned = re.sub(r"<[^>]+>", " ", str(val))
    cleaned = html_lib.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def infer_country_from_years(years_str: str, fallback: str = "N/A") -> str:
    if not years_str:
        return fallback
    m = re.search(r"\b([A-Z]{2})\b\s*$", years_str.strip())
    return m.group(1) if m else fallback


def parse_alibaba_html(html: str, category: str = "General", query_tag: str = "") -> Tuple[List[Dict[str, Any]], bool]:
    soup = BeautifulSoup(html, "html.parser")
    card_selectors = [
        ".search-card-e-wrapper",
        "div[data-content='ab-card']",
        "div[class*='search-card']",
        ".app-organic-search__list > div",
        ".fy23-search-card",
        "div[class*='organic-offer-card']",
        "div[class*='product-card']",
    ]

    cards = []
    for sel in card_selectors:
        found = soup.select(sel)
        if len(found) >= 2:
            cards = found
            break

    if not cards:
        cards = soup.find_all(
            lambda tag: tag.name == "div"
            and any(c in tag.get("class", []) for c in ["card-info", "list-no-v2-item", "search-card-e-wrapper"])
        )

    extracted: List[Dict[str, Any]] = []
    seen_urls = set()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for c in cards:
        title_el = (
            c.select_one(".search-card-e-title")
            or c.select_one("h2")
            or c.select_one("a[class*='title']")
            or c.select_one("[class*='search-card-title']")
            or c.select_one("[class*='subject']")
        )
        title = clean_text(title_el.get_text(" ", strip=True) if title_el else "")
        if not title or len(title) < 4:
            continue

        link_el = (
            c.select_one("a.search-card-e-slider__link")
            or c.select_one("h2 a")
            or c.select_one("a[href*='/product-detail/']")
            or c.select_one("a[href*='/p-detail/']")
            or c.select_one("a[href*='alibaba.com']")
            or (title_el if title_el and title_el.name == "a" else None)
        )
        url = ""
        if link_el and link_el.get("href"):
            raw_url = link_el["href"]
            if raw_url.startswith("//"):
                raw_url = "https:" + raw_url
            elif raw_url.startswith("/"):
                raw_url = "https://www.alibaba.com" + raw_url
            url = raw_url.split("?")[0] if "?" in raw_url else raw_url

        if not url:
            url = f"https://www.alibaba.com/trade/search?searchText={urllib.parse.quote_plus(title[:60])}"
        if url in seen_urls:
            continue
        seen_urls.add(url)

        price_el = (
            c.select_one(".search-card-e-price-main")
            or c.select_one("div[class*='price-main']")
            or c.select_one("div[class*='price']")
            or c.select_one("[class*='elements-title-normal__price']")
            or c.select_one("span[class*='price']")
        )
        price = clean_text(price_el.get_text(" ", strip=True) if price_el else "") or "Contact Supplier"

        moq_el = (
            c.select_one(".search-card-e-moq")
            or c.select_one("div[class*='moq']")
            or c.select_one("[class*='min-order']")
            or c.select_one("[class*='element-moq']")
            or c.select_one("span[class*='moq']")
        )
        moq = clean_text(moq_el.get_text(" ", strip=True) if moq_el else "") or "N/A"

        company_el = (
            c.select_one(".search-card-e-company")
            or c.select_one("div[class*='company'] a")
            or c.select_one("a[class*='company-name']")
            or c.select_one("[class*='supplier-name']")
            or c.select_one("[class*='company-name']")
        )
        supplier = clean_text(company_el.get_text(" ", strip=True) if company_el else "") or "N/A"

        years_el = c.select_one("[class*='supplier-year'], [class*='year']")
        years = clean_text(years_el.get_text(" ", strip=True) if years_el else "") or "N/A"

        country_el = c.select_one("[class*='country'], [class*='supplier-country']")
        country = clean_text(country_el.get_text(" ", strip=True) if country_el else "")
        if not country or country == "N/A":
            country = infer_country_from_years(years, "N/A")

        verified = "Yes" if c.select_one("[class*='verified'], [class*='Verified']") else "No"
        trade_assurance = "Yes" if c.select_one("[class*='trade-assurance'], [class*='ta-icon']") else "No"

        rating_el = c.select_one("[class*='review-score'], [class*='rating'], [class*='score']")
        rating = clean_text(rating_el.get_text(" ", strip=True) if rating_el else "") or "N/A"

        img_el = (
            c.select_one("img.search-card-e-slider__img")
            or c.select_one("img[class*='image']")
            or c.select_one("img")
        )
        image_url = ""
        if img_el:
            raw_img = img_el.get("src") or img_el.get("data-src") or ""
            if raw_img.startswith("//"):
                raw_img = "https:" + raw_img
            image_url = raw_img.split("?")[0] if "?" in raw_img else raw_img

        item = {
            "id": generate_id(url, title),
            "title": title,
            "price": price,
            "moq": moq,
            "supplier": supplier,
            "years": years,
            "country": country,
            "verified": verified,
            "trade_assurance": trade_assurance,
            "rating": rating,
            "category": category or "General",
            "query_tag": query_tag or "",
            "url": url,
            "image_url": image_url,
            "scraped_at": now_str,
        }
        extracted.append(item)
        save_product_item(item)

    has_next = False
    next_btn = soup.select_one(".searchx-pagination .pagination-item.next, [class*='pagination'] .next")
    if next_btn:
        classes = next_btn.get("class", [])
        if "disabled" not in classes and next_btn.get("aria-disabled", "false") != "true":
            has_next = True
    else:
        has_next = len(extracted) > 0

    return extracted, has_next


def fetch_live_alibaba(
    keyword: str = "laptops",
    category: str = "Electronics",
    limit: int = 20,
    max_pages: int = 1,
    headless: bool = False,
) -> List[Dict[str, Any]]:
    """
    Live Playwright fetch from Alibaba search using the persistent Chrome session pattern.
    Stops cleanly without bypassing if Alibaba serves a CAPTCHA/punish page.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return []

    encoded_kw = urllib.parse.quote_plus(keyword or "laptops")
    target_url = f"https://www.alibaba.com/trade/search?tab=all&searchText={encoded_kw}"
    session_dir = os.path.join(os.path.expanduser("~"), ".alibaba_api_session")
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
                page.goto(target_url, wait_until="domcontentloaded", timeout=45000)
                page.wait_for_timeout(3500)

                for page_idx in range(1, max(1, max_pages) + 1):
                    curr_url = page.url.lower()
                    title_lower = (page.title() or "").lower()
                    if any(w in curr_url or w in title_lower for w in ("punish", "captcha", "verify", "_____tmd_____")):
                        # Never bypass CAPTCHAs; stop live crawl cleanly
                        break

                    try:
                        page.evaluate("window.scrollTo(0, document.body.scrollHeight / 2);")
                        page.wait_for_timeout(700)
                        page.evaluate("window.scrollTo(0, document.body.scrollHeight);")
                        page.wait_for_timeout(900)
                    except Exception:
                        pass

                    items, has_next = parse_alibaba_html(page.content(), category=category, query_tag=keyword)
                    for it in items:
                        if it["id"] not in seen:
                            seen.add(it["id"])
                            collected.append(it)
                            if len(collected) >= limit:
                                break

                    if len(collected) >= limit or not has_next or page_idx >= max_pages:
                        break

                    next_loc = page.locator(".searchx-pagination .pagination-item.next:not(.disabled), [class*='pagination'] .next:not(.disabled)").first
                    if next_loc.count() > 0:
                        next_loc.scroll_into_view_if_needed()
                        next_loc.click(force=True)
                        page.wait_for_timeout(3000)
                    else:
                        break
            finally:
                try:
                    context.close()
                except Exception:
                    pass
    except Exception:
        return collected[:limit]

    return collected[:limit]
