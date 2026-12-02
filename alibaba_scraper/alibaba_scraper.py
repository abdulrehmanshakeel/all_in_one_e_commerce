"""
======================================================================
 Alibaba Advanced Scraper CLI
 Supports:
   - Custom Keyword & Direct Alibaba Search URL
   - Page Limit OR Continuous Scraping Mode
   - Real-time Terminal Display (Rich Tables & Live Progress)
   - Multiple Export Formats (Excel, CSV, JSON, or All)
   - Incremental Auto-Save (Zero data lost on Ctrl+C)
   - Persistent Browser Session (Anti-Bot & Captcha Friendly)
   - Dynamic SPA Next-Button Pagination (Navigates seamlessly beyond page 15+)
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
    """Interactive CLI menu for Alibaba Scraper settings"""
    if HAS_RICH:
        console.print(Panel(
            "[bold cyan]Alibaba Advanced Intelligence Scraper[/bold cyan]\n"
            "[dim]Scrape real-time Alibaba product search data, prices, MOQ, and suppliers with live terminal preview[/dim]",
            box=box.DOUBLE,
            style="cyan"
        ))
        console.print("\n[bold yellow]► STEP 1: Search Target[/bold yellow]")
        console.print("  [1] Custom Keyword (e.g. 'smart watch', 'laptops', 'leather shoes', 'solar panel')")
        console.print("  [2] Direct Alibaba Search URL (e.g. copy-pasted from browser)")
    else:
        print("\n" + "="*60)
        print(" Alibaba Advanced Intelligence Scraper")
        print("="*60)
        print("\n--- STEP 1: Search Target ---")
        print("  1: Custom Keyword")
        print("  2: Direct Alibaba Search URL")

    choice = input("\nSelect option (1-2) [default: 1]: ").strip() or "1"

    keyword = ""
    base_url = ""

    if choice == "2":
        base_url = input("\nEnter full Alibaba Search URL: ").strip()
    else:
        keyword = input("\nEnter search keyword (e.g. 'laptops', 't-shirt', 'drone'): ").strip()
        if not keyword:
            keyword = "laptops"

    # --- Step 2: Scraping Mode ---
    if HAS_RICH:
        console.print("\n[bold yellow]► STEP 2: Scraping Mode[/bold yellow]")
        console.print("  [1] Specific number of pages (e.g. 5, 10, 20, 50)")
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
        pages_input = input("How many pages do you want to scrape? [default: 20]: ").strip() or "20"
        try:
            max_pages = max(1, int(pages_input))
        except ValueError:
            max_pages = 20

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
    safe_kw = re.sub(r'[^a-zA-Z0-9_\-]', '_', keyword if keyword else "alibaba_search").strip("_")
    default_name = f"alibaba_{safe_kw}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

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


def build_initial_url(config):
    """Constructs the initial search URL for page 1"""
    if config.get("base_url"):
        return config["base_url"]

    encoded_keyword = urllib.parse.quote_plus(config["keyword"])
    return f"https://www.alibaba.com/trade/search?tab=all&searchText={encoded_keyword}"


def extract_items_from_page(page):
    """
    Extracts product records from current Alibaba search page.
    Scrolls down smoothly to trigger lazy-loaded cards, images, and prices.
    """
    # Scroll down smoothly to load all lazy elements
    try:
        page.evaluate("window.scrollTo(0, document.body.scrollHeight / 3);")
        page.wait_for_timeout(800)
        page.evaluate("window.scrollTo(0, (document.body.scrollHeight / 3) * 2);")
        page.wait_for_timeout(800)
        page.evaluate("window.scrollTo(0, document.body.scrollHeight);")
        page.wait_for_timeout(1200)
    except Exception:
        pass

    html = page.content()
    soup = BeautifulSoup(html, "html.parser")

    # Candidate card selectors across Alibaba layout revisions
    card_selectors = [
        ".search-card-e-wrapper",
        "div[data-content='ab-card']",
        "div[class*='search-card']",
        ".app-organic-search__list > div",
        ".fy23-search-card",
        "div[class*='organic-offer-card']",
        "div[class*='product-card']"
    ]

    cards = []
    for sel in card_selectors:
        found = soup.select(sel)
        if len(found) >= 3:
            cards = found
            break

    if not cards:
        cards = soup.find_all(lambda tag: tag.name == "div" and any(
            c in tag.get("class", []) for c in ["card-info", "list-no-v2-item", "search-card-e-wrapper"]
        ))

    extracted = []
    seen_urls = set()

    for c in cards:
        # 1. Title
        title_el = (
            c.select_one(".search-card-e-title") or
            c.select_one("h2") or
            c.select_one("a[class*='title']") or
            c.select_one("[class*='search-card-title']") or
            c.select_one("[class*='subject']")
        )
        title = title_el.get_text(" ", strip=True) if title_el else ""
        if not title or len(title) < 4:
            continue

        # 2. URL
        link_el = (
            c.select_one("a.search-card-e-slider__link") or
            c.select_one("h2 a") or
            c.select_one("a[href*='/product-detail/']") or
            c.select_one("a[href*='/p-detail/']") or
            c.select_one("a[href*='alibaba.com']") or
            (title_el if title_el and title_el.name == "a" else None)
        )
        url = "N/A"
        if link_el and link_el.get("href"):
            raw_url = link_el["href"]
            if raw_url.startswith("//"):
                raw_url = "https:" + raw_url
            elif raw_url.startswith("/"):
                raw_url = "https://www.alibaba.com" + raw_url
            url = raw_url.split("?")[0] if "?" in raw_url else raw_url

        if url in seen_urls and url != "N/A":
            continue
        if url != "N/A":
            seen_urls.add(url)

        # 3. Price
        price_el = (
            c.select_one(".search-card-e-price-main") or
            c.select_one("div[class*='price-main']") or
            c.select_one("div[class*='price']") or
            c.select_one("[class*='elements-title-normal__price']") or
            c.select_one("span[class*='price']")
        )
        price = price_el.get_text(" ", strip=True) if price_el else "Contact Supplier"
        price = re.sub(r'\s+', ' ', price).strip()

        # 4. Minimum Order Quantity (MOQ)
        moq_el = (
            c.select_one(".search-card-e-moq") or
            c.select_one("div[class*='moq']") or
            c.select_one("[class*='min-order']") or
            c.select_one("[class*='element-moq']") or
            c.select_one("span[class*='moq']")
        )
        moq = moq_el.get_text(" ", strip=True) if moq_el else "N/A"
        moq = re.sub(r'\s+', ' ', moq).strip()

        # 5. Supplier / Company Name
        company_el = (
            c.select_one(".search-card-e-company") or
            c.select_one("div[class*='company'] a") or
            c.select_one("a[class*='company-name']") or
            c.select_one("[class*='supplier-name']") or
            c.select_one("[class*='company-name']")
        )
        company = company_el.get_text(" ", strip=True) if company_el else "N/A"
        company = re.sub(r'\s+', ' ', company).strip()

        # 6. Supplier Badges / Years / Country
        years_el = c.select_one("[class*='supplier-year'], [class*='year']")
        years = years_el.get_text(" ", strip=True) if years_el else ""

        country_el = c.select_one("[class*='country'], [class*='supplier-country']")
        country = country_el.get_text(" ", strip=True) if country_el else ""

        verified = "Yes" if c.select_one("[class*='verified'], [class*='Verified']") else "No"
        trade_assurance = "Yes" if c.select_one("[class*='trade-assurance'], [class*='ta-icon']") else "No"

        # 7. Rating & Reviews
        rating_el = c.select_one("[class*='review-score'], [class*='rating'], [class*='score']")
        rating = rating_el.get_text(" ", strip=True) if rating_el else "N/A"

        # 8. Image URL
        img_el = (
            c.select_one("img.search-card-e-slider__img") or
            c.select_one("img[class*='image']") or
            c.select_one("img")
        )
        img_url = "N/A"
        if img_el:
            raw_img = img_el.get("src") or img_el.get("data-src") or img_el.get("srcset") or ""
            if raw_img.startswith("//"):
                raw_img = "https:" + raw_img
            img_url = raw_img.split("?")[0] if "?" in raw_img else raw_img

        extracted.append({
            "title": title,
            "price": price,
            "moq": moq,
            "supplier": company,
            "years": years if years else "N/A",
            "country": country if country else "N/A",
            "verified": verified,
            "trade_assurance": trade_assurance,
            "rating": rating,
            "url": url,
            "image": img_url,
            "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })

    # Check for next page indicator
    has_next_page = False
    next_btn_el = soup.select_one(".searchx-pagination .pagination-item.next, [class*='pagination'] .next")
    if next_btn_el:
        classes = next_btn_el.get("class", [])
        aria_disabled = next_btn_el.get("aria-disabled", "false")
        if "disabled" not in classes and aria_disabled != "true":
            has_next_page = True
    else:
        has_next_page = len(extracted) > 0

    return extracted, has_next_page


def display_items_terminal(items, page_num, total_scraped, config):
    """Prints scraped items and live progress in real-time to the terminal"""
    if HAS_RICH:
        table = Table(
            title=f"📦 Alibaba Live Scraped Items — Page {page_num} ({len(items)} items on page)",
            box=box.MINIMAL_DOUBLE_HEAD,
            header_style="bold green"
        )
        table.add_column("#", style="dim", width=4)
        table.add_column("Product Title", style="cyan", max_width=40, overflow="ellipsis")
        table.add_column("Price Range / Unit", style="bold yellow", width=22)
        table.add_column("MOQ", style="bold magenta", width=18)
        table.add_column("Supplier", style="blue", max_width=25, overflow="ellipsis")
        table.add_column("Verified", style="green", width=10)
        table.add_column("Product URL", style="dim underline", max_width=35, overflow="ellipsis")

        for idx, item in enumerate(items, 1):
            table.add_row(
                str(total_scraped - len(items) + idx),
                item["title"],
                item["price"],
                item["moq"],
                item["supplier"],
                item["verified"],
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
            print(f"      Price: {item['price']} | MOQ: {item['moq']} | Supplier: {item['supplier']}")
            print(f"      Verified: {item['verified']} | URL: {item['url']}")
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
        "title", "price", "moq", "supplier", "years", "country",
        "verified", "trade_assurance", "rating", "url", "image", "scraped_at"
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
            ws.title = "Alibaba Products"

            headers = [
                "Product Title", "Price / Range", "MOQ", "Supplier Name",
                "Years", "Country", "Verified", "Trade Assurance",
                "Rating", "Product URL", "Image URL", "Scraped At"
            ]
            ws.append(headers)

            # Styling header
            header_fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid")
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
                    item.get("moq", ""),
                    item.get("supplier", ""),
                    item.get("years", ""),
                    item.get("country", ""),
                    item.get("verified", ""),
                    item.get("trade_assurance", ""),
                    item.get("rating", ""),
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
    """Main execution flow for Alibaba Scraper with SPA Dynamic Pagination"""
    if config is None:
        config = prompt_user_choice()

    base_filename = config["file_name"]
    all_scraped_items = []
    seen_urls = set()

    if HAS_RICH:
        console.print(f"\n[bold green]🚀 Launching Alibaba Scraper...[/bold green]")
        if config["is_continuous"]:
            console.print("[bold cyan]Mode: CONTINUOUS SCRAPING (Press Ctrl+C at any time to stop and save)[/bold cyan]")
        else:
            console.print(f"[bold cyan]Mode: FIXED PAGES (Target: {config['max_pages']} pages)[/bold cyan]")
        console.print(f"[bold white]Format: {config['export_format'].upper()} | Output File: {base_filename}[/bold white]\n")

    profile_dir = os.path.join(os.path.expanduser("~"), ".alibaba_scraper_session")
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
            initial_url = build_initial_url(config)
            if HAS_RICH:
                console.print(f"[bold blue]► Loading Search Page 1:[/bold blue] {initial_url}")
            else:
                print(f"► Loading Search Page 1: {initial_url}")

            try:
                page.goto(initial_url, wait_until="domcontentloaded", timeout=40000)
                page.wait_for_timeout(3000)
            except Exception as e:
                if HAS_RICH:
                    console.print(f"[yellow]⚠️ Page load warning: {e}[/yellow]")
                else:
                    print(f"⚠️ Page load warning: {e}")

            page_num = 1
            consecutive_empty_pages = 0

            while page_num <= config["max_pages"]:
                # Check for verification challenge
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

                if "CAPTCHA" in title_check or "punish" in content_check or "sufei" in content_check:
                    msg = "⚠️ CAPTCHA / Slider Verification detected! Please complete verification in the opened Chrome window..."
                    if HAS_RICH:
                        console.print(f"[bold red]{msg}[/bold red]")
                    else:
                        print(f"\n{msg}\n")

                    for _ in range(90):
                        time.sleep(2)
                        try:
                            t = page.title()
                            c = page.content()
                            if "CAPTCHA" not in t and "punish" not in c:
                                if HAS_RICH:
                                    console.print("[bold green]✔ Verification completed! Continuing scraping...[/bold green]")
                                else:
                                    print("✔ Verification completed! Continuing scraping...")
                                time.sleep(2)
                                break
                        except Exception:
                            # Page is actively navigating/reloading
                            continue

                # Extract items from current page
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

                if page_num >= config["max_pages"]:
                    break

                # --- Dynamic SPA Pagination to Next Page ---
                if HAS_RICH:
                    console.print(f"[cyan]⏳ Navigating to Page {page_num + 1} via Next button...[/cyan]")
                else:
                    print(f"⏳ Navigating to Page {page_num + 1} via Next button...")

                # Scroll down to reveal pagination controls
                page.evaluate("window.scrollTo(0, document.body.scrollHeight);")
                page.wait_for_timeout(1500)

                # Locate Next button in Alibaba's searchx-pagination
                next_btn = page.locator(
                    ".searchx-pagination .pagination-item.next:not(.disabled), "
                    "[class*='pagination'] .next:not(.disabled), "
                    "[data-params*='floorName=next']:not([aria-disabled='true'])"
                ).first

                clicked = False
                if next_btn.count() > 0:
                    try:
                        next_btn.scroll_into_view_if_needed()
                        next_btn.click(timeout=5000)
                        clicked = True
                        # Wait for new page content to load
                        page.wait_for_timeout(3500)
                        # Scroll to top smoothly
                        page.evaluate("window.scrollTo(0, 0);")
                        page.wait_for_timeout(1000)
                    except Exception as click_err:
                        clicked = False

                if not clicked:
                    # Check if Next button is disabled (truly last page)
                    disabled_next = page.locator(".searchx-pagination .pagination-item.next.disabled, [data-params*='floorName=next'][aria-disabled='true']").first
                    if disabled_next.count() > 0:
                        if HAS_RICH:
                            console.print("[yellow]✔ Reached the final available page on Alibaba.[/yellow]")
                        else:
                            print("✔ Reached the final available page on Alibaba.")
                        break

                    # Fallback to direct page URL
                    fallback_url = f"https://www.alibaba.com/trade/search?tab=all&searchText={urllib.parse.quote_plus(config.get('keyword', ''))}&page={page_num + 1}"
                    if HAS_RICH:
                        console.print(f"[dim]Next button not clickable directly; fallback to: {fallback_url}[/dim]")
                    try:
                        page.goto(fallback_url, wait_until="domcontentloaded", timeout=35000)
                        page.wait_for_timeout(3000)
                    except Exception:
                        pass

                page_num += 1
                sleep_delay = random.uniform(2.0, 3.5)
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
    parser = argparse.ArgumentParser(description="Alibaba Advanced Scraper CLI")
    parser.add_argument("--keyword", "-k", help="Search keyword (e.g. laptops)")
    parser.add_argument("--pages", "-p", type=int, default=20, help="Number of pages to scrape")
    parser.add_argument("--format", "-f", choices=["all", "excel", "csv", "json"], default="all", help="Output file format")
    parser.add_argument("--output", "-o", help="Custom output filename base (without extension)")
    parser.add_argument("--url", "-u", help="Direct Alibaba search URL")

    args = parser.parse_args()

    if args.keyword or args.url:
        cfg = {
            "keyword": args.keyword or "",
            "base_url": args.url or "",
            "is_continuous": False,
            "max_pages": args.pages,
            "export_format": args.format,
            "file_name": args.output or f"alibaba_{(args.keyword or 'results').replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        }
        run_scraper(cfg)
    else:
        run_scraper()
