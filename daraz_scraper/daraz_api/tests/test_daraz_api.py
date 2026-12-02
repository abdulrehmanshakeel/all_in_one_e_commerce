import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient
from daraz_engine.database import init_db, save_product_item, query_products, generate_id, get_connection
from daraz_engine.scraper import clean_text, parse_json_item, parse_daraz_html
from daraz_engine.exporter import export_data, EXPORT_DIR
from cli import get_available_categories
from app import app

client = TestClient(app)


def _delete_test_ids(ids):
    conn = get_connection()
    with conn:
        for tid in ids:
            conn.execute("DELETE FROM products WHERE id = ?", (tid,))
    conn.close()


def test_clean_text():
    assert clean_text("<p>HP <b>EliteBook</b> &amp; Charger</p>") == "HP EliteBook & Charger"
    assert clean_text(None) == ""


def test_parse_daraz_json_and_html():
    json_rec = parse_json_item(
        {
            "itemId": "999888777",
            "name": "Dell Latitude 7400 Core i5 8th Gen",
            "price": "55000",
            "originalPrice": "70000",
            "discount": "21% Off",
            "itemSoldCntShow": "45 sold",
            "ratingScore": "4.8",
            "review": 30,
            "sellerName": "Lahore Laptops",
            "brandName": "Dell",
            "location": "Punjab",
            "inStock": True,
        },
        {},
        category="Electronics",
        query_tag="laptop",
    )
    assert json_rec is not None
    assert json_rec["price"] == "Rs. 55,000"
    assert json_rec["seller"] == "Lahore Laptops"

    sample_html = """
    <div data-qa-locator="product-item" data-item-id="888777666">
        <a href="//www.daraz.pk/products/test-laptop-i888777666.html" title="Lenovo ThinkPad X1 Carbon"></a>
        <div>Rs. 85,000</div>
        <div>15% Off</div>
        <div>12 sold</div>
        <div>(9)</div>
        <div>Sindh</div>
    </div>
    """
    dom_items, has_next = parse_daraz_html(sample_html, category="Electronics", query_tag="laptop")
    assert len(dom_items) == 1
    assert dom_items[0]["item_id"] == "888777666"
    assert dom_items[0]["price"] == "Rs. 85,000"
    assert dom_items[0]["location"] == "Sindh"
    assert has_next is False

    _delete_test_ids([json_rec["id"], dom_items[0]["id"]])


def test_database_crud_and_deduplication():
    init_db()
    test_url = "https://www.daraz.pk/products/unit-test-product-i999111222.html"
    test_id = generate_id(test_url, "Unit Test Anker Soundcore Earbuds")
    item = {
        "id": test_id,
        "item_id": "999111222",
        "title": "Unit Test Anker Soundcore Earbuds",
        "price": "Rs. 6,499",
        "original_price": "Rs. 8,999",
        "discount": "28% Off",
        "sold": "120 sold",
        "rating": "4.9",
        "reviews": "45",
        "seller": "Anker Official",
        "brand": "Anker",
        "location": "Punjab",
        "in_stock": "Yes",
        "category": "Audio & Headsets",
        "query_tag": "earbuds",
        "url": test_url,
        "image_url": "https://pk-live-21.slatic.net/kf/test.jpg",
        "scraped_at": "2026-12-02 12:00:00",
    }
    first = save_product_item(item)
    assert first in (True, False)
    dup = save_product_item(item)
    assert dup is False

    rows = query_products(limit=10, search="Unit Test Anker Soundcore")
    assert any(r["id"] == test_id for r in rows)
    _delete_test_ids([test_id])


def test_exporters():
    sample_items = [
        {
            "id": "dz_exp_1",
            "item_id": "703680999",
            "category": "Electronics",
            "title": "Export Test Chromebook G8",
            "price": "Rs. 13,500",
            "original_price": "Rs. 18,000",
            "discount": "25% Off",
            "sold": "50 sold",
            "rating": "4.6",
            "reviews": "20",
            "seller": "Laptop Hub",
            "brand": "HP",
            "location": "Punjab",
            "in_stock": "Yes",
            "url": "https://www.daraz.pk/products/export-test-i703680999.html",
            "image_url": "",
            "scraped_at": "2026-12-02 12:00:00",
        }
    ]
    res = export_data(sample_items, "all", "unit_test_daraz_export", append_mode=False)
    for key in ("excel", "csv", "json"):
        assert key in res and os.path.exists(res[key])
        os.remove(res[key])
    state_file = os.path.join(EXPORT_DIR, ".last_export.json")
    if os.path.exists(state_file):
        os.remove(state_file)
    if os.path.isdir(EXPORT_DIR) and not os.listdir(EXPORT_DIR):
        os.rmdir(EXPORT_DIR)


def test_dashboard_and_health_check():
    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "DarazRadar" in r_home.text

    r_get = client.get("/health_check")
    assert r_get.status_code == 200
    data = r_get.json()
    assert data["status"] == "completed"
    assert data["extracted"]["health"]["status"] == "healthy"
    assert data["extracted"]["health"]["providers"]["total_products_indexed"] > 0

    r_post = client.post("/health_check", json={})
    assert r_post.status_code == 200
    assert r_post.json()["status"] == "completed"


def test_search_and_products_endpoints():
    r_auto = client.get("/search")
    assert r_auto.status_code == 200
    d_auto = r_auto.json()
    assert d_auto["status"] == "completed"
    assert d_auto["extracted"]["total_results"] > 0

    r_post = client.post("/search", json={"query": "chromebook", "limit": 5})
    assert r_post.status_code == 200
    d_post = r_post.json()
    assert d_post["status"] == "completed"
    assert len(d_post["extracted"]["results"]) <= 5

    r_prod = client.get("/products?limit=5")
    assert r_prod.status_code == 200
    assert r_prod.json()["status"] == "success"
    assert len(r_prod.json()["data"]) > 0


def test_categories_and_stats_endpoints():
    r_cat = client.get("/categories")
    assert r_cat.status_code == 200
    d_cat = r_cat.json()
    assert d_cat["status"] == "success"
    assert "Electronics" in d_cat["categories"]
    assert "Punjab" in d_cat["locations"]

    r_stats = client.get("/stats")
    assert r_stats.status_code == 200
    d_stats = r_stats.json()
    assert d_stats["status"] == "success"
    assert d_stats["data"]["total_products"] > 0


def test_export_endpoints():
    for fmt, prefix in (
        ("json", "application/json"),
        ("csv", "text/csv"),
        ("excel", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ):
        res = client.get(f"/export?format={fmt}&limit=5")
        assert res.status_code == 200
        assert res.headers["content-type"].startswith(prefix)


def test_websocket_stream():
    with client.websocket_connect("/ws/products") as ws:
        msg = ws.receive_json()
        assert msg["event"] == "connected"
        assert isinstance(msg["initial_data"], list)

        ws.send_text(json.dumps({"action": "ping"}))
        pong = ws.receive_json()
        assert pong["event"] == "pong"


def test_cli_categories():
    cats = get_available_categories()
    assert "Electronics" in cats
    assert len(cats) >= 5
