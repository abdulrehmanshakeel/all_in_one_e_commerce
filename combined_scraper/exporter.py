"""
Unified Terminal Display & Multi-Format Exporter (Excel, CSV, JSON)
for Combined Multi-Platform Scraper.
"""

import csv
import json
from datetime import datetime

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

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False


UNIFIED_KEYS = [
    "platform",
    "item_id",
    "title",
    "price",
    "original_price",
    "discount",
    "rating",
    "reviews",
    "sales_or_moq",
    "seller_or_brand",
    "location",
    "badges_or_specs",
    "url",
    "image",
    "scraped_at",
]

EXCEL_HEADERS = [
    "Platform",
    "Item ID",
    "Product Title",
    "Current Price",
    "Original Price",
    "Discount",
    "Rating",
    "Reviews",
    "Sales / MOQ",
    "Seller / Brand",
    "Location",
    "Badges / Specs",
    "Product URL",
    "Image URL",
    "Scraped At",
]


def make_unified_record(
    platform,
    title,
    url,
    item_id="N/A",
    price="N/A",
    original_price="N/A",
    discount="N/A",
    rating="N/A",
    reviews="0",
    sales_or_moq="N/A",
    seller_or_brand="N/A",
    location="N/A",
    badges_or_specs="None",
    image="N/A",
):
    """Builds a normalized product dict conforming to UNIFIED_KEYS."""
    return {
        "platform": platform,
        "item_id": str(item_id or "N/A"),
        "title": str(title or "").strip(),
        "price": str(price or "N/A").strip(),
        "original_price": str(original_price or "N/A").strip(),
        "discount": str(discount or "N/A").strip(),
        "rating": str(rating or "N/A").strip(),
        "reviews": str(reviews or "0").strip(),
        "sales_or_moq": str(sales_or_moq or "N/A").strip(),
        "seller_or_brand": str(seller_or_brand or "N/A").strip(),
        "location": str(location or "N/A").strip(),
        "badges_or_specs": str(badges_or_specs or "None").strip(),
        "url": str(url or "N/A").strip(),
        "image": str(image or "N/A").strip(),
        "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def display_items_terminal(platform_label, items, page_num, total_platform, total_all, config):
    """Prints live scraped items and progress in real-time to the terminal."""
    if HAS_RICH:
        table = Table(
            title=f"📦 [{platform_label}] Live Scraped Items — Page {page_num} ({len(items)} new items)",
            box=box.MINIMAL_DOUBLE_HEAD,
            header_style="bold green"
        )
        table.add_column("#", style="dim", width=4)
        table.add_column("Platform", style="bold magenta", width=11, no_wrap=True)
        table.add_column("Product Title", style="cyan", max_width=36, no_wrap=True, overflow="ellipsis")
        table.add_column("Price", style="bold yellow", width=13, no_wrap=True)
        table.add_column("Rating", style="bold green", width=6, no_wrap=True)
        table.add_column("Sales/MOQ", style="blue", max_width=14, no_wrap=True, overflow="ellipsis")
        table.add_column("Seller/Loc", style="white", max_width=18, no_wrap=True, overflow="ellipsis")
        table.add_column("Product URL", style="dim underline", max_width=30, no_wrap=True, overflow="ellipsis")

        start_idx = total_all - len(items) + 1
        for offset, item in enumerate(items):
            seller_loc = item["seller_or_brand"] if item["seller_or_brand"] != "N/A" else item["location"]
            table.add_row(
                str(start_idx + offset),
                item["platform"],
                item["title"],
                item["price"],
                item["rating"],
                item["sales_or_moq"],
                seller_loc,
                item["url"],
            )
        console.print(table)

        progress_text = Text()
        progress_text.append("• Active Platform:       ", style="bold")
        progress_text.append(f"{platform_label} (Scraped on platform: {total_platform:,})\n", style="bold magenta")
        progress_text.append("• Search Target:         ", style="bold")
        progress_text.append(f"{config.get('keyword') or config.get('base_url')}\n", style="bold cyan")
        progress_text.append("• Current Page:          ", style="bold")
        if not config.get("is_continuous"):
            progress_text.append(f"Page {page_num} of {config['max_pages']}\n", style="bold yellow")
        else:
            progress_text.append(f"Page {page_num} (Continuous Mode)\n", style="bold yellow")
        progress_text.append("• Combined Total So Far: ", style="bold")
        progress_text.append(f"{total_all:,} products\n", style="bold green")
        progress_text.append("• Export Format:         ", style="bold")
        progress_text.append(f"{config['export_format'].upper()}\n", style="bold white")

        console.print(Panel(progress_text, title=f"📊 Live Combined Progress — {platform_label} (Page {page_num})", box=box.ROUNDED))
    else:
        print(f"\n{'=' * 75}")
        print(f"--- [{platform_label}] Page {page_num}: Found {len(items)} items ---")
        print(f"{'=' * 75}")
        start_idx = total_all - len(items) + 1
        for offset, item in enumerate(items):
            print(f"[{start_idx + offset:3d}] [{item['platform']}] {item['title'][:60]}")
            print(f"      Price: {item['price']} | Rating: {item['rating']} | Sales: {item['sales_or_moq']}")
            print(f"      URL: {item['url']}")
            print("-" * 55)
        print(f"\n📊 Combined Total So Far: {total_all:,} items\n{'=' * 75}\n")


def _write_excel_sheet(ws, rows, header_hex="1F497D"):
    """Writes header + data rows onto an openpyxl worksheet with styled header and auto column widths."""
    ws.append(EXCEL_HEADERS)
    header_fill = PatternFill(start_color=header_hex, end_color=header_hex, fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")

    for col_num in range(1, len(EXCEL_HEADERS) + 1):
        cell = ws.cell(row=1, column=col_num)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for item in rows:
        ws.append([item.get(k, "") for k in UNIFIED_KEYS])

    for col in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        col_letter = openpyxl.utils.get_column_letter(col[0].column)
        ws.column_dimensions[col_letter].width = min(max_len + 3, 50)


def save_data(data, format_type, base_filename):
    """Saves accumulated data into requested formats (Excel, CSV, JSON, or All)."""
    if not data:
        return []

    saved_files = []

    if format_type in ("csv", "all"):
        csv_file = f"{base_filename}.csv"
        with open(csv_file, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=UNIFIED_KEYS)
            writer.writeheader()
            writer.writerows(data)
        saved_files.append(csv_file)

    if format_type in ("json", "all"):
        json_file = f"{base_filename}.json"
        with open(json_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        saved_files.append(json_file)

    if format_type in ("excel", "all"):
        if HAS_OPENPYXL:
            xlsx_file = f"{base_filename}.xlsx"
            wb = openpyxl.Workbook()
            ws_all = wb.active
            ws_all.title = "All Platforms"
            _write_excel_sheet(ws_all, data, header_hex="1F497D")

            # Add one sheet per scraped platform when multiple platforms exist
            by_platform = {}
            for row in data:
                by_platform.setdefault(row.get("platform", "Other"), []).append(row)

            if len(by_platform) > 1:
                for plat_name, plat_rows in by_platform.items():
                    safe_sheet = plat_name[:31]
                    ws_p = wb.create_sheet(title=safe_sheet)
                    _write_excel_sheet(ws_p, plat_rows, header_hex="2C3E50")

            wb.save(xlsx_file)
            saved_files.append(xlsx_file)
        else:
            if HAS_RICH:
                console.print("[yellow]openpyxl not found; Excel saved as CSV instead[/yellow]")
            csv_file = f"{base_filename}.csv"
            if csv_file not in saved_files:
                with open(csv_file, "w", newline="", encoding="utf-8-sig") as f:
                    writer = csv.DictWriter(f, fieldnames=UNIFIED_KEYS)
                    writer.writeheader()
                    writer.writerows(data)
                saved_files.append(csv_file)

    return saved_files
