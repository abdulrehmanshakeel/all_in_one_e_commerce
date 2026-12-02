import os
import sys
import re
import time
import random
import argparse
from typing import Callable

from playwright.sync_api import sync_playwright

try:
    from rich.prompt import Prompt
    from rich.panel import Panel
    from rich.table import Table
except ImportError:
    Prompt = None
    Panel = None
    Table = None

from exporter import (
    console,
    HAS_RICH,
    HAS_OPENPYXL,
    display_items_terminal,
    save_data,
)
from platforms import (
    PLATFORM_ORDER,
    PLATFORM_META,
    PLATFORM_SCRAPERS,
    detect_platform_from_url,
)


def log_msg(msg: str, style: str | None = None):
    if HAS_RICH and console:
        if style:
            console.print(f"[{style}]{msg}[/{style}]")
        else:
            console.print(msg)
    else:
        clean = re.sub(r"\[/?[a-zA-Z0-9_ ]+\]", "", str(msg))
        print(clean)


def _ask(prompt_text: str, default: str | None = None) -> str:
    if HAS_RICH and Prompt:
        return Prompt.ask(prompt_text, default=default) if default is not None else Prompt.ask(prompt_text)
    suffix = f" [{default}]" if default is not None else ""
    val = input(f"{prompt_text}{suffix}: ").strip()
    return val if val else (default or "")


def parse_platforms_arg(raw: str) -> list[str]:
    """
    Parse platform selection string such as:
      'all', 'amazon,daraz,olx', or '1,4,6'
    """
    if not raw:
        return list(PLATFORM_ORDER)

    cleaned = raw.strip().lower()
    if cleaned in ("all", "*"):
        return list(PLATFORM_ORDER)

    selected: list[str] = []
    aliases = {
        "az": "amazon",
        "amz": "amazon",
        "wm": "walmart",
        "ali": "aliexpress",
        "ae": "aliexpress",
        "dz": "daraz",
        "fk": "flipkart",
        "ab": "alibaba",
        "et": "etsy",
    }

    for token in re.split(r"[\s,]+", cleaned):
        if not token:
            continue
        if token.isdigit():
            idx = int(token) - 1
            if 0 <= idx < len(PLATFORM_ORDER):
                plat = PLATFORM_ORDER[idx]
                if plat not in selected:
                    selected.append(plat)
            continue

        plat = aliases.get(token, token)
        if plat in PLATFORM_META and plat not in selected:
            selected.append(plat)

    return selected


def _print_banner():
    platform_lines = "\n".join(
        f"  [cyan]{i + 1}.[/cyan] [bold]{PLATFORM_META[p]['label']}[/bold] ({PLATFORM_META[p]['domain']})"
        for i, p in enumerate(PLATFORM_ORDER)
    )
    if HAS_RICH and console and Panel:
        console.print(Panel.fit(
            "[bold cyan]All-in-One Multi-Platform E-Commerce Scraper[/bold cyan]\n"
            "Unified extraction across 8 platforms with Real-time Terminal UI & Multi-Sheet Excel Export\n\n"
            f"{platform_lines}",
            border_style="cyan",
        ))
    else:
        print("=" * 64)
        print("All-in-One Multi-Platform E-Commerce Scraper")
        for i, p in enumerate(PLATFORM_ORDER):
            print(f"  {i + 1}. {PLATFORM_META[p]['label']} ({PLATFORM_META[p]['domain']})")
        print("=" * 64)


def prompt_user_choice() -> dict:
    _print_banner()

    print("\nSelect scraping mode:")
    print("  1. Scrape ALL 8 platforms for a keyword")
    print("  2. Select specific platforms (by numbers or names, e.g., 1,4,6 or amazon,daraz)")
    print("  3. Paste a direct search URL (auto-detects platform)")

    mode_raw = _ask("Enter choice (1/2/3)", default="1").strip()

    platforms: list[str] = []
    keyword = ""
    base_url = ""

    if mode_raw == "3":
        raw_url = _ask("Paste direct search URL").strip()
        detected = detect_platform_from_url(raw_url)
        if detected:
            platforms = [detected]
            base_url = raw_url
            log_msg(f"Detected platform: {PLATFORM_META[detected]['label']}", "green")
        else:
            log_msg("Could not auto-detect platform from URL; falling back to keyword search across all platforms.", "yellow")
            keyword = _ask("Enter search keyword", default="laptops").strip()
            platforms = list(PLATFORM_ORDER)
    elif mode_raw == "2":
        sel_raw = _ask(
            "Enter platforms (numbers 1-8 or names, comma-separated)",
            default="1,4,6",
        )
        platforms = parse_platforms_arg(sel_raw)
        if not platforms:
            log_msg("No valid platforms selected; defaulting to all 8 platforms.", "yellow")
            platforms = list(PLATFORM_ORDER)
        keyword = _ask("Enter search keyword (or paste a single-platform URL)", default="laptops").strip()
        if keyword.lower().startswith(("http://", "https://")):
            detected = detect_platform_from_url(keyword)
            if detected:
                base_url = keyword
                platforms = [detected]
                keyword = ""
                log_msg(f"Detected URL for {PLATFORM_META[detected]['label']}", "green")
    else:
        platforms = list(PLATFORM_ORDER)
        keyword = _ask("Enter search keyword (or paste a platform URL)", default="laptops").strip()
        if keyword.lower().startswith(("http://", "https://")):
            detected = detect_platform_from_url(keyword)
            if detected:
                base_url = keyword
                platforms = [detected]
                keyword = ""
                log_msg(f"Detected URL for {PLATFORM_META[detected]['label']}", "green")

    zip_code = ""
    if "amazon" in platforms:
        zip_code = _ask("Amazon delivery ZIP code (blank = skip)", default="10001").strip()

    marketplace_only = False
    if "walmart" in platforms:
        mp_ans = _ask("Walmart: 3rd-party Marketplace sellers only? (y/n)", default="n").strip().lower()
        marketplace_only = mp_ans in ("y", "yes", "1", "true")

    print("\nPagination Limit Options:")
    print("  - Enter a number (e.g., 1, 2, 5) for max pages PER platform")
    print("  - Enter 'all' / '0' for continuous scraping until no more pages")
    pages_input = _ask("Pages per platform", default="1").strip().lower()

    is_continuous = False
    max_pages = 1
    if pages_input in ("all", "0", "continuous", "unlimited", ""):
        is_continuous = True
        max_pages = 9999
    else:
        try:
            max_pages = max(1, int(pages_input))
        except ValueError:
            max_pages = 1

    print("\nExport Format:")
    print("  1. CSV (.csv)")
    print("  2. JSON (.json)")
    print("  3. Excel (.xlsx with All Platforms + per-platform sheets)")
    print("  4. All formats (CSV + JSON + Excel)")

    fmt_map = {
        "1": "csv", "csv": "csv",
        "2": "json", "json": "json",
        "3": "excel", "excel": "excel", "xlsx": "excel",
        "4": "all", "all": "all",
    }
    fmt_choice = _ask("Choose export format", default="4").strip().lower()
    export_format = fmt_map.get(fmt_choice, "all")

    slug = re.sub(r"[^a-zA-Z0-9]+", "_", keyword or base_url or "combined").strip("_").lower()[:40]
    default_name = f"combined_{slug}" if slug else "combined_results"
    file_name = _ask("Output base filename (without extension)", default=default_name).strip() or default_name

    return {
        "platforms": platforms,
        "keyword": keyword,
        "base_url": base_url,
        "zip_code": zip_code,
        "marketplace_only": marketplace_only,
        "is_continuous": is_continuous,
        "max_pages": max_pages,
        "export_format": export_format,
        "file_name": file_name,
    }


def _launch_platform_context(playwright, platform_key: str):
    user_data_dir = os.path.join(
        os.path.expanduser("~"),
        ".combined_scraper_sessions",
        platform_key,
    )
    os.makedirs(user_data_dir, exist_ok=True)

    launch_kwargs = {
        "user_data_dir": user_data_dir,
        "headless": False,
        "args": [
            "--disable-blink-features=AutomationControlled",
            "--start-maximized",
        ],
        "no_viewport": True,
        "locale": "en-US",
    }

    try:
        context = playwright.chromium.launch_persistent_context(
            channel="chrome",
            **launch_kwargs,
        )
    except Exception:
        context = playwright.chromium.launch_persistent_context(**launch_kwargs)

    context.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined
        });
    """)
    page = context.pages[0] if context.pages else context.new_page()
    return context, page


def _print_final_summary(platform_counts: dict[str, int], total_items: int, saved_files: list[str]):
    if HAS_RICH and console and Table:
        table = Table(title="Combined Scraping Summary", show_lines=False)
        table.add_column("Platform", style="cyan", no_wrap=True)
        table.add_column("Items Collected", justify="right", style="green")
        for label, count in platform_counts.items():
            table.add_row(label, str(count))
        table.add_row("[bold]TOTAL[/bold]", f"[bold]{total_items}[/bold]")
        console.print(table)
    else:
        print("\n=== Combined Scraping Summary ===")
        for label, count in platform_counts.items():
            print(f"  {label}: {count}")
        print(f"  TOTAL: {total_items}")

    if saved_files:
        log_msg(f"Saved output files: {', '.join(saved_files)}", "bold green")


def run_scraper(config: dict | None = None) -> dict:
    if config is None:
        config = prompt_user_choice()

    platforms = config.get("platforms") or list(PLATFORM_ORDER)
    export_format = config.get("export_format", "all")
    file_name = config.get("file_name", "combined_results")

    if export_format in ("excel", "all") and not HAS_OPENPYXL:
        log_msg(
            "Warning: 'openpyxl' is not installed. Excel (.xlsx) export will be skipped (CSV/JSON still work).",
            "yellow",
        )

    all_items: list[dict] = []
    seen_keys: set[tuple[str, str]] = set()
    platform_counts: dict[str, int] = {
        PLATFORM_META[p]["label"]: 0 for p in platforms if p in PLATFORM_META
    }
    saved_files: list[str] = []

    log_msg(
        f"\nStarting Combined Scraper | Platforms: {', '.join(PLATFORM_META[p]['label'] for p in platforms if p in PLATFORM_META)} | "
        f"Query: '{config.get('keyword') or config.get('base_url')}' | Max pages/platform: "
        f"{'ALL' if config.get('is_continuous') else config.get('max_pages')}",
        "bold green",
    )

    try:
        with sync_playwright() as p:
            for plat_key in platforms:
                if plat_key not in PLATFORM_SCRAPERS:
                    log_msg(f"Unknown platform key '{plat_key}', skipping.", "yellow")
                    continue

                plat_label = PLATFORM_META[plat_key]["label"]
                scraper_fn = PLATFORM_SCRAPERS[plat_key]
                log_msg(f"\n=== Starting Platform: {plat_label} ===", "bold cyan")

                consecutive_empty = 0
                plat_total = 0

                def make_callback(label: str) -> Callable[[str, list[dict], int], bool]:
                    def on_page(cb_label: str, items: list[dict], page_num: int) -> bool:
                        nonlocal consecutive_empty, plat_total, saved_files

                        unique_items: list[dict] = []
                        for item in items:
                            uid = str(item.get("item_id") or item.get("url") or item.get("title") or "").strip()
                            dedup_key = (cb_label, uid) if uid else None
                            if dedup_key and dedup_key in seen_keys:
                                continue
                            if dedup_key:
                                seen_keys.add(dedup_key)
                            unique_items.append(item)

                        if not unique_items:
                            consecutive_empty += 1
                            log_msg(
                                f"[{cb_label}] Page {page_num}: 0 new items ({consecutive_empty}/3 empty).",
                                "yellow",
                            )
                            return consecutive_empty < 3

                        consecutive_empty = 0
                        all_items.extend(unique_items)
                        plat_total += len(unique_items)
                        platform_counts[cb_label] = plat_total

                        display_items_terminal(
                            cb_label,
                            unique_items,
                            page_num,
                            plat_total,
                            len(all_items),
                            config,
                        )

                        # Incremental Ctrl+C-safe save after every page
                        saved_files = save_data(all_items, export_format, file_name)
                        return True

                    return on_page

                context = None
                try:
                    context, page = _launch_platform_context(p, plat_key)
                    scraper_fn(page, config, make_callback(plat_label), log_msg)
                except KeyboardInterrupt:
                    raise
                except Exception as e:
                    log_msg(f"[{plat_label}] Error during scraping: {e}", "red")
                finally:
                    if context is not None:
                        try:
                            context.close()
                        except Exception:
                            pass

                time.sleep(random.uniform(1.0, 2.0))

    except KeyboardInterrupt:
        log_msg("\nInterrupted by user (Ctrl+C). Saving collected data so far...", "bold yellow")
    finally:
        if all_items:
            saved_files = save_data(all_items, export_format, file_name)

    if all_items:
        _print_final_summary(platform_counts, len(all_items), saved_files)
    else:
        log_msg("No items were extracted across the selected platforms.", "bold red")

    return {
        "total_items": len(all_items),
        "platform_counts": platform_counts,
        "saved_files": saved_files,
        "items": all_items,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Combined Multi-Platform E-Commerce Scraper (Amazon, Walmart, AliExpress, Daraz, Flipkart, OLX, Alibaba, Etsy)"
    )
    parser.add_argument(
        "-s", "--platforms",
        type=str,
        default=None,
        help="Platforms to scrape: 'all', comma-separated names (amazon,daraz,olx), or numbers 1-8 (1,4,6)",
    )
    parser.add_argument("-k", "--keyword", type=str, default=None, help="Search keyword")
    parser.add_argument("-u", "--url", type=str, default=None, help="Direct search URL (auto-detects platform)")
    parser.add_argument("-p", "--pages", type=str, default="1", help="Max pages per platform ('1', '5', or 'all')")
    parser.add_argument(
        "-f", "--format",
        type=str,
        default="all",
        choices=["csv", "json", "excel", "all"],
        help="Export format (default: all)",
    )
    parser.add_argument("-o", "--output", type=str, default=None, help="Output base filename (without extension)")
    parser.add_argument("-z", "--zip", type=str, default="10001", help="Amazon delivery ZIP code (default: 10001)")
    parser.add_argument(
        "-m", "--marketplace-only",
        action="store_true",
        help="Walmart: keep only 3rd-party marketplace sellers",
    )

    args = parser.parse_args()

    if args.keyword or args.url or args.platforms:
        if args.url:
            detected = detect_platform_from_url(args.url)
            if not detected:
                log_msg("Could not auto-detect platform from --url.", "bold red")
                sys.exit(1)
            platforms = [detected]
            base_url = args.url
            keyword = args.keyword or ""
        else:
            platforms = parse_platforms_arg(args.platforms or "all")
            if not platforms:
                log_msg("No valid platforms matched --platforms.", "bold red")
                sys.exit(1)
            base_url = ""
            keyword = args.keyword or "laptops"

        pages_raw = str(args.pages).strip().lower()
        is_continuous = pages_raw in ("all", "0", "continuous", "unlimited")
        try:
            max_pages = 9999 if is_continuous else max(1, int(pages_raw))
        except ValueError:
            max_pages = 1
            is_continuous = False

        slug = re.sub(r"[^a-zA-Z0-9]+", "_", keyword or base_url or "combined").strip("_").lower()[:40]
        file_name = args.output or (f"combined_{slug}" if slug else "combined_results")

        config = {
            "platforms": platforms,
            "keyword": keyword,
            "base_url": base_url,
            "zip_code": args.zip,
            "marketplace_only": args.marketplace_only,
            "is_continuous": is_continuous,
            "max_pages": max_pages,
            "export_format": args.format,
            "file_name": file_name,
        }
        run_scraper(config)
    else:
        run_scraper()


if __name__ == "__main__":
    main()
