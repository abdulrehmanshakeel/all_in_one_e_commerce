---
display_name: Quark Combined Multi-Platform E-Commerce Intelligence API
category: ecommerce
icon: layers
color: "#0F172A"
tags: ["ecommerce-api", "amazon", "walmart", "aliexpress", "daraz", "flipkart", "olx", "alibaba", "etsy", "price-comparison", "multi-platform", "excel-export"]
description: "Enterprise-grade unified multi-platform e-commerce intelligence API covering Amazon, Walmart, AliExpress, Daraz, Flipkart, OLX, Alibaba, and Etsy with normalized schema, price benchmarking, and Excel/CSV/JSON exports."
rapidapi_proxy_secret: "7ee47c90-e525-11f1-b659-e7ce71adbfcf"
rapidapi_base_url: "https://apistudio.quarksol.org/v2/services/ecommerce/combined_intelligence"
---
# Quark Combined Multi-Platform E-Commerce Intelligence API

🛒 **One Unified API Across 8 Global & Regional Marketplaces: Amazon, Walmart, AliExpress, Daraz, Flipkart, OLX, Alibaba & Etsy**

The **Quark Combined E-Commerce Intelligence API** normalizes global B2C marketplaces, US big-box retail, cross-border DTC, regional South Asian stores, local classifieds, B2B wholesale suppliers, and handmade storefronts into a single consistent REST, streaming, and CLI schema (`combined.db`).

---

### 🔍 Why Quark Combined Intelligence API?

* **8 Marketplaces Under One Endpoint**:
  - **Global & US Retail**: `Amazon`, `Walmart`
  - **Cross-Border & Wholesale**: `AliExpress`, `Alibaba`
  - **Regional Powerhouses**: `Daraz` (Pakistan/South Asia), `Flipkart` (India), `OLX` (Classifieds)
  - **Handmade & Vintage**: `Etsy`
* **15-Field Normalized Product Model** — Consistent `platform`, `item_id`, `title`, `price`, `original_price`, `discount`, `rating`, `reviews`, `sales_or_moq`, `seller_or_brand`, `location`, `badges_or_specs`, `url`, `image_url`, and `scraped_at`.
* **Cross-Platform Benchmarking** — Filter by `platform`, `category`, `seller`, `location`, `min_rating`, or keyword across **4,648+** pre-indexed products.
* **Multi-Format Exports** — Styled `.xlsx` workbooks, UTF-8 BOM `.csv`, and `.json` downloads via `/export`.
* **Real-Time Streaming** — WebSocket (`/ws/products`) and SSE (`/sse/products`).

---

### 🚀 Code Examples

#### cURL: Cross-Platform Search
```bash
curl -X GET "https://api.yourdomain.com/search?query=laptop&limit=10" \
  -H "Accept: application/json"
```

#### Python: Compare Platform Listings
```python
import requests

res = requests.get(
    "https://api.yourdomain.com/search",
    params={"query": "laptop", "platform": "Amazon", "limit": 10},
).json()

for item in res["extracted"]["results"]:
    print(f"[{item['platform']}] {item['price']} - {item['title']}")
```
