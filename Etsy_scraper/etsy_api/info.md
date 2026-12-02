---
display_name: Quark Etsy Handmade & Vintage Marketplace Intelligence API
category: ecommerce
icon: shopping-bag
color: "#F1641E"
tags: ["etsy-api", "etsy-scraper", "handmade", "vintage", "print-on-demand", "bestseller", "star-seller", "ecommerce-data", "product-research", "excel-export"]
description: "Enterprise-grade real-time Etsy.com listing & shop intelligence API extracting prices, original prices, shop names, ratings, and Bestseller/Star Seller/Free Shipping badges with SQLite WAL caching, live streaming, and multi-format exports."
rapidapi_proxy_secret: "7ee47c90-e525-11f1-b659-e7ce71adbfcf"
rapidapi_base_url: "https://apistudio.quarksol.org/v2/services/ecommerce/etsy_api"
---
# Quark Etsy Handmade & Vintage Marketplace Intelligence API

**Quark Etsy Handmade & Vintage Marketplace Intelligence API — Real-Time Prices, Shop Attribution, Ratings, Bestseller Badges & Multi-Format Export**  
One unified Etsy marketplace REST and streaming API providing niche product discovery, shop research, badge filtering, and instant Excel (`.xlsx`), CSV, and JSON exports.

---

### Key Features
* **Complete Etsy Card Intelligence** — Extracts `listing_id`, `title`, `price`, `original_price`, `shop_name`, `rating`, `badges`, `url`, and `image_url`.
* **Badge & Shop Segmentation** — Filter by `Bestseller`, `Star Seller`, `Free shipping`, `Etsy's Pick`, shop name, or category.
* **Dual Method Support (GET / POST)** — Compatible with REST clients, RapidAPI/API.market gateways, Apify Actors, and AI workflows.
* **Multi-Format Dataset Exporter** — Generate styled `.xlsx`, UTF-8 BOM `.csv`, or `.json` datasets directly from `/export`.
* **Real-Time Streaming** — WebSocket (`/ws/listings`) and SSE (`/sse/listings`) endpoints for live niche trackers.

---

### Integration Code Examples

#### 1. cURL: Search Etsy Bestseller Listings
```bash
curl -X GET "https://api.yourdomain.com/search?query=laptop&bestseller_only=true&limit=10" \
  -H "Accept: application/json"
```

#### 2. Python: Query Etsy Shop & Badge Data
```python
import requests

url = "https://api.yourdomain.com/search"
params = {"query": "thinkpad", "limit": 15}
response = requests.get(url, params=params)
data = response.json()

for item in data.get("extracted", {}).get("results", []):
    print(f"{item['title']} | {item['price']} | Shop: {item['shop_name']} | {item['url']}")
```

#### 3. JavaScript / Node.js: Fetch Etsy Listings
```javascript
const axios = require('axios');

async function fetchEtsyListings() {
  const res = await axios.post('https://api.yourdomain.com/search', {
    query: 'vintage',
    limit: 10
  });
  console.log(res.data.extracted.results);
}

fetchEtsyListings();
```
