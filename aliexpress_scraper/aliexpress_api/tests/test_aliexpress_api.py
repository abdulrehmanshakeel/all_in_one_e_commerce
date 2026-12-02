import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient
from aliexpress_engine.database import init_db, save_product_item, query_products, generate_id, get_connection
from aliexpress_engine.scraper import clean_text, parse_aliexpress_html
from aliexpress_engine.exporter import export_data, EXPORT_DIR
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
    assert clean_text("<p>Fast <b>USB-C</b> &amp; GaN Charger</p>") == "Fast USB-C & GaN Charger"
    assert clean_text(None) == ""


def test_parse_aliexpress_html():
    sample_html = """
    <div class="product-card">
        <a href="//www.aliexpress.com/item/1005099999001.html?spm=test">
            <h3>Pro Slim Gaming Laptop 16GB RAM 1TB SSD</h3>
            <img src="//ae-pic-a1.aliexpress-media.com/sample1.jpg" />
        </a>
        <span>$450.00</span>
        <span>$900.00</span>
        <span>-50%</span>
        <span>4.8</span>
        <span>120 sold</span>
        <span>Free shipping</span>
        <a href="/store/123456">Tech Direct Store</a>
    </div>
    <div class="product-card">
        <a href="/item/1005099999002.html">
            <h3>Aluminum Portable Business Notebook i7</h3>
            <img src="//ae-pic-a1.aliexpress-media.com/sample2.jpg" />
        </a>
        <span>$520.00</span>
        <span>4.7</span>
        <span>35 sold</span>
    </div>
    """
    items, has_next = parse_aliexpress_html(sample_html, category="Electronics", query_tag="laptop")
    assert len(items) == 2
    assert items[0]["item_id"] == "1005099999001"
    assert items[0]["discount"] == "-50%"
    assert items[0]["rating"] == "4.8"
    assert items[0]["sold"] == "120 sold"
    assert items[1]["url"] == "https://www.aliexpress.com/item/1005099999002.html"
    assert isinstance(has_next, bool)
    _delete_test_ids([it["id"] for it in items])


def test_database_crud_and_deduplication():
    init_db()
    test_url = "https://www.aliexpress.com/item/999999000011.html"
    test_id = generate_id(test_url, "Unit Test GaN Charger 100W")
    item = {
        "id": test_id,
        "item_id": "999999000011",
        "title": "Unit Test GaN Charger 100W",
        "price": "$24.99",
        "original_price": "$49.98",
        "discount": "-50%",
        "sold": "300+ sold",
        "rating": "4.9",
        "shipping_promo": "Free shipping",
        "store": "Baseus Test Store",
        "category": "Mobile Accessories",
        "query_tag": "charger",
        "url": test_url,
        "image_url": "https://ae-pic-a1.aliexpress-media.com/charger.jpg",
        "scraped_at": "2026-12-02 12:00:00",
    }
    first = save_product_item(item)
    assert first in (True, False)
    dup = save_product_item(item)
    assert dup is False

    rows = query_products(limit=10, search="Unit Test GaN Charger")
    assert any(r["id"] == test_id for r in rows)
    _delete_test_ids([test_id])


def test_exporters():
    sample_items = [
        {
            "id": "ae_exp_1",
            "item_id": "100500001122",
            "category": "Electronics",
            "title": "Export Test Wireless Earbuds",
            "price": "$19.99",
            "original_price": "$39.99",
            "discount": "-50%",
            "sold": "500 sold",
            "rating": "4.8",
            "shipping_promo": "Free shipping",
            "store": "Audio Store",
            "url": "https://www.aliexpress.com/item/100500001122.html",
            "image_url": "",
            "scraped_at": "2026-12-02 12:00:00",
        }
    ]
    res = export_data(sample_items, "all", "unit_test_ae_export", append_mode=False)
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
    assert "AliExpressRadar" in r_home.text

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

    r_post = client.post("/search", json={"query": "laptop", "limit": 5})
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
