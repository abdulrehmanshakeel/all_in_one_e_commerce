# 🛒 Flipkart Advanced Intelligence Scraper CLI

Real-time, interactive **Flipkart** product search scraper (supports both List View & Grid View) with live terminal tables and multi-format export (**Excel**, **CSV**, **JSON**).

---

## 🚀 Key Features

* **Real-time Terminal Display:** Displays every scraped Flipkart product live in a styled table (`Rich` UI) including Product Title, Current Price, Original Price, Discount, Rating, Reviews Count, and Product URL.
* **Dual Layout Support:** Extracts seamlessly from both Flipkart List View (`laptops`, `mobiles`) and Grid View (`shoes`, `watches`, `clothing`).
* **Multi-Format Export:**
  * **Excel (`.xlsx`):** Formatted headers with Flipkart Blue (`#2874F0`), auto-fitted columns.
  * **CSV (`.csv`):** UTF-8 encoded with BOM (`utf-8-sig`) for Excel compatibility.
  * **JSON (`.json`):** Clean formatted JSON with complete metadata.
  * **All Formats:** Generates all three simultaneously with a single command.
* **Zero Data Loss (Incremental Auto-Save):** Data is auto-saved on every page. If you press `Ctrl+C` to stop, all scraped items are instantly saved.

---

## 📦 Extracted Data Fields

| Field | Description | Example |
|---|---|---|
| `Product ID` | Unique Flipkart PID | `COMHM94A7PHVCQT7` |
| `Product Title` | Full title of the product | `HP 15 (i5 14th Gen) Intel Core 5 120U...` |
| `Current Price` | Current selling price | `₹74,990` |
| `Original Price` | MRP / Price before discount | `₹1,32,489` |
| `Discount` | Percentage discount | `43% off` |
| `Rating` | Average buyer star rating | `4.1` |
| `Ratings Count` | Total ratings count | `1,293` |
| `Reviews Count` | Total written reviews | `84` |
| `Key Highlights` | Specifications & warranty bullets | `Intel Core 5 Processor \| 24 GB DDR5 RAM...` |
| `Offers & Badges` | Deal / Exchange / Stock badges | `Hot Deal \| Only 4 left` |
| `Product URL` | Clean direct Flipkart link | `https://www.flipkart.com/.../p/...?pid=...` |
| `Image URL` | Product thumbnail image | `https://rukminim2.flixcart.com/...` |
| `Scraped At` | Timestamp of scraping | `2026-12-01 17:15:00` |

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
cd flipkart_scraper
python flipkart_scraper.py
```

### Mode 2: Direct Command Line Flags
```bash
# Scrape 2 pages for "laptops" and export in all formats (Excel, CSV, JSON):
python flipkart_scraper.py --keyword "laptops" --pages 2 --format all

# Scrape 5 pages for "shoes" and save as Excel (.xlsx):
python flipkart_scraper.py -k "shoes" -p 5 -f excel -o flipkart_shoes

# Scrape direct Flipkart search or category URL:
python flipkart_scraper.py --url "https://www.flipkart.com/search?q=iphone" --pages 3 -f all
```
