import os
import time
import json
import random
import asyncio
from io import BytesIO
from typing import Optional, Dict, Any, List

from fastapi import FastAPI, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from olx_engine.database import init_db, query_ads, get_stats
from olx_engine.scraper import (
    CATEGORY_KEYWORDS,
    ROTATING_CATEGORIES,
    PAKISTAN_CITIES,
    fetch_live_olx,
)
from olx_engine.broadcaster import hub

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

app = FastAPI(
    title="Quark OLX Pakistan Classifieds & Ads Intelligence API",
    description=(
        "Enterprise-grade real-time OLX.com.pk classifieds, PKR pricing, city/neighborhood location, "
        "posted timestamp, featured badge, seller, condition, and specs intelligence API "
        "with Playwright extraction, WAL SQLite caching, WebSocket/SSE streaming, and Excel/CSV/JSON exports."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

try:
    init_db()
except Exception:
    pass


async def get_request_params(request: Request) -> dict:
    combined = dict(request.query_params)
    if request.method in ("POST", "PUT", "PATCH"):
        try:
            body = await request.json()
            if isinstance(body, dict):
                combined.update(body)
        except Exception:
            pass
    return combined


def _parse_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    return str(val or "").strip().lower() in ("1", "true", "yes", "y")


@app.api_route("/", methods=["GET", "POST"], response_class=HTMLResponse)
async def serve_index(request: Request):
    index_path = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_path):
        with open(index_path, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(content="""
        <html>
            <head><title>Quark OLX Intelligence API</title></head>
            <body style='font-family: sans-serif; background: #0b132b; color: white; padding: 40px;'>
                <h1 style='color: #23e5db;'>Quark OLX Pakistan Classifieds & Ads Intelligence API</h1>
                <p>Status: <strong style='color: #00e699;'>Operational (Worker Ready)</strong></p>
                <p>Interactive Docs: <a href='/docs' style='color: #00c8ff;'>/docs</a></p>
                <p>Live Search: <a href='/search' style='color: #00c8ff;'>/search</a></p>
                <p>Health Diagnostics: <a href='/health_check' style='color: #00c8ff;'>/health_check</a></p>
            </body>
        </html>
    """)


@app.api_route("/health_check", methods=["GET", "POST"])
async def health_check_endpoint(request: Request):
    st = get_stats()
    return {
        "status": "completed",
        "extracted": {
            "health": {
                "status": "healthy",
                "service": "Quark OLX Pakistan Classifieds & Ads Intelligence API",
                "version": "1.0.0",
                "timestamp": int(time.time()),
                "gateway": "ok",
                "providers": {
                    "database_sqlite_wal": "connected",
                    "live_playwright_engine": "connected",
                    "supported_categories_count": len(CATEGORY_KEYWORDS),
                    "total_ads_indexed": st.get("total_ads", 0),
                },
                "supported_parameters": [
                    "query",
                    "category",
                    "city",
                    "condition",
                    "featured_only",
                    "date",
                    "date_from",
                    "date_to",
                    "format",
                    "limit",
                    "offset",
                ],
            }
        },
    }


@app.api_route("/search", methods=["GET", "POST"])
async def search_endpoint(request: Request):
    params = await get_request_params(request)
    query = params.get("query") or params.get("search") or params.get("q")
    category = params.get("category") or params.get("topic")
    city = params.get("city") or params.get("location")
    condition = params.get("condition")
    featured_only = _parse_bool(params.get("featured_only"))
    live_mode = _parse_bool(params.get("live"))
    date_val = params.get("date")
    date_from = params.get("date_from")
    date_to = params.get("date_to")

    try:
        limit = max(1, min(100, int(params.get("limit", 10))))
    except Exception:
        limit = 10

    try:
        offset = max(0, int(params.get("offset", 0)))
    except Exception:
        offset = 0

    ads: List[Dict[str, Any]] = []
    if not live_mode:
        ads = query_ads(
            limit=limit,
            offset=offset,
            category=category,
            city=city,
            condition=condition,
            featured_only=featured_only,
            search=query,
            date=date_val,
            date_from=date_from,
            date_to=date_to,
        )

    is_auto_rotated = False
    active_category = category

    if not ads:
        if not query and not category and not city and not date_val:
            is_auto_rotated = True
            active_category = random.choice(ROTATING_CATEGORIES)
            ads = query_ads(limit=limit, offset=offset)

    if not ads or live_mode:
        target_kw = query or CATEGORY_KEYWORDS.get(active_category or "", "laptops")
        live_items = await asyncio.to_thread(
            fetch_live_olx,
            target_kw,
            active_category or "Electronics & Computers",
            limit,
            1,
            False,
        )
        if live_items:
            ads = live_items

    return {
        "status": "completed",
        "extracted": {
            "result_type": "auto_rotated_ads" if is_auto_rotated else "filtered_ads",
            "active_category": active_category or "All",
            "city_filter": city or "All Cities",
            "query": query,
            "date_filter": date_val or (f"{date_from} to {date_to}" if date_from else None),
            "total_results": len(ads),
            "results": ads[:limit],
        },
    }


@app.api_route("/ads", methods=["GET", "POST"])
@app.get("/api/ads")
@app.api_route("/products", methods=["GET", "POST"])
@app.get("/api/products")
async def ads_endpoint(request: Request):
    params = await get_request_params(request)
    category = params.get("category")
    city = params.get("city") or params.get("location")
    condition = params.get("condition")
    featured_only = _parse_bool(params.get("featured_only"))
    search = params.get("search") or params.get("query") or params.get("q")
    date_val = params.get("date")

    try:
        limit = max(1, min(500, int(params.get("limit", 50))))
    except Exception:
        limit = 50

    try:
        offset = max(0, int(params.get("offset", 0)))
    except Exception:
        offset = 0

    items = query_ads(
        limit=limit,
        offset=offset,
        category=category,
        city=city,
        condition=condition,
        featured_only=featured_only,
        search=search,
        date=date_val,
    )

    if not items:
        live_res = await search_endpoint(request)
        items = live_res.get("extracted", {}).get("results", [])

    return {
        "status": "success",
        "count": len(items),
        "limit": limit,
        "offset": offset,
        "data": items,
    }


@app.api_route("/categories", methods=["GET", "POST"])
@app.get("/api/categories")
@app.api_route("/sources", methods=["GET", "POST"])
@app.get("/api/sources")
async def categories_endpoint():
    cats = sorted(list(CATEGORY_KEYWORDS.keys()))
    return {
        "status": "success",
        "total_categories": len(cats),
        "categories": cats,
        "category_keywords": CATEGORY_KEYWORDS,
        "cities": PAKISTAN_CITIES,
        "supported_filters": ["query", "category", "city", "condition", "featured_only"],
    }


@app.api_route("/stats", methods=["GET", "POST"])
@app.get("/api/stats")
async def stats_endpoint():
    st = get_stats()
    st["active_websockets"] = len(hub.active_websockets)
    st["active_sse_clients"] = len(hub.sse_queues)
    st["scheduler_crawling"] = False
    st["scheduler_status"] = "Ready"
    st["system_time"] = int(time.time())

    result = dict(st)
    result["status"] = "success"
    result["data"] = st
    return result


@app.api_route("/export", methods=["GET", "POST"])
@app.get("/api/export")
async def export_endpoint(request: Request):
    params = await get_request_params(request)
    fmt = (params.get("format") or "excel").lower()
    category = params.get("category")
    city = params.get("city") or params.get("location")
    condition = params.get("condition")
    featured_only = _parse_bool(params.get("featured_only"))
    search = params.get("search") or params.get("query")
    date_val = params.get("date")

    try:
        limit = max(1, min(1000, int(params.get("limit", 100))))
    except Exception:
        limit = 100

    items = query_ads(
        limit=limit,
        category=category,
        city=city,
        condition=condition,
        featured_only=featured_only,
        search=search,
        date=date_val,
    )
    if not items:
        live = await search_endpoint(request)
        items = live.get("extracted", {}).get("results", [])

    if fmt in ("excel", "xlsx"):
        try:
            import openpyxl
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "OLX Ads"
            headers = [
                "ID", "Ad ID", "Category", "Ad Title", "Price", "Location",
                "Posted At", "Featured", "Seller", "Condition", "Brand",
                "Verified", "Specs", "URL", "Scraped At",
            ]
            ws.append(headers)
            for it in items:
                ws.append([
                    it.get("id", ""),
                    it.get("ad_id", ""),
                    it.get("category", ""),
                    it.get("title", ""),
                    it.get("price", ""),
                    it.get("location", ""),
                    it.get("posted_at", ""),
                    it.get("featured", ""),
                    it.get("seller", ""),
                    it.get("condition", ""),
                    it.get("brand", ""),
                    it.get("verified", ""),
                    it.get("specs", ""),
                    it.get("url", ""),
                    it.get("scraped_at", ""),
                ])
            buf = BytesIO()
            wb.save(buf)
            buf.seek(0)
            return Response(
                content=buf.getvalue(),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"Content-Disposition": f"attachment; filename=olx_export_{int(time.time())}.xlsx"},
            )
        except Exception:
            fmt = "json"

    if fmt == "csv":
        import csv
        import io
        buf = io.StringIO()
        buf.write("\ufeff")
        fieldnames = [
            "id", "ad_id", "category", "title", "price", "location", "posted_at",
            "featured", "seller", "condition", "brand", "verified", "specs", "url", "scraped_at",
        ]
        writer = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for it in items:
            writer.writerow(it)
        return Response(
            content=buf.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f"attachment; filename=olx_export_{int(time.time())}.csv"},
        )

    return JSONResponse(content={"status": "success", "count": len(items), "data": items})


class ScrapeTriggerRequest(BaseModel):
    query: Optional[str] = "laptops"
    category: Optional[str] = "Electronics & Computers"
    limit: Optional[int] = 15


@app.post("/api/scrape")
async def trigger_scrape(req: Optional[ScrapeTriggerRequest] = None):
    kw = (req.query if req and req.query else "laptops")
    cat = (req.category if req and req.category else "Electronics & Computers")
    lim = (req.limit if req and req.limit else 15)
    hub.set_loop(asyncio.get_running_loop())
    items = await asyncio.to_thread(fetch_live_olx, kw, cat, lim, 1, False)
    for it in items:
        await hub.broadcast_ad_item(it)
    return {
        "status": "triggered",
        "message": f"Scraped {len(items)} ads for '{kw}'",
        "count": len(items),
    }


@app.websocket("/ws/ads")
@app.websocket("/ws/products")
async def websocket_ads_endpoint(websocket: WebSocket):
    hub.set_loop(asyncio.get_running_loop())
    await hub.connect_ws(websocket)
    try:
        init_items = query_ads(limit=12)
        await websocket.send_text(json.dumps({
            "event": "connected",
            "message": "Connected to Real-Time OLX Classifieds Stream",
            "initial_data": init_items,
        }))
        while True:
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
                if msg.get("action") == "ping":
                    await websocket.send_text(json.dumps({"event": "pong"}))
            except Exception:
                pass
    except WebSocketDisconnect:
        hub.disconnect_ws(websocket)
    except Exception:
        hub.disconnect_ws(websocket)


@app.get("/sse/ads")
@app.get("/sse/products")
async def sse_ads_endpoint(request: Request):
    async def event_generator():
        q: asyncio.Queue = asyncio.Queue()
        hub.sse_queues.add(q)
        try:
            yield f"event: connected\ndata: {json.dumps({'message': 'Connected to SSE OLX Stream'})}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    payload = await asyncio.wait_for(q.get(), timeout=15)
                    yield f"data: {payload}\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        finally:
            hub.sse_queues.discard(q)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("ACTOR_WEB_SERVER_PORT", os.environ.get("PORT", 8080)))
    print(f"Starting Quark OLX Intelligence API on port {port}...")
    uvicorn.run(app, host="0.0.0.0", port=port)
