# Marketplace Deployment & Monetization Master Guide
### Quark Etsy Handmade & Vintage Marketplace Intelligence API

This guide outlines deployment instructions for publishing the **Quark Etsy Handmade & Vintage Marketplace Intelligence API** across:
1. API.market (`openapi.json`, `plans.json`, `info.md`)
2. Zyla Labs (`endpoints.json`, `templates/*.json`)
3. Apify Console & Store (`.actor/actor.json`, `Dockerfile`, `main.py`)
4. Fluide Global (`openapi.json`, `plans.json`)
5. Tollara AI (`openapi.json`, `info.md`)
6. Snowflake Marketplace & Datarade (`exports/*.xlsx|csv|json`)

---

## Quick Verification

```bash
pytest tests/ -v
uvicorn app:app --host 0.0.0.0 --port 8080
```
