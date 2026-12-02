"""
======================================================================
 Flipkart Advanced Scraper CLI
 Supports:
   - Custom Keyword & Direct Flipkart Search / Category URL
   - List View (Electronics/Laptops) + Grid View (Fashion/Shoes/Home)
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
    """Interactive CLI menu for Flipkart Scraper settings"""
    if HAS_RICH:
        console.print(Panel(
            "[bold cyan]Flipkart Advanced Intelligence Scraper[/bold cyan]\n"
            "[dim]Scrape real-time Flipkart products, prices, discounts, ratings, reviews & specs with live preview[/dim]",
            box=box.DOUBLE,
            style="cyan"
        ))
        console.print("\n[bold yellow]► STEP 1: Search Target[/bold yellow]")
        console.print("  [1] Custom Keyword (e.g. 'laptops', 'shoes', 'iphone', 'smart watch')")
        console.print("  [2] Direct Flipkart URL (e.g. search or category URL copy-pasted from browser)")
    else:
        print("\n" + "=" * 60)
        print(" Flipkart Advanced Intelligence Scraper")
        print("=" * 60)
        print("\n--- STEP 1: Search Target ---")
        print("  1: Custom Keyword")
        print("  2: Direct Flipkart URL")

    choice = input("\nSelect option (1-2) [default: 1]: ").strip() or "1"

    keyword = ""
    base_url = ""

    if choice == "2":
        raw_input = input("\nEnter full Flipkart URL: ").strip()
        if raw_input.startswith(("http://", "https://")):
            base_url = raw_input
        elif "flipkart." in raw_input.lower():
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
        raw_kw = input("\nEnter search keyword (e.g. 'laptops', 'shoes', 'iphone'): ").strip()
        if raw_kw.startswith(("http://", "https://")):
            base_url = raw_kw
        elif "flipkart." in raw_kw.lower():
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
    safe_kw = re.sub(r'[^a-zA-Z0-9_\-]', '_', keyword if keyword else "flipkart_search").strip("_")
    default_name = f"flipkart_{safe_kw}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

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
        elif "flipkart." in base_url.lower():
            config["base_url"] = "https://" + base_url.lstrip("/")
        else:
            config["keyword"] = base_url
            config["base_url"] = ""
    elif keyword and (keyword.startswith(("http://", "https://")) or "flipkart." in keyword.lower()):
        config["base_url"] = keyword if keyword.startswith(("http://", "https://")) else "https://" + keyword.lstrip("/")
        config["keyword"] = ""
    return config


def build_flipkart_url(config, page_num=1):
    """Constructs the Flipkart search URL for a given page number"""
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
        return f"https://www.flipkart.com/search?q={encoded_kw}&page={page_num}"
    return f"https://www.flipkart.com/search?q={encoded_kw}"


def close_login_popup_if_present(page):
    """Closes Flipkart's optional guest login popup if it appears."""
    try:
        close_btn = page.locator("button:has-text('✕'), span[role='button']:has-text('✕'), button._2KpZ6l._2doB4z").first
        if close_btn.count() > 0 and close_btn.is_visible():
            close_btn.click(timeout=2000)
            page.wait_for_timeout(400)
    except Exception:
        pass


def clean_flipkart_url(raw_href):
    """Builds a clean canonical Flipkart product URL preserving ?pid= when present."""
    if not raw_href:
        return "N/A"
    u = raw_href.strip()
    if u.startswith("//"):
        u = "https:" + u
    elif u.startswith("/"):
        u = "https://www.flipkart.com" + u

    base = u.split("?")[0]
    pid_m = re.search(r'[?&]pid=([A-Z0-9]+)', u)
    if pid_m:
        return f"{base}?pid={pid_m.group(1)}"
    return base


def extract_items_from_page(page):
    """
    Scrolls smoothly and extracts structured Flipkart product cards across both
    list view (electronics/laptops) and grid view (fashion/shoes/home).
    """
    try:
        page.wait_for_selector("div[data-id], a[href*='/p/']", timeout=12000)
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
            const cards = Array.from(document.querySelectorAll('div[data-id]'));
            const out = [];
            const seen = new Set();

            for (const c of cards) {
                const pid = (c.getAttribute('data-id') || '').trim();
                const linkEl = c.querySelector('a[href*="/p/"]');
                if (!linkEl) continue;
                const href = linkEl.getAttribute('href') || '';
                const key = pid || href.split('?')[0];
                if (!key || seen.has(key)) continue;
                seen.add(key);

                const img = c.querySelector('img');
                const ratingNode = c.querySelector('[id*="productRating"], div[class*="XQDdHH"], span[id*="productRating"]');
                const lis = Array.from(c.querySelectorAll('ul li')).map(li => li.innerText.trim()).filter(Boolean);
                const priceNodes = Array.from(c.querySelectorAll('div, span'))
                    .filter(d => d.children.length === 0 && d.innerText && d.innerText.includes('₹'))
                    .map(d => d.innerText.trim());
                const discNodes = Array.from(c.querySelectorAll('div, span'))
                    .filter(d => d.children.length === 0 && d.innerText && /%\\s*off/i.test(d.innerText))
                    .map(d => d.innerText.trim());
                const anchorTitles = Array.from(c.querySelectorAll('a[title]'))
                    .map(a => (a.getAttribute('title') || '').trim())
                    .filter(Boolean);
                const lines = (c.innerText || '').split('\\n').map(x => x.trim()).filter(Boolean);

                out.push({
                    pid: pid,
                    href: href,
                    img: img ? (img.getAttribute('src') || img.getAttribute('data-src') || '') : '',
                    img_alt: img ? (img.getAttribute('alt') || '').trim() : '',
                    anchor_title: anchorTitles[0] || '',
                    rating_text: ratingNode ? ratingNode.innerText.trim() : '',
                    lis: lis,
                    price_nodes: priceNodes,
                    disc_nodes: discNodes,
                    lines: lines
                });
            }

            const nextEl = Array.from(document.querySelectorAll('a')).find(a => /^next$/i.test((a.innerText || '').trim()));
            return { cards: out, has_next: !!nextEl };
        }""")
    except Exception:
        return [], False

    raw_cards = payload.get("cards") or []
    has_next = bool(payload.get("has_next"))
    extracted = []

    price_re = re.compile(r'^₹[\d,]+$')
    offer_keywords = ("deal", "offer", "only ", "left", "exchange", "coming soon", "bank", "lowest", "saver", "best seller", "bestseller")

    for c in raw_cards:
        pid = c.get("pid") or ""
        url = clean_flipkart_url(c.get("href") or "")
        lines = c.get("lines") or []
        lis = c.get("lis") or []

        # Price & Original Price
        prices = [p for p in (c.get("price_nodes") or []) if price_re.match(p)]
        price = prices[0] if len(prices) >= 1 else "N/A"
        orig_price = prices[1] if len(prices) >= 2 else "N/A"
        discount = (c.get("disc_nodes") or ["N/A"])[0]

        # Rating, Ratings Count & Reviews Count
        rating = (c.get("rating_text") or "").strip() or "N/A"
        ratings_count = "0"
        reviews_count = "0"
        for ln in lines:
            if "ratings" in ln.lower() or "reviews" in ln.lower():
                clean_ln = ln
                if rating != "N/A" and clean_ln.startswith(rating):
                    clean_ln = clean_ln[len(rating):].strip()
                m_rat = re.search(r'([\d,]+)\s*Ratings?', clean_ln, re.IGNORECASE)
                m_rev = re.search(r'([\d,]+)\s*Reviews?', clean_ln, re.IGNORECASE)
                if m_rat:
                    ratings_count = m_rat.group(1)
                if m_rev:
                    reviews_count = m_rev.group(1)
                break

        # Title resolution (handles both List view and Grid view with Brand)
        title = (c.get("anchor_title") or "").strip()
        if not title:
            title = (c.get("img_alt") or "").strip()
        if not title:
            for ln in lines:
                low = ln.lower()
                if low in ("add to compare", "coming soon", "sponsored") or "₹" in ln or "ratings" in low or "% off" in low:
                    continue
                if len(ln) >= 6:
                    title = ln
                    break
        else:
            # In grid view (e.g. shoes), line[0] may be Brand like "U.S. POLO ASSN."
            if lines and lines[0] != title and len(lines[0]) <= 30 and "₹" not in lines[0] and lines[0].lower() not in ("add to compare", "coming soon", "sponsored"):
                if not title.lower().startswith(lines[0].lower()):
                    title = f"{lines[0]} {title}"

        if not title or len(title) < 3:
            continue

        # Offers / Badges
        badges = []
        for ln in lines:
            low = ln.lower()
            if ln == title or ln in lis or "₹" in ln or "ratings" in low or low == "add to compare":
                continue
            if any(k in low for k in offer_keywords) and ln not in badges:
                badges.append(ln)

        highlights = " | ".join(lis[:6]) if lis else "N/A"
        badges_str = " | ".join(badges[:4]) if badges else "None"
        img_url = (c.get("img") or "").strip() or "N/A"

        extracted.append({
            "pid": pid or url,
            "title": title,
            "price": price,
            "original_price": orig_price,
            "discount": discount,
            "rating": rating,
            "ratings_count": ratings_count,
            "reviews_count": reviews_count,
            "highlights": highlights,
            "badges": badges_str,
            "url": url,
            "image": img_url,
            "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        })

    return extracted, has_next


def display_items_terminal(items, page_num, total_scraped, config):
    """Prints scraped items and live progress in real-time to the terminal"""
    if HAS_RICH:
        table = Table(
            title=f"📦 Flipkart Live Scraped Products — Page {page_num} ({len(items)} new items)",
            box=box.MINIMAL_DOUBLE_HEAD,
            header_style="bold green"
        )
        table.add_column("#", style="dim", width=4)
        table.add_column("Product Title", style="cyan", max_width=38, no_wrap=True, overflow="ellipsis")
        table.add_column("Price", style="bold yellow", width=11, no_wrap=True)
        table.add_column("Original", style="dim", width=11, no_wrap=True)
        table.add_column("Disc.", style="red", width=8, no_wrap=True)
        table.add_column("Rating", style="bold green", width=6, no_wrap=True)
        table.add_column("Reviews", style="magenta", width=8, no_wrap=True)
        table.add_column("Product URL", style="dim underline", max_width=34, no_wrap=True, overflow="ellipsis")

        for idx, item in enumerate(items, 1):
            table.add_row(
                str(total_scraped - len(items) + idx),
                item["title"],
                item["price"],
                item["original_price"],
                item["discount"],
                item["rating"],
                item["reviews_count"],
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
            print(f"      Price: {item['price']} ({item['discount']}) | Rating: {item['rating']} ({item['reviews_count']} reviews)")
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
        "pid", "title", "price", "original_price", "discount",
        "rating", "ratings_count", "reviews_count", "highlights",
        "badges", "url", "image", "scraped_at"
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
            ws.title = "Flipkart Products"

            headers = [
                "Product ID", "Product Title", "Current Price", "Original Price", "Discount",
                "Rating", "Ratings Count", "Reviews Count", "Key Highlights",
                "Offers & Badges", "Product URL", "Image URL", "Scraped At"
            ]
            ws.append(headers)

            # Flipkart Blue (#2874F0)
            header_fill = PatternFill(start_color="2874F0", end_color="2874F0", fill_type="solid")
            header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
            for col_num in range(1, len(headers) + 1):
                cell = ws.cell(row=1, column=col_num)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")

            for item in data:
                ws.append([
                    item.get("pid", ""),
                    item.get("title", ""),
                    item.get("price", ""),
                    item.get("original_price", ""),
                    item.get("discount", ""),
                    item.get("rating", ""),
                    item.get("ratings_count", ""),
                    item.get("reviews_count", ""),
                    item.get("highlights", ""),
                    item.get("badges", ""),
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
    """Main execution flow for Flipkart Scraper"""
    if config is None:
        config = prompt_user_choice()

    normalize_target_config(config)
    base_filename = config["file_name"]
    all_scraped_items = []
    seen_pids = set()

    if HAS_RICH:
        console.print("\n[bold green]🚀 Launching Flipkart Scraper...[/bold green]")
        if config["is_continuous"]:
            console.print("[bold cyan]Mode: CONTINUOUS SCRAPING (Press Ctrl+C at any time to stop and save)[/bold cyan]")
        else:
            console.print(f"[bold cyan]Mode: FIXED PAGES (Target: {config['max_pages']} pages)[/bold cyan]")
        console.print(f"[bold white]Format: {config['export_format'].upper()} | Output File: {base_filename}[/bold white]\n")

    profile_dir = os.path.join(os.path.expanduser("~"), ".flipkart_scraper_session")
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
            page_num = 1
            consecutive_empty_pages = 0

            while page_num <= config["max_pages"]:
                url = build_flipkart_url(config, page_num=page_num)
                if HAS_RICH:
                    console.print(f"[bold blue]► Fetching Page {page_num}:[/bold blue] {url}")
                else:
                    print(f"► Fetching Page {page_num}: {url}")

                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=40000)
                    page.wait_for_timeout(3500)
                except Exception as e:
                    if HAS_RICH:
                        console.print(f"[yellow]⚠️ Page load warning: {e}[/yellow]")
                    else:
                        print(f"⚠️ Page load warning: {e}")

                close_login_popup_if_present(page)

                page_items, has_next = extract_items_from_page(page)

                new_items = []
                for it in page_items:
                    key = it.get("pid") or it.get("url")
                    if key in seen_pids:
                        continue
                    seen_pids.add(key)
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
                        console.print("[yellow]✔ Reached last available page on Flipkart.[/yellow]")
                    else:
                        print("✔ Reached last available page on Flipkart.")
                    break

                page_num += 1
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
    parser = argparse.ArgumentParser(description="Flipkart Advanced Scraper CLI")
    parser.add_argument("--keyword", "-k", help="Search keyword (e.g. 'laptops')")
    parser.add_argument("--pages", "-p", type=int, default=2, help="Number of pages to scrape")
    parser.add_argument("--format", "-f", choices=["all", "excel", "csv", "json"], default="all", help="Output file format")
    parser.add_argument("--output", "-o", help="Custom output filename base (without extension)")
    parser.add_argument("--url", "-u", help="Direct Flipkart search or category URL")

    args = parser.parse_args()

    if args.keyword or args.url:
        cfg = {
            "keyword": args.keyword or "",
            "base_url": args.url or "",
            "is_continuous": False,
            "max_pages": args.pages,
            "export_format": args.format,
            "file_name": args.output or f"flipkart_{(args.keyword or 'results').replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        }
        run_scraper(cfg)
    else:
        run_scraper()
