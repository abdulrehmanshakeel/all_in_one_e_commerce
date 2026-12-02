"""
======================================================================
 Amazon Advanced Scraper CLI
 Supports:
   - Custom Keyword & Direct Amazon Search URL
   - Automatic US Delivery ZIP Setup (Unlocks full US pricing & Prime)
   - Page Limit OR Continuous Scraping Mode
   - Real-time Terminal Display (Rich Tables & Live Progress)
   - Multiple Export Formats (Excel, CSV, JSON, or All)
   - Incremental Auto-Save (Zero data lost on Ctrl+C)
   - Smart Next-Button + URL Pagination
======================================================================
"""

import os
import sys
import time
import json
import csv
import re
import random
import urllib.parse
from datetime import datetime

# Rich library for terminal UI
try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.text import Text
    from rich import box
    console = Console()
    HAS_RICH = True
except ImportError:
    HAS_RICH = False
    console = None

# Openpyxl for Excel (.xlsx)
try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

from playwright.sync_api import sync_playwright


def prompt_user_choice():
    """Interactive CLI menu for Amazon Scraper settings"""
    if HAS_RICH:
        console.print(Panel(
            "[bold cyan]Amazon Advanced Intelligence Scraper[/bold cyan]\n"
            "[dim]Scrape real-time Amazon products, ASINs, prices, ratings, reviews, sales & delivery with live preview[/dim]",
            box=box.DOUBLE,
            style="cyan"
        ))
        console.print("\n[bold yellow]► STEP 1: Search Target[/bold yellow]")
        console.print("  [1] Custom Keyword (e.g. 'laptops', 'wireless earbuds', 'coffee maker', 'gaming mouse')")
        console.print("  [2] Direct Amazon Search URL (e.g. copy-pasted from browser)")
    else:
        print("\n" + "=" * 60)
        print(" Amazon Advanced Intelligence Scraper")
        print("=" * 60)
        print("\n--- STEP 1: Search Target ---")
        print("  1: Custom Keyword")
        print("  2: Direct Amazon Search URL")

    choice = input("\nSelect option (1-2) [default: 1]: ").strip() or "1"

    keyword = ""
    base_url = ""

    if choice == "2":
        raw_input = input("\nEnter full Amazon Search URL: ").strip()
        if raw_input.startswith(("http://", "https://")):
            base_url = raw_input
        elif "amazon." in raw_input.lower():
            base_url = "https://" + raw_input.lstrip("/")
        elif raw_input:
            keyword = raw_input
            if HAS_RICH:
                console.print(f"[yellow]ℹ️ '{raw_input}' is a keyword (not a URL) — searching by keyword instead.[/yellow]")
            else:
                print(f"ℹ️ '{raw_input}' is a keyword (not a URL) — searching by keyword instead.")
        else:
            keyword = "laptops"
    else:
        raw_kw = input("\nEnter search keyword (e.g. 'laptops', 'smart watch', 'shoes'): ").strip()
        if raw_kw.startswith(("http://", "https://")):
            base_url = raw_kw
        elif "amazon." in raw_kw.lower():
            base_url = "https://" + raw_kw.lstrip("/")
        else:
            keyword = raw_kw or "laptops"

    # --- Step 2: Delivery ZIP Code ---
    if HAS_RICH:
        console.print("\n[bold yellow]► STEP 2: Delivery Location (Unlocks US Prices & Prime)[/bold yellow]")
        console.print("  [dim]Default: 10001 (New York, USA) — press Enter to use 10001, or type 'skip' to keep current[/dim]")
    else:
        print("\n--- STEP 2: Delivery Location ---")
        print("  Default: 10001 (New York, USA)")

    zip_input = input("Enter US ZIP code [default: 10001]: ").strip() or "10001"
    zip_code = "" if zip_input.lower() == "skip" else zip_input

    # --- Step 3: Scraping Mode ---
    if HAS_RICH:
        console.print("\n[bold yellow]► STEP 3: Scraping Mode[/bold yellow]")
        console.print("  [1] Specific number of pages (e.g. 2, 5, 10, 20)")
        console.print("  [2] Continuous Scraping (Runs until stopped with Ctrl+C or all pages end)")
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

    # --- Step 4: Export Format ---
    if HAS_RICH:
        console.print("\n[bold yellow]► STEP 4: Export Format[/bold yellow]")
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

    format_choice = input("\nSelect storage format (1-4) [default: 1]: ").strip() or "1"
    format_map = {"1": "all", "2": "excel", "3": "csv", "4": "json"}
    export_format = format_map.get(format_choice, "all")

    # --- Step 5: Output File Name ---
    safe_kw = re.sub(r'[^a-zA-Z0-9_\-]', '_', keyword if keyword else "amazon_search").strip("_")
    default_name = f"amazon_{safe_kw}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    if HAS_RICH:
        console.print("\n[bold yellow]► STEP 5: Output File Name[/bold yellow]")
        console.print(f"  [dim]Default: {default_name}[/dim]")
    else:
        print("\n--- STEP 5: Output File Name ---")
        print(f"  Default: {default_name}")

    filename_input = input(f"Enter file name (without extension) [press Enter for '{default_name}']: ").strip()
    if filename_input:
        base_name = os.path.splitext(filename_input)[0].strip()
        final_filename = base_name if base_name else default_name
    else:
        final_filename = default_name

    return {
        "keyword": keyword,
        "base_url": base_url,
        "zip_code": zip_code,
        "is_continuous": is_continuous,
        "max_pages": max_pages,
        "export_format": export_format,
        "file_name": final_filename,
    }


def normalize_target_config(config):
    """Normalizes keyword/base_url so invalid URL strings never break navigation."""
    base_url = (config.get("base_url") or "").strip()
    keyword = (config.get("keyword") or "").strip()

    if base_url:
        if base_url.startswith(("http://", "https://")):
            pass
        elif "amazon." in base_url.lower():
            config["base_url"] = "https://" + base_url.lstrip("/")
        else:
            config["keyword"] = base_url
            config["base_url"] = ""
    elif keyword and (keyword.startswith(("http://", "https://")) or "amazon." in keyword.lower()):
        config["base_url"] = keyword if keyword.startswith(("http://", "https://")) else "https://" + keyword.lstrip("/")
        config["keyword"] = ""
    return config


def build_amazon_url(config, page_num=1):
    """Constructs the Amazon search URL for a given page number"""
    normalize_target_config(config)
    if config.get("base_url"):
        u = config["base_url"]
        if "page=" in u:
            return re.sub(r'page=\d+', f'page={page_num}', u)
        if page_num > 1:
            delimiter = "&" if "?" in u else "?"
            return f"{u}{delimiter}page={page_num}"
        return u

    encoded_kw = urllib.parse.quote_plus(config["keyword"].strip())
    if page_num > 1:
        return f"https://www.amazon.com/s?k={encoded_kw}&page={page_num}"
    return f"https://www.amazon.com/s?k={encoded_kw}"


def ensure_delivery_zip(page, zip_code):
    """Warms up Amazon homepage and sets delivery ZIP code so US prices & Prime unlock."""
    if HAS_RICH:
        console.print("[cyan]⏳ Initializing session with Amazon...[/cyan]")
    else:
        print("⏳ Initializing session with Amazon...")

    try:
        page.goto("https://www.amazon.com/", wait_until="domcontentloaded", timeout=35000)
        page.wait_for_timeout(2500)
    except Exception:
        return

    if not zip_code:
        return

    try:
        loc_el = page.locator("#glow-ingress-line2").first
        current_loc = loc_el.inner_text().strip() if loc_el.count() > 0 else ""
        if zip_code in current_loc:
            if HAS_RICH:
                console.print(f"[green]✔ Delivery location already set: {current_loc}[/green]\n")
            return

        loc_btn = page.locator("#nav-global-location-popover-link").first
        if loc_btn.count() > 0:
            loc_btn.click(timeout=5000)
            page.wait_for_timeout(1500)
            zip_inp = page.locator("#GLUXZipUpdateInput").first
            if zip_inp.count() > 0:
                zip_inp.fill(zip_code)
                page.wait_for_timeout(400)
                apply_btn = page.locator("#GLUXZipUpdate input[type='submit'], #GLUXZipUpdate button, span#GLUXZipUpdate").first
                apply_btn.click(timeout=5000)
                page.wait_for_timeout(1500)
                done_btn = page.locator("button[name='glowDoneButton'], #GLUXConfirmClose").first
                if done_btn.count() > 0 and done_btn.is_visible():
                    done_btn.click(timeout=3000)
                    page.wait_for_timeout(1200)
                else:
                    page.reload(wait_until="domcontentloaded")
                    page.wait_for_timeout(1500)

                new_loc = page.locator("#glow-ingress-line2").first.inner_text().strip() if page.locator("#glow-ingress-line2").count() > 0 else zip_code
                if HAS_RICH:
                    console.print(f"[green]✔ Delivery location set to: {new_loc}[/green]\n")
                else:
                    print(f"✔ Delivery location set to: {new_loc}\n")
    except Exception:
        pass


def extract_items_from_page(page):
    """
    Scrolls smoothly and extracts structured Amazon product cards from search results.
    """
    try:
        page.wait_for_selector("div[data-component-type='s-search-result'][data-asin]", timeout=12000)
    except Exception:
        pass

    try:
        for frac in (0.4, 0.8, 1.0):
            page.evaluate(f"window.scrollTo(0, document.body.scrollHeight * {frac});")
            page.wait_for_timeout(700)
    except Exception:
        pass

    try:
        payload = page.evaluate("""() => {
            const cards = Array.from(document.querySelectorAll('div[data-component-type="s-search-result"][data-asin]'));
            const items = [];

            for (const c of cards) {
                const asin = (c.getAttribute('data-asin') || '').trim();
                if (!asin) continue;

                const titleEl = c.querySelector('h2 a span, h2 span, [data-cy="title-recipe"] h2');
                const linkEl = c.querySelector('h2 a, a[href*="/dp/"]');
                const priceOff = c.querySelector('.a-price:not(.a-text-price) .a-offscreen');
                const origOff = c.querySelector('.a-price.a-text-price .a-offscreen');
                const ratingEl = c.querySelector('i[class*="a-star"] span, .a-icon-alt');
                const revLink = c.querySelector('a[aria-label*="ratings" i], [data-cy="reviews-block"] a[href*="#customerReviews"]');
                const primeEl = c.querySelector('i.a-icon-prime, i[aria-label*="Prime" i], span[aria-label*="Prime" i]');
                const badgeEl = c.querySelector('.a-badge-text, [data-component-type="s-status-badge-component"] .a-badge-text');
                const sponsoredEl = c.querySelector('.puis-sponsored-label-text, span[aria-label*="Sponsored" i]');
                const imgEl = c.querySelector('img.s-image');

                const lines = (c.innerText || '').split('\\n').map(x => x.trim()).filter(Boolean);

                items.push({
                    asin: asin,
                    title: titleEl ? titleEl.innerText.trim() : '',
                    href: linkEl ? (linkEl.getAttribute('href') || '') : '',
                    price: priceOff ? priceOff.innerText.trim() : '',
                    original_price: origOff ? origOff.innerText.trim() : '',
                    rating_raw: ratingEl ? ratingEl.innerText.trim() : '',
                    reviews_aria: revLink ? (revLink.getAttribute('aria-label') || revLink.innerText || '').trim() : '',
                    prime: !!primeEl,
                    badge: badgeEl ? badgeEl.innerText.trim() : '',
                    sponsored: !!sponsoredEl,
                    img: imgEl ? (imgEl.getAttribute('src') || '') : '',
                    lines: lines
                });
            }

            const nextBtn = document.querySelector('a.s-pagination-next:not(.s-pagination-disabled)');
            return { items: items, has_next: !!nextBtn };
        }""")
    except Exception:
        return [], False

    raw_items = payload.get("items") or []
    has_next = bool(payload.get("has_next"))

    extracted = []
    for it in raw_items:
        asin = it["asin"]
        title = (it.get("title") or "").strip()
        if not title or len(title) < 3:
            continue

        # Clean canonical DP URL
        url = f"https://www.amazon.com/dp/{asin}"

        # Rating cleanup ("4.5 out of 5 stars" -> "4.5")
        rating_raw = it.get("rating_raw") or ""
        rm = re.search(r'([1-5](?:\.\d)?)', rating_raw)
        rating = rm.group(1) if rm else "N/A"

        # Reviews count + Bought in past month + Delivery info from card text lines
        lines = it.get("lines") or []
        reviews = "0"
        bought_monthly = "N/A"
        delivery = "Standard"

        rev_aria = it.get("reviews_aria") or ""
        rev_m = re.search(r'([\d,\.]+[KkMm]?)', rev_aria)
        if rev_m and "out of" not in rev_aria.lower():
            reviews = rev_m.group(1)

        delivery_parts = []
        for ln in lines:
            low = ln.lower()
            if reviews == "0":
                m_paren = re.match(r'^\(([\d,\.]+[KkMm]?)\)$', ln)
                if m_paren:
                    reviews = m_paren.group(1)
                    continue
            if "bought in past month" in low:
                bought_monthly = ln
                continue
            if ("delivery" in low or "ships to" in low) and len(ln) <= 60:
                if ln not in delivery_parts:
                    delivery_parts.append(ln)

        if delivery_parts:
            delivery = " | ".join(delivery_parts[:2])

        price = (it.get("price") or "").strip() or "See options"
        orig_price = (it.get("original_price") or "").strip() or "N/A"
        badge = (it.get("badge") or "").strip() or "None"
        prime = "Yes" if it.get("prime") else "No"
        sponsored = "Yes" if it.get("sponsored") else "No"
        img_url = (it.get("img") or "").strip() or "N/A"

        extracted.append({
            "asin": asin,
            "title": title,
            "price": price,
            "original_price": orig_price,
            "rating": rating,
            "reviews": reviews,
            "bought_past_month": bought_monthly,
            "prime": prime,
            "badge": badge,
            "delivery": delivery,
            "sponsored": sponsored,
            "url": url,
            "image": img_url,
            "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        })

    return extracted, has_next


def display_items_terminal(items, page_num, total_scraped, config):
    """Prints scraped items and live progress in real-time to the terminal"""
    if HAS_RICH:
        table = Table(
            title=f"📦 Amazon Live Scraped Items — Page {page_num} ({len(items)} new items)",
            box=box.MINIMAL_DOUBLE_HEAD,
            header_style="bold green"
        )
        table.add_column("#", style="dim", width=4)
        table.add_column("Product Title", style="cyan", max_width=38, no_wrap=True, overflow="ellipsis")
        table.add_column("Price", style="bold yellow", width=11, no_wrap=True)
        table.add_column("Was", style="dim", width=10, no_wrap=True)
        table.add_column("Rating", style="bold green", width=6, no_wrap=True)
        table.add_column("Reviews", style="magenta", width=8, no_wrap=True)
        table.add_column("Sales / Mo", style="blue", max_width=16, no_wrap=True, overflow="ellipsis")
        table.add_column("Product URL", style="dim underline", max_width=34, no_wrap=True, overflow="ellipsis")

        for idx, item in enumerate(items, 1):
            table.add_row(
                str(total_scraped - len(items) + idx),
                item["title"],
                item["price"],
                item["original_price"],
                item["rating"],
                item["reviews"],
                item["bought_past_month"],
                item["url"]
            )
        console.print(table)

        progress_text = Text()
        progress_text.append("• Search Target:         ", style="bold")
        progress_text.append(f"{config.get('keyword') or config.get('base_url')}\n", style="bold cyan")
        progress_text.append("• Current Page:          ", style="bold")
        if not config["is_continuous"]:
            progress_text.append(f"Page {page_num} of {config['max_pages']}\n", style="bold yellow")
        else:
            progress_text.append(f"Page {page_num} (Continuous Mode)\n", style="bold yellow")
        progress_text.append("• Total Scraped So Far:  ", style="bold")
        progress_text.append(f"{total_scraped:,} products\n", style="bold green")
        progress_text.append("• Export Format:         ", style="bold")
        progress_text.append(f"{config['export_format'].upper()}\n", style="bold white")

        console.print(Panel(progress_text, title=f"📊 Live Scraping Progress — Page {page_num}", box=box.ROUNDED))
    else:
        print(f"\n{'=' * 75}")
        print(f"--- Page {page_num}: Found {len(items)} items ---")
        print(f"{'=' * 75}")
        for idx, item in enumerate(items, 1):
            item_num = total_scraped - len(items) + idx
            print(f"[{item_num:3d}] {item['title'][:65]}")
            print(f"      Price: {item['price']} | Rating: {item['rating']} ({item['reviews']}) | {item['bought_past_month']}")
            print(f"      URL: {item['url']}")
            print("-" * 55)

        print(f"\n📊 LIVE PROGRESS (Page {page_num})")
        print(f"  • Total Scraped So Far: {total_scraped:,} items")
        if not config["is_continuous"]:
            print(f"  • Pages Progress:       {page_num} of {config['max_pages']}")
        else:
            print("  • Scraping Mode:        Continuous Scraping")
        print(f"{'=' * 75}\n")


def save_data(data, format_type, base_filename):
    """Saves accumulated data into requested formats (Excel, CSV, JSON, or All)"""
    if not data:
        return []

    saved_files = []
    keys = [
        "asin", "title", "price", "original_price", "rating", "reviews",
        "bought_past_month", "prime", "badge", "delivery", "sponsored",
        "url", "image", "scraped_at"
    ]

    # 1. Save CSV
    if format_type in ("csv", "all"):
        csv_file = f"{base_filename}.csv"
        with open(csv_file, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(data)
        saved_files.append(csv_file)

    # 2. Save JSON
    if format_type in ("json", "all"):
        json_file = f"{base_filename}.json"
        with open(json_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        saved_files.append(json_file)

    # 3. Save Excel (.xlsx)
    if format_type in ("excel", "all"):
        if HAS_OPENPYXL:
            xlsx_file = f"{base_filename}.xlsx"
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Amazon Products"

            headers = [
                "ASIN", "Product Title", "Current Price", "Original Price", "Rating",
                "Reviews Count", "Bought Past Month", "Prime", "Badge",
                "Delivery Info", "Sponsored", "Product URL", "Image URL", "Scraped At"
            ]
            ws.append(headers)

            # Amazon Dark Slate (#232F3E) with White Bold Text
            header_fill = PatternFill(start_color="232F3E", end_color="232F3E", fill_type="solid")
            header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
            for col_num in range(1, len(headers) + 1):
                cell = ws.cell(row=1, column=col_num)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")

            for item in data:
                ws.append([
                    item.get("asin", ""),
                    item.get("title", ""),
                    item.get("price", ""),
                    item.get("original_price", ""),
                    item.get("rating", ""),
                    item.get("reviews", ""),
                    item.get("bought_past_month", ""),
                    item.get("prime", ""),
                    item.get("badge", ""),
                    item.get("delivery", ""),
                    item.get("sponsored", ""),
                    item.get("url", ""),
                    item.get("image", ""),
                    item.get("scraped_at", "")
                ])

            for col in ws.columns:
                max_len = max(len(str(cell.value or '')) for cell in col)
                col_letter = openpyxl.utils.get_column_letter(col[0].column)
                ws.column_dimensions[col_letter].width = min(max_len + 3, 50)

            wb.save(xlsx_file)
            saved_files.append(xlsx_file)
        else:
            if HAS_RICH:
                console.print("[yellow]openpyxl not found; Excel saved as CSV instead[/yellow]")
            csv_file = f"{base_filename}.csv"
            if csv_file not in saved_files:
                with open(csv_file, "w", newline="", encoding="utf-8-sig") as f:
                    writer = csv.DictWriter(f, fieldnames=keys)
                    writer.writeheader()
                    writer.writerows(data)
                saved_files.append(csv_file)

    return saved_files


def wait_for_verification_if_needed(page):
    """Safely pauses if Amazon ever presents a verification challenge."""
    title_check = ""
    content_check = ""
    try:
        title_check = page.title()
        content_check = page.content()
    except Exception:
        time.sleep(2)
        try:
            title_check = page.title()
            content_check = page.content()
        except Exception:
            return

    if "robot check" in title_check.lower() or "validatecaptcha" in content_check.lower():
        msg = "⚠️ Amazon Verification detected! Please complete verification in the opened Chrome window..."
        if HAS_RICH:
            console.print(f"[bold red]{msg}[/bold red]")
        else:
            print(f"\n{msg}\n")

        for _ in range(90):
            time.sleep(2)
            try:
                t = page.title()
                c = page.content()
                if "robot check" not in t.lower() and "validatecaptcha" not in c.lower():
                    if HAS_RICH:
                        console.print("[bold green]✔ Verification completed! Continuing scraping...[/bold green]")
                    else:
                        print("✔ Verification completed! Continuing scraping...")
                    time.sleep(2)
                    break
            except Exception:
                continue


def run_scraper(config=None):
    """Main execution flow for Amazon Scraper"""
    if config is None:
        config = prompt_user_choice()

    normalize_target_config(config)
    base_filename = config["file_name"]
    all_scraped_items = []
    seen_asins = set()

    if HAS_RICH:
        console.print("\n[bold green]🚀 Launching Amazon Scraper...[/bold green]")
        if config["is_continuous"]:
            console.print("[bold cyan]Mode: CONTINUOUS SCRAPING (Press Ctrl+C at any time to stop and save)[/bold cyan]")
        else:
            console.print(f"[bold cyan]Mode: FIXED PAGES (Target: {config['max_pages']} pages)[/bold cyan]")
        console.print(f"[bold white]Format: {config['export_format'].upper()} | Output File: {base_filename}[/bold white]\n")

    profile_dir = os.path.join(os.path.expanduser("~"), ".amazon_scraper_session")
    os.makedirs(profile_dir, exist_ok=True)

    with sync_playwright() as p:
        browser_args = [
            "--disable-blink-features=AutomationControlled",
            "--start-maximized"
        ]

        try:
            context = p.chromium.launch_persistent_context(
                user_data_dir=profile_dir,
                channel="chrome",
                headless=False,
                args=browser_args,
                viewport=None
            )
        except Exception:
            context = p.chromium.launch_persistent_context(
                user_data_dir=profile_dir,
                headless=False,
                args=browser_args,
                viewport=None
            )

        page = context.pages[0] if context.pages else context.new_page()

        try:
            # Step 0: Warm up homepage & set US delivery ZIP (unlocks prices & Prime)
            ensure_delivery_zip(page, config.get("zip_code", "10001"))

            initial_url = build_amazon_url(config, page_num=1)
            if HAS_RICH:
                console.print(f"[bold blue]► Fetching Page 1:[/bold blue] {initial_url}")
            else:
                print(f"► Fetching Page 1: {initial_url}")

            try:
                page.goto(initial_url, wait_until="domcontentloaded", timeout=40000)
                page.wait_for_timeout(3000)
            except Exception as e:
                if HAS_RICH:
                    console.print(f"[yellow]⚠️ Page load warning: {e}[/yellow]")
                else:
                    print(f"⚠️ Page load warning: {e}")

            # Handle occasional cold-hit 503 ("Sorry! Something went wrong!")
            if "something went wrong" in (page.title() or "").lower():
                page.wait_for_timeout(2000)
                page.reload(wait_until="domcontentloaded")
                page.wait_for_timeout(3000)

            page_num = 1
            consecutive_empty_pages = 0

            while page_num <= config["max_pages"]:
                wait_for_verification_if_needed(page)

                page_items, has_next = extract_items_from_page(page)

                new_items = []
                for it in page_items:
                    asin = it.get("asin") or it.get("url")
                    if asin in seen_asins:
                        continue
                    seen_asins.add(asin)
                    new_items.append(it)

                if new_items:
                    consecutive_empty_pages = 0
                    all_scraped_items.extend(new_items)

                    display_items_terminal(
                        items=new_items,
                        page_num=page_num,
                        total_scraped=len(all_scraped_items),
                        config=config
                    )

                    save_data(all_scraped_items, config["export_format"], base_filename)
                else:
                    consecutive_empty_pages += 1
                    if HAS_RICH:
                        console.print(f"[yellow]⚠️ No new items found on Page {page_num}[/yellow]")
                    else:
                        print(f"⚠️ No new items found on Page {page_num}")

                    if consecutive_empty_pages >= 3:
                        if HAS_RICH:
                            console.print("[bold red]🛑 3 consecutive pages returned no items. Ending search.[/bold red]")
                        else:
                            print("🛑 3 consecutive pages returned no items. Ending search.")
                        break

                if page_num >= config["max_pages"]:
                    break

                if not has_next:
                    if HAS_RICH:
                        console.print("[yellow]✔ Reached last available page on Amazon.[/yellow]")
                    else:
                        print("✔ Reached last available page on Amazon.")
                    break

                next_page_num = page_num + 1
                if HAS_RICH:
                    console.print(f"[cyan]⏳ Navigating to Page {next_page_num}...[/cyan]")
                else:
                    print(f"⏳ Navigating to Page {next_page_num}...")

                clicked = False
                next_btn = page.locator("a.s-pagination-next:not(.s-pagination-disabled)").first
                if next_btn.count() > 0:
                    try:
                        next_btn.scroll_into_view_if_needed()
                        next_btn.click(timeout=5000)
                        clicked = True
                        page.wait_for_timeout(3500)
                        page.evaluate("window.scrollTo(0, 0);")
                        page.wait_for_timeout(700)
                    except Exception:
                        clicked = False

                if not clicked:
                    next_url = build_amazon_url(config, page_num=next_page_num)
                    if HAS_RICH:
                        console.print(f"[bold blue]► Fetching Page {next_page_num}:[/bold blue] {next_url}")
                    else:
                        print(f"► Fetching Page {next_page_num}: {next_url}")
                    try:
                        page.goto(next_url, wait_until="domcontentloaded", timeout=40000)
                        page.wait_for_timeout(3000)
                    except Exception as e:
                        if HAS_RICH:
                            console.print(f"[yellow]⚠️ Page load warning: {e}[/yellow]")
                        else:
                            print(f"⚠️ Page load warning: {e}")

                page_num = next_page_num
                time.sleep(random.uniform(2.0, 3.5))

        except KeyboardInterrupt:
            if HAS_RICH:
                console.print("\n[bold yellow]⚠️ Scraper stopped by user (Ctrl+C). Saving all scraped data...[/bold yellow]")
            else:
                print("\n⚠️ Scraper stopped by user (Ctrl+C). Saving all scraped data...")

        finally:
            context.close()

    saved = save_data(all_scraped_items, config["export_format"], base_filename)

    if HAS_RICH:
        summary_panel = Table(title="🎉 Scraping Complete!", box=box.ROUNDED, header_style="bold green")
        summary_panel.add_column("Metric", style="cyan")
        summary_panel.add_column("Value", style="bold white")
        summary_panel.add_row("Total Items Scraped", f"{len(all_scraped_items):,} items")
        summary_panel.add_row("Export Format", config["export_format"].upper())
        summary_panel.add_row("Saved Files", "\n".join(saved) if saved else "None")
        console.print(summary_panel)
    else:
        print("\n" + "=" * 60)
        print("🎉 Scraping Complete!")
        print(f"Total Items Scraped: {len(all_scraped_items):,}")
        print("Saved Files:")
        for sf in saved:
            print(f"  • {sf}")
        print("=" * 60 + "\n")

    return all_scraped_items, saved


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Amazon Advanced Scraper CLI")
    parser.add_argument("--keyword", "-k", help="Search keyword (e.g. 'laptops')")
    parser.add_argument("--pages", "-p", type=int, default=2, help="Number of pages to scrape")
    parser.add_argument("--format", "-f", choices=["all", "excel", "csv", "json"], default="all", help="Output file format")
    parser.add_argument("--output", "-o", help="Custom output filename base (without extension)")
    parser.add_argument("--url", "-u", help="Direct Amazon search URL")
    parser.add_argument("--zip", "-z", default="10001", help="Delivery ZIP code (default: 10001 for US prices)")

    args = parser.parse_args()

    if args.keyword or args.url:
        cfg = {
            "keyword": args.keyword or "",
            "base_url": args.url or "",
            "zip_code": "" if args.zip.lower() == "skip" else args.zip,
            "is_continuous": False,
            "max_pages": args.pages,
            "export_format": args.format,
            "file_name": args.output or f"amazon_{(args.keyword or 'results').replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        }
        run_scraper(cfg)
    else:
        run_scraper()
