# Etsy Handmade & Vintage Marketplace Intelligence API (FastAPI + Playwright + WebSockets / SSE + CLI + Exporter)

A production-grade Etsy.com product intelligence and shop research system built with **FastAPI**, **Playwright + BeautifulSoup**, **SQLite (WAL mode)**, **WebSockets / SSE**, and an **Interactive Terminal CLI (`cli.py`)** with **Excel (.xlsx), CSV (.csv), and JSON (.json) exporting**.

---

## Key Features

1. **FastAPI REST + Streaming Server (`app.py`)**:
   - `GET / POST /health_check` — System & database health diagnostics.
   - `GET / POST /search` — Universal listing search with category, badge, shop_name, free_shipping, and bestseller_only filters.
   - `GET / POST /listings` (`/api/listings`, `/products`) — Paginated Etsy listings feed.
   - `GET / POST /categories` (`/api/categories`) — Supported categories & Etsy badge taxonomy.
   - `GET / POST /export` (`/api/export`) — Downloadable `.xlsx`, `.csv`, and `.json` datasets.
   - `GET / POST /stats` (`/api/stats`) — Live catalog telemetry & WebSocket counts.
   - `WS /ws/listings` & `GET /sse/listings` — Real-time streaming updates.
2. **Interactive Terminal Scraper (`cli.py`)** & **Apify Standby Entrypoint (`main.py`)**.
3. **Marketplace & Container Packaging** (`openapi.json`, `endpoints.json`, `plans.json`, `info.md`, `Dockerfile`, `.actor/`, `templates/`, `docs/`).

---

## Running Locally

```powershell
# Start API Server
python app.py

# Or via uvicorn
uvicorn app:app --host 0.0.0.0 --port 8080

# Run Interactive CLI
python cli.py

# Run Test Suite
pytest tests/ -v
```
