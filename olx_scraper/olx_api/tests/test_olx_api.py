import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient
from olx_engine.database import init_db, save_ad_item, query_ads, generate_id, get_connection
from olx_engine.scraper import clean_text, parse_olx_html
from olx_engine.exporter import export_data, EXPORT_DIR
from cli import get_available_categories
from app import app

client = TestClient(app)


def _delete_test_ids(ids):
    conn = get_connection()
    with conn:
        for tid in ids:
            conn.execute("DELETE FROM ads WHERE id = ?", (tid,))
    conn.close()


def test_clean_text():
    assert clean_text("<p>HP <b>ProBook</b> &amp; Bag</p>") == "HP ProBook & Bag"
    assert clean_text(None) == ""


def test_parse_olx_html():
    sample_html = """
    <ul>
      <li aria-label="Listing">
        <a href="/item/dell-latitude-7420-i7-11th-gen-iid-1122334455"></a>
        <img src="https://images.olx.com.pk/thumbnails/test1.jpeg" />
        <div>Featured</div>
        <div>Rs 92,000</div>
        <div>Dell Latitude 7420 Core i7 11th Gen 16GB/512GB</div>
        <div>Gulberg III, Lahore • 2 days ago</div>
      </li>
    </ul>
    """
    items, _ = parse_olx_html(sample_html, category="Electronics & Computers", query_tag="laptop")
    assert len(items) == 1
    assert items[0]["ad_id"] == "1122334455"
    assert items[0]["price"] == "Rs 92,000"
    assert items[0]["featured"] == "Yes"
    assert items[0]["location"] == "Gulberg III, Lahore"
    assert items[0]["posted_at"] == "2 days ago"
    _delete_test_ids([items[0]["id"]])


def test_database_crud_and_deduplication():
    init_db()
    test_url = "https://www.olx.com.pk/item/unit-test-thinkpad-iid-999888777"
    test_id = generate_id(test_url, "Unit Test ThinkPad X1 Carbon")
    item = {
        "id": test_id,
        "ad_id": "999888777",
        "title": "Unit Test ThinkPad X1 Carbon",
        "price": "Rs 115,000",
        "location": "F-10, Islamabad",
        "posted_at": "1 day ago",
        "featured": "Yes",
        "seller": "IslamabadTech",
        "condition": "Used",
        "brand": "Lenovo",
        "verified": "Yes",
        "specs": "16GB / 512GB",
        "category": "Electronics & Computers",
        "query_tag": "laptop",
        "url": test_url,
        "image_url": "https://images.olx.com.pk/test.jpeg",
        "scraped_at": "2026-12-02 12:00:00",
    }
    first = save_ad_item(item)
    assert first in (True, False)
    dup = save_ad_item(item)
    assert dup is False

    rows = query_ads(limit=10, search="Unit Test ThinkPad X1")
    assert any(r["id"] == test_id for r in rows)
    _delete_test_ids([test_id])


def test_exporters():
    sample_items = [
        {
            "id": "olx_exp_1",
            "ad_id": "1122019210",
            "category": "Electronics & Computers",
            "title": "Export Test HP ProBook 650",
            "price": "Rs 65,000",
            "location": "Shahra-e-Faisal, Karachi",
            "posted_at": "4 days ago",
            "featured": "Yes",
            "seller": "TechZone",
            "condition": "Used",
            "brand": "HP",
            "verified": "Yes",
            "specs": "16GB / 512GB",
            "url": "https://www.olx.com.pk/item/export-test-iid-1122019210",
            "image_url": "",
            "scraped_at": "2026-12-02 12:00:00",
        }
    ]
    res = export_data(sample_items, "all", "unit_test_olx_export", append_mode=False)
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
    assert "OLXRadar" in r_home.text

    r_get = client.get("/health_check")
    assert r_get.status_code == 200
    data = r_get.json()
    assert data["status"] == "completed"
    assert data["extracted"]["health"]["status"] == "healthy"
    assert data["extracted"]["health"]["providers"]["total_ads_indexed"] > 0

    r_post = client.post("/health_check", json={})
    assert r_post.status_code == 200
    assert r_post.json()["status"] == "completed"


def test_search_and_ads_endpoints():
    r_auto = client.get("/search")
    assert r_auto.status_code == 200
    d_auto = r_auto.json()
    assert d_auto["status"] == "completed"
    assert d_auto["extracted"]["total_results"] > 0

    r_post = client.post("/search", json={"query": "Pro Book", "limit": 5})
    assert r_post.status_code == 200
    d_post = r_post.json()
    assert d_post["status"] == "completed"
    assert len(d_post["extracted"]["results"]) <= 5

    r_ads = client.get("/ads?limit=5")
    assert r_ads.status_code == 200
    assert r_ads.json()["status"] == "success"
    assert len(r_ads.json()["data"]) > 0


def test_categories_and_stats_endpoints():
    r_cat = client.get("/categories")
    assert r_cat.status_code == 200
    d_cat = r_cat.json()
    assert d_cat["status"] == "success"
    assert "Electronics & Computers" in d_cat["categories"]
    assert "Karachi" in d_cat["cities"]

    r_stats = client.get("/stats")
    assert r_stats.status_code == 200
    d_stats = r_stats.json()
    assert d_stats["status"] == "success"
    assert d_stats["data"]["total_ads"] > 0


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
    with client.websocket_connect("/ws/ads") as ws:
        msg = ws.receive_json()
        assert msg["event"] == "connected"
        assert isinstance(msg["initial_data"], list)

        ws.send_text(json.dumps({"action": "ping"}))
        pong = ws.receive_json()
        assert pong["event"] == "pong"


def test_cli_categories():
    cats = get_available_categories()
    assert "Electronics & Computers" in cats
    assert len(cats) >= 5
