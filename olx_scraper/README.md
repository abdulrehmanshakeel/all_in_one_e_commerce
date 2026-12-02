# 📦 OLX Pakistan Advanced Intelligence Scraper CLI

Real-time, interactive **OLX Pakistan** classifieds scraper with live terminal tables and multi-format export (**Excel**, **CSV**, **JSON**).

---

## 🚀 Key Features

* **Real-time Terminal Display:** Displays every scraped OLX listing live in a styled table (`Rich` UI) including Ad Title, Price, Location, Posted Time, Featured Status, and Ad URL.
* **Keyword & Category / City URLs:** Search by any keyword (`laptops`, `iphone 15`, `honda civic`) or paste any OLX category/city URL (`https://www.olx.com.pk/lahore_g4060673/mobile-phones_c1453`).
* **Multi-Format Export:**
  * **Excel (`.xlsx`):** Formatted headers with OLX Dark Teal (`#002F34`), auto-fitted columns.
  * **CSV (`.csv`):** UTF-8 encoded with BOM (`utf-8-sig`) for Excel compatibility.
  * **JSON (`.json`):** Clean formatted JSON with complete metadata.
  * **All Formats:** Generates all three simultaneously with a single command.
* **Zero Data Loss (Incremental Auto-Save):** Data is auto-saved on every page. If you press `Ctrl+C` to stop, all scraped ads are instantly saved.

---

## 📦 Extracted Data Fields

| Field | Description | Example |
|---|---|---|
| `Ad ID` | Unique OLX listing ID | `1122019210` |
| `Ad Title` | Full title of the classified ad | `HP EliteBook 840 G9 Core i7 12th Gen` |
| `Price` | Listed price | `Rs 1.35 Lac` / `Rs 75,000` |
| `Location` | Area & city | `DHA Defence, Lahore` |
| `Posted At` | Relative time posted | `2 days ago` |
| `Featured` | Whether promoted ad | `Yes` / `No` |
| `Ad URL` | Direct OLX listing link | `https://www.olx.com.pk/item/...` |
| `Image URL` | Thumbnail photo URL | `https://images.olx.com.pk/thumbnails/...` |
| `Scraped At` | Timestamp of scraping | `2026-12-01 16:34:00` |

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
cd olx_scraper
python olx_scraper.py
```

### Mode 2: Direct Command Line Flags
```bash
# Scrape 2 pages for "laptops" and export in all formats (Excel, CSV, JSON):
python olx_scraper.py --keyword "laptops" --pages 2 --format all

# Scrape 5 pages for "iphone 15" and save as Excel (.xlsx):
python olx_scraper.py -k "iphone 15" -p 5 -f excel -o olx_iphones

# Scrape direct OLX category/city URL:
python olx_scraper.py --url "https://www.olx.com.pk/cars_c84" --pages 3 -f all
```
