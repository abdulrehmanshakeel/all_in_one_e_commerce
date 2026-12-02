import os
import csv
import json
from datetime import datetime
from typing import List, Dict, Any, Optional, Set
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

EXPORT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "exports")
STATE_FILE = os.path.join(EXPORT_DIR, ".last_export.json")

LISTING_FIELDS = [
    "id",
    "item_id",
    "category",
    "title",
    "price",
    "shipping",
    "condition",
    "buying_format",
    "watchers_or_sold",
    "seller",
    "seller_rating",
    "location",
    "specs",
    "promo_or_badges",
    "sponsored",
    "url",
    "image_url",
    "scraped_at",
]


def ensure_export_dir() -> str:
    os.makedirs(EXPORT_DIR, exist_ok=True)
    return EXPORT_DIR


def sanitize_filename(name: str) -> str:
    for ext in [".xlsx", ".xls", ".csv", ".json"]:
        if name.lower().endswith(ext):
            name = name[:-len(ext)]
    for ch in '<>:"/\\|?*':
        name = name.replace(ch, "_")
    return name.strip() or "ebay_listings"


def get_last_export_state() -> Optional[Dict[str, Any]]:
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None
    return None


def save_last_export_state(format_type: str, filename: str, file_paths: Dict[str, str]) -> None:
    ensure_export_dir()
    try:
        data = {
            "format": format_type,
            "filename": filename,
            "file_paths": file_paths,
            "last_updated": datetime.now().isoformat(),
        }
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass


def export_to_json(items: List[Dict[str, Any]], filename: str, append_mode: bool = True) -> str:
    ensure_export_dir()
    clean_name = sanitize_filename(filename) + ".json"
    file_path = os.path.join(EXPORT_DIR, clean_name)

    existing_items: List[Dict[str, Any]] = []
    seen_urls: Set[str] = set()

    if append_mode and os.path.exists(file_path):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                existing_items = json.load(f)
                seen_urls = {str(i.get("url", "")).strip() for i in existing_items if i.get("url")}
        except Exception:
            existing_items = []

    new_to_add = [it for it in items if str(it.get("url", "")).strip() not in seen_urls]
    combined = existing_items + new_to_add

    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(combined, f, indent=2, ensure_ascii=False)

    return file_path


def export_to_csv(items: List[Dict[str, Any]], filename: str, append_mode: bool = True) -> str:
    ensure_export_dir()
    clean_name = sanitize_filename(filename) + ".csv"
    file_path = os.path.join(EXPORT_DIR, clean_name)

    seen_urls: Set[str] = set()
    file_exists = os.path.exists(file_path)

    if append_mode and file_exists:
        try:
            with open(file_path, "r", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                seen_urls = {str(row.get("url", "")).strip() for row in reader if row.get("url")}
        except Exception:
            seen_urls = set()

    new_items = [it for it in items if str(it.get("url", "")).strip() not in seen_urls]

    mode = "a" if (append_mode and file_exists) else "w"
    with open(file_path, mode, newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=LISTING_FIELDS, extrasaction="ignore")
        if not (append_mode and file_exists):
            writer.writeheader()
        for item in new_items:
            writer.writerow(item)

    return file_path


def export_to_excel(items: List[Dict[str, Any]], filename: str, append_mode: bool = True) -> str:
    ensure_export_dir()
    clean_name = sanitize_filename(filename) + ".xlsx"
    file_path = os.path.join(EXPORT_DIR, clean_name)

    file_exists = os.path.exists(file_path)
    seen_urls: Set[str] = set()

    thin_border = Border(
        left=Side(style="thin", color="E5E7EB"),
        right=Side(style="thin", color="E5E7EB"),
        top=Side(style="thin", color="E5E7EB"),
        bottom=Side(style="thin", color="E5E7EB"),
    )
    align_center = Alignment(horizontal="center", vertical="center")
    align_left = Alignment(horizontal="left", vertical="center")
    row_font = Font(name="Calibri", size=10)

    if append_mode and file_exists:
        try:
            wb = openpyxl.load_workbook(file_path)
            ws = wb.active
            for r in range(2, ws.max_row + 1):
                url_val = ws.cell(row=r, column=16).value
                if url_val:
                    seen_urls.add(str(url_val).strip())
        except Exception:
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "eBay Listings"
            file_exists = False
    else:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "eBay Listings"

    if not (append_mode and file_exists):
        headers = [
            ("ID", 18),
            ("Item ID", 15),
            ("Category", 18),
            ("Title", 48),
            ("Price", 14),
            ("Shipping", 20),
            ("Condition", 20),
            ("Buying Format", 16),
            ("Watchers / Sold", 20),
            ("Seller", 20),
            ("Seller Rating", 20),
            ("Location", 16),
            ("Specs", 18),
            ("Promo / Badges", 22),
            ("Sponsored", 12),
            ("URL", 38),
            ("Image URL", 32),
            ("Scraped At", 20),
        ]
        header_fill = PatternFill(start_color="0064D2", end_color="0064D2", fill_type="solid")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")

        for col_idx, (header_text, width) in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_idx, value=header_text)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = align_center
            ws.column_dimensions[get_column_letter(col_idx)].width = width
        ws.row_dimensions[1].height = 26
        ws.freeze_panes = "A2"

    new_items = [it for it in items if str(it.get("url", "")).strip() not in seen_urls]
    start_row = ws.max_row + 1

    for idx, item in enumerate(new_items):
        cur_row = start_row + idx
        ws.cell(row=cur_row, column=1, value=item.get("id", "")).alignment = align_center
        ws.cell(row=cur_row, column=2, value=item.get("item_id", "")).alignment = align_center
        ws.cell(row=cur_row, column=3, value=item.get("category", "")).alignment = align_center

        title_cell = ws.cell(row=cur_row, column=4, value=item.get("title", ""))
        title_cell.font = Font(name="Calibri", size=10, bold=True)
        title_cell.alignment = align_left

        ws.cell(row=cur_row, column=5, value=item.get("price", "")).alignment = align_center
        ws.cell(row=cur_row, column=6, value=item.get("shipping", "")).alignment = align_left
        ws.cell(row=cur_row, column=7, value=item.get("condition", "")).alignment = align_center
        ws.cell(row=cur_row, column=8, value=item.get("buying_format", "")).alignment = align_center
        ws.cell(row=cur_row, column=9, value=item.get("watchers_or_sold", "")).alignment = align_center
        ws.cell(row=cur_row, column=10, value=item.get("seller", "")).alignment = align_left
        ws.cell(row=cur_row, column=11, value=item.get("seller_rating", "")).alignment = align_center
        ws.cell(row=cur_row, column=12, value=item.get("location", "")).alignment = align_center
        ws.cell(row=cur_row, column=13, value=item.get("specs", "")).alignment = align_left
        ws.cell(row=cur_row, column=14, value=item.get("promo_or_badges", "")).alignment = align_left
        ws.cell(row=cur_row, column=15, value=item.get("sponsored", "")).alignment = align_center

        url = item.get("url", "")
        url_cell = ws.cell(row=cur_row, column=16, value=url)
        if url and url.startswith("http"):
            url_cell.hyperlink = url
            url_cell.font = Font(name="Calibri", size=10, color="2563EB", underline="single")

        ws.cell(row=cur_row, column=17, value=item.get("image_url", "")).alignment = align_left
        ws.cell(row=cur_row, column=18, value=item.get("scraped_at", "")).alignment = align_center

        for c in range(1, 19):
            cell = ws.cell(row=cur_row, column=c)
            cell.border = thin_border
            if c not in (4, 16):
                cell.font = row_font
        ws.row_dimensions[cur_row].height = 20

    wb.save(file_path)
    return file_path


def export_data(items: List[Dict[str, Any]], format_type: str, filename: str, append_mode: bool = True) -> Dict[str, str]:
    fmt = format_type.lower()
    results: Dict[str, str] = {}

    if fmt in ("excel", "xlsx"):
        results["excel"] = export_to_excel(items, filename, append_mode=append_mode)
    elif fmt == "csv":
        results["csv"] = export_to_csv(items, filename, append_mode=append_mode)
    elif fmt == "json":
        results["json"] = export_to_json(items, filename, append_mode=append_mode)
    elif fmt == "all":
        results["excel"] = export_to_excel(items, filename, append_mode=append_mode)
        results["csv"] = export_to_csv(items, filename, append_mode=append_mode)
        results["json"] = export_to_json(items, filename, append_mode=append_mode)

    if results:
        save_last_export_state(format_type, filename, results)

    return results
