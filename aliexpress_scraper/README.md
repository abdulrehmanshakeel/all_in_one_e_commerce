# 🛒 AliExpress Advanced Intelligence Scraper CLI

Real-time, interactive AliExpress product search scraper with live terminal tables and multi-format export (**Excel**, **CSV**, **JSON**).

---

## 🚀 Key Features

* **Real-time Terminal Display:** Displays every scraped AliExpress product live in a styled table (`Rich` UI) including Product Title, Price, Original Price, Discount, Sold Count, Rating, and Product Link.
* **Multi-Format Export:**
  * **Excel (`.xlsx`):** Formatted headers with AliExpress theme (`#E62E04`), auto-fitted columns.
  * **CSV (`.csv`):** UTF-8 encoded with BOM (`utf-8-sig`) for Excel compatibility.
  * **JSON (`.json`):** Clean formatted JSON with complete metadata.
  * **All Formats:** Generates all three simultaneously with a single command.
* **Zero Data Loss (Incremental Auto-Save):** Data is auto-saved on every page. If you press `Ctrl+C` to stop, all scraped items are instantly flushed to disk.
* **Smart Next-Button + URL Pagination:** Automatically clicks AliExpress pagination controls (`.comet-pagination-next`) with direct URL fallback.
* **Smart Input Handling:** Automatically detects whether you entered a search keyword or a full AliExpress URL.

---

## 📦 Extracted Data Fields

| Field | Description | Example |
|---|---|---|
| `Product Title` | Full title of the product listing | `Intel Core i9 10980HK 14.1 Inch Gaming Laptop` |
| `Current Price` | Current discounted price | `Rs.99,929.02` / `$359.00` |
| `Original Price` | Original price before discount | `Rs.202,757.90` |
| `Discount` | Percentage discount | `-50%` |
| `Sold Count` | Units sold | `1,000+ sold` |
| `Rating` | Buyer star rating | `4.9` |
| `Shipping & Promos`| Free shipping / coin / promo badges | `Free shipping \| Extra 2% off with coins` |
| `Store` | Seller store name (when shown) | `Tech Global Store` |
| `Product URL` | Clean direct listing link | `https://www.aliexpress.com/item/1005013111062280.html` |
| `Image URL` | Product thumbnail image | `https://ae-pic-a1.aliexpress-media.com/...` |
| `Scraped At` | Timestamp of scraping | `2026-12-01 15:35:00` |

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
cd aliexpress_scraper
python aliexpress_scraper.py
```
You will be prompted interactively:
1. **Search Target:** Enter keyword (e.g. `laptops`, `smart watch`, `shoes`) or a direct AliExpress search URL.
2. **Scraping Mode:** Enter number of pages (e.g., `2`, `5`, `10`) or choose continuous scraping.
3. **Export Format:** Choose `[1] All Formats (Excel + CSV + JSON)`, `[2] Excel`, `[3] CSV`, or `[4] JSON`.
4. **File Name:** Press Enter for auto-generated timestamped name or enter a custom name.

### Mode 2: Direct Command Line Flags
```bash
# Scrape 2 pages for "laptops" and export in all formats (Excel, CSV, JSON):
python aliexpress_scraper.py --keyword "laptops" --pages 2 --format all

# Scrape 5 pages for "smart watch" and save as Excel (.xlsx):
python aliexpress_scraper.py -k "smart watch" -p 5 -f excel -o aliexpress_watches

# Scrape direct AliExpress search URL:
python aliexpress_scraper.py --url "https://www.aliexpress.com/w/wholesale-drone.html" --pages 3 -f all
```
