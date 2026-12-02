import argparse
import os
import re
import sys
from typing import List

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from combined_engine.database import init_db, query_products
from combined_engine.exporter import export_data
from combined_engine.scraper import (
    PLATFORM_META,
    PLATFORM_ORDER,
    ROTATING_CATEGORIES,
    SUPPORTED_PLATFORMS,
    detect_platform_from_url,
    fetch_live_combined,
    parse_platforms_arg,
)

console = Console()


def get_available_platforms() -> List[str]:
    return list(SUPPORTED_PLATFORMS)


def get_available_categories() -> List[str]:
    return list(ROTATING_CATEGORIES)


def interactive_cli() -> None:
    init_db()
    console.print(
        Panel.fit(
            "[bold cyan]Quark Combined Multi-Platform Scraper & Intelligence CLI[/bold cyan]\n"
            "[dim]Amazon | Walmart | AliExpress | Daraz | Flipkart | OLX | Alibaba | Etsy[/dim]",
            border_style="cyan",
        )
    )

    table = Table(title="Supported Platforms", header_style="bold magenta")
    table.add_column("#", justify="center")
    table.add_column("Platform")
    table.add_column("Domain")
    table.add_column("Region")
    for idx, pk in enumerate(PLATFORM_ORDER, 1):
        meta = PLATFORM_META[pk]
        table.add_row(str(idx), meta["label"], meta["domain"], meta["region"])
    console.print(table)

    plat_raw = Prompt.ask("Select platforms ('all', comma-separated names, or numbers e.g. 1,2,4)", default="all")
    platforms = parse_platforms_arg(plat_raw)
    keyword = Prompt.ask("Enter search keyword", default="laptops")
    category = Prompt.ask("Category label", default="Electronics")
    pages = int(Prompt.ask("Max pages per platform", default="1"))
    fmt = Prompt.ask("Export format (excel / csv / json / all)", default="excel")
    out_base = Prompt.ask("Output filename (without extension)", default=f"combined_{re.sub(r'[^a-zA-Z0-9]+', '_', keyword).strip('_').lower()}")

    console.print(f"[yellow]Fetching live listings for '{keyword}' across {', '.join(platforms)}...[/yellow]")
    items = fetch_live_combined(keyword=keyword, platforms=platforms, category=category, max_pages=pages, headless=True)
    if not items:
        console.print("[cyan]Live request yielded 0 items; loading cached multi-platform records from combined.db...[/cyan]")
        items = query_products(limit=50, search=keyword)

    paths = export_data(items, fmt, out_base, append_mode=False)
    console.print(f"[green]Done! Exported {len(items)} records -> {paths}[/green]")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Quark Combined Multi-Platform E-Commerce Intelligence CLI"
    )
    parser.add_argument("-s", "--platforms", type=str, default="all", help="Platforms: 'all', names, or 1-8")
    parser.add_argument("-k", "--keyword", type=str, default=None, help="Search keyword")
    parser.add_argument("-u", "--url", type=str, default=None, help="Direct platform search URL")
    parser.add_argument("-c", "--category", type=str, default="Electronics", help="Category label")
    parser.add_argument("-p", "--pages", type=int, default=1, help="Pages per platform")
    parser.add_argument("-f", "--format", type=str, default="excel", choices=["excel", "csv", "json", "all"], help="Export format")
    parser.add_argument("-o", "--output", type=str, default=None, help="Output base filename")

    args = parser.parse_args()
    if not args.keyword and not args.url:
        interactive_cli()
        return

    init_db()
    if args.url:
        detected = detect_platform_from_url(args.url)
        platforms = [detected] if detected else list(PLATFORM_ORDER)
    else:
        platforms = parse_platforms_arg(args.platforms)

    keyword = args.keyword or "laptops"
    items = fetch_live_combined(keyword=keyword, platforms=platforms, category=args.category, max_pages=args.pages, headless=True)
    if not items:
        items = query_products(limit=50, search=keyword)

    out_base = args.output or f"combined_{re.sub(r'[^a-zA-Z0-9]+', '_', keyword).strip('_').lower()}"
    paths = export_data(items, args.format, out_base, append_mode=False)
    console.print(f"Exported {len(items)} multi-platform records -> {paths}")


if __name__ == "__main__":
    main()
