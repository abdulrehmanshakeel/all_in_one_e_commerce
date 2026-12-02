import json
import os
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app
from combined_engine.database import (
    generate_id,
    get_connection,
    get_stats,
    query_products,
    save_product_item,
)
from combined_engine.exporter import EXPORT_DIR, export_data
from combined_engine.scraper import (
    clean_text,
    detect_platform_from_url,
    normalize_platform_label,
    parse_platform_html,
    parse_platforms_arg,
)

client = TestClient(app)


def _cleanup_ids(ids):
    if not ids:
        return
    conn = get_connection()
    try:
        with conn:
            ph = ",".join("?" for _ in ids)
            conn.execute(f"DELETE FROM products WHERE id IN ({ph})", list(ids))
    finally:
        conn.close()


def test_scraper_helpers():
    assert clean_text("  <b>HP Laptop</b>\n  15.6  ") == "HP Laptop 15.6"
    assert normalize_platform_label("wm") == "Walmart"
    assert normalize_platform_label("daraz") == "Daraz"
    assert parse_platforms_arg("1,4,8") == ["amazon", "daraz", "etsy"]
    assert detect_platform_from_url("https://www.etsy.com/listing/12345") == "etsy"


def test_parse_platform_html():
    amazon_html = """
    <html><body>
      <div data-component-type="s-search-result" data-asin="B0PYTEST99">
        <h2><a href="/dp/B0PYTEST99">PyTest Amazon Ultrabook</a></h2>
        <span class="a-price"><span class="a-offscreen">$599.99</span></span>
        <span class="a-icon-alt">4.6 out of 5 stars</span>
      </div>
    </body></html>
    """
    walmart_payload = {
        "props": {
            "pageProps": {
                "initialData": {
                    "searchResult": {
                        "itemStacks": [
                            {
                                "items": [
                                    {
                                        "usItemId": "99001122",
                                        "name": "PyTest Walmart Laptop",
                                        "canonicalUrl": "/ip/PyTest-Walmart-Laptop/99001122",
                                        "priceInfo": {"linePriceDisplay": "$399.00"},
                                        "averageRating": 4.5,
                                        "numberOfReviews": 42,
                                        "sellerName": "Walmart.com",
                                    }
                                ]
                            }
                        ]
                    }
                }
            }
        }
    }
    walmart_html = f'<html><body><script id="__NEXT_DATA__">{json.dumps(walmart_payload)}</script></body></html>'
    generic_html = """
    <html><body>
      <div data-product-card data-item-id="GEN1001">
        <a href="/product/gen1001"><span data-title>PyTest Daraz Laptop Bag</span></a>
        <span data-price>Rs. 2,500</span>
        <span data-seller>Lahore Gear</span>
        <span data-location>Pakistan</span>
      </div>
    </body></html>
    """

    created_ids = []
    try:
        amz = parse_platform_html("amazon", amazon_html, category="Electronics", query_tag="laptops")
        created_ids.extend([x["id"] for x in amz])
        assert len(amz) == 1
        assert amz[0]["platform"] == "Amazon"
        assert amz[0]["price"] == "$599.99"

        wm = parse_platform_html("walmart", walmart_html, category="Electronics", query_tag="laptops")
        created_ids.extend([x["id"] for x in wm])
        assert len(wm) == 1
        assert wm[0]["platform"] == "Walmart"
        assert wm[0]["price"] == "$399.00"

        dz = parse_platform_html("daraz", generic_html, category="Electronics", query_tag="bag")
        created_ids.extend([x["id"] for x in dz])
        assert len(dz) == 1
        assert dz[0]["platform"] == "Daraz"
        assert dz[0]["seller_or_brand"] == "Lahore Gear"
    finally:
        _cleanup_ids(created_ids)


def test_database_crud_and_deduplication():
    url = "https://www.amazon.com/dp/B0SYNTHETICTEST01"
    title = "PyTest Combined Synthetic Laptop"
    rec_id = generate_id("Amazon", url, title)
    sample = {
        "id": rec_id,
        "platform": "Amazon",
        "item_id": "B0SYNTHETICTEST01",
        "title": title,
        "price": "$699.00",
        "original_price": "$899.00",
        "discount": "-22%",
        "rating": "4.8",
        "reviews": "312",
        "sales_or_moq": "1K+ bought",
        "seller_or_brand": "PyTestTech",
        "location": "United States",
        "badges_or_specs": "Prime",
        "category": "Electronics",
        "query_tag": "pytest",
        "url": url,
        "image_url": "",
        "scraped_at": "2026-12-02 16:59:00",
    }

    _cleanup_ids([rec_id])
    try:
        assert save_product_item(sample) is True
        assert save_product_item(sample) is False

        rows = query_products(limit=10, platform="Amazon", min_rating=4.5, search="PyTest Combined Synthetic")
        assert len(rows) == 1
        assert rows[0]["id"] == rec_id
        assert rows[0]["seller_or_brand"] == "PyTestTech"

        stats = get_stats()
        assert stats["total_products"] >= 4600
        assert stats["platform_count"] == 8
    finally:
        _cleanup_ids([rec_id])


def test_exporters():
    sample_items = [
        {
            "id": "cmbexp001",
            "platform": "Amazon",
            "item_id": "B0EXP1",
            "category": "Electronics",
            "title": "Sample MultiPlatform Export Item",
            "price": "$499.00",
            "original_price": "$599.00",
            "discount": "-17%",
            "rating": "4.6",
            "reviews": "120",
            "sales_or_moq": "500+",
            "seller_or_brand": "Amazon.com",
            "location": "United States",
            "badges_or_specs": "Free delivery",
            "query_tag": "laptops",
            "url": "https://www.amazon.com/dp/B0EXP1",
            "image_url": "",
            "scraped_at": "2026-12-02 16:40:00",
        }
    ]
    base_name = "_pytest_combined_export"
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
    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "OmniCartRadar" in r_home.text

    for method in (client.get, client.post):
        rh = method("/health_check")
        assert rh.status_code == 200
        j = rh.json()
        assert j["status"] == "completed"
        assert j["extracted"]["health"]["providers"]["supported_platforms_count"] == 8
        assert j["extracted"]["health"]["providers"]["total_products_indexed"] >= 4600

    rs_get = client.get("/search?platform=Amazon&query=laptop&limit=5")
    assert rs_get.status_code == 200
    jg = rs_get.json()
    assert jg["status"] == "completed"
    assert jg["extracted"]["active_platform"] == "Amazon"
    assert jg["extracted"]["total_results"] >= 1

    rs_post = client.post("/search", json={"platform": "Daraz", "limit": 5})
    assert rs_post.status_code == 200
    assert rs_post.json()["extracted"]["active_platform"] == "Daraz"

    rs_auto = client.get("/search?limit=5")
    assert rs_auto.status_code == 200
    assert rs_auto.json()["extracted"]["total_results"] >= 1

    for path in ("/products?limit=5", "/api/products?limit=5"):
        rp = client.get(path)
        assert rp.status_code == 200
        assert rp.json()["count"] >= 1

    for path in ("/platforms", "/api/platforms", "/categories", "/sources"):
        rc = client.get(path)
        assert rc.status_code == 200
        assert rc.json()["total_platforms"] == 8

    for path in ("/stats", "/api/stats"):
        rst = client.get(path)
        assert rst.status_code == 200
        assert rst.json()["data"]["platform_count"] == 8

    try:
        for fmt in ("json", "csv", "excel"):
            rexp = client.get(f"/export?format={fmt}&limit=3&filename=_pytest_cmb_api_{fmt}")
            assert rexp.status_code == 200
            assert len(rexp.content) > 0
            ext = "xlsx" if fmt == "excel" else fmt
            fp = os.path.join(EXPORT_DIR, f"_pytest_cmb_api_{fmt}.{ext}")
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


def test_cli_discovery():
    from cli import get_available_categories, get_available_platforms

    assert len(get_available_platforms()) == 8
    assert len(get_available_categories()) == 8
