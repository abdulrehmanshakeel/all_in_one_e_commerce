import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient
from etsy_engine.database import init_db, save_listing_item, query_listings, generate_id, get_connection
from etsy_engine.scraper import clean_text, parse_etsy_html
from etsy_engine.exporter import export_data, EXPORT_DIR
from cli import get_available_categories
from app import app

client = TestClient(app)


def _delete_test_ids(ids):
    conn = get_connection()
    with conn:
        for tid in ids:
            conn.execute("DELETE FROM listings WHERE id = ?", (tid,))
    conn.close()


def test_clean_text():
    assert clean_text("<p>Handmade <b>Silver</b> &amp; Leather</p>") == "Handmade Silver & Leather"
    assert clean_text(None) == ""


def test_parse_etsy_html():
    sample_html = """
    <div class="wt-listing-card" data-palette-listing-id="4455667788">
      <a class="listing-link" href="/listing/4455667788/handmade-leather-laptop-sleeve?ref=sr">
        <h2>Handmade Full Grain Leather Laptop Sleeve 14 Inch</h2>
        <img class="wt-width-full" src="https://i.etsystatic.com/sample1.jpg" />
      </a>
      <span class="currency-symbol">$</span><span class="currency-value">49.50</span>
      <span class="wt-text-strikethrough">$65.00</span>
      <p class="wt-text-caption">Ad by ArtisanLeatherShop</p>
      <input type="hidden" name="rating" value="4.9" />
      <span class="wt-text-body-smaller">(412)</span>
      <span class="wt-badge">Bestseller</span>
      <span class="wt-badge">Free shipping</span>
    </div>
    <a data-direction="next" href="https://www.etsy.com/search?q=laptop&page=2">Next</a>
    """
    items, has_next = parse_etsy_html(sample_html, category="Handmade & Tech", query_tag="laptop")
    assert len(items) == 1
    assert items[0]["listing_id"] == "4455667788"
    assert items[0]["price"] == "$49.50"
    assert items[0]["original_price"] == "$65.00"
    assert items[0]["shop_name"] == "ArtisanLeatherShop"
    assert "Bestseller" in items[0]["badges"]
    assert has_next is True
    _delete_test_ids([items[0]["id"]])


def test_database_crud_and_deduplication():
    init_db()
    test_url = "https://www.etsy.com/listing/9998887771/unit-test-leather-stand"
    test_id = generate_id(test_url, "Unit Test Solid Walnut Laptop Stand")
    item = {
        "id": test_id,
        "listing_id": "9998887771",
        "title": "Unit Test Solid Walnut Laptop Stand",
        "price": "USD85.00",
        "original_price": "USD110.00",
        "shop_name": "WoodCraftShop",
        "rating": "4.9 (120)",
        "badges": "Star Seller | Free shipping",
        "category": "Handmade & Tech",
        "query_tag": "laptop stand",
        "url": test_url,
        "image_url": "https://i.etsystatic.com/stand.jpg",
        "scraped_at": "2026-12-02 12:00:00",
    }
    first = save_listing_item(item)
    assert first in (True, False)
    dup = save_listing_item(item)
    assert dup is False

    rows = query_listings(limit=10, search="Unit Test Solid Walnut")
    assert any(r["id"] == test_id for r in rows)
    _delete_test_ids([test_id])


def test_exporters():
    sample_items = [
        {
            "id": "et_exp_1",
            "listing_id": "4306668476",
            "category": "Vintage Finds",
            "title": "Export Test Vintage ThinkPad Sleeve",
            "price": "USD55.00",
            "original_price": "N/A",
            "shop_name": "RetroTechShop",
            "rating": "4.8 (95)",
            "badges": "Bestseller",
            "url": "https://www.etsy.com/listing/4306668476/export-test",
            "image_url": "",
            "scraped_at": "2026-12-02 12:00:00",
        }
    ]
    res = export_data(sample_items, "all", "unit_test_etsy_export", append_mode=False)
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
    assert "EtsyRadar" in r_home.text

    r_get = client.get("/health_check")
    assert r_get.status_code == 200
    data = r_get.json()
    assert data["status"] == "completed"
    assert data["extracted"]["health"]["status"] == "healthy"
    assert data["extracted"]["health"]["providers"]["total_listings_indexed"] > 0

    r_post = client.post("/health_check", json={})
    assert r_post.status_code == 200
    assert r_post.json()["status"] == "completed"


def test_search_and_listings_endpoints():
    r_auto = client.get("/search")
    assert r_auto.status_code == 200
    d_auto = r_auto.json()
    assert d_auto["status"] == "completed"
    assert d_auto["extracted"]["total_results"] > 0

    r_post = client.post("/search", json={"query": "thinkpad", "limit": 5})
    assert r_post.status_code == 200
    d_post = r_post.json()
    assert d_post["status"] == "completed"
    assert len(d_post["extracted"]["results"]) <= 5

    r_list = client.get("/listings?limit=5")
    assert r_list.status_code == 200
    assert r_list.json()["status"] == "success"
    assert len(r_list.json()["data"]) > 0


def test_categories_and_stats_endpoints():
    r_cat = client.get("/categories")
    assert r_cat.status_code == 200
    d_cat = r_cat.json()
    assert d_cat["status"] == "success"
    assert "Handmade & Tech" in d_cat["categories"]
    assert "Bestseller" in d_cat["badge_types"]

    r_stats = client.get("/stats")
    assert r_stats.status_code == 200
    d_stats = r_stats.json()
    assert d_stats["status"] == "success"
    assert d_stats["data"]["total_listings"] > 0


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
    with client.websocket_connect("/ws/listings") as ws:
        msg = ws.receive_json()
        assert msg["event"] == "connected"
        assert isinstance(msg["initial_data"], list)

        ws.send_text(json.dumps({"action": "ping"}))
        pong = ws.receive_json()
        assert pong["event"] == "pong"


def test_cli_categories():
    cats = get_available_categories()
    assert "Handmade & Tech" in cats
    assert len(cats) >= 5
