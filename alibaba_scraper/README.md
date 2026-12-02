# 🌐 Alibaba Advanced Intelligence Scraper CLI

Real-time, interactive Alibaba product search scraper with live terminal tables and multi-format export (**Excel**, **CSV**, **JSON**).

---

## 🚀 Key Features

* **Real-time Terminal Display:** Shows each scraped product live in a styled table (`Rich` UI) including Product Title, Price Range, MOQ, Supplier, Verified status, and Link.
* **Multi-Format Export:**
  * **Excel (`.xlsx`):** Formatted and auto-fitted table headers with dark blue theme.
  * **CSV (`.csv`):** UTF-8 encoded with BOM (`utf-8-sig`) for Excel compatibility.
  * **JSON (`.json`):** Formatted JSON structure with full metadata.
  * **All Formats:** Generates all three simultaneously with a single command.
* **Zero Data Loss (Incremental Auto-Save):** Data is saved on every page and flushed instantly if interrupted with `Ctrl+C`.
* **Persistent Session & Anti-Bot Handling:** Uses a persistent Chrome browser profile to preserve session tokens and handle verification challenges.
* **Flexible Modes:** Interactive step-by-step menu OR direct command-line arguments.

---

## 📦 Extracted Data Fields

| Field | Description | Example |
|---|---|---|
| `Product Title` | Full title of product listing | `15.6 inch Core i7 Gaming Laptop 16GB RAM` |
| `Price / Range` | Wholesale price or tiered range | `$180.00 - $250.00 / piece` |
| `MOQ` | Minimum Order Quantity | `Min. order: 2 pieces` |
| `Supplier Name` | Manufacturer / Company name | `Shenzhen Top Technology Co., Ltd.` |
| `Years` | Years active on Alibaba | `6 yrs` |
| `Country` | Supplier registration country | `CN` |
| `Verified` | Alibaba Verified Supplier badge | `Yes` / `No` |
| `Trade Assurance`| Protected by Trade Assurance | `Yes` / `No` |
| `Rating` | Star rating & review score | `4.9` |
| `Product URL` | Direct product listing link | `https://www.alibaba.com/product-detail/...` |
| `Image URL` | High-resolution thumbnail image | `https://s.alicdn.com/...` |
| `Scraped At` | Timestamp of scraping | `2026-11-30 18:30:00` |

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
Simply run the script with no arguments:
```bash
python alibaba_scraper.py
```
You will be prompted interactively:
1. **Search Target:** Enter keyword (e.g. `laptop`, `smart watch`, `shoes`) or a direct Alibaba URL.
2. **Scraping Mode:** Choose page limit (e.g., 2, 5 pages) or Continuous Scraping.
3. **Export Format:** Choose `[1] All Formats (Excel + CSV + JSON)`, `[2] Excel`, `[3] CSV`, or `[4] JSON`.
4. **File Name:** Press Enter for auto-generated timestamped name or enter a custom name.

---

### Mode 2: Command Line Flags
Run non-interactively using CLI flags:

```bash
# Scrape 2 pages for "laptop" and export in all formats (Excel, CSV, JSON)
python alibaba_scraper.py --keyword "laptop" --pages 2 --format all

# Scrape 5 pages for "smart watch" and save as Excel (.xlsx)
python alibaba_scraper.py -k "smart watch" -p 5 -f excel -o my_watches

# Scrape direct Alibaba search URL
python alibaba_scraper.py --url "https://www.alibaba.com/trade/search?tab=all&searchText=drone" --pages 3 -f all
```

---

## ⚡ Live Terminal Preview

During execution, as products are retrieved, a live formatted table appears directly in the terminal:
```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 📦 Alibaba Live Scraped Items — Page 1 (48 items on page)                              │
├────┬──────────────────────────────────┬────────────────────┬──────────────┬────────────────┤
│ #  │ Product Title                    │ Price Range / Unit │ MOQ          │ Supplier       │
├────┼──────────────────────────────────┼────────────────────┼──────────────┼────────────────┤
│ 1  │ 15.6 Inch Gaming Laptop i7 16GB  │ $220.00 - $280.00  │ Min: 1 piece │ Shenzhen Co... │
│ 2  │ Ultrabook Slim 14 Inch Win 11    │ $160.00 - $195.00  │ Min: 5 pcs   │ Guangzhou T... │
└────┴──────────────────────────────────┴────────────────────┴──────────────┴────────────────┘
```
And a live status summary showing:
* **Total Scraped So Far**
* **Current Page / Total Target**
* **Auto-saved output files**
