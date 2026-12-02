# eBay Marketplace & Seller Intelligence API (FastAPI + Playwright + WebSockets / SSE + CLI + Exporter)

A production-grade eBay.com listing intelligence and seller analytics system built with **FastAPI**, **Playwright + BeautifulSoup (`li.s-card` + `li.s-item`)**, **SQLite (WAL mode)**, **WebSockets / SSE**, and an **Interactive Terminal CLI (`cli.py`)** with **Excel (.xlsx), CSV (.csv), and JSON (.json) exporting**.

---

## Key Features

1. **FastAPI REST + Streaming Server (`app.py`)**:
   - `GET / POST /health_check` — System & database health diagnostics.
   - `GET / POST /search` — Universal listing search with category, condition, location, buying_format, free_shipping, and exclude_sponsored filters.
   - `GET / POST /listings` (`/api/listings`, `/products`) — Paginated eBay listings feed.
   - `GET / POST /categories` (`/api/categories`) — Supported categories & condition taxonomy.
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
