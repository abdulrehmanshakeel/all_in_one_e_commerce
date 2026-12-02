"""
======================================================================
 eBay Advanced Scraper CLI
 Supports:
   - Custom Keyword & Direct eBay Search / Category URL
   - Optional Condition Filter (All, Brand New, Refurbished, Used)
   - Modern eBay Cards (li.s-card) + Legacy Layout Fallback (li.s-item)
   - Page Limit OR Continuous Scraping Mode
   - Real-time Terminal Display (Rich Tables & Live Progress)
   - Multiple Export Formats (Excel, CSV, JSON, or All)
   - Incremental Auto-Save (Zero data lost on Ctrl+C)
======================================================================
"""

import os
import sys
import time
import json
import csv
import re
import random
import shutil
import tempfile
import urllib.parse
from datetime import datetime

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich import box
    console = Console()
    HAS_RICH = True
except ImportError:
    HAS_RICH = False
    console = None

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False


CONDITION_PARAM_MAP = {
    "all": "",
    "new": "1000",
    "refurbished": "2000",
    "used": "3000",
}


def log_msg(msg: str, style: str | None = None):
    if HAS_RICH and console:
        if style:
            console.print(f"[{style}]{msg}[/{style}]")
        else:
            console.print(msg)
    else:
        clean = re.sub(r"\[/?[a-zA-Z0-9_ #]+\]", "", str(msg))
        print(clean)


def prompt_user_choice() -> dict:
    """Interactive CLI menu for eBay Scraper settings."""
    if HAS_RICH:
        console.print(Panel(
            "[bold cyan]eBay Advanced Intelligence Scraper[/bold cyan]\n"
            "[dim]Scrape real-time eBay listings, prices, shipping, condition, seller feedback & watchers[/dim]",
            box=box.DOUBLE,
            style="cyan",
        ))
        console.print("\n[bold yellow]> STEP 1: Search Target[/bold yellow]")
        console.print("  [1] Custom Keyword (e.g. 'laptops', 'watches', 'iphone 15')")
        console.print("  [2] Direct eBay URL (search or category URL copy-pasted from browser)")
    else:
        print("\n" + "=" * 60)
        print(" eBay Advanced Intelligence Scraper")
        print("=" * 60)
        print("\n--- STEP 1: Search Target ---")
        print("  1: Custom Keyword")
        print("  2: Direct eBay URL")

    choice = input("\nSelect option (1-2) [default: 1]: ").strip() or "1"

    keyword = ""
    base_url = ""

    if choice == "2":
        raw_input = input("\nEnter full eBay URL: ").strip()
        if raw_input.startswith(("http://", "https://")):
            base_url = raw_input
        elif "ebay." in raw_input.lower():
            base_url = "https://" + raw_input.lstrip("/")
        elif raw_input:
            keyword = raw_input
            log_msg(f"'{raw_input}' looks like a keyword — searching by keyword instead.", "yellow")
        else:
            keyword = "laptops"
    else:
        raw_kw = input("\nEnter search keyword (e.g. 'laptops', 'watches'): ").strip()
        if raw_kw.startswith(("http://", "https://")):
            base_url = raw_kw
        elif "ebay." in raw_kw.lower():
            base_url = "https://" + raw_kw.lstrip("/")
        else:
            keyword = raw_kw or "laptops"

    condition = "all"
    if keyword and not base_url:
        if HAS_RICH:
            console.print("\n[bold yellow]> STEP 2: Condition Filter[/bold yellow]")
            console.print("  [1] All Conditions [default]")
            console.print("  [2] Brand New")
            console.print("  [3] Refurbished")
            console.print("  [4] Used / Pre-Owned")
        else:
            print("\n--- STEP 2: Condition Filter ---")
            print("  1: All Conditions [default]")
            print("  2: Brand New")
            print("  3: Refurbished")
            print("  4: Used / Pre-Owned")
        cond_choice = input("\nSelect condition (1-4) [default: 1]: ").strip() or "1"
        condition = {"1": "all", "2": "new", "3": "refurbished", "4": "used"}.get(cond_choice, "all")

    if HAS_RICH:
        console.print("\n[bold yellow]> STEP 3: Scraping Mode[/bold yellow]")
        console.print("  [1] Specific number of pages (e.g. 2, 5, 10)")
        console.print("  [2] Continuous Scraping (Runs until Ctrl+C or last page)")
    else:
        print("\n--- STEP 3: Scraping Mode ---")
        print("  1: Specific number of pages")
        print("  2: Continuous Scraping")

    mode_choice = input("\nEnter mode (1-2) [default: 1]: ").strip() or "1"
    if mode_choice == "2":
        is_continuous = True
        max_pages = 999999
    else:
        is_continuous = False
        pages_input = input("How many pages do you want to scrape? [default: 2]: ").strip() or "2"
        try:
            max_pages = max(1, int(pages_input))
        except ValueError:
            max_pages = 2

    if HAS_RICH:
        console.print("\n[bold yellow]> STEP 4: Export Format[/bold yellow]")
        console.print("  [1] All Formats (Excel .xlsx + CSV .csv + JSON .json) [Recommended]")
        console.print("  [2] Excel (.xlsx)")
        console.print("  [3] CSV (.csv)")
        console.print("  [4] JSON (.json)")
    else:
        print("\n--- STEP 4: Export Format ---")
        print("  1: All Formats (Excel + CSV + JSON)")
        print("  2: Excel")
        print("  3: CSV")
        print("  4: JSON")

    fmt_choice = input("\nSelect storage format (1-4) [default: 1]: ").strip() or "1"
    export_format = {"1": "all", "2": "excel", "3": "csv", "4": "json"}.get(fmt_choice, "all")

    safe_kw = re.sub(r"[^a-zA-Z0-9_\-]", "_", keyword if keyword else "ebay_search").strip("_")
    default_name = f"ebay_{safe_kw}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    if HAS_RICH:
        console.print("\n[bold yellow]> STEP 5: Output File Name[/bold yellow]")
        console.print(f"  [dim]Default: {default_name}[/dim]")
    else:
        print("\n--- STEP 5: Output File Name ---")
        print(f"  Default: {default_name}")

    filename_input = input(f"Enter file name (without extension) [press Enter for '{default_name}']: ").strip()
    base_name = os.path.splitext(filename_input)[0].strip() if filename_input else ""
    final_filename = base_name if base_name else default_name

    return {
        "keyword": keyword,
        "base_url": base_url,
        "condition": condition,
        "is_continuous": is_continuous,
        "max_pages": max_pages,
        "export_format": export_format,
        "file_name": final_filename,
    }


def normalize_target_config(config: dict) -> None:
    kw = (config.get("keyword") or "").strip()
    url = (config.get("base_url") or "").strip()
    if kw and not url:
        if kw.startswith(("http://", "https://")):
            config["base_url"] = kw
            config["keyword"] = ""
        elif "ebay." in kw.lower():
            config["base_url"] = "https://" + kw.lstrip("/")
            config["keyword"] = ""
    elif url and not url.startswith(("http://", "https://")):
        if "ebay." in url.lower():
            config["base_url"] = "https://" + url.lstrip("/")
        else:
            config["keyword"] = url
            config["base_url"] = ""


def build_ebay_url(config: dict, page_num: int = 1) -> str:
    base_url = (config.get("base_url") or "").strip()
    if base_url:
        parsed = urllib.parse.urlsplit(base_url)
        qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
        if page_num > 1:
            qs["_pgn"] = [str(page_num)]
        elif "_pgn" in qs and page_num == 1:
            qs["_pgn"] = ["1"]
        new_query = urllib.parse.urlencode(qs, doseq=True)
        return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path, new_query, parsed.fragment))

    keyword = (config.get("keyword") or "laptops").strip()
    params = {"_nkw": keyword, "_ipg": "60"}
    cond_code = CONDITION_PARAM_MAP.get((config.get("condition") or "all").lower(), "")
    if cond_code:
        params["LH_ItemCondition"] = cond_code
    if page_num > 1:
        params["_pgn"] = str(page_num)
    return "https://www.ebay.com/sch/i.html?" + urllib.parse.urlencode(params)


def _clean_text(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip()


def _clean_ebay_title(title: str) -> str:
    title = _clean_text(title)
    title = re.sub(r"\s*Opens in a new window or tab\s*$", "", title, flags=re.IGNORECASE)
    title = re.sub(r"^New Listing\s*", "", title, flags=re.IGNORECASE)
    return title.strip()


def _extract_item_id_from_url(url: str) -> str:
    m = re.search(r"/itm/(?:[^/]+/)?(\d{9,15})", url or "")
    return m.group(1) if m else ""


def _parse_s_card(card) -> dict | None:
    """Parse eBay's modern li.s-card result element."""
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
    price = _clean_text(price_el.get_text(" ", strip=True)) if price_el else ""

    # Subtitles: typically brand/specs and item condition
    subtitles = []
    for sub in card.select(".s-card__subtitle-row .s-card__subtitle"):
        txt = _clean_text(sub.get_text(" ", strip=True))
        if txt and txt not in subtitles:
            subtitles.append(txt)

    condition = ""
    specs_parts = []
    condition_keywords = (
        "brand new", "new", "pre-owned", "used", "refurbished",
        "open box", "parts only", "for parts", "unopened",
    )
    for st in subtitles:
        low = st.lower()
        if not condition and any(ck in low for ck in condition_keywords):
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
        txt = _clean_text(row.get_text(" ", strip=True))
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
            spans = [_clean_text(sp.get_text(" ", strip=True)) for sp in row.select("span")]
            spans = [s for s in spans if s]
            if len(spans) >= 2:
                seller = spans[0]
                seller_rating = spans[1]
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

    # Badges like eBay Refurbished
    for b_el in card.select(".su-card-container__content > span.su-styled-text, .s-card__program-badge"):
        b_txt = _clean_text(b_el.get_text(" ", strip=True))
        if b_txt and b_txt not in badges and len(b_txt) < 60:
            badges.append(b_txt)

    footer_txt = _clean_text((card.select_one(".s-card__footer--row") or card.select_one(".s-card__sep")).get_text(" ", strip=True)) if card.select_one(".s-card__footer--row, .s-card__sep") else ""
    is_sponsored = "sponsored" if ("sponsored" in footer_txt.lower() or "derosnops" in footer_txt.lower()) else "No"

    img_el = card.select_one("img.s-card__image") or card.select_one("img")
    image = ""
    if img_el:
        image = (img_el.get("src") or img_el.get("data-defer-load") or img_el.get("data-src") or "").strip()

    return {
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
        "url": clean_url,
        "image": image,
        "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def _parse_s_item(card) -> dict | None:
    """Fallback parser for eBay's legacy li.s-item layout."""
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

    return {
        "item_id": item_id,
        "title": title,
        "price": _clean_text(price_el.get_text(" ", strip=True)) if price_el else "",
        "shipping": _clean_text(ship_el.get_text(" ", strip=True)) if ship_el else "",
        "condition": _clean_text(cond_el.get_text(" ", strip=True)) if cond_el else "",
        "buying_format": _clean_text(bids_el.get_text(" ", strip=True)) if bids_el else "",
        "watchers_or_sold": _clean_text(hotness_el.get_text(" ", strip=True)) if hotness_el else "",
        "seller": _clean_text(seller_el.get_text(" ", strip=True)) if seller_el else "",
        "seller_rating": "",
        "location": re.sub(r"^(?:located in|from)\s+", "", _clean_text(loc_el.get_text(" ", strip=True)), flags=re.IGNORECASE) if loc_el else "",
        "specs": "",
        "promo_or_badges": "",
        "sponsored": "No",
        "url": clean_url,
        "image": (img_el.get("src") or img_el.get("data-src") or "").strip() if img_el else "",
        "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def extract_items_from_html(html: str) -> tuple[list[dict], bool, str]:
    """Parse search results HTML and return (items, has_next, next_url)."""
    soup = BeautifulSoup(html, "html.parser")
    items = []

    cards = soup.select("ul.srp-results li.s-card")
    if cards:
        for card in cards:
            parsed = _parse_s_card(card)
            if parsed:
                items.append(parsed)
    else:
        for card in soup.select("ul.srp-results li.s-item"):
            parsed = _parse_s_item(card)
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


def check_challenge_or_error(page) -> str:
    """Detect eBay bot verification challenge or temporary Error Page."""
    try:
        title = (page.title() or "").lower()
        url = (page.url or "").lower()
    except Exception:
        return ""
    if "splashui/challenge" in url or "pardon our interruption" in title or "verify yourself" in title or "security measure" in title:
        return "captcha"
    if "error page" in title:
        return "error_page"
    return ""


def wait_for_manual_verification(page, max_wait_seconds: int = 180) -> bool:
    """Pause cleanly for user verification in visible Chrome if eBay asks for it (never bypasses)."""
    log_msg(
        "\n[eBay Verification] eBay showed a verification check in the browser window.\n"
        "Please complete it manually in the open Chrome window — scraping will resume automatically.",
        "bold yellow",
    )
    start = time.time()
    while time.time() - start < max_wait_seconds:
        time.sleep(2.5)
        state = check_challenge_or_error(page)
        if not state:
            log_msg("Verification cleared! Resuming eBay scraping...", "bold green")
            return True
    log_msg("Timed out waiting for verification.", "bold red")
    return False


def display_items_terminal(items: list[dict], page_num: int, total_scraped: int, config: dict):
    target_desc = config.get("keyword") or config.get("base_url") or "eBay Search"
    page_limit = "ALL (Continuous)" if config.get("is_continuous") else str(config.get("max_pages"))

    if HAS_RICH and console:
        table = Table(
            title=f"[eBay] Live Scraped Listings — Page {page_num} ({len(items)} items)",
            box=box.ROUNDED,
            header_style="bold cyan",
            show_lines=False,
        )
        table.add_column("#", style="dim", width=4, justify="right")
        table.add_column("Title", style="white", max_width=40, no_wrap=True)
        table.add_column("Price", style="bold green", width=13)
        table.add_column("Condition", style="yellow", width=16, no_wrap=True)
        table.add_column("Shipping", style="cyan", width=18, no_wrap=True)
        table.add_column("Seller / Feedback", style="magenta", width=22, no_wrap=True)
        table.add_column("Item ID", style="blue", width=14)

        start_idx = total_scraped - len(items) + 1
        for i, item in enumerate(items):
            seller_txt = " ".join(filter(None, [item.get("seller"), item.get("seller_rating")]))
            table.add_row(
                str(start_idx + i),
                item.get("title", "")[:40],
                item.get("price", "") or "-",
                item.get("condition", "")[:16] or "-",
                item.get("shipping", "")[:18] or "-",
                seller_txt[:22] or "-",
                item.get("item_id", "") or "-",
            )

        console.print(table)
        console.print(Panel(
            f"[bold]Target:[/bold] {target_desc[:70]} | "
            f"[bold]Page:[/bold] {page_num}/{page_limit} | "
            f"[bold green]Total Collected:[/bold green] {total_scraped} | "
            f"[bold]Format:[/bold] {config.get('export_format', 'all').upper()}",
            border_style="green",
        ))
    else:
        print(f"\n--- Page {page_num}/{page_limit} | New: {len(items)} | Total: {total_scraped} ---")
        for i, item in enumerate(items[:10], start=1):
            print(f"  {i}. {item.get('title', '')[:50]} | {item.get('price', '')} | {item.get('condition', '')}")


def save_data(data: list[dict], export_format: str, base_filename: str) -> list[str]:
    if not data:
        return []

    keys = [
        "item_id", "title", "price", "shipping", "condition",
        "buying_format", "watchers_or_sold", "seller", "seller_rating",
        "location", "specs", "promo_or_badges", "sponsored",
        "url", "image", "scraped_at",
    ]
    saved_files = []

    if export_format in ("csv", "all"):
        csv_file = f"{base_filename}.csv"
        with open(csv_file, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(data)
        saved_files.append(csv_file)

    if export_format in ("json", "all"):
        json_file = f"{base_filename}.json"
        with open(json_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        saved_files.append(json_file)

    if export_format in ("excel", "all"):
        if HAS_OPENPYXL:
            xlsx_file = f"{base_filename}.xlsx"
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "eBay Listings"

            headers = [k.replace("_", " ").title() for k in keys]
            ws.append(headers)
            header_fill = PatternFill(start_color="0064D2", end_color="0064D2", fill_type="solid")
            header_font = Font(bold=True, color="FFFFFF")
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")

            for item in data:
                ws.append([item.get(k, "") for k in keys])

            for col in ws.columns:
                max_len = max((len(str(cell.value or "")) for cell in col), default=10)
                col_letter = openpyxl.utils.get_column_letter(col[0].column)
                ws.column_dimensions[col_letter].width = min(max_len + 3, 55)

            wb.save(xlsx_file)
            saved_files.append(xlsx_file)
        else:
            log_msg("openpyxl not installed; Excel (.xlsx) skipped.", "yellow")

    return saved_files


def run_scraper(config: dict | None = None) -> tuple[list[dict], list[str]]:
    if config is None:
        config = prompt_user_choice()

    normalize_target_config(config)
    base_filename = config["file_name"]
    all_scraped_items: list[dict] = []
    seen_ids: set[str] = set()

    log_msg("\nLaunching eBay Scraper...", "bold green")
    if config.get("is_continuous"):
        log_msg("Mode: CONTINUOUS SCRAPING (Press Ctrl+C at any time to stop and save)", "bold cyan")
    else:
        log_msg(f"Mode: FIXED PAGES (Target: {config.get('max_pages', 1)} pages)", "bold cyan")
    log_msg(f"Format: {config.get('export_format', 'all').upper()} | Output Base: {base_filename}\n", "bold white")

    # Fresh temporary browser profile per run prevents stale Akamai token triggers seen when reusing closed sessions rapidly
    temp_profile_dir = tempfile.mkdtemp(prefix="ebay_scraper_profile_")

    with sync_playwright() as p:
        browser_args = [
            "--disable-blink-features=AutomationControlled",
            "--start-maximized",
        ]
        try:
            context = p.chromium.launch_persistent_context(
                user_data_dir=temp_profile_dir,
                channel="chrome",
                headless=False,
                args=browser_args,
                no_viewport=True,
                locale="en-US",
            )
        except Exception:
            context = p.chromium.launch_persistent_context(
                user_data_dir=temp_profile_dir,
                headless=False,
                args=browser_args,
                no_viewport=True,
                locale="en-US",
            )

        page = context.pages[0] if context.pages else context.new_page()

        try:
            # Warm up homepage so Akamai/eBay session cookies settle before search pagination
            log_msg("Warming up eBay session on homepage...", "cyan")
            try:
                page.goto("https://www.ebay.com/", wait_until="domcontentloaded", timeout=45000)
                page.wait_for_timeout(3000)
            except Exception:
                pass

            page_num = 1
            consecutive_empty_pages = 0
            next_page_url = build_ebay_url(config, page_num=1)

            while page_num <= config.get("max_pages", 1) and next_page_url:
                log_msg(f"Fetching Page {page_num}: {next_page_url}", "bold blue")

                try:
                    page.goto(next_page_url, wait_until="domcontentloaded", timeout=60000)
                    page.wait_for_timeout(random.randint(3200, 4600))
                except Exception as e:
                    log_msg(f"Page load warning: {e}", "yellow")

                # Handle challenge or temporary error page cleanly
                state = check_challenge_or_error(page)
                if state == "captcha":
                    if not wait_for_manual_verification(page):
                        break
                    page.wait_for_timeout(2000)
                elif state == "error_page":
                    for retry_idx in range(1, 3):
                        log_msg(f"eBay returned temporary 'Error Page'. Waiting 5s before retry {retry_idx}/2...", "yellow")
                        time.sleep(5)
                        try:
                            page.goto(next_page_url, wait_until="domcontentloaded", timeout=60000)
                            page.wait_for_timeout(4000)
                        except Exception:
                            pass
                        if not check_challenge_or_error(page):
                            break
                    state = check_challenge_or_error(page)
                    if state == "captcha":
                        if not wait_for_manual_verification(page):
                            break
                    elif state == "error_page":
                        log_msg("eBay still returned Error Page / challenge. Stopping cleanly to preserve collected data.", "red")
                        break

                # Light scroll to ensure lazy attributes/images populate
                try:
                    page.evaluate("window.scrollBy(0, document.body.scrollHeight * 0.5)")
                    page.wait_for_timeout(700)
                except Exception:
                    pass

                html = page.content()
                page_items, has_next, parsed_next_url = extract_items_from_html(html)

                new_items = []
                for it in page_items:
                    dedup_key = it.get("item_id") or it.get("url") or it.get("title")
                    if dedup_key in seen_ids:
                        continue
                    seen_ids.add(dedup_key)
                    new_items.append(it)

                if new_items:
                    consecutive_empty_pages = 0
                    all_scraped_items.extend(new_items)
                    display_items_terminal(new_items, page_num, len(all_scraped_items), config)
                    save_data(all_scraped_items, config["export_format"], base_filename)
                else:
                    consecutive_empty_pages += 1
                    log_msg(f"No new items extracted on Page {page_num} ({consecutive_empty_pages}/3).", "yellow")
                    if consecutive_empty_pages >= 3:
                        log_msg("3 consecutive empty pages. Stopping search.", "bold red")
                        break

                if page_num >= config.get("max_pages", 1):
                    break

                if not has_next:
                    log_msg("Reached last available page on eBay.", "yellow")
                    break

                page_num += 1
                next_page_url = parsed_next_url or build_ebay_url(config, page_num=page_num)
                time.sleep(random.uniform(2.5, 4.2))

        except KeyboardInterrupt:
            log_msg("\nScraper stopped by user (Ctrl+C). Saving collected data...", "bold yellow")
        finally:
            try:
                context.close()
            except Exception:
                pass
            shutil.rmtree(temp_profile_dir, ignore_errors=True)

    saved = save_data(all_scraped_items, config["export_format"], base_filename)

    if HAS_RICH and console:
        summary = Table(title="eBay Scraping Complete", box=box.ROUNDED, header_style="bold green")
        summary.add_column("Metric", style="cyan")
        summary.add_column("Value", style="bold white")
        summary.add_row("Total Items Scraped", f"{len(all_scraped_items):,}")
        summary.add_row("Export Format", config["export_format"].upper())
        summary.add_row("Saved Files", "\n".join(saved) if saved else "None")
        console.print(summary)
    else:
        print(f"\nScraping Complete! Total Items: {len(all_scraped_items)} | Files: {saved}")

    return all_scraped_items, saved


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="eBay Advanced Scraper CLI")
    parser.add_argument("--keyword", "-k", help="Search keyword (e.g. 'laptops')")
    parser.add_argument("--url", "-u", help="Direct eBay search or category URL")
    parser.add_argument("--pages", "-p", type=str, default="2", help="Max pages ('2', '5', or 'all')")
    parser.add_argument(
        "--condition", "-c",
        choices=["all", "new", "refurbished", "used"],
        default="all",
        help="Optional item condition filter for keyword search (default: all)",
    )
    parser.add_argument(
        "--format", "-f",
        choices=["all", "excel", "csv", "json"],
        default="all",
        help="Output file format (default: all)",
    )
    parser.add_argument("--output", "-o", help="Custom output filename base (without extension)")

    args = parser.parse_args()

    if args.keyword or args.url:
        pages_raw = str(args.pages).strip().lower()
        is_cont = pages_raw in ("all", "0", "continuous", "unlimited")
        try:
            max_p = 999999 if is_cont else max(1, int(pages_raw))
        except ValueError:
            max_p = 2
            is_cont = False

        safe_slug = re.sub(r"[^a-zA-Z0-9_\-]", "_", (args.keyword or "ebay_results")).strip("_")
        cfg = {
            "keyword": args.keyword or "",
            "base_url": args.url or "",
            "condition": args.condition,
            "is_continuous": is_cont,
            "max_pages": max_p,
            "export_format": args.format,
            "file_name": args.output or f"ebay_{safe_slug}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        }
        run_scraper(cfg)
    else:
        run_scraper()
