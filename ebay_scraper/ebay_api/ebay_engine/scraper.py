import re
import time
import html as html_lib
import shutil
import tempfile
import urllib.parse
from datetime import datetime
from typing import List, Dict, Any, Tuple

from bs4 import BeautifulSoup
from ebay_engine.database import generate_id, save_listing_item

CATEGORY_KEYWORDS = {
    "Electronics": "laptops",
    "Watches & Jewelry": "watches",
    "Smartphones": "iphone 15",
    "Cameras & Photo": "mirrorless camera",
    "Collectibles": "vintage coins",
    "Fashion & Sneakers": "nike sneakers",
    "Home & Garden": "dyson vacuum",
}

ROTATING_CATEGORIES = list(CATEGORY_KEYWORDS.keys())

CONDITION_PARAM_MAP = {
    "all": "",
    "new": "1000",
    "refurbished": "2000",
    "used": "3000",
}


def clean_text(val: Any) -> str:
    if val is None:
        return ""
    cleaned = re.sub(r"<[^>]+>", " ", str(val))
    cleaned = html_lib.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _clean_ebay_title(title: str) -> str:
    t = clean_text(title)
    t = re.sub(r"\s*Opens in a new window or tab\s*$", "", t, flags=re.IGNORECASE)
    t = re.sub(r"^New Listing\s*", "", t, flags=re.IGNORECASE)
    return t.strip()


def _extract_item_id_from_url(url: str) -> str:
    m = re.search(r"/itm/(?:[^/]+/)?(\d{9,15})", url or "")
    return m.group(1) if m else ""


def _parse_s_card(card, category: str = "Electronics", query_tag: str = "") -> Dict[str, Any] | None:
    link_el = card.select_one("a.s-card__link[href*='/itm/']") or card.select_one("a[href*='/itm/']")
    url = link_el.get("href", "").strip() if link_el else ""
    if not url:
        return None
    clean_url = url.split("?")[0] if "/itm/" in url else url
    item_id = (card.get("data-listingid") or "").strip() or _extract_item_id_from_url(url)

    title_el = card.select_one(".s-card__title") or link_el
    title = _clean_ebay_title(title_el.get_text(" ", strip=True) if title_el else "")
    if not title or title.lower().startswith("shop on ebay"):
        return None

    price_el = card.select_one("span.s-card__price")
    price = clean_text(price_el.get_text(" ", strip=True) if price_el else "")

    subtitles = []
    for sub in card.select(".s-card__subtitle-row .s-card__subtitle"):
        txt = clean_text(sub.get_text(" ", strip=True))
        if txt and txt not in subtitles:
            subtitles.append(txt)

    condition = ""
    specs_parts = []
    cond_keys = ("brand new", "new", "pre-owned", "used", "refurbished", "open box", "parts only", "for parts")
    for st in subtitles:
        if not condition and any(ck in st.lower() for ck in cond_keys):
            condition = st
        else:
            specs_parts.append(st)

    shipping = ""
    buying_format = ""
    location = ""
    seller = ""
    seller_rating = ""
    watchers_or_sold = ""
    discount_or_promo = ""
    badges = []

    for row in card.select(".s-card__attribute-row"):
        txt = clean_text(row.get_text(" ", strip=True))
        if not txt or txt == price:
            continue
        low = txt.lower()
        if "located in " in low or low.startswith("from "):
            location = re.sub(r"^(?:located in|from)\s+", "", txt, flags=re.IGNORECASE).strip()
        elif "delivery" in low or "shipping" in low or "postage" in low or "free returns" in low:
            if not shipping:
                shipping = txt
            else:
                badges.append(txt)
        elif "positive" in low and "%" in txt:
            spans = [clean_text(sp.get_text(" ", strip=True)) for sp in row.select("span")]
            spans = [s for s in spans if s]
            if len(spans) >= 2:
                seller, seller_rating = spans[0], spans[1]
            else:
                seller_rating = txt
        elif "watcher" in low or "sold" in low or "last one" in low:
            watchers_or_sold = f"{watchers_or_sold}; {txt}".strip("; ")
        elif "best offer" in low or "buy it now" in low or "bid" in low:
            buying_format = f"{buying_format}; {txt}".strip("; ")
        elif "save " in low or "% off" in low or "was " in low:
            discount_or_promo = txt
        else:
            badges.append(txt)

    for b_el in card.select(".su-card-container__content > span.su-styled-text, .s-card__program-badge"):
        b_txt = clean_text(b_el.get_text(" ", strip=True))
        if b_txt and b_txt not in badges and len(b_txt) < 60:
            badges.append(b_txt)

    footer_el = card.select_one(".s-card__footer--row, .s-card__sep")
    footer_txt = clean_text(footer_el.get_text(" ", strip=True)) if footer_el else ""
    is_sponsored = "sponsored" if ("sponsored" in footer_txt.lower() or "derosnops" in footer_txt.lower()) else "No"

    img_el = card.select_one("img.s-card__image") or card.select_one("img")
    image_url = (img_el.get("src") or img_el.get("data-defer-load") or img_el.get("data-src") or "").strip() if img_el else ""

    rec = {
        "id": generate_id(clean_url, title),
        "item_id": item_id,
        "title": title,
        "price": price,
        "shipping": shipping,
        "condition": condition,
        "buying_format": buying_format,
        "watchers_or_sold": watchers_or_sold,
        "seller": seller,
        "seller_rating": seller_rating,
        "location": location,
        "specs": " | ".join(specs_parts),
        "promo_or_badges": " | ".join(filter(None, [discount_or_promo, *badges])),
        "sponsored": is_sponsored,
        "category": category or "Electronics",
        "query_tag": query_tag or "",
        "url": clean_url,
        "image_url": image_url,
        "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    save_listing_item(rec)
    return rec


def _parse_s_item(card, category: str = "Electronics", query_tag: str = "") -> Dict[str, Any] | None:
    link_el = card.select_one("a.s-item__link[href*='/itm/']")
    url = link_el.get("href", "").strip() if link_el else ""
    if not url:
        return None
    clean_url = url.split("?")[0] if "/itm/" in url else url
    item_id = _extract_item_id_from_url(url)

    title_el = card.select_one(".s-item__title")
    title = _clean_ebay_title(title_el.get_text(" ", strip=True) if title_el else "")
    if not title or title.lower().startswith("shop on ebay"):
        return None

    price_el = card.select_one(".s-item__price")
    ship_el = card.select_one(".s-item__shipping, .s-item__logisticsCost")
    cond_el = card.select_one(".SECONDARY_INFO")
    loc_el = card.select_one(".s-item__location")
    seller_el = card.select_one(".s-item__seller-info-text")
    hotness_el = card.select_one(".s-item__hotness, .s-item__quantitySold")
    bids_el = card.select_one(".s-item__bids, .s-item__purchase-options")
    img_el = card.select_one(".s-item__image-wrapper img, img")

    rec = {
        "id": generate_id(clean_url, title),
        "item_id": item_id,
        "title": title,
        "price": clean_text(price_el.get_text(" ", strip=True)) if price_el else "",
        "shipping": clean_text(ship_el.get_text(" ", strip=True)) if ship_el else "",
        "condition": clean_text(cond_el.get_text(" ", strip=True)) if cond_el else "",
        "buying_format": clean_text(bids_el.get_text(" ", strip=True)) if bids_el else "",
        "watchers_or_sold": clean_text(hotness_el.get_text(" ", strip=True)) if hotness_el else "",
        "seller": clean_text(seller_el.get_text(" ", strip=True)) if seller_el else "",
        "seller_rating": "",
        "location": re.sub(r"^(?:located in|from)\s+", "", clean_text(loc_el.get_text(" ", strip=True)), flags=re.IGNORECASE) if loc_el else "",
        "specs": "",
        "promo_or_badges": "",
        "sponsored": "No",
        "category": category or "Electronics",
        "query_tag": query_tag or "",
        "url": clean_url,
        "image_url": (img_el.get("src") or img_el.get("data-src") or "").strip() if img_el else "",
        "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    save_listing_item(rec)
    return rec


def parse_ebay_html(html_text: str, category: str = "Electronics", query_tag: str = "") -> Tuple[List[Dict[str, Any]], bool, str]:
    soup = BeautifulSoup(html_text, "html.parser")
    items: List[Dict[str, Any]] = []

    cards = soup.select("ul.srp-results li.s-card")
    if cards:
        for card in cards:
            parsed = _parse_s_card(card, category=category, query_tag=query_tag)
            if parsed:
                items.append(parsed)
    else:
        for card in soup.select("ul.srp-results li.s-item"):
            parsed = _parse_s_item(card, category=category, query_tag=query_tag)
            if parsed:
                items.append(parsed)

    nxt = soup.select_one("a.pagination__next, nav.pagination a[type='next']")
    has_next = False
    next_url = ""
    if nxt:
        aria_dis = (nxt.get("aria-disabled") or "").lower()
        href = (nxt.get("href") or "").strip()
        if aria_dis != "true" and href:
            has_next = True
            next_url = href

    return items, has_next, next_url


def fetch_live_ebay(
    keyword: str = "laptops",
    category: str = "Electronics",
    condition: str = "all",
    limit: int = 20,
    max_pages: int = 1,
    headless: bool = False,
) -> List[Dict[str, Any]]:
    """
    Live Playwright fetch from eBay using homepage warm-up + modern/legacy DOM parser.
    Stops cleanly without bypassing CAPTCHAs if verification appears.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return []

    params = {"_nkw": (keyword or "laptops").strip(), "_ipg": "60"}
    cond_code = CONDITION_PARAM_MAP.get((condition or "all").lower(), "")
    if cond_code:
        params["LH_ItemCondition"] = cond_code
    next_url = "https://www.ebay.com/sch/i.html?" + urllib.parse.urlencode(params)

    temp_profile = tempfile.mkdtemp(prefix="ebay_api_prof_")
    collected: List[Dict[str, Any]] = []
    seen = set()

    try:
        with sync_playwright() as p:
            launch_kwargs = {
                "user_data_dir": temp_profile,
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
                try:
                    page.goto("https://www.ebay.com/", wait_until="domcontentloaded", timeout=45000)
                    page.wait_for_timeout(2500)
                except Exception:
                    pass

                for page_idx in range(1, max(1, max_pages) + 1):
                    if not next_url:
                        break
                    page.goto(next_url, wait_until="domcontentloaded", timeout=50000)
                    page.wait_for_timeout(3200)

                    title_low = (page.title() or "").lower()
                    url_low = (page.url or "").lower()
                    if any(w in url_low or w in title_low for w in ("splashui/challenge", "pardon our interruption", "verify yourself")):
                        break
                    if "error page" in title_low:
                        time.sleep(5)
                        page.goto(next_url, wait_until="domcontentloaded", timeout=50000)
                        page.wait_for_timeout(3500)
                        if "error page" in (page.title() or "").lower():
                            break

                    items, has_next, parsed_next = parse_ebay_html(page.content(), category=category, query_tag=keyword)
                    for it in items:
                        if it["id"] not in seen:
                            seen.add(it["id"])
                            collected.append(it)
                            if len(collected) >= limit:
                                break

                    if len(collected) >= limit or not has_next or page_idx >= max_pages:
                        break
                    next_url = parsed_next
            finally:
                try:
                    context.close()
                except Exception:
                    pass
    except Exception:
        return collected[:limit]
    finally:
        shutil.rmtree(temp_profile, ignore_errors=True)

    return collected[:limit]
