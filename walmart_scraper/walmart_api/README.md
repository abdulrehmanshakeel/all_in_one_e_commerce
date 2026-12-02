# Walmart Marketplace & Retail Intelligence API (FastAPI + Playwright Engine + WebSockets / SSE + CLI + Exporter)

A production-grade Walmart product intelligence, catalog search, and streaming API built with **FastAPI**, **Playwright / BeautifulSoup4 (`__NEXT_DATA__` + DOM fallback)**, **SQLite (WAL mode)**, **WebSockets / SSE**, an **Interactive CLI (`cli.py`)**, and **Excel (.xlsx), CSV (.csv), and JSON (.json) exporting**.

---

## 🌟 Key Features

1. **Pre-Seeded Real Walmart Index (`walmart.db`)**:
   - Seeded directly from real scraped Walmart catalog data (`417` indexed Walmart products).
   - WAL-mode SQLite persistence with SHA-256 deduplication across title and canonical URL.
2. **REST, Streaming & Interactive UI (`app.py`, `static/`)**:
   - Interactive WalmartRadar dashboard at `/`
   - Universal search hub at `/search` (supports `GET` & `POST`)
   - Paginated product feed at `/products` & `/api/products`
   - Category taxonomy at `/categories` & `/api/categories`
   - Live metrics at `/stats` & `/api/stats`
   - Dataset downloads at `/export` & `/api/export` (`excel`, `csv`, `json`)
   - Live WebSocket (`/ws/products`) & Server-Sent Events (`/sse/products`)
3. **Interactive CLI (`cli.py`)**:
   - Supports interactive menu prompts as well as direct flags (`-k`, `-c`, `-m`, `-p`, `-f`, `-o`).

---

## 🚀 Running Locally

```powershell
# Start the API server (default port 8000, override via PORT=8080)
python main.py

# Run CLI search & export
python cli.py -k "laptops" -c "Electronics" -p 1 -f excel
```

---

## 🧪 Running Tests

```powershell
pytest tests/ -v
```
