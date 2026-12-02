"""
======================================================================
 Daraz.pk Advanced Scraper CLI
 Supports:
   - Custom Keyword & Direct Daraz Search / Category URL
   - Page Limit OR Continuous Scraping Mode
   - Real-time Terminal Display (Rich Tables & Live Progress)
   - Multiple Export Formats (Excel, CSV, JSON, or All)
   - Incremental Auto-Save (Zero data lost on Ctrl+C)
   - Hybrid AJAX JSON Interception + DOM Extraction
   - Native Next-Button Pagination (Clean Page 1, 2, 3+ Navigation)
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
    """Interactive CLI menu for Daraz Scraper settings"""
    if HAS_RICH:
        console.print(Panel(
            "[bold cyan]Daraz.pk Advanced Intelligence Scraper[/bold cyan]\n"
            "[dim]Scrape real-time Daraz products, prices, discounts, sold counts, ratings & sellers with live preview[/dim]",
            box=box.DOUBLE,
            style="cyan"
        ))
        console.print("\n[bold yellow]► STEP 1: Search Target[/bold yellow]")
        console.print("  [1] Custom Keyword (e.g. 'laptops', 'smart watch', 'airpods', 'shoes')")
        console.print("  [2] Direct Daraz URL (e.g. category or search URL copy-pasted from browser)")
    else:
        print("\n" + "=" * 60)
        print(" Daraz.pk Advanced Intelligence Scraper")
        print("=" * 60)
        print("\n--- STEP 1: Search Target ---")
        print("  1: Custom Keyword")
        print("  2: Direct Daraz URL")

    choice = input("\nSelect option (1-2) [default: 1]: ").strip() or "1"

    keyword = ""
    base_url = ""

    if choice == "2":
        raw_input = input("\nEnter full Daraz URL: ").strip()
        if raw_input.startswith(("http://", "https://")):
            base_url = raw_input
        elif "daraz." in raw_input.lower():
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
        raw_kw = input("\nEnter search keyword (e.g. 'laptops', 'smart watch', 'airpods'): ").strip()
        if raw_kw.startswith(("http://", "https://")):
            base_url = raw_kw
        elif "daraz." in raw_kw.lower():
            base_url = "https://" + raw_kw.lstrip("/")
        else:
            keyword = raw_kw or "laptops"

    # --- Step 2: Scraping Mode ---
    if HAS_RICH:
        console.print("\n[bold yellow]► STEP 2: Scraping Mode[/bold yellow]")
        console.print("  [1] Specific number of pages (e.g. 2, 5, 10, 20)")
        console.print("  [2] Continuous Scraping (Runs until stopped with Ctrl+C or all pages end)")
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
    safe_kw = re.sub(r'[^a-zA-Z0-9_\-]', '_', keyword if keyword else "daraz_search").strip("_")
    default_name = f"daraz_{safe_kw}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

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
        elif "daraz." in base_url.lower():
            config["base_url"] = "https://" + base_url.lstrip("/")
        else:
            config["keyword"] = base_url
            config["base_url"] = ""
    elif keyword and (keyword.startswith(("http://", "https://")) or "daraz." in keyword.lower()):
        config["base_url"] = keyword if keyword.startswith(("http://", "https://")) else "https://" + keyword.lstrip("/")
        config["keyword"] = ""
    return config


def build_initial_url(config):
    """Constructs the initial Daraz search URL"""
    normalize_target_config(config)
    if config.get("base_url"):
        return config["base_url"]

    encoded_kw = urllib.parse.quote_plus(config["keyword"].strip())
    return f"https://www.daraz.pk/catalog/?q={encoded_kw}"


def format_pkr(val):
    """Formats numeric PKR value nicely (e.g. '18500' -> 'Rs. 18,500')"""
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


def parse_json_item(item, dom_urls_by_id):
    """Normalizes a Daraz listItems dict from AJAX catalog JSON."""
    if not isinstance(item, dict):
        return None
    item_id = str(item.get("itemId") or item.get("nid") or "").strip()
    title = (item.get("name") or "").strip()
    if not title or not item_id:
        return None

    price = (item.get("priceShow") or "").strip() or format_pkr(item.get("price"))
    orig_price = (item.get("originalPriceShow") or "").strip()
    if not orig_price and item.get("originalPrice"):
        orig_price = format_pkr(item.get("originalPrice"))
    if not orig_price:
        orig_price = "N/A"

    discount = (item.get("discount") or "").strip() or "N/A"
    sold = (item.get("itemSoldCntShow") or "").strip() or "N/A"

    rating_raw = item.get("ratingScore") or ""
    try:
        rating = f"{float(rating_raw):.1f}" if rating_raw != "" else "N/A"
    except ValueError:
        rating = str(rating_raw) or "N/A"

    reviews = str(item.get("review") or "0")
    seller = (item.get("sellerName") or "").strip() or "N/A"
    brand = (item.get("brandName") or "").strip() or "N/A"
    location = (item.get("location") or "").strip() or "N/A"
    in_stock = "Yes" if item.get("inStock", True) else "No"

    raw_url = dom_urls_by_id.get(item_id) or item.get("itemUrl") or f"https://www.daraz.pk/products/-i{item_id}.html"
    if raw_url.startswith("//"):
        raw_url = "https:" + raw_url
    elif raw_url.startswith("/"):
        raw_url = "https://www.daraz.pk" + raw_url
    url = raw_url.split("?")[0]

    img_url = (item.get("image") or "").strip() or "N/A"
    if img_url.startswith("//"):
        img_url = "https:" + img_url

    return {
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
        "url": url,
        "image": img_url,
        "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def extract_dom_items_and_urls(page):
    """
    Extracts DOM card items and item_id -> full URL map from rendered Daraz search cards.
    Also checks whether pagination Next button is enabled.
    """
    try:
        page.wait_for_selector("div[data-qa-locator='product-item'], div[data-item-id]", timeout=12000)
    except Exception:
        pass

    try:
        for frac in (0.4, 0.8, 1.0):
            page.evaluate(f"window.scrollTo(0, document.body.scrollHeight * {frac});")
            page.wait_for_timeout(700)
    except Exception:
        pass

    try:
        data = page.evaluate("""() => {
            const cards = Array.from(document.querySelectorAll('div[data-qa-locator="product-item"], div[data-item-id]'));
            const out = [];
            const seen = new Set();

            for (const c of cards) {
                const itemId = (c.getAttribute('data-item-id') || '').trim();
                const a = c.querySelector('a[href*="/products/"], a');
                const href = a ? (a.getAttribute('href') || '') : '';
                const key = itemId || href;
                if (!key || seen.has(key)) continue;
                seen.add(key);

                const img = c.querySelector('img');
                const lines = (c.innerText || '').split('\\n').map(x => x.trim()).filter(Boolean);

                out.push({
                    item_id: itemId,
                    href: href,
                    img: img ? (img.getAttribute('src') || img.getAttribute('data-src') || '') : '',
                    lines: lines
                });
            }

            const nextBtn = document.querySelector('li.ant-pagination-next:not(.ant-pagination-disabled)');
            return { cards: out, has_next: !!nextBtn };
        }""")
    except Exception:
        return [], {}, False

    cards = data.get("cards") or []
    has_next = bool(data.get("has_next"))
    dom_urls_by_id = {}
    dom_items = []

    for c in cards:
        iid = (c.get("item_id") or "").strip()
        href = (c.get("href") or "").strip()
        if href.startswith("//"):
            href = "https:" + href
        elif href.startswith("/"):
            href = "https://www.daraz.pk" + href
        clean_url = href.split("?")[0] if href else (f"https://www.daraz.pk/products/-i{iid}.html" if iid else "N/A")
        if iid and clean_url != "N/A":
            dom_urls_by_id[iid] = clean_url

        lines = c.get("lines") or []
        title = lines[0] if lines else ""
        if not title or len(title) < 3:
            continue

        price = "N/A"
        discount = "N/A"
        sold = "N/A"
        reviews = "0"
        location = "N/A"

        for ln in lines[1:]:
            low = ln.lower()
            if price == "N/A" and (ln.startswith("Rs.") or ln.startswith("Rs ")):
                price = ln
            elif "off" in low and "%" in ln:
                discount = ln
            elif "sold" in low:
                sold = ln
            elif re.match(r'^\(\d[\d,]*\)$', ln):
                reviews = ln.strip("()")
            elif len(ln) <= 30:
                location = ln

        img_url = (c.get("img") or "").strip() or "N/A"
        if img_url.startswith("//"):
            img_url = "https:" + img_url

        dom_items.append({
            "item_id": iid or clean_url,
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
            "url": clean_url,
            "image": img_url,
            "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        })

    return dom_items, dom_urls_by_id, has_next


def collect_page_items(json_buffer, page, seen_ids):
    """Combines intercepted Daraz AJAX JSON items + DOM cards, deduplicated by item_id."""
    dom_items, dom_urls_by_id, has_next = extract_dom_items_and_urls(page)

    candidates = []
    while json_buffer:
        raw = json_buffer.pop(0)
        parsed = parse_json_item(raw, dom_urls_by_id)
        if parsed:
            candidates.append(parsed)

    # Add DOM fallback items if JSON buffer wasn't captured for any card
    candidates.extend(dom_items)

    new_items = []
    for it in candidates:
        key = it.get("item_id") or it.get("url")
        if key in seen_ids:
            continue
        seen_ids.add(key)
        new_items.append(it)

    return new_items, has_next


def display_items_terminal(items, page_num, total_scraped, config):
    """Prints scraped items and live progress in real-time to the terminal"""
    if HAS_RICH:
        table = Table(
            title=f"📦 Daraz.pk Live Scraped Products — Page {page_num} ({len(items)} new items)",
            box=box.MINIMAL_DOUBLE_HEAD,
            header_style="bold green"
        )
        table.add_column("#", style="dim", width=4)
        table.add_column("Product Title", style="cyan", max_width=36, no_wrap=True, overflow="ellipsis")
        table.add_column("Price", style="bold yellow", width=12, no_wrap=True)
        table.add_column("Disc.", style="red", width=8, no_wrap=True)
        table.add_column("Sold", style="magenta", width=11, no_wrap=True)
        table.add_column("Rating", style="bold green", width=6, no_wrap=True)
        table.add_column("Seller", style="blue", max_width=16, no_wrap=True, overflow="ellipsis")
        table.add_column("Product URL", style="dim underline", max_width=32, no_wrap=True, overflow="ellipsis")

        for idx, item in enumerate(items, 1):
            table.add_row(
                str(total_scraped - len(items) + idx),
                item["title"],
                item["price"],
                item["discount"],
                item["sold"],
                item["rating"],
                item["seller"],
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
            print(f"      Price: {item['price']} ({item['discount']}) | Sold: {item['sold']} | Seller: {item['seller']}")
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
        "item_id", "title", "price", "original_price", "discount", "sold",
        "rating", "reviews", "seller", "brand", "location", "in_stock",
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
            ws.title = "Daraz Products"

            headers = [
                "Item ID", "Product Title", "Current Price", "Original Price", "Discount",
                "Sold Count", "Rating", "Reviews", "Seller Name", "Brand",
                "Location", "In Stock", "Product URL", "Image URL", "Scraped At"
            ]
            ws.append(headers)

            # Daraz Orange (#F85606)
            header_fill = PatternFill(start_color="F85606", end_color="F85606", fill_type="solid")
            header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
            for col_num in range(1, len(headers) + 1):
                cell = ws.cell(row=1, column=col_num)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")

            for item in data:
                ws.append([
                    item.get("item_id", ""),
                    item.get("title", ""),
                    item.get("price", ""),
                    item.get("original_price", ""),
                    item.get("discount", ""),
                    item.get("sold", ""),
                    item.get("rating", ""),
                    item.get("reviews", ""),
                    item.get("seller", ""),
                    item.get("brand", ""),
                    item.get("location", ""),
                    item.get("in_stock", ""),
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


def run_scraper(config=None):
    """Main execution flow for Daraz.pk Scraper"""
    if config is None:
        config = prompt_user_choice()

    normalize_target_config(config)
    base_filename = config["file_name"]
    all_scraped_items = []
    seen_ids = set()
    json_buffer = []

    if HAS_RICH:
        console.print("\n[bold green]🚀 Launching Daraz.pk Scraper...[/bold green]")
        if config["is_continuous"]:
            console.print("[bold cyan]Mode: CONTINUOUS SCRAPING (Press Ctrl+C at any time to stop and save)[/bold cyan]")
        else:
            console.print(f"[bold cyan]Mode: FIXED PAGES (Target: {config['max_pages']} pages)[/bold cyan]")
        console.print(f"[bold white]Format: {config['export_format'].upper()} | Output File: {base_filename}[/bold white]\n")

    profile_dir = os.path.join(os.path.expanduser("~"), ".daraz_scraper_session")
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

        def on_resp(r):
            if r.status == 200 and ("ajax=true" in r.url or "catalog" in r.url):
                try:
                    ct = r.headers.get("content-type", "")
                    if "json" in ct:
                        data = r.json()
                        items = (data.get("mods") or {}).get("listItems") or []
                        if isinstance(items, list) and items:
                            json_buffer.extend(items)
                except Exception:
                    pass

        page.on("response", on_resp)

        try:
            initial_url = build_initial_url(config)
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
                new_items, has_next = collect_page_items(json_buffer, page, seen_ids)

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
                        console.print("[yellow]✔ Reached last available page on Daraz.[/yellow]")
                    else:
                        print("✔ Reached last available page on Daraz.")
                    break

                next_page_num = page_num + 1
                if HAS_RICH:
                    console.print(f"[cyan]⏳ Navigating to Page {next_page_num} via Next button...[/cyan]")
                else:
                    print(f"⏳ Navigating to Page {next_page_num} via Next button...")

                next_btn = page.locator("li.ant-pagination-next:not(.ant-pagination-disabled)").first
                if next_btn.count() > 0:
                    try:
                        json_buffer.clear()
                        next_btn.scroll_into_view_if_needed()
                        next_btn.click(timeout=5000)
                        page.wait_for_timeout(4000)
                        page.evaluate("window.scrollTo(0, 0);")
                        page.wait_for_timeout(700)
                    except Exception:
                        break
                else:
                    break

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
    parser = argparse.ArgumentParser(description="Daraz.pk Advanced Scraper CLI")
    parser.add_argument("--keyword", "-k", help="Search keyword (e.g. 'laptops')")
    parser.add_argument("--pages", "-p", type=int, default=2, help="Number of pages to scrape")
    parser.add_argument("--format", "-f", choices=["all", "excel", "csv", "json"], default="all", help="Output file format")
    parser.add_argument("--output", "-o", help="Custom output filename base (without extension)")
    parser.add_argument("--url", "-u", help="Direct Daraz search or category URL")

    args = parser.parse_args()

    if args.keyword or args.url:
        cfg = {
            "keyword": args.keyword or "",
            "base_url": args.url or "",
            "is_continuous": False,
            "max_pages": args.pages,
            "export_format": args.format,
            "file_name": args.output or f"daraz_{(args.keyword or 'results').replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        }
        run_scraper(cfg)
    else:
        run_scraper()
