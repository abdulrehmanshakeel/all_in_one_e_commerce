# 🛒 Walmart Marketplace Advanced Intelligence Scraper CLI

Real-time, interactive **Walmart & Walmart Marketplace** product search scraper with live terminal tables and multi-format export (**Excel**, **CSV**, **JSON**).

---

## 🚀 Key Features

* **Real-time Terminal Display:** Displays every scraped Walmart product live in a styled table (`Rich` UI) including Product Title, Price, Original Price, Rating, Reviews, Seller Name, and Product URL.
* **Marketplace Seller Identification:** Extracts exact `sellerName` (e.g., `Walmart.com` vs 3rd-party Marketplace sellers) with an optional `--marketplace-only` filter.
* **Multi-Format Export:**
  * **Excel (`.xlsx`):** Formatted headers with Walmart Blue (`#0071DC`), auto-fitted columns.
  * **CSV (`.csv`):** UTF-8 encoded with BOM (`utf-8-sig`) for Excel compatibility.
  * **JSON (`.json`):** Clean formatted JSON with complete metadata.
  * **All Formats:** Generates all three simultaneously with a single command.
* **Zero Data Loss (Incremental Auto-Save):** Data is auto-saved on every page. If you press `Ctrl+C` to stop, all scraped items are instantly saved.
* **High-Accuracy Extraction:** Reads structured `__NEXT_DATA__` JSON directly from Walmart search pages (with DOM fallback).

---

## 📦 Extracted Data Fields

| Field | Description | Example |
|---|---|---|
| `Product Title` | Full title of the product | `ASUS Chromebook CX15 Laptop, 15.6" FHD Display...` |
| `Current Price` | Current selling price | `$197.00` |
| `Original Price` | Was / comparison price | `$219.00` |
| `Rating` | Average buyer star rating | `4.3` |
| `Reviews Count` | Total number of customer reviews | `2,844` |
| `Seller Name` | Direct Walmart or 3rd-party seller | `Walmart.com` / `Tech Deals LLC` |
| `Marketplace Seller` | Whether sold by a 3rd-party seller | `Yes` / `No` |
| `Availability` | Stock status | `In stock` |
| `Fulfillment & Badges`| Shipping, pickup & promo flags | `Free shipping, arrives tomorrow \| Rollback` |
| `Sponsored` | Whether listing is sponsored | `Yes` / `No` |
| `Product URL` | Direct Walmart product link | `https://www.walmart.com/ip/...` |
| `Image URL` | Product thumbnail image | `https://i5.walmartimages.com/...` |
| `Scraped At` | Timestamp of scraping | `2026-12-01 16:05:00` |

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
cd walmart_scraper
python walmart_scraper.py
```

### Mode 2: Direct Command Line Flags
```bash
# Scrape 2 pages for "laptops" (Walmart + Marketplace) and export in all formats:
python walmart_scraper.py --keyword "laptops" --pages 2 --format all

# Scrape 3rd-party Marketplace sellers only and save as Excel (.xlsx):
python walmart_scraper.py -k "laptops" -p 3 -f excel --marketplace-only

# Scrape direct Walmart search URL:
python walmart_scraper.py --url "https://www.walmart.com/search?q=coffee+maker" --pages 2 -f all
```
