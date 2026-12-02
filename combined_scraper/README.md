# Combined Multi-Platform E-Commerce Scraper

Unified Playwright + BeautifulSoup scraper combining all 8 platforms into a single interface with a shared schema, live Rich terminal tables, per-platform session isolation, fault isolation, and multi-sheet Excel / CSV / JSON export.

## Supported Platforms

1. **Amazon** (`amazon.com`) — Homepage warm-up, ZIP delivery setup, sponsored & organic listing extraction, Next-button pagination.
2. **Walmart** (`walmart.com`) — `__NEXT_DATA__` JSON extraction (`searchResult.itemStacks`), optional 3rd-party Marketplace filter, `paginationV2` pagination.
3. **AliExpress** (`aliexpress.com`) — Wholesale keyword slugs, card walking, `.comet-pagination-next` + `?page=` fallback.
4. **Daraz** (`daraz.pk`) — XHR `ajax=true` JSON interception (`mods.listItems`) + DOM fallback, Ant Design pagination.
5. **Flipkart** (`flipkart.com`) — Dual List + Grid view extraction (`div[data-id]`), `?page=` pagination.
6. **OLX** (`olx.com.pk`) — `li[aria-label="Listing"]` card parsing + price/location/date extraction, `?page=` pagination.
7. **Alibaba** (`alibaba.com`) — `.search-card-e-wrapper` extraction, SPA Next-button pagination, manual CAPTCHA wait hook.
8. **Etsy** (`etsy.com`) — `.wt-listing-card` / `.v2-listing-card` extraction, DataDome manual verification pause hook.

## Files

- `combined_scraper.py` — Interactive menu, CLI runner, per-platform browser context manager, incremental saver.
- `platforms.py` — Modular platform adapters (`PLATFORM_ORDER`, `PLATFORM_META`, `PLATFORM_SCRAPERS`, `detect_platform_from_url`).
- `exporter.py` — Unified 15-column schema (`UNIFIED_KEYS`), live Rich table display, CSV / JSON / multi-sheet Excel writer.
- `requirements.txt` — Python dependencies.

## Usage

### Interactive Mode
```bash
python combined_scraper.py
```

### CLI Mode
```bash
# Scrape all 8 platforms for 2 pages each and export CSV + JSON + Excel
python combined_scraper.py -s all -k "wireless headphones" -p 2 -f all -o headphones_all

# Scrape specific platforms (by name or numbers 1-8)
python combined_scraper.py -s amazon,daraz,olx -k "laptops" -p 1 -f excel -o laptops_compare
python combined_scraper.py -s 1,4,6 -k "gaming mouse" -p 2

# Scrape from a direct URL (auto-detects platform)
python combined_scraper.py -u "https://www.daraz.pk/catalog/?q=smart+watch" -p 2 -f all
```

## Output Schema

Every scraped record uses 15 unified columns:
`platform`, `item_id`, `title`, `price`, `original_price`, `discount`, `rating`, `reviews`, `sales_or_moq`, `seller_or_brand`, `location`, `badges_or_specs`, `url`, `image`, `scraped_at`.

Excel (`.xlsx`) exports include an **`All Platforms`** combined worksheet followed by an individual worksheet for each scraped platform.
