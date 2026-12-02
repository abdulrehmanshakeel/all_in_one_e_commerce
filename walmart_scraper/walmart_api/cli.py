import os
import argparse
from datetime import datetime
from typing import List, Dict, Any

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.prompt import Prompt

from walmart_engine.database import init_db, query_products
from walmart_engine.scraper import ROTATING_CATEGORIES, fetch_live_walmart
from walmart_engine.exporter import (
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
    banner.append("WALMART MARKETPLACE & RETAIL TERMINAL SCRAPER\n", style="bold blue")
    banner.append("Live __NEXT_DATA__ Extraction with SQLite WAL Caching & Custom File Exporter\n", style="dim white")
    banner.append("USD Prices | 3rd-Party Sellers | Stock | Fulfillment | Excel | CSV | JSON", style="dim green")
    console.print(Panel(banner, border_style="blue", padding=(1, 2)))


def display_products_table(items: List[Dict[str, Any]]):
    table = Table(title=f"Walmart Scraped Products ({len(items)} items)", header_style="bold cyan")
    table.add_column("#", style="dim", width=4)
    table.add_column("Title", style="white", max_width=40, overflow="ellipsis")
    table.add_column("Price", style="bold green", width=12)
    table.add_column("Seller", style="yellow", width=18)
    table.add_column("Marketplace", style="magenta", width=11)
    table.add_column("Rating", style="cyan", width=8)

    for idx, it in enumerate(items, 1):
        table.add_row(
            str(idx),
            it.get("title", ""),
            it.get("price", ""),
            it.get("seller", ""),
            it.get("is_marketplace", ""),
            it.get("rating", ""),
        )
    console.print(table)


def run_interactive():
    init_db()
    print_banner()

    kw = Prompt.ask("\nEnter product search keyword", default="laptops").strip() or "laptops"
    mp_raw = Prompt.ask("3rd-party Marketplace sellers only? (y/n)", default="n").strip().lower()
    mp_only = mp_raw in ("y", "yes", "1", "true")
    pages_raw = Prompt.ask("Max pages to scrape", default="1").strip()
    try:
        pages = max(1, int(pages_raw))
    except ValueError:
        pages = 1

    last_state = get_last_export_state()
    fmt = Prompt.ask("Export format (excel/csv/json/all)", default=(last_state.get("format") if last_state else "all")).lower()
    default_fn = f"walmart_{kw.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    filename = Prompt.ask("Export filename (without extension)", default=default_fn).strip() or default_fn

    console.print(f"\n[bold cyan]Fetching Walmart results for '{kw}' ({pages} page(s))...[/bold cyan]")
    items = fetch_live_walmart(keyword=kw, category="Electronics", marketplace_only=mp_only, limit=pages * 40, max_pages=pages, headless=False)
    if not items:
        console.print("[yellow]No new live items fetched; checking local SQLite index...[/yellow]")
        items = query_products(limit=25, marketplace_only=mp_only, search=kw)

    if items:
        display_products_table(items[:25])
        saved = export_data(items, fmt, filename, append_mode=True)
        console.print(f"[bold green]Saved exports:[/bold green] {saved}")
    else:
        console.print("[red]No products found.[/red]")


def main():
    parser = argparse.ArgumentParser(description="Quark Walmart Terminal Scraper CLI")
    parser.add_argument("-k", "--keyword", help="Search keyword")
    parser.add_argument("-c", "--category", default="Electronics", help="Category label")
    parser.add_argument("-m", "--marketplace-only", action="store_true", help="3rd-party marketplace sellers only")
    parser.add_argument("-p", "--pages", type=int, default=1, help="Pages to scrape")
    parser.add_argument("-f", "--format", default="all", choices=["excel", "csv", "json", "all"], help="Export format")
    parser.add_argument("-o", "--output", help="Output filename base")
    args = parser.parse_args()

    if args.keyword:
        init_db()
        items = fetch_live_walmart(keyword=args.keyword, category=args.category, marketplace_only=args.marketplace_only, limit=args.pages * 40, max_pages=args.pages)
        if not items:
            items = query_products(limit=25, marketplace_only=args.marketplace_only, search=args.keyword)
        if items:
            display_products_table(items[:25])
            out = args.output or f"walmart_{args.keyword.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            export_data(items, args.format, out, append_mode=True)
    else:
        run_interactive()


if __name__ == "__main__":
    main()
