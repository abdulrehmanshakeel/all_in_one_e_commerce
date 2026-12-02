"""
======================================================================
 Walmart Marketplace Advanced Scraper CLI
 Supports:
   - Custom Keyword & Direct Walmart Search URL
   - All Sellers (Walmart + 3rd-Party Marketplace) OR Marketplace-Only Filter
   - Page Limit OR Continuous Scraping Mode
   - Real-time Terminal Display (Rich Tables & Live Progress)
   - Multiple Export Formats (Excel, CSV, JSON, or All)
   - Incremental Auto-Save (Zero data lost on Ctrl+C)
   - __NEXT_DATA__ Structured JSON + DOM Fallback Extraction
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
    """Interactive CLI menu for Walmart Marketplace Scraper settings"""
    if HAS_RICH:
        console.print(Panel(
            "[bold cyan]Walmart Marketplace Advanced Intelligence Scraper[/bold cyan]\n"
            "[dim]Scrape real-time Walmart & Marketplace products, prices, ratings, reviews, sellers, and links[/dim]",
            box=box.DOUBLE,
            style="cyan"
        ))
        console.print("\n[bold yellow]► STEP 1: Search Target[/bold yellow]")
        console.print("  [1] Custom Keyword (e.g. 'laptops', 'smart watch', 'coffee maker', 'shoes')")
        console.print("  [2] Direct Walmart Search URL (e.g. copy-pasted from browser)")
    else:
        print("\n" + "=" * 60)
        print(" Walmart Marketplace Advanced Intelligence Scraper")
        print("=" * 60)
        print("\n--- STEP 1: Search Target ---")
        print("  1: Custom Keyword")
        print("  2: Direct Walmart Search URL")

    choice = input("\nSelect option (1-2) [default: 1]: ").strip() or "1"

    keyword = ""
    base_url = ""

    if choice == "2":
        raw_input = input("\nEnter full Walmart Search URL: ").strip()
        if raw_input.startswith(("http://", "https://")):
            base_url = raw_input
        elif "walmart.com" in raw_input.lower():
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
        elif "walmart.com" in raw_kw.lower():
            base_url = "https://" + raw_kw.lstrip("/")
        else:
            keyword = raw_kw or "laptops"

    # --- Step 1B: Seller Scope ---
    if HAS_RICH:
        console.print("\n[bold yellow]► STEP 2: Seller Scope[/bold yellow]")
        console.print("  [1] All Results (Walmart.com + 3rd-Party Marketplace Sellers) [Recommended]")
        console.print("  [2] 3rd-Party Marketplace Sellers Only (Excludes Walmart.com direct)")
    else:
        print("\n--- STEP 2: Seller Scope ---")
        print("  1: All Results (Walmart.com + Marketplace Sellers)")
        print("  2: 3rd-Party Marketplace Sellers Only")

    seller_choice = input("\nSelect seller scope (1-2) [default: 1]: ").strip() or "1"
    marketplace_only = (seller_choice == "2")

    # --- Step 3: Scraping Mode ---
    if HAS_RICH:
        console.print("\n[bold yellow]► STEP 3: Scraping Mode[/bold yellow]")
        console.print("  [1] Specific number of pages (e.g. 2, 5, 10)")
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
    safe_kw = re.sub(r'[^a-zA-Z0-9_\-]', '_', keyword if keyword else "walmart_search").strip("_")
    default_name = f"walmart_{safe_kw}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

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
        "marketplace_only": marketplace_only,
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
        elif "walmart.com" in base_url.lower():
            config["base_url"] = "https://" + base_url.lstrip("/")
        else:
            config["keyword"] = base_url
            config["base_url"] = ""
    elif keyword and (keyword.startswith(("http://", "https://")) or "walmart.com" in keyword.lower()):
        config["base_url"] = keyword if keyword.startswith(("http://", "https://")) else "https://" + keyword.lstrip("/")
        config["keyword"] = ""
    return config


def build_walmart_url(config, page_num=1):
    """Constructs the Walmart search URL for a given page number"""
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
        return f"https://www.walmart.com/search?q={encoded_kw}&page={page_num}"
    return f"https://www.walmart.com/search?q={encoded_kw}"


def format_walmart_price(val, currency="USD"):
    """Formats numeric or string price cleanly"""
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


def extract_badges_text(item):
    """Extracts human-readable shipping, fulfillment, and promo badges from a Walmart item dict"""
    texts = []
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


def parse_next_data_item(item):
    """Parses a single product record from Walmart __NEXT_DATA__ searchResult.itemStacks"""
    if not isinstance(item, dict):
        return None
    title = (item.get("name") or "").strip()
    canonical = (item.get("canonicalUrl") or "").strip()
    if not title or not canonical:
        return None

    item_id = str(item.get("usItemId") or item.get("id") or "")
    url = f"https://www.walmart.com{canonical.split('?')[0]}" if canonical.startswith("/") else canonical.split("?")[0]

    # Price extraction from priceInfo.priceDetails.priceLines + fallback to item.price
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

    # Seller / Marketplace details
    seller_name = (item.get("sellerName") or "").strip() or "Walmart.com"
    is_marketplace = "Yes" if seller_name.lower() != "walmart.com" else "No"

    # Rating & reviews
    avg_rating = item.get("averageRating")
    rating = f"{avg_rating}" if avg_rating is not None else "N/A"
    reviews_num = item.get("numberOfReviews")
    reviews = f"{reviews_num:,}" if isinstance(reviews_num, int) else (str(reviews_num) if reviews_num is not None else "0")

    # Availability
    avail_obj = item.get("availabilityStatusV2") if isinstance(item.get("availabilityStatusV2"), dict) else {}
    availability = avail_obj.get("display") or ("Out of stock" if item.get("isOutOfStock") else "In stock")

    # Image
    img_info = item.get("imageInfo") if isinstance(item.get("imageInfo"), dict) else {}
    img_url = img_info.get("thumbnailUrl") or item.get("image") or "N/A"
    if isinstance(img_url, str) and "?" in img_url:
        img_url = img_url.split("?")[0]

    return {
        "item_id": item_id or url,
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
        "url": url,
        "image": img_url,
        "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def extract_items_from_page(page):
    """
    Extracts Walmart product listings primarily from __NEXT_DATA__ JSON,
    with DOM fallback if __NEXT_DATA__ is unavailable.
    """
    try:
        page.wait_for_selector("#__NEXT_DATA__, a[href*='/ip/']", timeout=12000)
    except Exception:
        pass

    # Scroll smoothly to ensure lazy UI & pagination settle
    try:
        page.evaluate("window.scrollTo(0, document.body.scrollHeight * 0.5);")
        page.wait_for_timeout(700)
        page.evaluate("window.scrollTo(0, document.body.scrollHeight);")
        page.wait_for_timeout(900)
    except Exception:
        pass

    try:
        payload = page.evaluate("""() => {
            const nd = document.getElementById('__NEXT_DATA__');
            if (nd && nd.textContent) {
                try {
                    const data = JSON.parse(nd.textContent);
                    const sr = data && data.props && data.props.pageProps && data.props.pageProps.initialData
                        ? data.props.pageProps.initialData.searchResult
                        : null;
                    if (sr && Array.isArray(sr.itemStacks)) {
                        const rawItems = sr.itemStacks.flatMap(st => st.items || []);
                        const pag = sr.paginationV2 || {};
                        return {
                            source: 'next_data',
                            items: rawItems,
                            max_page: pag.maxPage || null,
                            has_more: !!sr.hasMorePages || (pag.maxPage && pag.pageProperties && pag.pageProperties.page < pag.maxPage)
                        };
                    }
                } catch (e) {}
            }

            // DOM Fallback
            const links = Array.from(document.querySelectorAll('a[href*="/ip/"]'));
            const seen = new Set();
            const domItems = [];
            for (const a of links) {
                const href = a.getAttribute('href') || '';
                const clean = href.split('?')[0];
                if (!clean || seen.has(clean)) continue;
                seen.add(clean);
                let box = a;
                for (let i = 0; i < 5 && box.parentElement; i++) {
                    if (box.parentElement.querySelectorAll('a[href*="/ip/"]').length > 1) break;
                    box = box.parentElement;
                }
                const img = box.querySelector('img');
                domItems.push({
                    href: clean,
                    title: (a.innerText || a.getAttribute('aria-label') || '').trim(),
                    lines: (box.innerText || '').split('\\n').map(x => x.trim()).filter(Boolean),
                    img: img ? (img.getAttribute('src') || '') : ''
                });
            }
            const nextEl = document.querySelector('a[aria-label="Next Page"], a[data-testid="NextPage"]');
            return { source: 'dom', items: domItems, max_page: null, has_more: !!nextEl };
        }""")
    except Exception:
        return [], None, False

    max_page = payload.get("max_page")
    has_more = bool(payload.get("has_more"))
    extracted = []

    if payload.get("source") == "next_data":
        for raw in payload.get("items") or []:
            parsed = parse_next_data_item(raw)
            if parsed:
                extracted.append(parsed)
    else:
        price_re = re.compile(r'^\$[\d,]+(?:\.\d{2})?$')
        for d in payload.get("items") or []:
            title = d.get("title") or ""
            lines = d.get("lines") or []
            if not title:
                for ln in lines:
                    if len(ln) > 15 and not ln.startswith("$"):
                        title = ln
                        break
            if not title or len(title) < 4:
                continue
            prices = [ln for ln in lines if price_re.match(ln)]
            href = d.get("href") or ""
            url = f"https://www.walmart.com{href}" if href.startswith("/") else href
            extracted.append({
                "item_id": url,
                "title": title,
                "price": prices[0] if prices else "N/A",
                "original_price": prices[1] if len(prices) > 1 else "N/A",
                "rating": "N/A",
                "reviews": "0",
                "seller": "Walmart / Marketplace",
                "is_marketplace": "Unknown",
                "availability": "In stock",
                "fulfillment_badges": "Standard",
                "sponsored": "No",
                "url": url,
                "image": d.get("img") or "N/A",
                "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            })

    return extracted, max_page, has_more


def display_items_terminal(items, page_num, total_scraped, max_avail_pages, config):
    """Prints scraped items and live progress in real-time to the terminal"""
    if HAS_RICH:
        table = Table(
            title=f"📦 Walmart Marketplace Live Scraped Items — Page {page_num} ({len(items)} new items)",
            box=box.MINIMAL_DOUBLE_HEAD,
            header_style="bold green"
        )
        table.add_column("#", style="dim", width=4)
        table.add_column("Product Title", style="cyan", max_width=38, no_wrap=True, overflow="ellipsis")
        table.add_column("Price", style="bold yellow", width=11, no_wrap=True)
        table.add_column("Was", style="dim", width=10, no_wrap=True)
        table.add_column("Rating", style="bold green", width=7, no_wrap=True)
        table.add_column("Reviews", style="magenta", width=8, no_wrap=True)
        table.add_column("Seller", style="blue", max_width=20, no_wrap=True, overflow="ellipsis")
        table.add_column("Product URL", style="dim underline", max_width=32, no_wrap=True, overflow="ellipsis")

        for idx, item in enumerate(items, 1):
            table.add_row(
                str(total_scraped - len(items) + idx),
                item["title"],
                item["price"],
                item["original_price"],
                item["rating"],
                item["reviews"],
                item["seller"],
                item["url"]
            )
        console.print(table)

        progress_text = Text()
        progress_text.append("• Search Target:         ", style="bold")
        progress_text.append(f"{config.get('keyword') or config.get('base_url')}\n", style="bold cyan")
        progress_text.append("• Seller Filter:         ", style="bold")
        progress_text.append(f"{'3rd-Party Marketplace Only' if config.get('marketplace_only') else 'All (Walmart + Marketplace)'}\n", style="bold magenta")
        progress_text.append("• Current Page:          ", style="bold")
        avail_str = f" (Max Available: {max_avail_pages})" if max_avail_pages else ""
        if not config["is_continuous"]:
            progress_text.append(f"Page {page_num} of {config['max_pages']}{avail_str}\n", style="bold yellow")
        else:
            progress_text.append(f"Page {page_num}{avail_str} (Continuous Mode)\n", style="bold yellow")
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
            print(f"      Price: {item['price']} | Rating: {item['rating']} ({item['reviews']}) | Seller: {item['seller']}")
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
        "title", "price", "original_price", "rating", "reviews",
        "seller", "is_marketplace", "availability", "fulfillment_badges",
        "sponsored", "url", "image", "scraped_at"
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
            ws.title = "Walmart Marketplace"

            headers = [
                "Product Title", "Current Price", "Original Price", "Rating",
                "Reviews Count", "Seller Name", "Marketplace Seller", "Availability",
                "Fulfillment & Badges", "Sponsored", "Product URL", "Image URL", "Scraped At"
            ]
            ws.append(headers)

            # Walmart Blue (#0071DC)
            header_fill = PatternFill(start_color="0071DC", end_color="0071DC", fill_type="solid")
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
                    item.get("rating", ""),
                    item.get("reviews", ""),
                    item.get("seller", ""),
                    item.get("is_marketplace", ""),
                    item.get("availability", ""),
                    item.get("fulfillment_badges", ""),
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
    """Pauses safely if Walmart shows a Robot/Human verification gate."""
    url_check = ""
    title_check = ""
    try:
        url_check = page.url
        title_check = page.title()
    except Exception:
        time.sleep(2)
        try:
            url_check = page.url
            title_check = page.title()
        except Exception:
            return

    if "/blocked" in url_check or "robot or human" in title_check.lower():
        msg = "⚠️ Walmart Verification ('Robot or human?') detected! Please complete verification in the opened Chrome window..."
        if HAS_RICH:
            console.print(f"[bold red]{msg}[/bold red]")
        else:
            print(f"\n{msg}\n")

        for _ in range(90):
            time.sleep(2)
            try:
                u = page.url
                t = page.title()
                if "/blocked" not in u and "robot or human" not in t.lower():
                    if HAS_RICH:
                        console.print("[bold green]✔ Verification completed! Continuing scraping...[/bold green]")
                    else:
                        print("✔ Verification completed! Continuing scraping...")
                    time.sleep(2)
                    break
            except Exception:
                continue


def run_scraper(config=None):
    """Main execution flow for Walmart Marketplace Scraper"""
    if config is None:
        config = prompt_user_choice()

    normalize_target_config(config)
    base_filename = config["file_name"]
    all_scraped_items = []
    seen_ids = set()

    if HAS_RICH:
        console.print("\n[bold green]🚀 Launching Walmart Marketplace Scraper...[/bold green]")
        if config["is_continuous"]:
            console.print("[bold cyan]Mode: CONTINUOUS SCRAPING (Press Ctrl+C at any time to stop and save)[/bold cyan]")
        else:
            console.print(f"[bold cyan]Mode: FIXED PAGES (Target: {config['max_pages']} pages)[/bold cyan]")
        console.print(f"[bold white]Format: {config['export_format'].upper()} | Output File: {base_filename}[/bold white]\n")

    profile_dir = os.path.join(os.path.expanduser("~"), ".walmart_scraper_session")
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
            max_avail_pages = None

            while page_num <= config["max_pages"]:
                url = build_walmart_url(config, page_num=page_num)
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

                wait_for_verification_if_needed(page)

                page_items, detected_max_page, has_more = extract_items_from_page(page)
                if detected_max_page:
                    max_avail_pages = detected_max_page

                new_items = []
                for it in page_items:
                    if config.get("marketplace_only") and it.get("is_marketplace") != "Yes":
                        continue
                    item_key = it.get("item_id") or it.get("url")
                    if item_key in seen_ids:
                        continue
                    seen_ids.add(item_key)

                    clean_item = {
                        "title": it["title"],
                        "price": it["price"],
                        "original_price": it["original_price"],
                        "rating": it["rating"],
                        "reviews": it["reviews"],
                        "seller": it["seller"],
                        "is_marketplace": it["is_marketplace"],
                        "availability": it["availability"],
                        "fulfillment_badges": it["fulfillment_badges"],
                        "sponsored": it["sponsored"],
                        "url": it["url"],
                        "image": it["image"],
                        "scraped_at": it["scraped_at"],
                    }
                    new_items.append(clean_item)

                if new_items:
                    consecutive_empty_pages = 0
                    all_scraped_items.extend(new_items)

                    display_items_terminal(
                        items=new_items,
                        page_num=page_num,
                        total_scraped=len(all_scraped_items),
                        max_avail_pages=max_avail_pages,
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

                if max_avail_pages and page_num >= max_avail_pages:
                    if HAS_RICH:
                        console.print(f"[yellow]✔ Reached last available page ({max_avail_pages}) on Walmart.[/yellow]")
                    else:
                        print(f"✔ Reached last available page ({max_avail_pages}) on Walmart.")
                    break

                if page_num >= config["max_pages"]:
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
    parser = argparse.ArgumentParser(description="Walmart Marketplace Advanced Scraper CLI")
    parser.add_argument("--keyword", "-k", help="Search keyword (e.g. 'laptops')")
    parser.add_argument("--pages", "-p", type=int, default=2, help="Number of pages to scrape")
    parser.add_argument("--format", "-f", choices=["all", "excel", "csv", "json"], default="all", help="Output file format")
    parser.add_argument("--output", "-o", help="Custom output filename base (without extension)")
    parser.add_argument("--url", "-u", help="Direct Walmart search URL")
    parser.add_argument("--marketplace-only", "-m", action="store_true", help="Only keep 3rd-party Marketplace sellers (exclude Walmart.com)")

    args = parser.parse_args()

    if args.keyword or args.url:
        cfg = {
            "keyword": args.keyword or "",
            "base_url": args.url or "",
            "marketplace_only": args.marketplace_only,
            "is_continuous": False,
            "max_pages": args.pages,
            "export_format": args.format,
            "file_name": args.output or f"walmart_{(args.keyword or 'results').replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        }
        run_scraper(cfg)
    else:
        run_scraper()
