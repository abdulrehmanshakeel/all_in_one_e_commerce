import os
import re
import html as html_lib
import urllib.parse
from datetime import datetime
from typing import List, Dict, Any, Tuple

from bs4 import BeautifulSoup
from daraz_engine.database import generate_id, save_product_item

CATEGORY_KEYWORDS = {
    "Electronics": "laptops",
    "Mobile Phones": "smartphones",
    "Computing & Accessories": "mechanical keyboard",
    "Home Appliances": "air fryer",
    "Audio & Headsets": "wireless earbuds",
    "Fashion": "mens sneakers",
    "Health & Beauty": "skincare serum",
}

ROTATING_CATEGORIES = list(CATEGORY_KEYWORDS.keys())

DARAZ_LOCATIONS = ["Punjab", "Sindh", "Islamabad", "Khyber Pakhtunkhwa", "Overseas", "Balochistan"]


def clean_text(val: Any) -> str:
    if val is None:
        return ""
    cleaned = re.sub(r"<[^>]+>", " ", str(val))
    cleaned = html_lib.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def format_pkr(val: Any) -> str:
    if val is None or val == "":
        return "N/A"
    s = str(val).strip()
    if s.lower().startswith("rs"):
        return s
    try:
        num = int(float(s.replace(",", "")))
        return f"Rs. {num:,}"
    except ValueError:
        return s


def parse_json_item(item: dict, dom_urls_by_id: dict, category: str = "Electronics", query_tag: str = "") -> Dict[str, Any] | None:
    if not isinstance(item, dict):
        return None
    item_id = str(item.get("itemId") or item.get("nid") or "").strip()
    title = clean_text(item.get("name") or "")
    if not title or not item_id:
        return None

    price = clean_text(item.get("priceShow") or "") or format_pkr(item.get("price"))
    orig_price = clean_text(item.get("originalPriceShow") or "")
    if not orig_price and item.get("originalPrice"):
        orig_price = format_pkr(item.get("originalPrice"))
    if not orig_price:
        orig_price = "N/A"

    discount = clean_text(item.get("discount") or "") or "N/A"
    sold = clean_text(item.get("itemSoldCntShow") or "") or "N/A"

    rating_raw = item.get("ratingScore") or ""
    try:
        rating = f"{float(rating_raw):.1f}" if rating_raw != "" else "N/A"
    except ValueError:
        rating = str(rating_raw) or "N/A"

    reviews = str(item.get("review") or "0")
    seller = clean_text(item.get("sellerName") or "") or "N/A"
    brand = clean_text(item.get("brandName") or "") or "N/A"
    location = clean_text(item.get("location") or "") or "N/A"
    in_stock = "Yes" if item.get("inStock", True) else "No"

    raw_url = dom_urls_by_id.get(item_id) or item.get("itemUrl") or f"https://www.daraz.pk/products/-i{item_id}.html"
    if raw_url.startswith("//"):
        raw_url = "https:" + raw_url
    elif raw_url.startswith("/"):
        raw_url = "https://www.daraz.pk" + raw_url
    url = raw_url.split("?")[0]

    img_url = (item.get("image") or "").strip()
    if img_url.startswith("//"):
        img_url = "https:" + img_url

    rec = {
        "id": generate_id(url, title),
        "item_id": item_id,
        "title": title,
        "price": price,
        "original_price": orig_price,
        "discount": discount,
        "sold": sold,
        "rating": rating,
        "reviews": reviews,
        "seller": seller,
        "brand": brand,
        "location": location,
        "in_stock": in_stock,
        "category": category or "Electronics",
        "query_tag": query_tag or "",
        "url": url,
        "image_url": img_url,
        "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    save_product_item(rec)
    return rec


def parse_daraz_html(html_text: str, category: str = "Electronics", query_tag: str = "") -> Tuple[List[Dict[str, Any]], bool]:
    soup = BeautifulSoup(html_text, "html.parser")
    cards = soup.select("div[data-qa-locator='product-item'], div[data-item-id]")

    items: List[Dict[str, Any]] = []
    seen = set()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for c in cards:
        iid = (c.get("data-item-id") or "").strip()
        a = c.select_one("a[href*='/products/']") or c.select_one("a")
        href = (a.get("href") or "").strip() if a else ""
        if href.startswith("//"):
            href = "https:" + href
        elif href.startswith("/"):
            href = "https://www.daraz.pk" + href
        url = href.split("?")[0] if href else (f"https://www.daraz.pk/products/-i{iid}.html" if iid else "")
        key = iid or url
        if not key or key in seen:
            continue
        seen.add(key)

        lines = [clean_text(x) for x in (c.get_text("\n") or "").splitlines() if clean_text(x)]
        title_el = c.select_one("[class*='title'], a[title]")
        title = clean_text(title_el.get("title") or title_el.get_text(" ", strip=True)) if title_el else (lines[0] if lines else "")
        if not title or len(title) < 3:
            continue

        price = "N/A"
        discount = "N/A"
        sold = "N/A"
        reviews = "0"
        location = "N/A"
        for ln in lines:
            low = ln.lower()
            if ln == title:
                continue
            if price == "N/A" and (ln.startswith("Rs.") or ln.startswith("Rs ")):
                price = ln
            elif "off" in low and "%" in ln:
                discount = ln
            elif "sold" in low:
                sold = ln
            elif re.match(r"^\(\d[\d,]*\)$", ln):
                reviews = ln.strip("()")
            elif len(ln) <= 30:
                location = ln

        img_el = c.select_one("img")
        img_url = ""
        if img_el:
            raw_img = (img_el.get("src") or img_el.get("data-src") or "").strip()
            if raw_img.startswith("//"):
                raw_img = "https:" + raw_img
            img_url = raw_img

        rec = {
            "id": generate_id(url or title, title),
            "item_id": iid or "",
            "title": title,
            "price": price,
            "original_price": "N/A",
            "discount": discount,
            "sold": sold,
            "rating": "N/A",
            "reviews": reviews,
            "seller": "N/A",
            "brand": "N/A",
            "location": location,
            "in_stock": "Yes",
            "category": category or "Electronics",
            "query_tag": query_tag or "",
            "url": url or f"https://www.daraz.pk/catalog/?q={urllib.parse.quote_plus(title[:40])}",
            "image_url": img_url,
            "scraped_at": now_str,
        }
        save_product_item(rec)
        items.append(rec)

    next_btn = soup.select_one("li.ant-pagination-next:not(.ant-pagination-disabled)")
    return items, bool(next_btn)


def fetch_live_daraz(
    keyword: str = "laptops",
    category: str = "Electronics",
    limit: int = 20,
    max_pages: int = 1,
    headless: bool = False,
) -> List[Dict[str, Any]]:
    """
    Live Playwright fetch from Daraz.pk using XHR AJAX JSON capture + DOM fallback.
    Stops cleanly without bypassing CAPTCHAs if verification appears.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return []

    kw = (keyword or "laptops").strip()
    target_url = f"https://www.daraz.pk/catalog/?q={urllib.parse.quote_plus(kw)}"
    session_dir = os.path.join(os.path.expanduser("~"), ".daraz_api_session")
    os.makedirs(session_dir, exist_ok=True)

    collected: List[Dict[str, Any]] = []
    seen = set()
    captured_json_items: List[dict] = []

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

            def on_response(resp):
                try:
                    if "ajax=true" in resp.url and resp.status == 200:
                        data = resp.json()
                        mods = data.get("mods", {})
                        list_items = mods.get("listItems") or []
                        if list_items:
                            captured_json_items.extend(list_items)
                except Exception:
                    pass

            page.on("response", on_response)

            try:
                for page_idx in range(1, max(1, max_pages) + 1):
                    captured_json_items.clear()
                    url = target_url if page_idx == 1 else f"{target_url}&page={page_idx}"
                    page.goto(url, wait_until="domcontentloaded", timeout=45000)
                    page.wait_for_timeout(3500)

                    curr_url = page.url.lower()
                    title_low = (page.title() or "").lower()
                    if any(w in curr_url or w in title_low for w in ("punish", "captcha", "verify")):
                        break

                    try:
                        for frac in (0.4, 0.8, 1.0):
                            page.evaluate(f"window.scrollTo(0, document.body.scrollHeight * {frac});")
                            page.wait_for_timeout(700)
                    except Exception:
                        pass

                    dom_items, has_next = parse_daraz_html(page.content(), category=category, query_tag=kw)
                    dom_urls_by_id = {it["item_id"]: it["url"] for it in dom_items if it.get("item_id")}

                    batch = []
                    if captured_json_items:
                        for ji in captured_json_items:
                            parsed = parse_json_item(ji, dom_urls_by_id, category=category, query_tag=kw)
                            if parsed:
                                batch.append(parsed)
                    else:
                        batch = dom_items

                    for it in batch:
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
