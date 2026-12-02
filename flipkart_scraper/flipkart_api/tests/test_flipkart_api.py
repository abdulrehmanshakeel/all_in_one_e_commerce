import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient
from flipkart_engine.database import init_db, save_product_item, query_products, generate_id, get_connection
from flipkart_engine.scraper import clean_text, parse_flipkart_html
from flipkart_engine.exporter import export_data, EXPORT_DIR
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
    assert clean_text("<p>ASUS <b>Vivobook</b> &amp; Mouse</p>") == "ASUS Vivobook & Mouse"
    assert clean_text(None) == ""


def test_parse_flipkart_html():
    sample_html = """
    <div data-id="COMH9TESTPID1">
      <a title="ASUS Vivobook 15 Intel Core i5 12th Gen" href="/asus-vivobook-15/p/itmabc123?pid=COMH9TESTPID1&lid=1"></a>
      <img src="https://rukminim2.flixcart.com/image/sample.jpeg" />
      <div id="productRating_LSTCOMH9">4.4</div>
      <div>4.41,250 Ratings &amp; 140 Reviews</div>
      <div><span>₹44,990</span><span>₹62,990</span><span>28% off</span></div>
      <ul><li>16 GB RAM</li><li>512 GB SSD</li><li>15.6 inch Full HD Display</li></ul>
      <div>Bank Offer</div>
    </div>
    <a>Next</a>
    """
    items, has_next = parse_flipkart_html(sample_html, category="Electronics", query_tag="laptop")
    assert len(items) == 1
    assert items[0]["pid"] == "COMH9TESTPID1"
    assert items[0]["price"] == "₹44,990"
    assert items[0]["original_price"] == "₹62,990"
    assert items[0]["discount"] == "28% off"
    assert items[0]["rating"] == "4.4"
    assert "16 GB RAM" in items[0]["highlights"]
    assert has_next is True
    _delete_test_ids([items[0]["id"]])


def test_database_crud_and_deduplication():
    init_db()
    test_url = "https://www.flipkart.com/unit-test-laptop/p/itm999888?pid=TESTPID999"
    test_id = generate_id(test_url, "Unit Test Lenovo IdeaPad Slim 3")
    item = {
        "id": test_id,
        "pid": "TESTPID999",
        "title": "Unit Test Lenovo IdeaPad Slim 3",
        "price": "₹38,990",
        "original_price": "₹54,990",
        "discount": "29% off",
        "rating": "4.3",
        "ratings_count": "850",
        "reviews_count": "92",
        "highlights": "8 GB RAM | 512 GB SSD",
        "badges": "Bank Offer",
        "category": "Electronics",
        "query_tag": "laptop",
        "url": test_url,
        "image_url": "https://rukminim2.flixcart.com/image/test.jpeg",
        "scraped_at": "2026-12-02 12:00:00",
    }
    first = save_product_item(item)
    assert first in (True, False)
    dup = save_product_item(item)
    assert dup is False

    rows = query_products(limit=10, search="Unit Test Lenovo IdeaPad")
    assert any(r["id"] == test_id for r in rows)
    _delete_test_ids([test_id])


def test_exporters():
    sample_items = [
        {
            "id": "fk_exp_1",
            "pid": "TESTPID777",
            "category": "Electronics",
            "title": "Export Test HP Pavilion 15",
            "price": "₹56,990",
            "original_price": "₹74,990",
            "discount": "24% off",
            "rating": "4.5",
            "ratings_count": "1,100",
            "reviews_count": "130",
            "highlights": "16 GB RAM | 512 GB SSD",
            "badges": "Bank Offer",
            "url": "https://www.flipkart.com/export-test/p/itm777?pid=TESTPID777",
            "image_url": "",
            "scraped_at": "2026-12-02 12:00:00",
        }
    ]
    res = export_data(sample_items, "all", "unit_test_flipkart_export", append_mode=False)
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
    assert "FlipkartRadar" in r_home.text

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
