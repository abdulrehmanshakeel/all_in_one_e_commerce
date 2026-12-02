"""
======================================================================
 Etsy Advanced Scraper CLI
 Supports:
   - Custom Keyword & Direct Etsy Search URL
   - Page Limit OR Continuous Scraping Mode
   - Real-time Terminal Display (Rich Tables & Live Progress)
   - Multiple Export Formats (Excel, CSV, JSON, or All)
   - Incremental Auto-Save (Zero data lost on Ctrl+C)
   - Persistent Browser Session (DataDome & Anti-Bot Resilient)
   - Hybrid Pagination (Dynamic Next-Button + URL Fallback)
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
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright


def prompt_user_choice():
    """Interactive CLI menu for Etsy Scraper settings"""
    if HAS_RICH:
        console.print(Panel(
            "[bold cyan]Etsy Advanced Intelligence Scraper[/bold cyan]\n"
            "[dim]Scrape real-time Etsy handmade & vintage products, prices, sellers, and ratings with live terminal preview[/dim]",
            box=box.DOUBLE,
            style="cyan"
        ))
        console.print("\n[bold yellow]► STEP 1: Search Target[/bold yellow]")
        console.print("  [1] Custom Keyword (e.g. 'leather wallet', 'vintage jacket', 'handmade candle', 'wooden desk')")
        console.print("  [2] Direct Etsy Search URL (e.g. copy-pasted from browser)")
    else:
        print("\n" + "="*60)
        print(" Etsy Advanced Intelligence Scraper")
        print("="*60)
        print("\n--- STEP 1: Search Target ---")
        print("  1: Custom Keyword")
        print("  2: Direct Etsy Search URL")

    choice = input("\nSelect option (1-2) [default: 1]: ").strip() or "1"

    keyword = ""
    base_url = ""

    if choice == "2":
        base_url = input("\nEnter full Etsy Search URL: ").strip()
    else:
        keyword = input("\nEnter search keyword (e.g. 'leather wallet', 'handmade jewelry'): ").strip()
        if not keyword:
            keyword = "leather wallet"

    # --- Step 2: Scraping Mode ---
    if HAS_RICH:
        console.print("\n[bold yellow]► STEP 2: Scraping Mode[/bold yellow]")
        console.print("  [1] Specific number of pages (e.g. 1, 2, 5, 10)")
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
    safe_kw = re.sub(r'[^a-zA-Z0-9_\-]', '_', keyword if keyword else "etsy_search").strip("_")
    default_name = f"etsy_{safe_kw}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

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
        "file_name": final_filename
    }


def build_etsy_url(config, page_num=1):
    """Constructs the search URL for Etsy"""
    if config.get("base_url"):
        u = config["base_url"]
        if "page=" in u:
            return re.sub(r'page=\d+', f'page={page_num}', u)
        delimiter = '&' if '?' in u else '?'
        return f"{u}{delimiter}ref=pagination&page={page_num}"

    encoded_keyword = urllib.parse.quote_plus(config["keyword"])
    if page_num > 1:
        return f"https://www.etsy.com/search?q={encoded_keyword}&ref=pagination&page={page_num}"
    return f"https://www.etsy.com/search?q={encoded_keyword}"


def extract_items_from_page(page):
    """
    Extracts product listings from current Etsy search results page.
    Combines BeautifulSoup DOM inspection with JSON-LD schema parsing.
    """
    # Smooth scrolling to load lazy images, badges, and pricing
    try:
        page.evaluate("window.scrollTo(0, document.body.scrollHeight / 3);")
        page.wait_for_timeout(700)
        page.evaluate("window.scrollTo(0, (document.body.scrollHeight / 3) * 2);")
        page.wait_for_timeout(700)
        page.evaluate("window.scrollTo(0, document.body.scrollHeight);")
        page.wait_for_timeout(1200)
    except Exception:
        pass

    try:
        html = page.content()
    except Exception:
        time.sleep(2)
        try:
            html = page.content()
        except Exception:
            html = ""
    soup = BeautifulSoup(html, "html.parser")

    # Candidate listing card selectors
    card_selectors = [
        "div.wt-listing-card",
        "div.v2-listing-card",
        "div[data-component='listing-card']",
        "div[data-palette-listing-id]",
        "li.wt-list-unstyled",
        "[data-search-results-container] li"
    ]

    cards = []
    for sel in card_selectors:
        found = soup.select(sel)
        if len(found) >= 5:
            cards = found
            break

    if not cards:
        # Fallback to general listing matching
        cards = soup.find_all(lambda tag: tag.name in ["div", "li"] and any(
            c in tag.get("class", []) for c in ["wt-listing-card", "v2-listing-card", "listing-card", "js-merch-stash-check-listing"]
        ))

    extracted = []
    seen_urls = set()

    for c in cards:
        # 1. Product Link
        link_el = (
            c.select_one("a.listing-link") or
            c.select_one("a[href*='/listing/']") or
            c.select_one("a[data-listing-id]")
        )
        url = "N/A"
        if link_el and link_el.get("href"):
            raw_url = link_el["href"]
            if raw_url.startswith("/"):
                raw_url = "https://www.etsy.com" + raw_url
            url = raw_url.split("?")[0] if "?" in raw_url else raw_url

        if url in seen_urls and url != "N/A":
            continue

        # 2. Title
        title_el = (
            c.select_one("h2") or
            c.select_one("h3") or
            c.select_one(".v2-listing-card__title") or
            c.select_one("[class*='listing-card__title']") or
            c.select_one("a.listing-link")
        )
        title = title_el.get_text(" ", strip=True) if title_el else ""
        if not title or len(title) < 3 or "Shop on Etsy" in title:
            continue

        if url != "N/A":
            seen_urls.add(url)

        # 3. Price & Currency
        price_val_el = c.select_one(".currency-value, [class*='currency-value']")
        price_sym_el = c.select_one(".currency-symbol, [class*='currency-symbol']")
        raw_price_el = c.select_one("p.wt-text-title-01, span.wt-text-title-01, [class*='n-e5']")

        price = "N/A"
        if price_val_el:
            sym = price_sym_el.get_text(strip=True) if price_sym_el else "$"
            val = price_val_el.get_text(strip=True)
            price = f"{sym}{val}"
        elif raw_price_el:
            price = raw_price_el.get_text(" ", strip=True)
            price = re.sub(r'\s+', ' ', price).strip()

        # 4. Original Price (if discounted)
        orig_el = c.select_one(".wt-text-strikethrough, [class*='strike'], del")
        original_price = orig_el.get_text(strip=True) if orig_el else "N/A"

        # 5. Shop / Seller Name
        shop_el = (
            c.select_one("p.wt-text-caption") or
            c.select_one("span.shop-name") or
            c.select_one("[class*='shop-name']") or
            c.select_one("span[class*='wt-text-caption']") or
            c.select_one("p[class*='seller']")
        )
        shop_name = "N/A"
        if shop_el:
            s_text = shop_el.get_text(" ", strip=True)
            # Remove "Ad by" or extra labels
            s_text = re.sub(r'Ad by\s*', '', s_text, flags=re.IGNORECASE).strip()
            shop_name = s_text if s_text else "N/A"

        # 6. Rating & Reviews
        rating_el = c.select_one("[class*='rating'], input[name='rating'], [class*='stars']")
        review_count_el = c.select_one("span.wt-text-body-smaller, [class*='review-count']")

        rating = "N/A"
        if rating_el:
            if rating_el.name == "input" and rating_el.get("value"):
                rating = rating_el["value"]
            else:
                r_txt = rating_el.get_text(strip=True)
                m = re.search(r'([\d\.]+)', r_txt)
                rating = m.group(1) if m else "N/A"

        reviews = ""
        if review_count_el:
            rc = review_count_el.get_text(strip=True)
            if rc and "(" in rc or rc.isdigit():
                reviews = f" {rc}"

        rating_display = f"{rating}{reviews}" if rating != "N/A" else "N/A"

        # 7. Badges (Bestseller, Star Seller, Free Shipping, Sale)
        badges = []
        badge_els = c.select("span.wt-badge, [class*='badge'], span[class*='wt-text-caption--bold']")
        for b in badge_els:
            btxt = b.get_text(strip=True)
            if any(w in btxt.lower() for w in ["bestseller", "star seller", "free shipping", "popular", "sale", "etsy's pick"]):
                if btxt not in badges:
                    badges.append(btxt)

        badge_str = " | ".join(badges) if badges else "None"

        # 8. Thumbnail Image URL
        img_el = (
            c.select_one("img.wt-width-full") or
            c.select_one("img[class*='listing']") or
            c.select_one("img")
        )
        img_url = "N/A"
        if img_el:
            raw_img = img_el.get("src") or img_el.get("data-src") or ""
            if raw_img.startswith("//"):
                raw_img = "https:" + raw_img
            img_url = raw_img.split("?")[0] if "?" in raw_img else raw_img

        extracted.append({
            "title": title,
            "price": price,
            "original_price": original_price,
            "shop_name": shop_name,
            "rating": rating_display,
            "badges": badge_str,
            "url": url,
            "image": img_url,
            "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })

    # Check for next page
    next_btn = soup.select_one("a[data-direction='next'], nav.wt-pagination a[aria-label*='next'], a.wt-pagination__btn--next")
    has_next_page = bool(next_btn) or len(extracted) > 0

    return extracted, has_next_page


def display_items_terminal(items, page_num, total_scraped, config):
    """Prints scraped items and live progress in real-time to the terminal"""
    if HAS_RICH:
        table = Table(
            title=f"📦 Etsy Live Scraped Items — Page {page_num} ({len(items)} items on page)",
            box=box.MINIMAL_DOUBLE_HEAD,
            header_style="bold green"
        )
        table.add_column("#", style="dim", width=4)
        table.add_column("Product Title", style="cyan", max_width=38, overflow="ellipsis")
        table.add_column("Price", style="bold yellow", width=14)
        table.add_column("Shop Name", style="magenta", max_width=22, overflow="ellipsis")
        table.add_column("Rating", style="bold green", width=14)
        table.add_column("Badges", style="blue", max_width=20, overflow="ellipsis")
        table.add_column("Product URL", style="dim underline", max_width=32, overflow="ellipsis")

        for idx, item in enumerate(items, 1):
            table.add_row(
                str(total_scraped - len(items) + idx),
                item["title"],
                item["price"],
                item["shop_name"],
                item["rating"],
                item["badges"],
                item["url"]
            )
        console.print(table)

        # Live Progress Panel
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
        print(f"\n{'='*75}")
        print(f"--- Page {page_num}: Found {len(items)} items ---")
        print(f"{'='*75}")
        for idx, item in enumerate(items, 1):
            item_num = total_scraped - len(items) + idx
            print(f"[{item_num:3d}] {item['title'][:65]}")
            print(f"      Price: {item['price']} | Shop: {item['shop_name']} | Rating: {item['rating']}")
            print(f"      Badges: {item['badges']} | URL: {item['url']}")
            print("-" * 55)

        print(f"\n📊 LIVE PROGRESS (Page {page_num})")
        print(f"  • Total Scraped So Far: {total_scraped:,} items")
        if not config["is_continuous"]:
            print(f"  • Pages Progress:       {page_num} of {config['max_pages']}")
        else:
            print(f"  • Scraping Mode:        Continuous Scraping")
        print(f"{'='*75}\n")


def save_data(data, format_type, base_filename):
    """Saves accumulated data into requested formats (Excel, CSV, JSON, or All)"""
    if not data:
        return []

    saved_files = []
    keys = [
        "title", "price", "original_price", "shop_name", "rating",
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
            ws.title = "Etsy Listings"

            headers = [
                "Product Title", "Current Price", "Original Price", "Shop Name",
                "Rating & Reviews", "Badges", "Product URL", "Image URL", "Scraped At"
            ]
            ws.append(headers)

            # Styling header
            header_fill = PatternFill(start_color="D35400", end_color="D35400", fill_type="solid")  # Etsy Orange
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
                    item.get("shop_name", ""),
                    item.get("rating", ""),
                    item.get("badges", ""),
                    item.get("url", ""),
                    item.get("image", ""),
                    item.get("scraped_at", "")
                ])

            # Adjust column widths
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
    """Main execution flow for Etsy Scraper"""
    if config is None:
        config = prompt_user_choice()

    base_filename = config["file_name"]
    all_scraped_items = []
    seen_urls = set()

    if HAS_RICH:
        console.print(f"\n[bold green]🚀 Launching Etsy Scraper...[/bold green]")
        if config["is_continuous"]:
            console.print("[bold cyan]Mode: CONTINUOUS SCRAPING (Press Ctrl+C at any time to stop and save)[/bold cyan]")
        else:
            console.print(f"[bold cyan]Mode: FIXED PAGES (Target: {config['max_pages']} pages)[/bold cyan]")
        console.print(f"[bold white]Format: {config['export_format'].upper()} | Output File: {base_filename}[/bold white]\n")

    profile_dir = os.path.join(os.path.expanduser("~"), ".etsy_scraper_session")
    os.makedirs(profile_dir, exist_ok=True)

    with sync_playwright() as p:
        browser_args = [
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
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

        page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            window.navigator.chrome = { runtime: {} };
        """)

        try:
            page_num = 1
            consecutive_empty_pages = 0

            while page_num <= config["max_pages"]:
                url = build_etsy_url(config, page_num)
                if HAS_RICH:
                    console.print(f"[bold blue]► Fetching Page {page_num}:[/bold blue] {url}")
                else:
                    print(f"► Fetching Page {page_num}: {url}")

                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=40000)
                    page.wait_for_timeout(3000)
                except Exception as e:
                    if HAS_RICH:
                        console.print(f"[yellow]⚠️ Page load warning: {e}[/yellow]")
                    else:
                        print(f"⚠️ Page load warning: {e}")

                # Check for DataDome / Captcha verification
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
                        pass

                is_blocked = (
                    "captcha-delivery" in content_check or
                    "datadome" in content_check.lower() or
                    title_check.strip().lower() == "etsy.com" or
                    "human" in title_check.lower() or
                    "robot" in title_check.lower()
                )

                if is_blocked:
                    msg = "⚠️ DataDome / Slider Verification detected! Please complete verification in the opened Chrome window..."
                    if HAS_RICH:
                        console.print(f"[bold red]{msg}[/bold red]")
                    else:
                        print(f"\n{msg}\n")

                    # Wait for user to verify in the browser window
                    for attempt in range(90):
                        time.sleep(2)
                        try:
                            t = page.title()
                            c = page.content()
                            if "captcha-delivery" not in c and "datadome" not in c.lower() and t.strip().lower() != "etsy.com":
                                if HAS_RICH:
                                    console.print("[bold green]✔ Verification completed! Continuing scraping...[/bold green]")
                                else:
                                    print("✔ Verification completed! Continuing scraping...")
                                time.sleep(2)
                                break
                        except Exception:
                            # Page is actively navigating/reloading after verification slider is solved
                            continue

                # Extract items
                page_items, has_next = extract_items_from_page(page)

                # Filter duplicates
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

                    # Real-time Terminal Display
                    display_items_terminal(
                        items=new_items,
                        page_num=page_num,
                        total_scraped=len(all_scraped_items),
                        config=config
                    )

                    # Incremental auto-save (Excel, CSV, JSON)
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

                if not has_next and page_num > 1:
                    if HAS_RICH:
                        console.print("[yellow]Reached last available page on Etsy.[/yellow]")
                    else:
                        print("Reached last available page on Etsy.")
                    break

                page_num += 1
                sleep_delay = random.uniform(2.5, 4.0)
                time.sleep(sleep_delay)

        except KeyboardInterrupt:
            if HAS_RICH:
                console.print("\n[bold yellow]⚠️ Scraper stopped by user (Ctrl+C). Saving all scraped data...[/bold yellow]")
            else:
                print("\n⚠️ Scraper stopped by user (Ctrl+C). Saving all scraped data...")

        finally:
            context.close()

    # Final summary & file output report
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
        print("\n" + "="*60)
        print("🎉 Scraping Complete!")
        print(f"Total Items Scraped: {len(all_scraped_items):,}")
        print("Saved Files:")
        for sf in saved:
            print(f"  • {sf}")
        print("="*60 + "\n")

    return all_scraped_items, saved


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Etsy Advanced Scraper CLI")
    parser.add_argument("--keyword", "-k", help="Search keyword (e.g. 'leather wallet')")
    parser.add_argument("--pages", "-p", type=int, default=2, help="Number of pages to scrape")
    parser.add_argument("--format", "-f", choices=["all", "excel", "csv", "json"], default="all", help="Output file format")
    parser.add_argument("--output", "-o", help="Custom output filename base (without extension)")
    parser.add_argument("--url", "-u", help="Direct Etsy search URL")

    args = parser.parse_args()

    if args.keyword or args.url:
        cfg = {
            "keyword": args.keyword or "",
            "base_url": args.url or "",
            "is_continuous": False,
            "max_pages": args.pages,
            "export_format": args.format,
            "file_name": args.output or f"etsy_{(args.keyword or 'results').replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        }
        run_scraper(cfg)
    else:
        run_scraper()
