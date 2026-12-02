import os
import argparse
from datetime import datetime
from typing import List, Dict, Any

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.prompt import Prompt

from aliexpress_engine.database import init_db, query_products
from aliexpress_engine.scraper import ROTATING_CATEGORIES, fetch_live_aliexpress
from aliexpress_engine.exporter import (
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
    banner.append("ALIEXPRESS RETAIL & DROPSHIPPING TERMINAL SCRAPER\n", style="bold red")
    banner.append("Live Playwright Extraction with SQLite WAL Caching & Custom File Exporter\n", style="dim white")
    banner.append("Discounts | Sold Count | Store Ratings | Promos | Excel | CSV | JSON", style="dim green")
    console.print(Panel(banner, border_style="red", padding=(1, 2)))


def display_products_table(items: List[Dict[str, Any]]):
    table = Table(title=f"AliExpress Scraped Products ({len(items)} items)", header_style="bold cyan")
    table.add_column("#", style="dim", width=4)
    table.add_column("Title", style="white", max_width=40, overflow="ellipsis")
    table.add_column("Price", style="bold green", width=14)
    table.add_column("Disc.", style="red", width=7)
    table.add_column("Sold", style="magenta", width=12)
    table.add_column("Rating", style="yellow", width=7)

    for idx, it in enumerate(items, 1):
        table.add_row(
            str(idx),
            it.get("title", ""),
            it.get("price", ""),
            it.get("discount", ""),
            it.get("sold", ""),
            it.get("rating", ""),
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
    default_fn = f"aliexpress_{kw.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    filename = Prompt.ask("Export filename (without extension)", default=default_fn).strip() or default_fn

    console.print(f"\n[bold cyan]Fetching AliExpress results for '{kw}' ({pages} page(s))...[/bold cyan]")
    items = fetch_live_aliexpress(keyword=kw, category=cat, limit=pages * 55, max_pages=pages, headless=False)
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
    parser = argparse.ArgumentParser(description="Quark AliExpress Terminal Scraper CLI")
    parser.add_argument("-k", "--keyword", help="Search keyword")
    parser.add_argument("-c", "--category", default="Electronics", help="Category label")
    parser.add_argument("-p", "--pages", type=int, default=1, help="Pages to scrape")
    parser.add_argument("-f", "--format", default="all", choices=["excel", "csv", "json", "all"], help="Export format")
    parser.add_argument("-o", "--output", help="Output filename base")
    args = parser.parse_args()

    if args.keyword:
        init_db()
        items = fetch_live_aliexpress(keyword=args.keyword, category=args.category, limit=args.pages * 55, max_pages=args.pages)
        if not items:
            items = query_products(limit=25, search=args.keyword)
        if items:
            display_products_table(items[:25])
            out = args.output or f"aliexpress_{args.keyword.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            export_data(items, args.format, out, append_mode=True)
    else:
        run_interactive()


if __name__ == "__main__":
    main()
