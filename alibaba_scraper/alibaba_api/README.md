# Alibaba B2B Product & Supplier Intelligence API (FastAPI + Playwright + WebSockets / SSE + CLI + Exporter)

A production-grade Alibaba.com wholesale product and supplier intelligence system built with **FastAPI**, **Playwright + BeautifulSoup**, **SQLite (WAL mode)**, **WebSockets / SSE**, and an **Interactive Terminal CLI (`cli.py`)** with **Excel (.xlsx), CSV (.csv), and JSON (.json) exporting**.

---

## Key Features

1. **FastAPI REST + Streaming Server (`app.py`)**:
   - `GET / POST /health_check` — System & database health diagnostics.
   - `GET / POST /search` — Universal wholesale product search with category, country, verified, and Trade Assurance filters.
   - `GET / POST /products` (`/api/products`) — Paginated product catalog feed.
   - `GET / POST /categories` (`/api/categories`) — Supported categories & supplier regions.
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
