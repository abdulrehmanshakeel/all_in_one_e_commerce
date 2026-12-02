---
display_name: Quark Flipkart India E-Commerce Intelligence API
category: ecommerce
icon: shopping-cart
color: "#2874F0"
tags: ["flipkart-api", "flipkart-scraper", "india-ecommerce", "inr-pricing", "specs-extraction", "ecommerce-data", "product-research", "discounts", "ratings", "excel-export"]
description: "Enterprise-grade real-time Flipkart.com product & specs intelligence API extracting INR prices, discounts, ratings, ratings/reviews counts, bullet highlights, and bank/offer badges across List & Grid views with SQLite WAL caching, live streaming, and multi-format exports."
rapidapi_proxy_secret: "7ee47c90-e525-11f1-b659-e7ce71adbfcf"
rapidapi_base_url: "https://apistudio.quarksol.org/v2/services/ecommerce/flipkart_api"
---
# Quark Flipkart India E-Commerce Intelligence API

**Quark Flipkart India E-Commerce Intelligence API — Real-Time INR Prices, Discounts, Specs Highlights, Ratings & Multi-Format Export**  
One unified India retail REST and streaming API providing product search, technical spec highlights, rating analytics, and instant Excel (`.xlsx`), CSV, and JSON exports.

---

### Key Features
* **Complete Flipkart Card Intelligence** — Extracts `pid`, `title`, `price` (₹), `original_price`, `discount`, `rating`, `ratings_count`, `reviews_count`, `highlights`, and `badges`.
* **Dual Layout Extraction** — Supports both List View (Laptops, Smartphones, Electronics) and Grid View (Fashion, Footwear, Home).
* **Dual Method Support (GET / POST)** — Compatible with REST clients, RapidAPI/API.market gateways, Apify Actors, and AI workflows.
* **Multi-Format Dataset Exporter** — Generate styled `.xlsx`, UTF-8 BOM `.csv`, or `.json` datasets directly from `/export`.
* **Real-Time Streaming** — WebSocket (`/ws/products`) and SSE (`/sse/products`) endpoints for live retail price trackers.

---

### Integration Code Examples

#### 1. cURL: Search Discounted Flipkart Laptops
```bash
curl -X GET "https://api.yourdomain.com/search?query=laptop&discounted_only=true&limit=10" \
  -H "Accept: application/json"
```

#### 2. Python: Query High-Rated Flipkart Listings
```python
import requests

url = "https://api.yourdomain.com/search"
params = {"query": "HP", "min_rating": 4.2, "limit": 15}
response = requests.get(url, params=params)
data = response.json()

for item in data.get("extracted", {}).get("results", []):
    print(f"{item['title']} | {item['price']} ({item['discount']}) | Rating: {item['rating']} | {item['url']}")
```

#### 3. JavaScript / Node.js: Fetch Flipkart Catalog
```javascript
const axios = require('axios');

async function fetchFlipkartProducts() {
  const res = await axios.post('https://api.yourdomain.com/search', {
    query: 'laptop',
    limit: 10
  });
  console.log(res.data.extracted.results);
}

fetchFlipkartProducts();
```
