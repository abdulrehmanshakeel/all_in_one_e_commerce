import os
import sys
import json
import shutil
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient
from alibaba_engine.database import init_db, save_product_item, query_products, generate_id, get_connection
from alibaba_engine.scraper import clean_text, parse_alibaba_html
from alibaba_engine.exporter import export_data, EXPORT_DIR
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
    assert clean_text("<p>Wholesale <b>Laptop</b> &amp; Charger</p>") == "Wholesale Laptop & Charger"
    assert clean_text(None) == ""


def test_parse_alibaba_html():
    sample_html = """
    <div class="search-card-e-wrapper">
        <a class="search-card-e-slider__link" href="//www.alibaba.com/product-detail/Test-Laptop_1001.html?spm=abc"></a>
        <div class="search-card-e-title">Wholesale 14 Inch Aluminum Business Laptop</div>
        <div class="search-card-e-price-main">$280.00 - $320.00</div>
        <div class="search-card-e-moq">Min. order: 2 pieces</div>
        <div class="search-card-e-company">Shenzhen Tech Factory Ltd.</div>
        <span class="supplier-year">5 yrs CN</span>
        <span class="verified-icon">Verified</span>
        <span class="trade-assurance-icon">TA</span>
        <span class="review-score">4.8</span>
        <img class="search-card-e-slider__img" src="//s.alicdn.com/test1.jpg" />
    </div>
    <div class="search-card-e-wrapper">
        <a class="search-card-e-slider__link" href="/product-detail/Test-Laptop_1002.html"></a>
        <div class="search-card-e-title">Ultra Slim Office Notebook Computer i7</div>
        <div class="search-card-e-price-main">$410.00</div>
        <div class="search-card-e-moq">Min. order: 1 piece</div>
        <div class="search-card-e-company">Guangzhou Computing Co.</div>
        <img class="search-card-e-slider__img" src="//s.alicdn.com/test2.jpg" />
    </div>
    """
    items, has_next = parse_alibaba_html(sample_html, category="Electronics", query_tag="laptop")
    assert len(items) == 2
    assert items[0]["title"] == "Wholesale 14 Inch Aluminum Business Laptop"
    assert items[0]["country"] == "CN"
    assert items[0]["verified"] == "Yes"
    assert items[0]["trade_assurance"] == "Yes"
    assert items[1]["url"] == "https://www.alibaba.com/product-detail/Test-Laptop_1002.html"
    assert has_next is True
    _delete_test_ids([it["id"] for it in items])


def test_database_crud_and_deduplication():
    init_db()
    test_url = "https://www.alibaba.com/product-detail/Unit-Test-Product_999999.html"
    test_id = generate_id(test_url, "Unit Test Industrial Router")
    item = {
        "id": test_id,
        "title": "Unit Test Industrial Router",
        "price": "$45.00 - $55.00",
        "moq": "Min. order: 10 pieces",
        "supplier": "Unit Test Electronics Co.",
        "years": "4 yrs CN",
        "country": "CN",
        "verified": "Yes",
        "trade_assurance": "Yes",
        "rating": "4.9",
        "category": "Electronics",
        "query_tag": "router",
        "url": test_url,
        "image_url": "https://s.alicdn.com/router.jpg",
        "scraped_at": "2026-12-02 12:00:00",
    }
    first = save_product_item(item)
    assert first in (True, False)
    dup = save_product_item(item)
    assert dup is False

    rows = query_products(limit=10, search="Unit Test Industrial Router")
    assert any(r["id"] == test_id for r in rows)
    _delete_test_ids([test_id])


def test_exporters():
    sample_items = [
        {
            "id": "exp_test_1",
            "category": "Electronics",
            "title": "Export Test Gaming Laptop",
            "price": "$500.00",
            "moq": "Min. order: 1 piece",
            "supplier": "Shenzhen OEM Factory",
            "years": "6 yrs CN",
            "country": "CN",
            "verified": "Yes",
            "trade_assurance": "Yes",
            "rating": "4.7",
            "url": "https://www.alibaba.com/product-detail/Export-Test_8888.html",
            "image_url": "",
            "scraped_at": "2026-12-02 12:00:00",
        }
    ]
    res = export_data(sample_items, "all", "unit_test_alibaba_export", append_mode=False)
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
    assert "AlibabaRadar" in r_home.text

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
