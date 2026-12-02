# 🛒 Daraz.pk Advanced Intelligence Scraper CLI

Real-time, interactive **Daraz.pk** product search scraper with live terminal tables and multi-format export (**Excel**, **CSV**, **JSON**).

---

## 🚀 Key Features

* **Real-time Terminal Display:** Displays every scraped Daraz product live in a styled table (`Rich` UI) including Product Title, Price, Discount, Sold Count, Rating, Seller Name, and Product URL.
* **Hybrid AJAX JSON + DOM Extraction:** Captures Daraz's internal catalog JSON (`mods.listItems`) for rich metadata (Seller Name, Brand, Original Price, Exact Rating, Stock status) combined with live DOM slug URLs.
* **Native Next-Button Pagination:** Clicks Daraz's `ant-pagination-next` button so Page 2, 3, 4+ load fresh products cleanly.
* **Multi-Format Export:**
  * **Excel (`.xlsx`):** Formatted headers with Daraz Orange (`#F85606`), auto-fitted columns.
  * **CSV (`.csv`):** UTF-8 encoded with BOM (`utf-8-sig`) for Excel compatibility.
  * **JSON (`.json`):** Clean formatted JSON with complete metadata.
  * **All Formats:** Generates all three simultaneously with a single command.
* **Zero Data Loss (Incremental Auto-Save):** Data is auto-saved on every page. If you press `Ctrl+C` to stop, all scraped items are instantly saved.

---

## 📦 Extracted Data Fields

| Field | Description | Example |
|---|---|---|
| `Item ID` | Unique Daraz product ID | `703680254` |
| `Product Title` | Full title of the product | `Hp Chromebook G8 8th Gen 4Gb DDR4` |
| `Current Price` | Current selling price | `Rs. 13,299` |
| `Original Price` | Price before discount | `Rs. 18,500` |
| `Discount` | Percentage discount | `28% Off` |
| `Sold Count` | Units sold | `867 sold` |
| `Rating` | Average buyer rating | `4.6` |
| `Reviews` | Review count | `257` |
| `Seller Name` | Store / Seller name | `LAPTOPI HUB` |
| `Brand` | Product brand | `HP` / `No Brand` |
| `Location` | Seller province/city | `Punjab` |
| `In Stock` | Stock availability | `Yes` / `No` |
| `Product URL` | Direct Daraz product link | `https://www.daraz.pk/products/...` |
| `Image URL` | Product thumbnail image | `https://pk-live-21.slatic.net/...` |
| `Scraped At` | Timestamp of scraping | `2026-12-01 16:50:00` |

---

## 🛠️ Installation & Setup

1. Make sure Python 3.9+ is installed.
2. Install required dependencies:
```bash
pip install -r requirements.txt
playwright install chromium
```

---

## 💻 How to Run

### Mode 1: Interactive Menu (Recommended)
```bash
cd daraz_scraper
python daraz_scraper.py
```

### Mode 2: Direct Command Line Flags
```bash
# Scrape 2 pages for "laptops" and export in all formats (Excel, CSV, JSON):
python daraz_scraper.py --keyword "laptops" --pages 2 --format all

# Scrape 5 pages for "airpods" and save as Excel (.xlsx):
python daraz_scraper.py -k "airpods" -p 5 -f excel -o daraz_airpods

# Scrape direct Daraz category URL:
python daraz_scraper.py --url "https://www.daraz.pk/smartphones/" --pages 3 -f all
```
