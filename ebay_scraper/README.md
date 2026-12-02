# eBay Advanced Scraper CLI

Standalone Playwright + BeautifulSoup eBay product scraper with live Rich terminal tables, multi-page pagination, optional condition filtering, manual challenge pause support, and CSV / JSON / Excel export.

## Features

- **Custom Keyword & Direct URL Support:** Search by keyword or paste any eBay search/category URL.
- **Modern + Legacy Layout Support:** Extracts eBay's modern `ul.srp-results li.s-card` cards with fallback support for `li.s-item`.
- **Rich Data Fields:** Item ID, Title, Price, Shipping/Delivery, Condition, Buying Format (`Buy It Now` / `Best Offer` / Bids), Watchers/Sold Count, Seller & Feedback %, Location, Specs, Promo/Badges, Sponsored flag, Clean URL, Image URL, and Timestamp.
- **Ctrl+C Safe Incremental Export:** Auto-saves after every scraped page to `.csv`, `.json`, and `.xlsx`.

## Setup

```bash
pip install -r requirements.txt
python -m playwright install chromium
```

## Usage

### Interactive Mode
```bash
python ebay_scraper.py
```

### CLI Mode
```bash
# Scrape 2 pages of laptops and save CSV + JSON + Excel
python ebay_scraper.py -k "laptops" -p 2 -f all -o ebay_laptops

# Filter by condition (new, refurbished, used, all)
python ebay_scraper.py -k "iphone 15" -c refurbished -p 2 -f excel

# Scrape directly from an eBay URL
python ebay_scraper.py -u "https://www.ebay.com/sch/i.html?_nkw=watches" -p 3 -f json
```
