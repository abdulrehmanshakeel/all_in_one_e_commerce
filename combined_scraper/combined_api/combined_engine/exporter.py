import csv
import json
import os
import re
from typing import Any, Dict, List, Optional, Set

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

EXPORT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "exports")
STATE_FILE = os.path.join(EXPORT_DIR, ".last_export.json")


def ensure_export_dir() -> None:
    os.makedirs(EXPORT_DIR, exist_ok=True)


def sanitize_filename(name: str) -> str:
    base = re.sub(r"[^a-zA-Z0-9_\- ]", "", name or "combined_export").strip()
    base = base.replace(" ", "_")
    return base or "combined_export"


def save_last_export_state(format_type: str, filename: str, file_paths: Dict[str, str]) -> None:
    ensure_export_dir()
    state = {"format": format_type, "filename": filename, "paths": file_paths}
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def get_last_export_state() -> Optional[Dict[str, Any]]:
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None
    return None


def export_to_json(items: List[Dict[str, Any]], filename: str, append_mode: bool = True) -> str:
    ensure_export_dir()
    clean_name = sanitize_filename(filename) + ".json"
    file_path = os.path.join(EXPORT_DIR, clean_name)

    existing_items: List[Dict[str, Any]] = []
    seen_urls: Set[str] = set()

    if append_mode and os.path.exists(file_path):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    existing_items = data
                    seen_urls = {str(x.get("url", "")) for x in existing_items if x.get("url")}
        except Exception:
            pass

    new_items = [item for item in items if item.get("url") not in seen_urls]
    combined = existing_items + new_items

    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(combined, f, indent=4, ensure_ascii=False)

    return file_path


def export_to_csv(items: List[Dict[str, Any]], filename: str, append_mode: bool = True) -> str:
    ensure_export_dir()
    clean_name = sanitize_filename(filename) + ".csv"
    file_path = os.path.join(EXPORT_DIR, clean_name)

    fieldnames = [
        "id",
        "platform",
        "item_id",
        "category",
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
        "query_tag",
        "url",
        "image_url",
        "scraped_at",
    ]
    file_exists = os.path.exists(file_path)
    seen_urls: Set[str] = set()

    if append_mode and file_exists:
        try:
            with open(file_path, "r", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                for r in reader:
                    if r.get("url"):
                        seen_urls.add(r["url"])
        except Exception:
            pass

    new_items = [{k: item.get(k, "") for k in fieldnames} for item in items if item.get("url") not in seen_urls]
    mode = "a" if (append_mode and file_exists) else "w"

    with open(file_path, mode, newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if mode == "w":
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
                uval = ws.cell(row=r, column=15).value
                if uval:
                    seen_urls.add(str(uval).strip())
        except Exception:
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "All Platforms"
            file_exists = False
    else:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "All Platforms"

    if not (append_mode and file_exists):
        headers = [
            ("ID", 18),
            ("Platform", 14),
            ("Item ID", 16),
            ("Category", 18),
            ("Product Title", 46),
            ("Current Price", 14),
            ("Original Price", 14),
            ("Discount", 12),
            ("Rating", 10),
            ("Reviews", 12),
            ("Sales / MOQ", 16),
            ("Seller / Brand", 22),
            ("Location", 18),
            ("Badges / Specs", 28),
            ("Product URL", 38),
            ("Image URL", 30),
            ("Scraped At", 20),
        ]
        header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")

        for col_idx, (htext, width) in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_idx, value=htext)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = align_center
            cell.border = thin_border
            ws.column_dimensions[get_column_letter(col_idx)].width = width
        ws.row_dimensions[1].height = 24
        ws.freeze_panes = "A2"

    new_items = [item for item in items if str(item.get("url", "")).strip() not in seen_urls]
    next_row = ws.max_row + 1 if (append_mode and file_exists and ws.max_row >= 1) else 2

    for idx, item in enumerate(new_items):
        cur_row = next_row + idx
        url_val = str(item.get("url", ""))
        seen_urls.add(url_val.strip())

        ws.cell(row=cur_row, column=1, value=item.get("id", "")).alignment = align_center
        ws.cell(row=cur_row, column=2, value=item.get("platform", "")).alignment = align_center
        ws.cell(row=cur_row, column=3, value=item.get("item_id", "N/A")).alignment = align_center
        ws.cell(row=cur_row, column=4, value=item.get("category", "Electronics")).alignment = align_center
        tcell = ws.cell(row=cur_row, column=5, value=item.get("title", ""))
        tcell.alignment = align_left
        tcell.font = Font(name="Calibri", size=10, bold=True)

        ws.cell(row=cur_row, column=6, value=item.get("price", "N/A")).alignment = align_center
        ws.cell(row=cur_row, column=7, value=item.get("original_price", "N/A")).alignment = align_center
        ws.cell(row=cur_row, column=8, value=item.get("discount", "N/A")).alignment = align_center
        ws.cell(row=cur_row, column=9, value=item.get("rating", "N/A")).alignment = align_center
        ws.cell(row=cur_row, column=10, value=item.get("reviews", "0")).alignment = align_center
        ws.cell(row=cur_row, column=11, value=item.get("sales_or_moq", "N/A")).alignment = align_center
        ws.cell(row=cur_row, column=12, value=item.get("seller_or_brand", "N/A")).alignment = align_left
        ws.cell(row=cur_row, column=13, value=item.get("location", "N/A")).alignment = align_center
        ws.cell(row=cur_row, column=14, value=item.get("badges_or_specs", "None")).alignment = align_left

        ucell = ws.cell(row=cur_row, column=15, value=url_val)
        ucell.alignment = align_left
        if url_val.startswith("http"):
            ucell.hyperlink = url_val
            ucell.font = Font(name="Calibri", size=10, color="2563EB", underline="single")

        ws.cell(row=cur_row, column=16, value=item.get("image_url", "")).alignment = align_left
        ws.cell(row=cur_row, column=17, value=item.get("scraped_at", "")).alignment = align_center

        for c in range(1, 18):
            cell = ws.cell(row=cur_row, column=c)
            cell.border = thin_border
            if c not in (5, 15):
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
