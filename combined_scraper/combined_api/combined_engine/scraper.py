import html as html_lib
import json
import re
import time
import urllib.parse
from datetime import datetime
from typing import Any, Dict, List, Optional

from bs4 import BeautifulSoup

from combined_engine.database import generate_id, save_product_item

PLATFORM_ORDER: List[str] = [
    "amazon",
    "walmart",
    "aliexpress",
    "daraz",
    "flipkart",
    "olx",
    "alibaba",
    "etsy",
]

PLATFORM_META: Dict[str, Dict[str, str]] = {
    "amazon": {"label": "Amazon", "domain": "amazon.com", "region": "Global / US", "currency": "USD"},
    "walmart": {"label": "Walmart", "domain": "walmart.com", "region": "United States", "currency": "USD"},
    "aliexpress": {"label": "AliExpress", "domain": "aliexpress.com", "region": "Global", "currency": "USD"},
    "daraz": {"label": "Daraz", "domain": "daraz.pk", "region": "Pakistan / South Asia", "currency": "PKR"},
    "flipkart": {"label": "Flipkart", "domain": "flipkart.com", "region": "India", "currency": "INR"},
    "olx": {"label": "OLX", "domain": "olx.com.pk", "region": "Pakistan Classifieds", "currency": "PKR"},
    "alibaba": {"label": "Alibaba", "domain": "alibaba.com", "region": "Global B2B Wholesale", "currency": "USD"},
    "etsy": {"label": "Etsy", "domain": "etsy.com", "region": "Global Handmade & Vintage", "currency": "USD"},
}

SUPPORTED_PLATFORMS: List[str] = [PLATFORM_META[k]["label"] for k in PLATFORM_ORDER]

CATEGORY_KEYWORDS: Dict[str, str] = {
    "Electronics": "laptops",
    "Fashion & Apparel": "running shoes",
    "Home & Kitchen": "air fryer",
    "Gaming & Consoles": "gaming headset",
    "Mobile & Accessories": "wireless earbuds",
    "Beauty & Health": "skincare",
    "Industrial & Wholesale": "led lights",
    "Handmade & Vintage": "leather wallet",
}

ROTATING_CATEGORIES: List[str] = list(CATEGORY_KEYWORDS.keys())


def clean_text(val: Any) -> str:
    if val is None:
        return ""
    cleaned = re.sub(r"<[^>]+>", " ", str(val))
    cleaned = html_lib.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def normalize_platform_label(raw: Optional[str]) -> str:
    if not raw:
        return "Amazon"
    low = raw.strip().lower()
    aliases = {
        "az": "amazon",
        "amz": "amazon",
        "wm": "walmart",
        "ali": "aliexpress",
        "ae": "aliexpress",
        "dz": "daraz",
        "fk": "flipkart",
        "ab": "alibaba",
        "et": "etsy",
    }
    key = aliases.get(low, low)
    if key in PLATFORM_META:
        return PLATFORM_META[key]["label"]
    for meta in PLATFORM_META.values():
        if meta["label"].lower() == low:
            return meta["label"]
    return raw.strip()


def parse_platforms_arg(raw: Optional[str]) -> List[str]:
    if not raw:
        return list(PLATFORM_ORDER)
    cleaned = raw.strip().lower()
    if cleaned in ("all", "*"):
        return list(PLATFORM_ORDER)

    aliases = {
        "az": "amazon",
        "amz": "amazon",
        "wm": "walmart",
        "ali": "aliexpress",
        "ae": "aliexpress",
        "dz": "daraz",
        "fk": "flipkart",
        "ab": "alibaba",
        "et": "etsy",
    }
    selected: List[str] = []
    for token in re.split(r"[\s,]+", cleaned):
        if not token:
            continue
        if token.isdigit():
            idx = int(token) - 1
            if 0 <= idx < len(PLATFORM_ORDER):
                plat = PLATFORM_ORDER[idx]
                if plat not in selected:
                    selected.append(plat)
            continue
        plat = aliases.get(token, token)
        if plat in PLATFORM_META and plat not in selected:
            selected.append(plat)
    return selected


def detect_platform_from_url(url: str) -> Optional[str]:
    low = (url or "").lower()
    for key, meta in PLATFORM_META.items():
        if meta["domain"].split(".")[0] in low:
            return key
    return None


def make_unified_record(
    platform: str,
    title: str,
    url: str,
    item_id: str = "N/A",
    price: str = "N/A",
    original_price: str = "N/A",
    discount: str = "N/A",
    rating: str = "N/A",
    reviews: str = "0",
    sales_or_moq: str = "N/A",
    seller_or_brand: str = "N/A",
    location: str = "N/A",
    badges_or_specs: str = "None",
    category: str = "Electronics",
    query_tag: str = "",
    image_url: str = "",
) -> Dict[str, Any]:
    plat_label = normalize_platform_label(platform)
    clean_title = clean_text(title)
    clean_url = (url or "").strip()
    return {
        "id": generate_id(plat_label, clean_url, clean_title),
        "platform": plat_label,
        "item_id": str(item_id or "N/A").strip() or "N/A",
        "title": clean_title,
        "price": clean_text(price) or "N/A",
        "original_price": clean_text(original_price) or "N/A",
        "discount": clean_text(discount) or "N/A",
        "rating": str(rating if rating is not None else "N/A").strip() or "N/A",
        "reviews": str(reviews if reviews is not None else "0").strip() or "0",
        "sales_or_moq": clean_text(sales_or_moq) or "N/A",
        "seller_or_brand": clean_text(seller_or_brand) or "N/A",
        "location": clean_text(location) or "N/A",
        "badges_or_specs": clean_text(badges_or_specs) or "None",
        "category": category or "Electronics",
        "query_tag": query_tag or "",
        "url": clean_url,
        "image_url": (image_url or "").strip(),
        "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def _parse_amazon_html(soup: BeautifulSoup, category: str, query_tag: str) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    for card in soup.select('div[data-component-type="s-search-result"]'):
        asin = card.get("data-asin", "").strip()
        h2 = card.select_one("h2")
        title = clean_text(h2.get_text(" ", strip=True)) if h2 else ""
        if not title:
            continue
        link_el = card.select_one("h2 a") or card.select_one('a[href*="/dp/"]')
        href = (link_el.get("href") or "").strip() if link_el else ""
        url = f"https://www.amazon.com{href}" if href.startswith("/") else (href or f"https://www.amazon.com/dp/{asin}")
        price_el = card.select_one(".a-price .a-offscreen")
        price = clean_text(price_el.get_text()) if price_el else "N/A"
        rating_el = card.select_one(".a-icon-alt")
        rating = "N/A"
        if rating_el:
            m = re.search(r"(\d+(?:\.\d+)?)", rating_el.get_text())
            if m:
                rating = m.group(1)
        rev_el = card.select_one('span[aria-label*="ratings"], a[href*="#customerReviews"] span')
        reviews = clean_text(rev_el.get_text()) if rev_el else "0"
        img_el = card.select_one("img.s-image")
        rec = make_unified_record(
            platform="Amazon",
            title=title,
            url=url,
            item_id=asin or "N/A",
            price=price,
            rating=rating,
            reviews=reviews,
            location="United States",
            category=category,
            query_tag=query_tag,
            image_url=(img_el.get("src") or "") if img_el else "",
        )
        save_product_item(rec)
        items.append(rec)
    return items


def _parse_walmart_html(soup: BeautifulSoup, category: str, query_tag: str) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    nd = soup.select_one("#__NEXT_DATA__")
    if nd and nd.string:
        try:
            payload = json.loads(nd.string)
            stacks = (
                payload.get("props", {})
                .get("pageProps", {})
                .get("initialData", {})
                .get("searchResult", {})
                .get("itemStacks", [])
            )
            for stack in stacks:
                for raw in stack.get("items") or []:
                    title = clean_text(raw.get("name") or "")
                    canon = (raw.get("canonicalUrl") or "").strip()
                    if not title or not canon:
                        continue
                    url = f"https://www.walmart.com{canon.split('?')[0]}" if canon.startswith("/") else canon
                    pinfo = raw.get("priceInfo") or {}
                    price = clean_text(pinfo.get("linePriceDisplay") or raw.get("price") or "N/A")
                    rec = make_unified_record(
                        platform="Walmart",
                        title=title,
                        url=url,
                        item_id=str(raw.get("usItemId") or "N/A"),
                        price=price,
                        rating=str(raw.get("averageRating") or "N/A"),
                        reviews=str(raw.get("numberOfReviews") or "0"),
                        seller_or_brand=raw.get("sellerName") or "Walmart.com",
                        location="United States",
                        category=category,
                        query_tag=query_tag,
                        image_url=(raw.get("imageInfo") or {}).get("thumbnailUrl", ""),
                    )
                    save_product_item(rec)
                    items.append(rec)
        except Exception:
            pass
    return items


def _parse_generic_cards(plat_key: str, soup: BeautifulSoup, category: str, query_tag: str) -> List[Dict[str, Any]]:
    meta = PLATFORM_META.get(plat_key, {"label": plat_key.title(), "domain": f"{plat_key}.com", "region": "Global"})
    items: List[Dict[str, Any]] = []
    for card in soup.select("[data-product-card], article, div.product-card, div[data-item-id]"):
        title_el = card.select_one("[data-title], [data-automation-id='product-title'], h2, h3, .title")
        link_el = card.select_one("a[href]")
        if not title_el or not link_el:
            continue
        title = clean_text(title_el.get_text(" ", strip=True))
        href = (link_el.get("href") or "").strip()
        if not title or not href:
            continue
        if href.startswith("/"):
            url = f"https://www.{meta['domain']}{href}"
        elif href.startswith("//"):
            url = f"https:{href}"
        else:
            url = href
        price_el = card.select_one("[data-price], .price")
        seller_el = card.select_one("[data-seller], .seller")
        loc_el = card.select_one("[data-location], .location")
        img_el = card.select_one("img[src]")
        rec = make_unified_record(
            platform=meta["label"],
            title=title,
            url=url,
            item_id=card.get("data-item-id", "N/A"),
            price=clean_text(price_el.get_text()) if price_el else "N/A",
            seller_or_brand=clean_text(seller_el.get_text()) if seller_el else meta["label"],
            location=clean_text(loc_el.get_text()) if loc_el else meta["region"],
            category=category,
            query_tag=query_tag,
            image_url=(img_el.get("src") or "") if img_el else "",
        )
        save_product_item(rec)
        items.append(rec)
    return items


def parse_platform_html(platform: str, html_text: str, category: str = "Electronics", query_tag: str = "") -> List[Dict[str, Any]]:
    """Parse HTML snippet for any supported platform and save normalized records into combined.db."""
    plat_key = (platform or "amazon").strip().lower()
    soup = BeautifulSoup(html_text or "", "html.parser")
    if plat_key == "amazon":
        parsed = _parse_amazon_html(soup, category, query_tag)
        if parsed:
            return parsed
    elif plat_key == "walmart":
        parsed = _parse_walmart_html(soup, category, query_tag)
        if parsed:
            return parsed
    return _parse_generic_cards(plat_key, soup, category, query_tag)


def build_platform_search_url(plat_key: str, keyword: str, page_num: int = 1) -> str:
    kw_plus = urllib.parse.quote_plus(keyword or "laptops")
    kw_pct = urllib.parse.quote(keyword or "laptops")
    kw_slug = re.sub(r"[^a-zA-Z0-9]+", "-", (keyword or "laptops").strip().lower()).strip("-") or "laptops"

    urls = {
        "amazon": f"https://www.amazon.com/s?k={kw_plus}&page={page_num}",
        "walmart": f"https://www.walmart.com/search?q={kw_plus}&page={page_num}",
        "aliexpress": f"https://www.aliexpress.com/wholesale?SearchText={kw_plus}&page={page_num}",
        "daraz": f"https://www.daraz.pk/catalog/?q={kw_plus}&page={page_num}",
        "flipkart": f"https://www.flipkart.com/search?q={kw_plus}&page={page_num}",
        "olx": f"https://www.olx.com.pk/items/q-{kw_slug}?page={page_num}",
        "alibaba": f"https://www.alibaba.com/trade/search?SearchText={kw_pct}&page={page_num}",
        "etsy": f"https://www.etsy.com/search?q={kw_plus}&page={page_num}",
    }
    return urls.get(plat_key, f"https://www.amazon.com/s?k={kw_plus}")


def fetch_live_combined(
    keyword: str = "laptops",
    platforms: Optional[List[str]] = None,
    category: str = "Electronics",
    max_pages: int = 1,
    limit_per_platform: int = 15,
    headless: bool = True,
) -> List[Dict[str, Any]]:
    """
    Live Playwright extraction across selected platforms (best-effort; skips blocked/CAPTCHA pages
    without bypassing protections and falls back cleanly).
    """
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return []

    target_keys = parse_platforms_arg(",".join(platforms)) if platforms else list(PLATFORM_ORDER)
    collected: List[Dict[str, Any]] = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=headless,
                args=["--disable-blink-features=AutomationControlled"],
            )
            context = browser.new_context(
                viewport={"width": 1366, "height": 800},
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
                ),
            )
            page = context.new_page()
            for pk in target_keys:
                for pg in range(1, max(1, max_pages) + 1):
                    target_url = build_platform_search_url(pk, keyword, pg)
                    try:
                        page.goto(target_url, wait_until="domcontentloaded", timeout=25000)
                        page.wait_for_timeout(1500)
                        html = page.content()
                        lower_html = html.lower()
                        if any(tok in lower_html for tok in ("captcha", "datadome", "robot or human")):
                            break
                        parsed = parse_platform_html(pk, html, category=category, query_tag=keyword)
                        collected.extend(parsed[:limit_per_platform])
                    except Exception:
                        break
                    time.sleep(0.5)
            context.close()
            browser.close()
    except Exception:
        return collected

    return collected
