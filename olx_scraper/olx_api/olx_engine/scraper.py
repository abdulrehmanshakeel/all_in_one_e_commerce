import os
import re
import html as html_lib
import urllib.parse
from datetime import datetime
from typing import List, Dict, Any, Tuple

from bs4 import BeautifulSoup
from olx_engine.database import generate_id, save_ad_item

CATEGORY_KEYWORDS = {
    "Electronics & Computers": "laptops",
    "Mobile Phones": "iphone",
    "Vehicles & Cars": "cars",
    "Motorcycles": "bikes",
    "Property & Houses": "house for sale",
    "Furniture & Home": "sofa",
    "Jobs & Services": "developer jobs",
}

ROTATING_CATEGORIES = list(CATEGORY_KEYWORDS.keys())

PAKISTAN_CITIES = ["Karachi", "Lahore", "Islamabad", "Rawalpindi", "Faisalabad", "Multan", "Peshawar", "Quetta"]


def clean_text(val: Any) -> str:
    if val is None:
        return ""
    cleaned = re.sub(r"<[^>]+>", " ", str(val))
    cleaned = html_lib.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def extract_ad_id(href: str) -> str:
    m = re.search(r"-iid-(\d+)", href or "")
    return m.group(1) if m else ""


def parse_olx_html(html_text: str, category: str = "Electronics & Computers", query_tag: str = "") -> Tuple[List[Dict[str, Any]], bool]:
    """Parse OLX Pakistan li[aria-label='Listing'] cards cleanly."""
    soup = BeautifulSoup(html_text, "html.parser")
    cards = soup.select("li[aria-label='Listing']")
    if not cards:
        # Fallback to anchor boxes containing -iid-
        cards = []
        seen_links = set()
        for a in soup.select("a[href*='-iid-']"):
            href = (a.get("href") or "").strip()
            if href and href not in seen_links:
                seen_links.add(href)
                cards.append(a.parent or a)

    price_re = re.compile(r"^(?:Rs\.?|PKR|\$|USD|AED)\s*[\d,\.]+(?:\s*(?:Lac|Crore|K|M))?$", re.IGNORECASE)
    noise_lines = {"call", "chat", "sms", "featured"}

    extracted: List[Dict[str, Any]] = []
    seen_urls = set()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for c in cards:
        a = c.select_one("a[href*='/item/']") or c.select_one("a[href*='-iid-']") or (c if c.name == "a" else None)
        if not a:
            continue
        raw_href = (a.get("href") or "").strip()
        if not raw_href:
            continue

        if raw_href.startswith("//"):
            url = "https:" + raw_href
        elif raw_href.startswith("/"):
            url = "https://www.olx.com.pk" + raw_href
        else:
            url = raw_href
        url = url.split("?")[0]
        if url in seen_urls:
            continue
        seen_urls.add(url)

        ad_id = extract_ad_id(url)
        lines = [clean_text(x) for x in (c.get_text("\n") or "").splitlines() if clean_text(x)]
        featured = "Yes" if any(ln.lower() == "featured" for ln in lines) else "No"

        price = "Contact Seller"
        location = "N/A"
        posted_at = "N/A"
        title = ""
        extra_specs: List[str] = []

        for ln in lines:
            low = ln.lower()
            if low in noise_lines:
                continue
            if price == "Contact Seller" and price_re.match(ln):
                price = ln
                continue
            if "•" in ln and any(w in low for w in ("ago", "today", "yesterday", "just now", "week", "month", "day", "hour", "minute")):
                parts = [p.strip() for p in ln.split("•", 1)]
                location = parts[0] or "N/A"
                posted_at = parts[1] if len(parts) > 1 else "N/A"
                continue
            if not title and len(ln) >= 4 and not price_re.match(ln):
                title = ln
                continue
            if ln != title and len(ln) <= 50:
                extra_specs.append(ln)

        if not title:
            title = clean_text(a.get("aria-label") or a.get("title") or "")
        if not title or len(title) < 3:
            continue

        img_el = c.select_one("img")
        image_url = ""
        if img_el:
            raw_img = (img_el.get("src") or img_el.get("data-src") or "").strip()
            if raw_img.startswith("//"):
                raw_img = "https:" + raw_img
            image_url = raw_img

        item = {
            "id": generate_id(url, title),
            "ad_id": ad_id or url,
            "title": title,
            "price": price,
            "location": location,
            "posted_at": posted_at,
            "featured": featured,
            "seller": "N/A",
            "condition": "N/A",
            "brand": "N/A",
            "verified": "N/A",
            "specs": " | ".join(extra_specs[:3]) if extra_specs else "N/A",
            "category": category or "Electronics & Computers",
            "query_tag": query_tag or "",
            "url": url,
            "image_url": image_url,
            "scraped_at": now_str,
        }
        save_ad_item(item)
        extracted.append(item)

    return extracted, len(extracted) >= 15


def fetch_live_olx(
    keyword: str = "laptops",
    category: str = "Electronics & Computers",
    limit: int = 20,
    max_pages: int = 1,
    headless: bool = False,
) -> List[Dict[str, Any]]:
    """
    Live Playwright fetch from OLX.com.pk using persistent Chrome session.
    Stops cleanly without bypassing CAPTCHAs if verification appears.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return []

    kw = (keyword or "laptops").strip()
    slug = urllib.parse.quote(re.sub(r"\s+", "-", kw.lower()))
    session_dir = os.path.join(os.path.expanduser("~"), ".olx_api_session")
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
                    url = f"https://www.olx.com.pk/items/q-{slug}" + (f"?page={page_idx}" if page_idx > 1 else "")
                    page.goto(url, wait_until="domcontentloaded", timeout=45000)
                    page.wait_for_timeout(3200)

                    title_low = (page.title() or "").lower()
                    if any(w in title_low for w in ("captcha", "access denied", "attention required")):
                        break

                    try:
                        for frac in (0.4, 0.8, 1.0):
                            page.evaluate(f"window.scrollTo(0, document.body.scrollHeight * {frac});")
                            page.wait_for_timeout(700)
                    except Exception:
                        pass

                    items, has_next = parse_olx_html(page.content(), category=category, query_tag=kw)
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
