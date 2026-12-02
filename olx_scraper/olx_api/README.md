# OLX Pakistan Classifieds & Ads Intelligence API (FastAPI + Playwright + WebSockets / SSE + CLI + Exporter)

A production-grade OLX.com.pk classifieds monitoring and deal discovery system built with **FastAPI**, **Playwright + BeautifulSoup**, **SQLite (WAL mode)**, **WebSockets / SSE**, and an **Interactive Terminal CLI (`cli.py`)** with **Excel (.xlsx), CSV (.csv), and JSON (.json) exporting**.

---

## Key Features

1. **FastAPI REST + Streaming Server (`app.py`)**:
   - `GET / POST /health_check` — System & database health diagnostics.
   - `GET / POST /search` — Universal classifieds search with category, city, condition, and featured_only filters.
   - `GET / POST /ads` (`/api/ads`, `/products`) — Paginated OLX ads feed.
   - `GET / POST /categories` (`/api/categories`) — Supported categories & Pakistan cities taxonomy.
   - `GET / POST /export` (`/api/export`) — Downloadable `.xlsx`, `.csv`, and `.json` datasets.
   - `GET / POST /stats` (`/api/stats`) — Live catalog telemetry & WebSocket counts.
   - `WS /ws/ads` & `GET /sse/ads` — Real-time streaming updates.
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
