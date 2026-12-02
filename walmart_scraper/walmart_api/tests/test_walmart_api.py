import json
import os
import sys

import pytest
from fastapi.testclient import TestClient

# Add walmart_api root to sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app
from walmart_engine.database import (
    get_connection,
    generate_id,
    save_product_item,
    query_products,
    get_stats,
)
from walmart_engine.exporter import export_data, EXPORT_DIR
from walmart_engine.scraper import clean_text, parse_walmart_html


client = TestClient(app)


def _cleanup_product_ids(ids):
    if not ids:
        return
    conn = get_connection()
    try:
        with conn:
            placeholders = ",".join("?" for _ in ids)
            conn.execute(f"DELETE FROM products WHERE id IN ({placeholders})", list(ids))
    finally:
        conn.close()


def test_clean_text():
    assert clean_text("  HP   Laptop\n\t15.6   ") == "HP Laptop 15.6"
    assert clean_text(None) == ""
    assert clean_text("<b>Test</b>") == "Test"


def test_parse_walmart_html_next_data_and_dom():
    next_payload = {
        "props": {
            "pageProps": {
                "initialData": {
                    "searchResult": {
                        "paginationV2": {"maxPage": 5},
                        "itemStacks": [
                            {
                                "items": [
                                    {
                                        "__typename": "Product",
                                        "usItemId": "9988776611",
                                        "name": "Test Ultrabook Laptop 16GB RAM",
                                        "priceInfo": {
                                            "linePriceDisplay": "$499.00",
                                            "wasPrice": "649.00",
                                            "priceDetails": {
                                                "currency": "USD",
                                                "priceLines": [
                                                    {
                                                        "lineType": "CURRENT_PRICE",
                                                        "values": [{"key": "PRICE", "value": "499.00"}],
                                                    },
                                                    {
                                                        "lineType": "COMPARISON",
                                                        "values": [{"key": "WAS_PRICE", "value": "649.00"}],
                                                    },
                                                ],
                                            },
                                        },
                                        "averageRating": 4.7,
                                        "numberOfReviews": 215,
                                        "sellerName": "Walmart.com",
                                        "availabilityStatusV2": {"display": "In stock"},
                                        "badges": {
                                            "groupsV2": [
                                                {"members": [{"content": [{"value": "Free shipping"}]}]}
                                            ]
                                        },
                                        "isSponsoredFlag": False,
                                        "canonicalUrl": "/ip/Test-Ultrabook/9988776611",
                                        "imageInfo": {"thumbnailUrl": "https://i5.walmartimages.com/test.jpg"},
                                    }
                                ]
                            }
                        ],
                    }
                }
            }
        }
    }
    html_next = f'<html><body><script id="__NEXT_DATA__" type="application/json">{json.dumps(next_payload)}</script></body></html>'
    html_dom = """
    <html><body>
      <div data-item-id="5544332211">
        <a href="/ip/Dom-Fallback-Item/5544332211">
          <span data-automation-id="product-title">DOM Fallback Gaming Monitor</span>
        </a>
        <div data-automation-id="product-price">$179.99</div>
        <span>4.4 out of 5 stars</span>
      </div>
    </body></html>
    """
    created_ids = []
    try:
        items, max_page = parse_walmart_html(html_next, category="Electronics", query_tag="laptops")
        created_ids.extend([i["id"] for i in items if i.get("id")])
        assert max_page == 5
        assert len(items) == 1
        assert items[0]["item_id"] == "9988776611"
        assert items[0]["price"] == "$499.00"
        assert items[0]["original_price"] == "$649.00"
        assert items[0]["seller"] == "Walmart.com"
        assert items[0]["is_marketplace"] == "No"
        assert items[0]["url"] == "https://www.walmart.com/ip/Test-Ultrabook/9988776611"

        dom_items, _ = parse_walmart_html(html_dom, category="Electronics", query_tag="monitors")
        created_ids.extend([i["id"] for i in dom_items if i.get("id")])
        assert len(dom_items) == 1
        assert dom_items[0]["item_id"] == "5544332211"
        assert dom_items[0]["title"] == "DOM Fallback Gaming Monitor"
        assert dom_items[0]["price"] == "$179.99"
    finally:
        _cleanup_product_ids(created_ids)


def test_database_crud_and_deduplication():
    url = "https://www.walmart.com/ip/pytest-synthetic-walmart-item/900000001"
    title = "PyTest Synthetic Walmart Test Laptop"
    rec_id = generate_id(url, title)
    sample = {
        "id": rec_id,
        "item_id": "900000001",
        "title": title,
        "price": "$299.00",
        "original_price": "$399.00",
        "rating": "4.8",
        "reviews": "120",
        "seller": "ThirdParty Test Seller",
        "is_marketplace": "Yes",
        "availability": "In stock",
        "fulfillment_badges": "Free shipping",
        "sponsored": "No",
        "category": "Electronics",
        "query_tag": "pytest-laptop",
        "url": url,
        "image_url": "",
        "scraped_at": "2026-12-01 16:30:00",
    }

    _cleanup_product_ids([rec_id])
    try:
        assert save_product_item(sample) is True
        # Duplicate insert should be ignored
        assert save_product_item(sample) is False

        rows = query_products(
            limit=10,
            category="Electronics",
            marketplace_only=True,
            in_stock_only=True,
            exclude_sponsored=True,
            search="PyTest Synthetic Walmart",
        )
        assert len(rows) == 1
        assert rows[0]["id"] == rec_id
        assert rows[0]["is_marketplace"] == "Yes"

        stats = get_stats()
        assert stats["total_products"] >= 1
    finally:
        _cleanup_product_ids([rec_id])


def test_exporters():
    sample_items = [
        {
            "id": "testexp001",
            "item_id": "777888999",
            "title": "Walmart Sample Export Laptop",
            "price": "$449.00",
            "original_price": "$599.00",
            "rating": "4.5",
            "reviews": "89",
            "seller": "Walmart.com",
            "is_marketplace": "No",
            "availability": "In stock",
            "fulfillment_badges": "2-day shipping",
            "sponsored": "No",
            "category": "Electronics",
            "query_tag": "laptops",
            "url": "https://www.walmart.com/ip/777888999",
            "scraped_at": "2026-12-01 16:10:07",
        }
    ]
    base_name = "_pytest_walmart_export_check"
    paths = []
    try:
        for fmt in ("excel", "csv", "json"):
            res = export_data(sample_items, fmt, base_name, append_mode=False)
            fp = res[fmt]
            paths.append(fp)
            assert os.path.exists(fp)
            assert os.path.getsize(fp) > 0
    finally:
        for p in paths:
            if os.path.exists(p):
                os.remove(p)
        state_file = os.path.join(EXPORT_DIR, ".last_export.json")
        if os.path.exists(state_file):
            os.remove(state_file)


def test_api_endpoints():
    # Dashboard UI
    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "WalmartRadar" in r_home.text

    # Health check GET & POST
    for method in (client.get, client.post):
        r = method("/health_check")
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "completed"
        assert body["extracted"]["health"]["status"] == "healthy"
        assert body["extracted"]["health"]["providers"]["total_products_indexed"] >= 400

    # Universal search GET & POST
    r_search_get = client.get("/search?query=laptop&category=Electronics&limit=5")
    assert r_search_get.status_code == 200
    s_get = r_search_get.json()
    assert s_get["status"] == "completed"
    assert s_get["extracted"]["total_results"] >= 1

    r_search_post = client.post("/search", json={"marketplace_only": True, "limit": 5})
    assert r_search_post.status_code == 200
    s_post = r_search_post.json()
    assert s_post["status"] == "completed"
    assert s_post["extracted"]["marketplace_only"] is True

    # Auto-rotate empty search
    r_auto = client.get("/search?limit=5")
    assert r_auto.status_code == 200
    assert r_auto.json()["status"] == "completed"

    # Products feed
    for path in ("/products?limit=5", "/api/products?limit=5"):
        rp = client.get(path)
        assert rp.status_code == 200
        pj = rp.json()
        assert pj["status"] == "success"
        assert pj["count"] >= 1

    # Categories & Stats
    for path in ("/categories", "/api/categories"):
        rc = client.get(path)
        assert rc.status_code == 200
        assert rc.json()["total_categories"] == 7

    for path in ("/stats", "/api/stats"):
        rs = client.get(path)
        assert rs.status_code == 200
        assert rs.json()["data"]["total_products"] >= 400

    # Exports via API
    try:
        for fmt in ("json", "csv", "excel"):
            rexp = client.get(f"/export?format={fmt}&limit=3&filename=_pytest_api_exp_{fmt}")
            assert rexp.status_code == 200
            assert len(rexp.content) > 0
            ext = "xlsx" if fmt == "excel" else fmt
            fp = os.path.join(EXPORT_DIR, f"_pytest_api_exp_{fmt}.{ext}")
            if os.path.exists(fp):
                os.remove(fp)
    finally:
        state_file = os.path.join(EXPORT_DIR, ".last_export.json")
        if os.path.exists(state_file):
            os.remove(state_file)


def test_websocket_connection():
    with client.websocket_connect("/ws/products") as ws:
        hello = ws.receive_json()
        assert hello["event"] == "connected"
        assert isinstance(hello["initial_data"], list)
        ws.send_json({"action": "ping"})
        pong = ws.receive_json()
        assert pong["event"] == "pong"


def test_cli_categories():
    from cli import get_available_categories

    cats = get_available_categories()
    assert len(cats) == 7
    assert "Electronics" in cats
