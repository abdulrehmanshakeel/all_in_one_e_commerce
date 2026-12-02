"""
======================================================================
 AliExpress Advanced Scraper CLI
 Supports:
   - Custom Keyword & Direct AliExpress Search URL
   - Page Limit OR Continuous Scraping Mode
   - Real-time Terminal Display (Rich Tables & Live Progress)
   - Multiple Export Formats (Excel, CSV, JSON, or All)
   - Incremental Auto-Save (Zero data lost on Ctrl+C)
   - Persistent Browser Session & Smooth Lazy-Load Extraction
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
    """Interactive CLI menu for AliExpress Scraper settings"""
    if HAS_RICH:
        console.print(Panel(
            "[bold cyan]AliExpress Advanced Intelligence Scraper[/bold cyan]\n"
            "[dim]Scrape real-time AliExpress products, prices, discounts, ratings, sold counts & links with live preview[/dim]",
            box=box.DOUBLE,
            style="cyan"
        ))
        console.print("\n[bold yellow]► STEP 1: Search Target[/bold yellow]")
        console.print("  [1] Custom Keyword (e.g. 'laptops', 'smart watch', 'wireless earbuds', 'shoes')")
        console.print("  [2] Direct AliExpress Search URL (e.g. copy-pasted from browser)")
    else:
        print("\n" + "=" * 60)
        print(" AliExpress Advanced Intelligence Scraper")
        print("=" * 60)
        print("\n--- STEP 1: Search Target ---")
        print("  1: Custom Keyword")
        print("  2: Direct AliExpress Search URL")

    choice = input("\nSelect option (1-2) [default: 1]: ").strip() or "1"

    keyword = ""
    base_url = ""

    if choice == "2":
        raw_input = input("\nEnter full AliExpress Search URL: ").strip()
        if raw_input.startswith(("http://", "https://")):
            base_url = raw_input
        elif "aliexpress." in raw_input.lower():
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
        elif "aliexpress." in raw_kw.lower():
            base_url = "https://" + raw_kw.lstrip("/")
        else:
            keyword = raw_kw or "laptops"

    # --- Step 2: Scraping Mode ---
    if HAS_RICH:
        console.print("\n[bold yellow]► STEP 2: Scraping Mode[/bold yellow]")
        console.print("  [1] Specific number of pages (e.g. 2, 5, 10, 20)")
        console.print("  [2] Continuous Scraping (Runs until stopped with Ctrl+C or all results end)")
    else:
        print("\n--- STEP 2: Scraping Mode ---")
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

    # --- Step 3: Export Format ---
    if HAS_RICH:
        console.print("\n[bold yellow]► STEP 3: Export Format[/bold yellow]")
        console.print("  [1] All Formats (Excel .xlsx + CSV .csv + JSON .json) [Recommended]")
        console.print("  [2] Excel (.xlsx)")
        console.print("  [3] CSV (.csv)")
        console.print("  [4] JSON (.json)")
    else:
        print("\n--- STEP 3: Export Format ---")
        print("  1: All Formats (Excel + CSV + JSON)")
        print("  2: Excel")
        print("  3: CSV")
        print("  4: JSON")

    format_choice = input("\nSelect storage format (1-4) [default: 1]: ").strip() or "1"
    format_map = {"1": "all", "2": "excel", "3": "csv", "4": "json"}
    export_format = format_map.get(format_choice, "all")

    # --- Step 4: Output File Name ---
    safe_kw = re.sub(r'[^a-zA-Z0-9_\-]', '_', keyword if keyword else "aliexpress_search").strip("_")
    default_name = f"aliexpress_{safe_kw}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    if HAS_RICH:
        console.print("\n[bold yellow]► STEP 4: Output File Name[/bold yellow]")
        console.print(f"  [dim]Default: {default_name}[/dim]")
    else:
        print("\n--- STEP 4: Output File Name ---")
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
        elif "aliexpress." in base_url.lower():
            config["base_url"] = "https://" + base_url.lstrip("/")
        else:
            config["keyword"] = base_url
            config["base_url"] = ""
    elif keyword and (keyword.startswith(("http://", "https://")) or "aliexpress." in keyword.lower()):
        config["base_url"] = keyword if keyword.startswith(("http://", "https://")) else "https://" + keyword.lstrip("/")
        config["keyword"] = ""
    return config


def build_aliexpress_url(config, page_num=1):
    """Constructs the AliExpress search URL for a given page number"""
    normalize_target_config(config)
    if config.get("base_url"):
        u = config["base_url"]
        if "page=" in u:
            return re.sub(r'page=\d+', f'page={page_num}', u)
        if page_num > 1:
            delimiter = "&" if "?" in u else "?"
            return f"{u}{delimiter}page={page_num}"
        return u

    kw = config["keyword"].strip()
    slug = re.sub(r'[^a-zA-Z0-9]+', '-', kw).strip('-').lower() or "products"
    encoded_kw = urllib.parse.quote_plus(kw)
    if page_num > 1:
        return f"https://www.aliexpress.com/w/wholesale-{slug}.html?page={page_num}&g=y&SearchText={encoded_kw}"
    return f"https://www.aliexpress.com/w/wholesale-{slug}.html?SearchText={encoded_kw}"


def extract_items_from_page(page):
    """
    Scrolls smoothly to render all lazy-loaded cards on AliExpress and extracts
    structured product data directly from the rendered DOM.
    """
    try:
        page.wait_for_selector("a[href*='/item/']", timeout=12000)
    except Exception:
        pass

    # Smooth scroll to render all ~56-60 cards + pagination controls
    try:
        for frac in (0.35, 0.70, 1.0):
            page.evaluate(f"window.scrollTo(0, document.body.scrollHeight * {frac});")
            page.wait_for_timeout(900)
    except Exception:
        pass

    try:
        raw_cards = page.evaluate("""() => {
            const links = Array.from(document.querySelectorAll('a[href*="/item/"]'));
            const seen = new Set();
            const out = [];

            for (const a of links) {
                const href = a.getAttribute('href') || '';
                const m = href.match(/\\/item\\/(\\d+)\\.html/);
                const itemId = m ? m[1] : href.split('?')[0];
                if (!itemId || seen.has(itemId)) continue;
                seen.add(itemId);

                // Walk up to individual product card container
                let box = a;
                for (let i = 0; i < 6 && box.parentElement; i++) {
                    const parent = box.parentElement;
                    const pLinks = parent.querySelectorAll('a[href*="/item/"]');
                    const uniq = new Set();
                    for (const pl of pLinks) {
                        const ph = pl.getAttribute('href') || '';
                        const pm = ph.match(/\\/item\\/(\\d+)\\.html/);
                        uniq.add(pm ? pm[1] : ph.split('?')[0]);
                        if (uniq.size > 1) break;
                    }
                    if (uniq.size > 1) break;
                    box = parent;
                }

                const h3 = box.querySelector('h3, h2, h1, [class*="title" i]');
                const img = box.querySelector('img');
                const storeEl = box.querySelector('a[href*="/store/"], [class*="store" i]');
                const lines = (box.innerText || '')
                    .split('\\n')
                    .map(s => s.trim())
                    .filter(Boolean);

                out.push({
                    item_id: itemId,
                    href: href,
                    h3_title: h3 ? h3.innerText.trim() : '',
                    a_title: (a.getAttribute('title') || a.innerText || '').trim(),
                    store: storeEl ? storeEl.innerText.trim() : '',
                    img: img ? (img.getAttribute('src') || img.getAttribute('data-src') || '') : '',
                    lines: lines
                });
            }

            const nextBtn = document.querySelector('.comet-pagination-next, li.comet-pagination-next, button[aria-label*="next" i]');
            const hasNext = !!(nextBtn && !nextBtn.className.includes('disabled') && nextBtn.getAttribute('aria-disabled') !== 'true');
            return { cards: out, has_next: hasNext };
        }""")
    except Exception:
        return [], False

    cards = raw_cards.get("cards") or []
    has_next = bool(raw_cards.get("has_next")) or len(cards) >= 20

    price_re = re.compile(r'^(?:Rs\.?|PKR|US\s*\$|\$|€|£|AED|SAR|USD)\s*[\d,]+(?:\.\d+)?$', re.IGNORECASE)
    discount_re = re.compile(r'^-\d{1,2}%$')
    rating_re = re.compile(r'^[1-5]\.\d$')

    extracted = []
    for c in cards:
        item_id = c.get("item_id") or ""
        raw_href = c.get("href") or ""
        if raw_href.startswith("//"):
            raw_href = "https:" + raw_href
        elif raw_href.startswith("/"):
            raw_href = "https://www.aliexpress.com" + raw_href

        if item_id and item_id.isdigit():
            url = f"https://www.aliexpress.com/item/{item_id}.html"
        else:
            url = raw_href.split("?")[0] if raw_href else "N/A"

        lines = c.get("lines") or []
        title = (c.get("h3_title") or "").strip()
        if not title:
            title = (c.get("a_title") or "").strip()

        prices = []
        discount = "N/A"
        rating = "N/A"
        sold = "N/A"
        shipping_promos = []

        for ln in lines:
            low = ln.lower()
            if ln == title or low == "ad":
                continue
            if price_re.match(ln):
                if ln not in prices:
                    prices.append(ln)
                continue
            if discount_re.match(ln):
                discount = ln
                continue
            if rating_re.match(ln) and rating == "N/A":
                rating = ln
                continue
            if "sold" in low and len(ln) <= 25:
                sold = ln
                continue
            if not title and len(ln) >= 15:
                title = ln
                continue
            if len(ln) <= 45 and ln not in shipping_promos:
                shipping_promos.append(ln)

        if not title or len(title) < 4:
            continue

        price = prices[0] if len(prices) >= 1 else "N/A"
        orig_price = prices[1] if len(prices) >= 2 else "N/A"
        shipping_promo = " | ".join(shipping_promos[:3]) if shipping_promos else "Standard"
        store = (c.get("store") or "").strip() or "N/A"

        img_url = (c.get("img") or "").strip() or "N/A"
        if img_url.startswith("//"):
            img_url = "https:" + img_url

        extracted.append({
            "title": title,
            "price": price,
            "original_price": orig_price,
            "discount": discount,
            "sold": sold,
            "rating": rating,
            "shipping_promo": shipping_promo,
            "store": store,
            "url": url,
            "image": img_url,
            "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        })

    return extracted, has_next


def display_items_terminal(items, page_num, total_scraped, config):
    """Prints scraped items and live progress in real-time to the terminal"""
    if HAS_RICH:
        table = Table(
            title=f"📦 AliExpress Live Scraped Items — Page {page_num} ({len(items)} new items)",
            box=box.MINIMAL_DOUBLE_HEAD,
            header_style="bold green"
        )
        table.add_column("#", style="dim", width=4)
        table.add_column("Product Title", style="cyan", max_width=38, overflow="ellipsis")
        table.add_column("Price", style="bold yellow", width=15)
        table.add_column("Original", style="dim", width=14)
        table.add_column("Disc.", style="red", width=6)
        table.add_column("Sold", style="magenta", width=13)
        table.add_column("Rating", style="bold green", width=7)
        table.add_column("Product URL", style="dim underline", max_width=34, overflow="ellipsis")

        for idx, item in enumerate(items, 1):
            table.add_row(
                str(total_scraped - len(items) + idx),
                item["title"],
                item["price"],
                item["original_price"],
                item["discount"],
                item["sold"],
                item["rating"],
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
            print(f"      Price: {item['price']} ({item['discount']}) | Sold: {item['sold']} | Rating: {item['rating']}")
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
        "title", "price", "original_price", "discount", "sold",
        "rating", "shipping_promo", "store", "url", "image", "scraped_at"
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
            ws.title = "AliExpress Products"

            headers = [
                "Product Title", "Current Price", "Original Price", "Discount",
                "Sold Count", "Rating", "Shipping & Promos", "Store",
                "Product URL", "Image URL", "Scraped At"
            ]
            ws.append(headers)

            header_fill = PatternFill(start_color="E62E04", end_color="E62E04", fill_type="solid")  # AliExpress Red-Orange
            header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
            for col_num in range(1, len(headers) + 1):
                cell = ws.cell(row=1, column=col_num)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")

            for item in data:
                ws.append([
                    item.get("title", ""),
                    item.get("price", ""),
                    item.get("original_price", ""),
                    item.get("discount", ""),
                    item.get("sold", ""),
                    item.get("rating", ""),
                    item.get("shipping_promo", ""),
                    item.get("store", ""),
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
    """Safely pauses if AliExpress ever presents a verification challenge."""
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

    if "punish" in content_check.lower() or "captcha" in title_check.lower() or "baxia" in content_check.lower() and len(content_check) < 150000:
        msg = "⚠️ Verification challenge detected! Please complete verification in the opened Chrome window..."
        if HAS_RICH:
            console.print(f"[bold red]{msg}[/bold red]")
        else:
            print(f"\n{msg}\n")

        for _ in range(90):
            time.sleep(2)
            try:
                t = page.title()
                c = page.content()
                if "captcha" not in t.lower() and ("punish" not in c.lower() or len(c) > 200000):
                    if HAS_RICH:
                        console.print("[bold green]✔ Verification completed! Continuing scraping...[/bold green]")
                    else:
                        print("✔ Verification completed! Continuing scraping...")
                    time.sleep(2)
                    break
            except Exception:
                continue


def run_scraper(config=None):
    """Main execution flow for AliExpress Scraper"""
    if config is None:
        config = prompt_user_choice()

    normalize_target_config(config)
    base_filename = config["file_name"]
    all_scraped_items = []
    seen_urls = set()

    if HAS_RICH:
        console.print("\n[bold green]🚀 Launching AliExpress Scraper...[/bold green]")
        if config["is_continuous"]:
            console.print("[bold cyan]Mode: CONTINUOUS SCRAPING (Press Ctrl+C at any time to stop and save)[/bold cyan]")
        else:
            console.print(f"[bold cyan]Mode: FIXED PAGES (Target: {config['max_pages']} pages)[/bold cyan]")
        console.print(f"[bold white]Format: {config['export_format'].upper()} | Output File: {base_filename}[/bold white]\n")

    profile_dir = os.path.join(os.path.expanduser("~"), ".aliexpress_scraper_session")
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
            initial_url = build_aliexpress_url(config, page_num=1)
            if HAS_RICH:
                console.print(f"[bold blue]► Fetching Page 1:[/bold blue] {initial_url}")
            else:
                print(f"► Fetching Page 1: {initial_url}")

            try:
                page.goto(initial_url, wait_until="domcontentloaded", timeout=40000)
                page.wait_for_timeout(3500)
            except Exception as e:
                if HAS_RICH:
                    console.print(f"[yellow]⚠️ Page load warning: {e}[/yellow]")
                else:
                    print(f"⚠️ Page load warning: {e}")

            page_num = 1
            consecutive_empty_pages = 0

            while page_num <= config["max_pages"]:
                wait_for_verification_if_needed(page)

                page_items, has_next = extract_items_from_page(page)

                new_items = []
                for it in page_items:
                    u = it.get("url", "")
                    if u and u != "N/A":
                        if u not in seen_urls:
                            seen_urls.add(u)
                            new_items.append(it)
                    else:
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
                        console.print("[yellow]✔ Reached last available page on AliExpress.[/yellow]")
                    else:
                        print("✔ Reached last available page on AliExpress.")
                    break

                # Navigate to next page via Next button first, with direct URL fallback
                next_page_num = page_num + 1
                if HAS_RICH:
                    console.print(f"[cyan]⏳ Navigating to Page {next_page_num}...[/cyan]")
                else:
                    print(f"⏳ Navigating to Page {next_page_num}...")

                clicked = False
                next_btn = page.locator(
                    ".comet-pagination-next:not(.comet-pagination-disabled), "
                    "li.comet-pagination-next:not(.comet-pagination-disabled) button, "
                    "button[aria-label*='next' i]:not([disabled])"
                ).first
                if next_btn.count() > 0:
                    try:
                        next_btn.scroll_into_view_if_needed()
                        next_btn.click(timeout=5000)
                        clicked = True
                        page.wait_for_timeout(4000)
                        page.evaluate("window.scrollTo(0, 0);")
                        page.wait_for_timeout(800)
                    except Exception:
                        clicked = False

                if not clicked:
                    next_url = build_aliexpress_url(config, page_num=next_page_num)
                    if HAS_RICH:
                        console.print(f"[bold blue]► Fetching Page {next_page_num}:[/bold blue] {next_url}")
                    else:
                        print(f"► Fetching Page {next_page_num}: {next_url}")
                    try:
                        page.goto(next_url, wait_until="domcontentloaded", timeout=40000)
                        page.wait_for_timeout(3500)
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
    parser = argparse.ArgumentParser(description="AliExpress Advanced Scraper CLI")
    parser.add_argument("--keyword", "-k", help="Search keyword (e.g. 'laptops')")
    parser.add_argument("--pages", "-p", type=int, default=2, help="Number of pages to scrape")
    parser.add_argument("--format", "-f", choices=["all", "excel", "csv", "json"], default="all", help="Output file format")
    parser.add_argument("--output", "-o", help="Custom output filename base (without extension)")
    parser.add_argument("--url", "-u", help="Direct AliExpress search URL")

    args = parser.parse_args()

    if args.keyword or args.url:
        cfg = {
            "keyword": args.keyword or "",
            "base_url": args.url or "",
            "is_continuous": False,
            "max_pages": args.pages,
            "export_format": args.format,
            "file_name": args.output or f"aliexpress_{(args.keyword or 'results').replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        }
        run_scraper(cfg)
    else:
        run_scraper()
