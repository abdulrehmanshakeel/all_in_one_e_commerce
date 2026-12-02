# Marketplace Deployment & Monetization Master Guide
### Quark Alibaba B2B Product & Supplier Intelligence API

This guide outlines deployment instructions for publishing the **Quark Alibaba B2B Product & Supplier Intelligence API** across:
1. API.market (`openapi.json`, `plans.json`, `info.md`)
2. Zyla Labs (`endpoints.json`, `templates/*.json`)
3. Apify Console & Store (`.actor/actor.json`, `Dockerfile`, `main.py`)
4. Fluide Global (`openapi.json`, `plans.json`)
5. Tollara AI (`openapi.json`, `info.md`)
6. Snowflake Marketplace & Datarade (`exports/*.xlsx|csv|json`)

---

## Package Assets Overview

- `openapi.json` — OpenAPI 3.0.3 specification for instant gateway import.
- `endpoints.json` — Endpoint schemas, sample requests, and sample responses.
- `plans.json` — 4-tier pricing model (Free $0, Starter $29, Growth $99, Business $299).
- `info.md` — Marketplace overview, tags, and integration examples (cURL, Python, JS).
- `.actor/` — Apify Actor packaging (`actor.json`, `input_schema.json`, `output_schema.json`, `dataset_schema.json`).
- `Dockerfile` — Container build ready for cloud or Apify deployment.
- `templates/` — Mock/preview execution templates (`health_check.json`, `search.json`, `products.json`, `categories.json`, `stats.json`, `export.json`).

---

## Quick Verification

```bash
pytest tests/ -v
uvicorn app:app --host 0.0.0.0 --port 8080
```
