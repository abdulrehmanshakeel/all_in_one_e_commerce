import os
import re
import json
import html as html_lib
import urllib.parse
from datetime import datetime
from typing import List, Dict, Any, Tuple

from bs4 import BeautifulSoup
from walmart_engine.database import generate_id, save_product_item

CATEGORY_KEYWORDS = {
    "Electronics": "laptops",
    "Grocery & Snacks": "coffee",
    "Home & Kitchen": "air fryer",
    "Video Games": "nintendo switch",
    "Smart TVs & Audio": "4k tv",
    "Toys & Games": "lego",
    "Health & Personal Care": "vitamins",
}

ROTATING_CATEGORIES = list(CATEGORY_KEYWORDS.keys())


def clean_text(val: Any) -> str:
    if val is None:
        return ""
    cleaned = re.sub(r"<[^>]+>", " ", str(val))
    cleaned = html_lib.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def format_walmart_price(val: Any, currency: str = "USD") -> str:
    if val is None or val == "":
        return ""
    s = str(val).strip()
    if not s:
        return ""
    if s.startswith(("$", "USD", "£", "€")):
        return s
    sym = "$" if currency == "USD" else f"{currency} "
    try:
        num = float(s.replace(",", ""))
        return f"{sym}{num:,.2f}"
    except ValueError:
        return f"{sym}{s}"


def extract_badges_text(item: dict) -> str:
    texts: List[str] = []
    badges = item.get("badges")
    if isinstance(badges, dict):
        for grp in badges.get("groupsV2") or []:
            for mem in grp.get("members") or []:
                parts = [c.get("value", "").strip() for c in (mem.get("content") or []) if isinstance(c, dict) and c.get("value")]
                joined = " ".join(parts).strip()
                if joined and joined not in texts:
                    texts.append(joined)
    if not texts and item.get("fulfillmentTitle"):
        ft = str(item["fulfillmentTitle"]).replace("title_", "").replace("_", " ").strip()
        if ft:
            texts.append(ft)
    return " | ".join(texts[:4]) if texts else "Standard"


def extract_ip_id(url: str) -> str:
    m = re.search(r"/(\d{6,15})(?:$|\?)", url or "")
    return m.group(1) if m else ""


def parse_next_data_item(item: dict, category: str = "Electronics", query_tag: str = "") -> Dict[str, Any] | None:
    if not isinstance(item, dict):
        return None
    title = clean_text(item.get("name") or "")
    canonical = (item.get("canonicalUrl") or "").strip()
    if not title or not canonical:
        return None

    item_id = str(item.get("usItemId") or item.get("id") or "")
    url = f"https://www.walmart.com{canonical.split('?')[0]}" if canonical.startswith("/") else canonical.split("?")[0]

    price_info = item.get("priceInfo") if isinstance(item.get("priceInfo"), dict) else {}
    price_details = price_info.get("priceDetails") if isinstance(price_info.get("priceDetails"), dict) else {}
    currency = price_details.get("currency") or "USD"

    current_price = ""
    was_price = ""
    low_price = ""
    high_price = ""

    for pl in price_details.get("priceLines") or []:
        lt = pl.get("lineType", "")
        vals = {v.get("key"): v.get("value") for v in (pl.get("values") or []) if isinstance(v, dict)}
        if lt in ("DISCOUNTED_PRICE", "CURRENT_PRICE", "MAIN_PRICE") or ("PRICE" in vals and not current_price):
            if vals.get("PRICE"):
                current_price = format_walmart_price(vals["PRICE"], currency)
        if lt == "COMPARISON" and vals.get("WAS_PRICE"):
            was_price = format_walmart_price(vals["WAS_PRICE"], currency)
        if lt == "OPTIONS_RANGE":
            low_price = vals.get("LOW_PRICE") or ""
            high_price = vals.get("HIGH_PRICE") or ""

    if not current_price:
        if price_info.get("linePriceDisplay"):
            current_price = str(price_info["linePriceDisplay"]).strip()
        elif price_info.get("itemPrice"):
            current_price = str(price_info["itemPrice"]).strip()
        elif item.get("price") is not None:
            current_price = format_walmart_price(item["price"], currency)
        elif low_price and high_price:
            current_price = f"{format_walmart_price(low_price, currency)} - {format_walmart_price(high_price, currency)}"
        else:
            current_price = "N/A"

    if not was_price:
        was_price = format_walmart_price(price_info.get("wasPrice"), currency) or "N/A"

    seller_name = clean_text(item.get("sellerName") or "") or "Walmart.com"
    is_marketplace = "Yes" if seller_name.lower() != "walmart.com" else "No"

    avg_rating = item.get("averageRating")
    rating = f"{avg_rating}" if avg_rating is not None else "N/A"
    reviews_num = item.get("numberOfReviews")
    reviews = f"{reviews_num:,}" if isinstance(reviews_num, int) else (str(reviews_num) if reviews_num is not None else "0")

    avail_obj = item.get("availabilityStatusV2") if isinstance(item.get("availabilityStatusV2"), dict) else {}
    availability = avail_obj.get("display") or ("Out of stock" if item.get("isOutOfStock") else "In stock")

    img_info = item.get("imageInfo") if isinstance(item.get("imageInfo"), dict) else {}
    img_url = img_info.get("thumbnailUrl") or item.get("image") or ""
    if isinstance(img_url, str) and "?" in img_url:
        img_url = img_url.split("?")[0]

    rec = {
        "id": generate_id(url, title),
        "item_id": item_id or extract_ip_id(url) or url,
        "title": title,
        "price": current_price,
        "original_price": was_price,
        "rating": rating,
        "reviews": reviews,
        "seller": seller_name,
        "is_marketplace": is_marketplace,
        "availability": availability,
        "fulfillment_badges": extract_badges_text(item),
        "sponsored": "Yes" if item.get("isSponsoredFlag") else "No",
        "category": category or "Electronics",
        "query_tag": query_tag or "",
        "url": url,
        "image_url": img_url,
        "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    save_product_item(rec)
    return rec


def parse_walmart_html(html_text: str, category: str = "Electronics", query_tag: str = "") -> Tuple[List[Dict[str, Any]], int]:
    """Parse Walmart HTML (__NEXT_DATA__ primary + DOM fallback)."""
    soup = BeautifulSoup(html_text, "html.parser")
    nd = soup.select_one("#__NEXT_DATA__")
    extracted: List[Dict[str, Any]] = []
    max_page = 1

    if nd and nd.string:
        try:
            data = json.loads(nd.string)
            sr = ((data.get("props") or {}).get("pageProps") or {}).get("initialData", {}).get("searchResult")
            if sr and isinstance(sr.get("itemStacks"), list):
                raw_items = [it for st in sr["itemStacks"] for it in (st.get("items") or [])]
                pag = sr.get("paginationV2") or {}
                max_page = int(pag.get("maxPage") or 1)
                for ri in raw_items:
                    parsed = parse_next_data_item(ri, category=category, query_tag=query_tag)
                    if parsed:
                        extracted.append(parsed)
                if extracted:
                    return extracted, max_page
        except Exception:
            pass

    # DOM fallback
    seen = set()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for a in soup.select("a[href*='/ip/']"):
        href = (a.get("href") or "").strip()
        if not href:
            continue
        url = f"https://www.walmart.com{href.split('?')[0]}" if href.startswith("/") else href.split("?")[0]
        if url in seen:
            continue
        seen.add(url)
        card = a.parent or a
        lines = [clean_text(x) for x in (card.get_text("\n") or "").splitlines() if clean_text(x)]
        title = clean_text(a.get("aria-label") or (lines[0] if lines else ""))
        if not title or len(title) < 4:
            continue
        price = next((ln for ln in lines if ln.startswith("$")), "N/A")
        img_el = card.select_one("img")
        rec = {
            "id": generate_id(url, title),
            "item_id": extract_ip_id(url) or url,
            "title": title,
            "price": price,
            "original_price": "N/A",
            "rating": "N/A",
            "reviews": "0",
            "seller": "Walmart.com",
            "is_marketplace": "No",
            "availability": "In stock",
            "fulfillment_badges": "Standard",
            "sponsored": "No",
            "category": category or "Electronics",
            "query_tag": query_tag or "",
            "url": url,
            "image_url": (img_el.get("src") or "").strip() if img_el else "",
            "scraped_at": now_str,
        }
        save_product_item(rec)
        extracted.append(rec)

    return extracted, max_page


def fetch_live_walmart(
    keyword: str = "laptops",
    category: str = "Electronics",
    marketplace_only: bool = False,
    limit: int = 20,
    max_pages: int = 1,
    headless: bool = False,
) -> List[Dict[str, Any]]:
    """
    Live Playwright fetch from Walmart.com via __NEXT_DATA__ JSON + DOM fallback.
    Stops cleanly without bypassing PX / Robot or human challenges.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return []

    kw = (keyword or "laptops").strip()
    encoded_kw = urllib.parse.quote_plus(kw)
    session_dir = os.path.join(os.path.expanduser("~"), ".walmart_api_session")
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
                    url = f"https://www.walmart.com/search?q={encoded_kw}" + (f"&page={page_idx}" if page_idx > 1 else "")
                    page.goto(url, wait_until="domcontentloaded", timeout=45000)
                    page.wait_for_timeout(3200)

                    title_low = (page.title() or "").lower()
                    if any(w in title_low for w in ("robot or human", "blocked", "verify")):
                        break

                    try:
                        page.evaluate("window.scrollTo(0, document.body.scrollHeight * 0.5);")
                        page.wait_for_timeout(600)
                        page.evaluate("window.scrollTo(0, document.body.scrollHeight);")
                        page.wait_for_timeout(800)
                    except Exception:
                        pass

                    items, max_pg = parse_walmart_html(page.content(), category=category, query_tag=kw)
                    for it in items:
                        if marketplace_only and it.get("is_marketplace", "").lower() != "yes":
                            continue
                        if it["id"] not in seen:
                            seen.add(it["id"])
                            collected.append(it)
                            if len(collected) >= limit:
                                break

                    if len(collected) >= limit or page_idx >= max_pg:
                        break
            finally:
                try:
                    context.close()
                except Exception:
                    pass
    except Exception:
        return collected[:limit]

    return collected[:limit]
