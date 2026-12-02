# Daraz South Asia E-Commerce Intelligence API (FastAPI + Playwright XHR + WebSockets / SSE + CLI + Exporter)

A production-grade Daraz.pk product intelligence and seller tracking system built with **FastAPI**, **Playwright + XHR/DOM Extraction**, **SQLite (WAL mode)**, **WebSockets / SSE**, and an **Interactive Terminal CLI (`cli.py`)** with **Excel (.xlsx), CSV (.csv), and JSON (.json) exporting**.

---

## Key Features

1. **FastAPI REST + Streaming Server (`app.py`)**:
   - `GET / POST /health_check` — System & database health diagnostics.
   - `GET / POST /search` — Universal product search with category, location, brand, in_stock_only, and min_rating filters.
   - `GET / POST /products` (`/api/products`) — Paginated product catalog feed.
   - `GET / POST /categories` (`/api/categories`) — Supported categories & seller regions.
   - `GET / POST /export` (`/api/export`) — Downloadable `.xlsx`, `.csv`, and `.json` datasets.
   - `GET / POST /stats` (`/api/stats`) — Live catalog telemetry & WebSocket counts.
   - `WS /ws/products` & `GET /sse/products` — Real-time streaming updates.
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
