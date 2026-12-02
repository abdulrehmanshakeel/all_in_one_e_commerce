---
display_name: Quark OLX Pakistan Classifieds & Ads Intelligence API
category: classifieds
icon: tag
color: "#23E5DB"
tags: ["olx-api", "olx-scraper", "pakistan-classifieds", "pkr-pricing", "local-deals", "karachi", "lahore", "islamabad", "used-electronics", "vehicles", "excel-export"]
description: "Enterprise-grade real-time OLX.com.pk classifieds & ads intelligence API extracting PKR prices, city/neighborhood locations, posted timestamps, featured flags, specs, and ad URLs with SQLite WAL caching, live streaming, and multi-format exports."
rapidapi_proxy_secret: "7ee47c90-e525-11f1-b659-e7ce71adbfcf"
rapidapi_base_url: "https://apistudio.quarksol.org/v2/services/classifieds/olx_api"
---
# Quark OLX Pakistan Classifieds & Ads Intelligence API

**Quark OLX Pakistan Classifieds & Ads Intelligence API — Real-Time PKR Prices, City Filters, Posted Timestamps & Multi-Format Export**  
One unified classifieds REST and streaming API providing local marketplace search, city-level pricing intelligence, featured ad tracking, and instant Excel (`.xlsx`), CSV, and JSON exports.

---

### Key Features
* **Complete OLX Ad Card Intelligence** — Extracts `ad_id`, `title`, `price`, `location` (city & area), `posted_at`, `featured`, `specs`, `url`, and `image_url`.
* **City & Deal Filtering** — Filter across Karachi, Lahore, Islamabad, Rawalpindi, Faisalabad, Multan, and Featured ads.
* **Dual Method Support (GET / POST)** — Compatible with REST clients, RapidAPI/API.market gateways, Apify Actors, and AI workflows.
* **Multi-Format Dataset Exporter** — Generate styled `.xlsx`, UTF-8 BOM `.csv`, or `.json` datasets directly from `/export`.
* **Real-Time Streaming** — WebSocket (`/ws/ads`) and SSE (`/sse/ads`) endpoints for live local deal alerts.

---

### Integration Code Examples

#### 1. cURL: Search OLX Ads in Karachi
```bash
curl -X GET "https://api.yourdomain.com/search?query=Hp&city=Karachi&limit=10" \
  -H "Accept: application/json"
```

#### 2. Python: Query Classifieds Deals
```python
import requests

url = "https://api.yourdomain.com/search"
params = {"query": "laptop", "city": "Lahore", "limit": 15}
response = requests.get(url, params=params)
data = response.json()

for ad in data.get("extracted", {}).get("results", []):
    print(f"{ad['title']} | {ad['price']} | {ad['location']} ({ad['posted_at']}) | {ad['url']}")
```

#### 3. JavaScript / Node.js: Fetch Classifieds Dataset
```javascript
const axios = require('axios');

async function fetchOlxAds() {
  const res = await axios.post('https://api.yourdomain.com/search', {
    query: 'laptop',
    limit: 10
  });
  console.log(res.data.extracted.results);
}

fetchOlxAds();
```
