---
display_name: Quark eBay Marketplace & Seller Intelligence API
category: ecommerce
icon: shopping-cart
color: "#0064D2"
tags: ["ebay-api", "ebay-scraper", "reselling", "arbitrage", "seller-feedback", "ecommerce-data", "used-electronics", "refurbished", "pricing-api", "excel-export"]
description: "Enterprise-grade real-time eBay.com listing & seller intelligence API extracting prices, shipping, condition, buying formats, watchers/sold counts, seller ratings, specs, and locations with SQLite WAL caching, live streaming, and multi-format exports."
rapidapi_proxy_secret: "7ee47c90-e525-11f1-b659-e7ce71adbfcf"
rapidapi_base_url: "https://apistudio.quarksol.org/v2/services/ecommerce/ebay_api"
---
# Quark eBay Marketplace & Seller Intelligence API

**Quark eBay Marketplace & Seller Intelligence API — Real-Time Prices, Shipping, Conditions, Seller Feedback & Multi-Format Export**  
One unified eBay marketplace REST and streaming API providing product search, condition filtering, reseller demand metrics, and instant Excel (`.xlsx`), CSV, and JSON exports.

---

### Key Features
* **Complete eBay Card Intelligence** — Extracts `item_id`, `title`, `price`, `shipping`, `condition`, `buying_format`, `watchers_or_sold`, `seller`, `seller_rating`, `location`, `specs`, `promo_or_badges`, and `sponsored` status.
* **Modern + Legacy Layout Support** — Parses both eBay's `li.s-card` containers and legacy `li.s-item` results seamlessly.
* **Dual Method Support (GET / POST)** — Compatible with REST clients, RapidAPI/API.market gateways, Apify Actors, and AI workflows.
* **Multi-Format Dataset Exporter** — Generate styled `.xlsx`, UTF-8 BOM `.csv`, or `.json` datasets directly from `/export`.
* **Real-Time Streaming** — WebSocket (`/ws/listings`) and SSE (`/sse/listings`) endpoints for live arbitrage trackers.

---

### Integration Code Examples

#### 1. cURL: Search Refurbished Laptops on eBay
```bash
curl -X GET "https://api.yourdomain.com/search?query=laptop&condition=Refurbished&limit=10" \
  -H "Accept: application/json"
```

#### 2. Python: Query Seller Feedback & Watchers
```python
import requests

url = "https://api.yourdomain.com/search"
params = {"query": "Dell", "exclude_sponsored": True, "limit": 15}
response = requests.get(url, params=params)
data = response.json()

for item in data.get("extracted", {}).get("results", []):
    print(f"{item['title']} | {item['price']} | Seller: {item['seller']} ({item['seller_rating']})")
```

#### 3. JavaScript / Node.js: Fetch eBay Listings
```javascript
const axios = require('axios');

async function fetchEbayListings() {
  const res = await axios.post('https://api.yourdomain.com/search', {
    query: 'ThinkPad',
    limit: 10
  });
  console.log(res.data.extracted.results);
}

fetchEbayListings();
```
