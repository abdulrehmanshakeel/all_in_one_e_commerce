import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient
from ebay_engine.database import init_db, save_listing_item, query_listings, generate_id, get_connection
from ebay_engine.scraper import clean_text, parse_ebay_html
from ebay_engine.exporter import export_data, EXPORT_DIR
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
    assert clean_text("<p>Dell <b>Latitude</b> &amp; Dock</p>") == "Dell Latitude & Dock"
    assert clean_text(None) == ""


def test_parse_ebay_html_scard_and_sitem():
    modern_html = """
    <ul class="srp-results">
      <li class="s-card" data-listingid="111222333444">
        <a class="s-card__link" href="https://www.ebay.com/itm/111222333444?_skw=laptops"></a>
        <div class="s-card__title">Lenovo ThinkPad T14 Gen 2 i5 16GB Opens in a new window or tab</div>
        <div class="s-card__subtitle-row"><div class="s-card__subtitle">Lenovo</div></div>
        <div class="s-card__subtitle-row"><div class="s-card__subtitle">Very Good - Refurbished</div></div>
        <div class="s-card__attribute-row"><span class="s-card__price">$299.00</span></div>
        <div class="s-card__attribute-row">Buy It Now</div>
        <div class="s-card__attribute-row">Free delivery</div>
        <div class="s-card__attribute-row">Located in United States</div>
        <div class="s-card__attribute-row">12 watchers</div>
        <div class="s-card__attribute-row"><span>thinkstore</span><span>99.8% positive (12K)</span></div>
        <img class="s-card__image" src="https://i.ebayimg.com/images/g/test/s-l500.webp" />
      </li>
    </ul>
    <a class="pagination__next" href="https://www.ebay.com/sch/i.html?_nkw=laptops&_pgn=2">Next</a>
    """
    items, has_next, next_url = parse_ebay_html(modern_html, category="Electronics", query_tag="laptops")
    assert len(items) == 1
    assert items[0]["item_id"] == "111222333444"
    assert items[0]["title"] == "Lenovo ThinkPad T14 Gen 2 i5 16GB"
    assert items[0]["price"] == "$299.00"
    assert items[0]["condition"] == "Very Good - Refurbished"
    assert items[0]["seller"] == "thinkstore"
    assert items[0]["location"] == "United States"
    assert has_next is True
    assert "_pgn=2" in next_url
    _delete_test_ids([items[0]["id"]])


def test_database_crud_and_deduplication():
    init_db()
    test_url = "https://www.ebay.com/itm/999888777666"
    test_id = generate_id(test_url, "Unit Test Apple MacBook Air M2")
    item = {
        "id": test_id,
        "item_id": "999888777666",
        "title": "Unit Test Apple MacBook Air M2",
        "price": "$749.00",
        "shipping": "Free shipping",
        "condition": "Pre-Owned",
        "buying_format": "Buy It Now",
        "watchers_or_sold": "18 watchers",
        "seller": "unit_test_seller",
        "seller_rating": "100% positive (500)",
        "location": "United States",
        "specs": "Apple · 16 GB",
        "promo_or_badges": "",
        "sponsored": "No",
        "category": "Electronics",
        "query_tag": "macbook",
        "url": test_url,
        "image_url": "https://i.ebayimg.com/test.webp",
        "scraped_at": "2026-12-02 12:00:00",
    }
    first = save_listing_item(item)
    assert first in (True, False)
    dup = save_listing_item(item)
    assert dup is False

    rows = query_listings(limit=10, search="Unit Test Apple MacBook")
    assert any(r["id"] == test_id for r in rows)
    _delete_test_ids([test_id])


def test_exporters():
    sample_items = [
        {
            "id": "eb_exp_1",
            "item_id": "257810244569",
            "category": "Electronics",
            "title": "Export Test Dell Latitude 5520",
            "price": "$240.00",
            "shipping": "Free shipping",
            "condition": "Very Good - Refurbished",
            "buying_format": "Buy It Now",
            "watchers_or_sold": "5 watchers",
            "seller": "tech_dealer",
            "seller_rating": "99.5% positive",
            "location": "United States",
            "specs": "Dell",
            "promo_or_badges": "eBay Refurbished",
            "sponsored": "No",
            "url": "https://www.ebay.com/itm/257810244569",
            "image_url": "",
            "scraped_at": "2026-12-02 12:00:00",
        }
    ]
    res = export_data(sample_items, "all", "unit_test_ebay_export", append_mode=False)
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
    assert "eBayRadar" in r_home.text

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

    r_post = client.post("/search", json={"query": "Dell", "limit": 5})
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
    assert "Electronics" in d_cat["categories"]
    assert "refurbished" in d_cat["conditions"]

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
    assert "Electronics" in cats
    assert len(cats) >= 5
