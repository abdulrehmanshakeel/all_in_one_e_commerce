import os
import argparse
from datetime import datetime
from typing import List, Dict, Any

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.prompt import Prompt

from alibaba_engine.database import init_db, query_products
from alibaba_engine.scraper import CATEGORY_KEYWORDS, ROTATING_CATEGORIES, fetch_live_alibaba
from alibaba_engine.exporter import (
    export_data,
    get_last_export_state,
    EXPORT_DIR,
)

console = Console()


def get_available_categories() -> List[str]:
    return list(ROTATING_CATEGORIES)


def list_existing_export_files() -> List[str]:
    if not os.path.exists(EXPORT_DIR):
        return []
    valid_exts = (".xlsx", ".csv", ".json")
    files = [f for f in os.listdir(EXPORT_DIR) if f.lower().endswith(valid_exts) and not f.startswith(".")]
    files.sort(key=lambda x: os.path.getmtime(os.path.join(EXPORT_DIR, x)), reverse=True)
    return files


def print_banner():
    banner = Text()
    banner.append("ALIBABA B2B PRODUCT & SUPPLIER TERMINAL SCRAPER\n", style="bold bright_yellow")
    banner.append("Live Playwright Extraction with SQLite WAL Caching & Custom File Exporter\n", style="dim white")
    banner.append("Verified Suppliers | MOQ | Wholesale Pricing | Excel | CSV | JSON", style="dim green")
    console.print(Panel(banner, border_style="yellow", padding=(1, 2)))


def display_products_table(items: List[Dict[str, Any]]):
    table = Table(title=f"Alibaba Scraped Products ({len(items)} items)", header_style="bold cyan")
    table.add_column("#", style="dim", width=4)
    table.add_column("Title", style="white", max_width=42, overflow="ellipsis")
    table.add_column("Price", style="bold green", width=16)
    table.add_column("MOQ", style="magenta", width=18)
    table.add_column("Country", style="cyan", width=8)
    table.add_column("Verified", style="yellow", width=8)

    for idx, it in enumerate(items, 1):
        table.add_row(
            str(idx),
            it.get("title", ""),
            it.get("price", ""),
            it.get("moq", ""),
            it.get("country", ""),
            it.get("verified", ""),
        )
    console.print(table)


def run_interactive():
    init_db()
    print_banner()

    kw = Prompt.ask("\nEnter product search keyword", default="laptops").strip() or "laptops"
    cat = Prompt.ask("Category label", default="Electronics").strip() or "Electronics"
    pages_raw = Prompt.ask("Max pages to scrape", default="1").strip()
    try:
        pages = max(1, int(pages_raw))
    except ValueError:
        pages = 1

    last_state = get_last_export_state()
    fmt = Prompt.ask("Export format (excel/csv/json/all)", default=(last_state.get("format") if last_state else "all")).lower()
    default_fn = f"alibaba_{kw.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    filename = Prompt.ask("Export filename (without extension)", default=default_fn).strip() or default_fn

    console.print(f"\n[bold cyan]Fetching Alibaba results for '{kw}' ({pages} page(s))...[/bold cyan]")
    items = fetch_live_alibaba(keyword=kw, category=cat, limit=pages * 48, max_pages=pages, headless=False)
    if not items:
        console.print("[yellow]No new live items fetched; checking local SQLite index...[/yellow]")
        items = query_products(limit=25, search=kw)

    if items:
        display_products_table(items[:25])
        saved = export_data(items, fmt, filename, append_mode=True)
        console.print(f"[bold green]Saved exports:[/bold green] {saved}")
    else:
        console.print("[red]No products found.[/red]")


def main():
    parser = argparse.ArgumentParser(description="Quark Alibaba B2B Terminal Scraper CLI")
    parser.add_argument("-k", "--keyword", help="Search keyword")
    parser.add_argument("-c", "--category", default="Electronics", help="Category label")
    parser.add_argument("-p", "--pages", type=int, default=1, help="Pages to scrape")
    parser.add_argument("-f", "--format", default="all", choices=["excel", "csv", "json", "all"], help="Export format")
    parser.add_argument("-o", "--output", help="Output filename base")
    args = parser.parse_args()

    if args.keyword:
        init_db()
        items = fetch_live_alibaba(keyword=args.keyword, category=args.category, limit=args.pages * 48, max_pages=args.pages)
        if not items:
            items = query_products(limit=25, search=args.keyword)
        if items:
            display_products_table(items[:25])
            out = args.output or f"alibaba_{args.keyword.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            export_data(items, args.format, out, append_mode=True)
    else:
        run_interactive()


if __name__ == "__main__":
    main()
