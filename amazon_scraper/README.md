# 📦 Amazon Advanced Intelligence Scraper CLI

Real-time, interactive **Amazon** product search scraper with automatic US delivery ZIP setup, live terminal tables, and multi-format export (**Excel**, **CSV**, **JSON**).

---

## 🚀 Key Features

* **Real-time Terminal Display:** Displays every scraped Amazon product live in a styled table (`Rich` UI) including Title, Current Price, Original Price, Rating, Reviews, Monthly Sales (`2K+ bought in past month`), and canonical `/dp/ASIN` URL.
* **Automatic US Delivery ZIP (`10001`):** Automatically sets Amazon's delivery location to New York (`10001`) so US prices, Prime badges, and shipping estimates unlock even from outside the US.
* **Multi-Format Export:**
  * **Excel (`.xlsx`):** Formatted headers with Amazon theme (`#232F3E`), auto-fitted columns.
  * **CSV (`.csv`):** UTF-8 encoded with BOM (`utf-8-sig`) for Excel compatibility.
  * **JSON (`.json`):** Clean formatted JSON with complete metadata.
  * **All Formats:** Generates all three simultaneously with a single command.
* **Zero Data Loss (Incremental Auto-Save):** Data is auto-saved on every page. If you press `Ctrl+C` to stop, all scraped items are instantly saved.
* **Smart Pagination:** Uses Amazon's native `s-pagination-next` button with direct URL fallback.

---

## 📦 Extracted Data Fields

| Field | Description | Example |
|---|---|---|
| `ASIN` | Unique Amazon Standard ID | `B0GR1JTFP8` |
| `Product Title` | Full title of the product listing | `Apple 2026 MacBook Air 13-inch Laptop...` |
| `Current Price` | Current selling price | `$1,234.00` |
| `Original Price` | List / Was price before discount | `$1,299.00` |
| `Rating` | Average star rating | `4.7` |
| `Reviews Count` | Total customer reviews | `159` / `2.8K` |
| `Bought Past Month` | Monthly sales velocity badge | `2K+ bought in past month` |
| `Prime` | Prime eligibility | `Yes` / `No` |
| `Badge` | Special badge | `Overall Pick` / `Best Seller` |
| `Delivery Info` | Delivery text shown on listing | `FREE delivery Wed, Dec 3` |
| `Sponsored` | Whether listing is sponsored | `Yes` / `No` |
| `Product URL` | Canonical clean product URL | `https://www.amazon.com/dp/B0GR1JTFP8` |
| `Image URL` | Product thumbnail image | `https://m.media-amazon.com/images/...` |
| `Scraped At` | Timestamp of scraping | `2026-12-01 16:18:00` |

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
cd amazon_scraper
python amazon_scraper.py
```

### Mode 2: Direct Command Line Flags
```bash
# Scrape 2 pages for "laptops" and export in all formats (Excel, CSV, JSON):
python amazon_scraper.py --keyword "laptops" --pages 2 --format all

# Scrape 5 pages for "wireless earbuds" and save as Excel (.xlsx):
python amazon_scraper.py -k "wireless earbuds" -p 5 -f excel -o amazon_earbuds

# Scrape direct Amazon search URL:
python amazon_scraper.py --url "https://www.amazon.com/s?k=gaming+mouse" --pages 3 -f all
```
