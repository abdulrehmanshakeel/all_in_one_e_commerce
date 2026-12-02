---
display_name: Quark Daraz South Asia E-Commerce Intelligence API
category: ecommerce
icon: shopping-cart
color: "#F85606"
tags: ["daraz-api", "daraz-scraper", "pakistan-ecommerce", "pkr-pricing", "seller-analytics", "ecommerce-data", "product-research", "discounts", "sold-count", "excel-export"]
description: "Enterprise-grade real-time Daraz.pk product & seller intelligence API extracting PKR pricing, original prices, discounts, sold counts, seller names, brands, ratings, reviews, and locations with SQLite WAL caching, live streaming, and multi-format exports."
rapidapi_proxy_secret: "7ee47c90-e525-11f1-b659-e7ce71adbfcf"
rapidapi_base_url: "https://apistudio.quarksol.org/v2/services/ecommerce/daraz_api"
---
# Quark Daraz South Asia E-Commerce Intelligence API

**Quark Daraz South Asia E-Commerce Intelligence API — Real-Time PKR Prices, Discounts, Sellers, Reviews & Multi-Format Export**  
One unified South Asia e-commerce REST and streaming API providing product search, seller analytics, regional inventory tracking, and instant Excel (`.xlsx`), CSV, and JSON exports.

---

### Key Features
* **Complete Daraz Catalog Intelligence** — Extracts `item_id`, `title`, `price` (PKR), `original_price`, `discount`, `sold`, `rating`, `reviews`, `seller`, `brand`, `location`, and `in_stock`.
* **Regional & Seller Segmentation** — Filter across Punjab, Sindh, Islamabad, Khyber Pakhtunkhwa, Overseas sellers, and brands.
* **Dual Method Support (GET / POST)** — Compatible with REST clients, RapidAPI/API.market gateways, Apify Actors, and AI agents.
* **Multi-Format Dataset Exporter** — Generate styled `.xlsx`, UTF-8 BOM `.csv`, or `.json` datasets directly from `/export`.
* **Real-Time Streaming** — WebSocket (`/ws/products`) and SSE (`/sse/products`) endpoints for live price monitors.

---

### Integration Code Examples

#### 1. cURL: Search Daraz Products by Location
```bash
curl -X GET "https://api.yourdomain.com/search?query=laptop&location=Punjab&limit=10" \
  -H "Accept: application/json"
```

#### 2. Python: Query High-Rated Daraz Listings
```python
import requests

url = "https://api.yourdomain.com/search"
params = {"query": "chromebook", "min_rating": 4.2, "limit": 15}
response = requests.get(url, params=params)
data = response.json()

for item in data.get("extracted", {}).get("results", []):
    print(f"{item['title']} | {item['price']} | Seller: {item['seller']} | {item['url']}")
```

#### 3. JavaScript / Node.js: Fetch Daraz Catalog
```javascript
const axios = require('axios');

async function fetchDarazProducts() {
  const res = await axios.post('https://api.yourdomain.com/search', {
    query: 'laptop',
    limit: 10
  });
  console.log(res.data.extracted.results);
}

fetchDarazProducts();
```
