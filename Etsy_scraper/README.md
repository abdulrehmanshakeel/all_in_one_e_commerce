# 🛍️ Etsy Advanced Intelligence Scraper CLI

Real-time, interactive Etsy product search scraper with live terminal tables and multi-format export (**Excel**, **CSV**, **JSON**).

---

## 🚀 Key Features

* **Real-time Terminal Display:** Displays every scraped Etsy product live in a styled table (`Rich` UI) including Product Title, Price, Shop/Seller Name, Rating & Reviews, Badges, and Product Link.
* **Multi-Format Export:**
  * **Excel (`.xlsx`):** Formatted headers with Etsy theme (`#D35400`), auto-fitted columns.
  * **CSV (`.csv`):** UTF-8 encoded with BOM (`utf-8-sig`) for Excel compatibility.
  * **JSON (`.json`):** Clean formatted JSON with complete metadata.
  * **All Formats:** Generates all three simultaneously with a single command.
* **Zero Data Loss (Incremental Auto-Save):** Data is auto-saved on each page. If you press `Ctrl+C` to stop, all scraped items are instantly flushed to disk.
* **Persistent Session & DataDome Challenge Friendly:** Uses a persistent Chrome profile (`~/.etsy_scraper_session`) to retain cookies and easily handle verification challenges.
* **Flexible Modes:** Interactive step-by-step menu OR direct command-line arguments.

---

## 📦 Extracted Data Fields

| Field | Description | Example |
|---|---|---|
| `Product Title` | Full title of the listing | `Personalized Leather Wallet Men Groomsmen Gift` |
| `Current Price` | Listing price with currency | `$24.99` / `PKR 6,950` |
| `Original Price` | Strikethrough price if discounted | `$34.99` |
| `Shop Name` | Etsy Seller / Artisan shop name | `CraftsmanLeatherCo` |
| `Rating & Reviews`| Star score and total review count | `4.9 (2,450)` |
| `Badges` | Special badges | `Bestseller \| Star Seller \| FREE shipping` |
| `Product URL` | Direct listing link | `https://www.etsy.com/listing/...` |
| `Image URL` | High-resolution thumbnail image | `https://i.etsystatic.com/...` |
| `Scraped At` | Timestamp of scraping | `2026-11-30 19:35:00` |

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
Navigate to the directory and run:
```bash
cd Etsy_scraper
python etsy_scraper.py
```
You will be prompted interactively:
1. **Search Target:** Enter keyword (e.g. `leather wallet`, `handmade jewelry`, `vintage jacket`) or a direct Etsy search URL.
2. **Scraping Mode:** Enter number of pages (e.g., 2, 5, 10) or choose continuous scraping.
3. **Export Format:** Choose `[1] All Formats (Excel + CSV + JSON)`, `[2] Excel`, `[3] CSV`, or `[4] JSON`.
4. **File Name:** Press Enter for auto-generated timestamped name or enter a custom name.

---

### Mode 2: Direct Command Line Flags
Run non-interactively using CLI flags:

```bash
# Scrape 2 pages for "leather wallet" and export in all formats:
python etsy_scraper.py --keyword "leather wallet" --pages 2 --format all

# Scrape 5 pages for "handmade jewelry" and save as Excel (.xlsx):
python etsy_scraper.py -k "handmade jewelry" -p 5 -f excel -o my_jewelry

# Scrape direct Etsy search URL:
python etsy_scraper.py --url "https://www.etsy.com/search?q=vintage+watch" --pages 3 -f all
```

---

## ⚡ Live Terminal Preview

During execution, each product is shown live in the terminal:
```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 📦 Etsy Live Scraped Items — Page 1 (64 items on page)                                 │
├────┬──────────────────────────────────┬──────────────┬──────────────────┬──────────────────┤
│ #  │ Product Title                    │ Price        │ Shop Name        │ Rating           │
├────┼──────────────────────────────────┼──────────────┼──────────────────┼──────────────────┤
│ 1  │ Personalized Leather Wallet Men  │ $24.99       │ CraftsmanLeather │ 4.9 (2,450)      │
│ 2  │ Minimalist Bifold Slim Card Case │ $18.50       │ UrbanHide        │ 4.8 (890)        │
└────┴──────────────────────────────────┴──────────────┴──────────────────┴──────────────────┘
```
