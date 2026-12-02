"""
======================================================================
 OLX Pakistan Advanced Scraper CLI
 Supports:
   - Custom Keyword & Direct OLX Category / City / Search URL
   - Page Limit OR Continuous Scraping Mode
   - Real-time Terminal Display (Rich Tables & Live Progress)
   - Multiple Export Formats (Excel, CSV, JSON, or All)
   - Incremental Auto-Save (Zero data lost on Ctrl+C)
   - Hybrid Extraction (Live DOM Listings + _msearch API Enrichment)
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
    """Interactive CLI menu for OLX Scraper settings"""
    if HAS_RICH:
        console.print(Panel(
            "[bold cyan]OLX Advanced Intelligence Scraper[/bold cyan]\n"
            "[dim]Scrape real-time OLX Pakistan listings, prices, locations, posting times & links with live preview[/dim]",
            box=box.DOUBLE,
            style="cyan"
        ))
        console.print("\n[bold yellow]► STEP 1: Search Target[/bold yellow]")
        console.print("  [1] Custom Keyword (e.g. 'laptops', 'iphone 15', 'honda civic', 'apartments')")
        console.print("  [2] Direct OLX URL (e.g. category/city URL copy-pasted from browser)")
    else:
        print("\n" + "=" * 60)
        print(" OLX Advanced Intelligence Scraper")
        print("=" * 60)
        print("\n--- STEP 1: Search Target ---")
        print("  1: Custom Keyword")
        print("  2: Direct OLX URL")

    choice = input("\nSelect option (1-2) [default: 1]: ").strip() or "1"

    keyword = ""
    base_url = ""

    if choice == "2":
        raw_input = input("\nEnter full OLX URL: ").strip()
        if raw_input.startswith(("http://", "https://")):
            base_url = raw_input
        elif "olx." in raw_input.lower():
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
        raw_kw = input("\nEnter search keyword (e.g. 'laptops', 'iphone', 'bikes'): ").strip()
        if raw_kw.startswith(("http://", "https://")):
            base_url = raw_kw
        elif "olx." in raw_kw.lower():
            base_url = "https://" + raw_kw.lstrip("/")
        else:
            keyword = raw_kw or "laptops"

    # --- Step 2: Scraping Mode ---
    if HAS_RICH:
        console.print("\n[bold yellow]► STEP 2: Scraping Mode[/bold yellow]")
        console.print("  [1] Specific number of pages (e.g. 2, 5, 10, 20)")
        console.print("  [2] Continuous Scraping (Runs until stopped with Ctrl+C or all listings end)")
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
    safe_kw = re.sub(r'[^a-zA-Z0-9_\-]', '_', keyword if keyword else "olx_search").strip("_")
    default_name = f"olx_{safe_kw}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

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
        elif "olx." in base_url.lower():
            config["base_url"] = "https://" + base_url.lstrip("/")
        else:
            config["keyword"] = base_url
            config["base_url"] = ""
    elif keyword and (keyword.startswith(("http://", "https://")) or "olx." in keyword.lower()):
        config["base_url"] = keyword if keyword.startswith(("http://", "https://")) else "https://" + keyword.lstrip("/")
        config["keyword"] = ""
    return config


def build_olx_url(config, page_num=1):
    """Constructs the OLX Pakistan search URL for a given page number"""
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
    slug = urllib.parse.quote(re.sub(r'\s+', '-', kw.lower()))
    if page_num > 1:
        return f"https://www.olx.com.pk/items/q-{slug}?page={page_num}"
    return f"https://www.olx.com.pk/items/q-{slug}"


def extract_ad_id(href):
    """Extracts numeric OLX item ID from URL like /item/...-iid-1122019210"""
    m = re.search(r'-iid-(\d+)', href or "")
    return m.group(1) if m else ""


def extract_items_from_page(page, api_meta_by_id):
    """
    Scrolls smoothly to render all OLX listings and extracts structured ad records
    from li[aria-label="Listing"] cards, enriched with _msearch API metadata if present.
    """
    try:
        page.wait_for_selector("li[aria-label='Listing'], a[href*='-iid-']", timeout=12000)
    except Exception:
        pass

    try:
        for frac in (0.4, 0.8, 1.0):
            page.evaluate(f"window.scrollTo(0, document.body.scrollHeight * {frac});")
            page.wait_for_timeout(700)
    except Exception:
        pass

    try:
        raw_cards = page.evaluate("""() => {
            const cards = Array.from(document.querySelectorAll('li[aria-label="Listing"]'));
            const out = [];
            const seen = new Set();

            for (const c of cards) {
                const a = c.querySelector('a[href*="/item/"]');
                if (!a) continue;
                const href = a.getAttribute('href') || '';
                if (!href || seen.has(href)) continue;
                seen.add(href);

                const img = c.querySelector('img');
                const lines = (c.innerText || '').split('\\n').map(x => x.trim()).filter(Boolean);

                out.push({
                    href: href,
                    aria_title: (a.getAttribute('aria-label') || a.getAttribute('title') || '').trim(),
                    img: img ? (img.getAttribute('src') || img.getAttribute('data-src') || '') : '',
                    lines: lines
                });
            }

            // Fallback if li[aria-label="Listing"] isn't matched
            if (out.length === 0) {
                const links = Array.from(document.querySelectorAll('a[href*="-iid-"]'));
                for (const a of links) {
                    const href = a.getAttribute('href') || '';
                    if (!href || seen.has(href)) continue;
                    seen.add(href);
                    let box = a;
                    for (let i = 0; i < 4 && box.parentElement; i++) {
                        if (box.parentElement.querySelectorAll('a[href*="-iid-"]').length > 1) break;
                        box = box.parentElement;
                    }
                    const img = box.querySelector('img');
                    out.push({
                        href: href,
                        aria_title: (a.getAttribute('aria-label') || a.getAttribute('title') || '').trim(),
                        img: img ? (img.getAttribute('src') || img.getAttribute('data-src') || '') : '',
                        lines: (box.innerText || '').split('\\n').map(x => x.trim()).filter(Boolean)
                    });
                }
            }

            return out;
        }""")
    except Exception:
        return []

    price_re = re.compile(r'^(?:Rs\.?|PKR|\$|USD|AED)\s*[\d,\.]+(?:\s*(?:Lac|Crore|K|M))?$', re.IGNORECASE)
    noise_lines = {"call", "chat", "sms", "featured"}

    extracted = []
    for c in raw_cards:
        raw_href = c.get("href") or ""
        if raw_href.startswith("//"):
            url = "https:" + raw_href
        elif raw_href.startswith("/"):
            url = "https://www.olx.com.pk" + raw_href
        else:
            url = raw_href

        ad_id = extract_ad_id(url)
        lines = c.get("lines") or []

        featured = "Yes" if any(ln.lower() == "featured" for ln in lines) else "No"
        price = "Contact Seller"
        location = "N/A"
        posted_at = "N/A"
        title = ""
        extra_specs = []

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
            title = (c.get("aria_title") or "").strip()
        if not title or len(title) < 3:
            continue

        # Enrich with _msearch API metadata when available
        meta = api_meta_by_id.get(ad_id, {})
        seller_name = meta.get("seller") or "N/A"
        condition = meta.get("condition") or "N/A"
        brand = meta.get("brand") or "N/A"
        verified = meta.get("verified") or "N/A"

        img_url = (c.get("img") or "").strip() or "N/A"
        if img_url.startswith("//"):
            img_url = "https:" + img_url

        extracted.append({
            "ad_id": ad_id or url,
            "title": title,
            "price": price,
            "location": location,
            "posted_at": posted_at,
            "featured": featured,
            "seller": seller_name,
            "condition": condition,
            "brand": brand,
            "verified": verified,
            "specs": " | ".join(extra_specs[:3]) if extra_specs else "N/A",
            "url": url.split("?")[0] if "?" in url else url,
            "image": img_url,
            "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        })

    return extracted


def display_items_terminal(items, page_num, total_scraped, config):
    """Prints scraped items and live progress in real-time to the terminal"""
    if HAS_RICH:
        table = Table(
            title=f"📦 OLX Live Scraped Listings — Page {page_num} ({len(items)} new ads)",
            box=box.MINIMAL_DOUBLE_HEAD,
            header_style="bold green"
        )
        table.add_column("#", style="dim", width=4)
        table.add_column("Ad Title", style="cyan", max_width=38, no_wrap=True, overflow="ellipsis")
        table.add_column("Price", style="bold yellow", width=14, no_wrap=True)
        table.add_column("Location", style="magenta", max_width=24, no_wrap=True, overflow="ellipsis")
        table.add_column("Posted", style="green", width=13, no_wrap=True)
        table.add_column("Featured", style="blue", width=8, no_wrap=True)
        table.add_column("Ad URL", style="dim underline", max_width=34, no_wrap=True, overflow="ellipsis")

        for idx, item in enumerate(items, 1):
            table.add_row(
                str(total_scraped - len(items) + idx),
                item["title"],
                item["price"],
                item["location"],
                item["posted_at"],
                item["featured"],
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
        progress_text.append(f"{total_scraped:,} listings\n", style="bold green")
        progress_text.append("• Export Format:         ", style="bold")
        progress_text.append(f"{config['export_format'].upper()}\n", style="bold white")

        console.print(Panel(progress_text, title=f"📊 Live Scraping Progress — Page {page_num}", box=box.ROUNDED))
    else:
        print(f"\n{'=' * 75}")
        print(f"--- Page {page_num}: Found {len(items)} listings ---")
        print(f"{'=' * 75}")
        for idx, item in enumerate(items, 1):
            item_num = total_scraped - len(items) + idx
            print(f"[{item_num:3d}] {item['title'][:65]}")
            print(f"      Price: {item['price']} | Location: {item['location']} | Posted: {item['posted_at']}")
            print(f"      URL: {item['url']}")
            print("-" * 55)

        print(f"\n📊 LIVE PROGRESS (Page {page_num})")
        print(f"  • Total Scraped So Far: {total_scraped:,} listings")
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
        "ad_id", "title", "price", "location", "posted_at", "featured",
        "seller", "condition", "brand", "verified", "specs",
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
            ws.title = "OLX Listings"

            headers = [
                "Ad ID", "Ad Title", "Price", "Location", "Posted At", "Featured",
                "Seller Name", "Condition", "Brand", "Verified Seller", "Extra Specs",
                "Ad URL", "Image URL", "Scraped At"
            ]
            ws.append(headers)

            # OLX Dark Teal (#002F34)
            header_fill = PatternFill(start_color="002F34", end_color="002F34", fill_type="solid")
            header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
            for col_num in range(1, len(headers) + 1):
                cell = ws.cell(row=1, column=col_num)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")

            for item in data:
                ws.append([
                    item.get("ad_id", ""),
                    item.get("title", ""),
                    item.get("price", ""),
                    item.get("location", ""),
                    item.get("posted_at", ""),
                    item.get("featured", ""),
                    item.get("seller", ""),
                    item.get("condition", ""),
                    item.get("brand", ""),
                    item.get("verified", ""),
                    item.get("specs", ""),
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
    """Main execution flow for OLX Scraper"""
    if config is None:
        config = prompt_user_choice()

    normalize_target_config(config)
    base_filename = config["file_name"]
    all_scraped_items = []
    seen_ids = set()
    api_meta_by_id = {}

    if HAS_RICH:
        console.print("\n[bold green]🚀 Launching OLX Scraper...[/bold green]")
        if config["is_continuous"]:
            console.print("[bold cyan]Mode: CONTINUOUS SCRAPING (Press Ctrl+C at any time to stop and save)[/bold cyan]")
        else:
            console.print(f"[bold cyan]Mode: FIXED PAGES (Target: {config['max_pages']} pages)[/bold cyan]")
        console.print(f"[bold white]Format: {config['export_format'].upper()} | Output File: {base_filename}[/bold white]\n")

    profile_dir = os.path.join(os.path.expanduser("~"), ".olx_scraper_session")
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

        # Enrich DOM listings with _msearch metadata whenever fired
        def on_resp(r):
            if "_msearch" in r.url and r.status == 200:
                try:
                    for rr in (r.json().get("responses") or []):
                        for h in ((rr.get("hits") or {}).get("hits") or []):
                            src = h.get("_source") or {}
                            eid = str(src.get("externalID") or "")
                            if not eid:
                                continue
                            extra = src.get("extraFields") or {}
                            contact = src.get("contactInfo") or {}
                            api_meta_by_id[eid] = {
                                "seller": (contact.get("name") or "").strip(),
                                "condition": (extra.get("new_used") or "").strip(),
                                "brand": (extra.get("brand") or "").strip(),
                                "verified": "Yes" if src.get("isSellerVerified") else "No",
                            }
                except Exception:
                    pass

        page.on("response", on_resp)

        try:
            page_num = 1
            consecutive_empty_pages = 0

            while page_num <= config["max_pages"]:
                url = build_olx_url(config, page_num=page_num)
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

                page_items = extract_items_from_page(page, api_meta_by_id)

                new_items = []
                for it in page_items:
                    ad_key = it.get("ad_id") or it.get("url")
                    if ad_key in seen_ids:
                        continue
                    seen_ids.add(ad_key)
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
                        console.print(f"[yellow]⚠️ No new listings found on Page {page_num}[/yellow]")
                    else:
                        print(f"⚠️ No new listings found on Page {page_num}")

                    if consecutive_empty_pages >= 3:
                        if HAS_RICH:
                            console.print("[bold red]🛑 3 consecutive pages returned no new listings. Ending search.[/bold red]")
                        else:
                            print("🛑 3 consecutive pages returned no new listings. Ending search.")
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
        summary_panel.add_row("Total Listings Scraped", f"{len(all_scraped_items):,} listings")
        summary_panel.add_row("Export Format", config["export_format"].upper())
        summary_panel.add_row("Saved Files", "\n".join(saved) if saved else "None")
        console.print(summary_panel)
    else:
        print("\n" + "=" * 60)
        print("🎉 Scraping Complete!")
        print(f"Total Listings Scraped: {len(all_scraped_items):,}")
        print("Saved Files:")
        for sf in saved:
            print(f"  • {sf}")
        print("=" * 60 + "\n")

    return all_scraped_items, saved


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="OLX Advanced Scraper CLI")
    parser.add_argument("--keyword", "-k", help="Search keyword (e.g. 'laptops')")
    parser.add_argument("--pages", "-p", type=int, default=2, help="Number of pages to scrape")
    parser.add_argument("--format", "-f", choices=["all", "excel", "csv", "json"], default="all", help="Output file format")
    parser.add_argument("--output", "-o", help="Custom output filename base (without extension)")
    parser.add_argument("--url", "-u", help="Direct OLX search / category / city URL")

    args = parser.parse_args()

    if args.keyword or args.url:
        cfg = {
            "keyword": args.keyword or "",
            "base_url": args.url or "",
            "is_continuous": False,
            "max_pages": args.pages,
            "export_format": args.format,
            "file_name": args.output or f"olx_{(args.keyword or 'results').replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        }
        run_scraper(cfg)
    else:
        run_scraper()
