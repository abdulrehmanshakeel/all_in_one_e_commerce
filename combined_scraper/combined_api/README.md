# Combined Multi-Platform E-Commerce Intelligence API (FastAPI + Playwright Engine + WebSockets / SSE + CLI + Exporter)

Unified 8-platform e-commerce intelligence API covering **Amazon**, **Walmart**, **AliExpress**, **Daraz**, **Flipkart**, **OLX**, **Alibaba**, and **Etsy** with a pre-seeded WAL SQLite index (`combined.db` — **4,648** indexed product records across all 8 platforms), REST & POST search endpoints, WebSocket/SSE streaming, interactive Rich CLI (`cli.py`), and Excel/CSV/JSON exporters.

---

## 🌟 Supported Platforms (8)
1. **Amazon** (`amazon.com`)
2. **Walmart** (`walmart.com`)
3. **AliExpress** (`aliexpress.com`)
4. **Daraz** (`daraz.pk`)
5. **Flipkart** (`flipkart.com`)
6. **OLX** (`olx.com.pk`)
7. **Alibaba** (`alibaba.com`)
8. **Etsy** (`etsy.com`)

---

## 🚀 Running Locally

```powershell
# Start API server (http://localhost:8000)
python main.py

# Run CLI search & export
python cli.py -s amazon,walmart,daraz -k "laptops" -p 1 -f excel
```

---

## 🧪 Running Tests

```powershell
pytest tests/ -v
```
