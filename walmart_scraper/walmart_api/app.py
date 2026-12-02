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

from walmart_engine.database import init_db, query_products, get_stats
from walmart_engine.scraper import (
    CATEGORY_KEYWORDS,
    ROTATING_CATEGORIES,
    fetch_live_walmart,
)
from walmart_engine.broadcaster import hub

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

app = FastAPI(
    title="Quark Walmart Marketplace & Retail Intelligence API",
    description=(
        "Enterprise-grade real-time Walmart.com product, pricing, rollback/original price, rating, "
        "reviews count, 3rd-party Marketplace seller detection, stock availability, and fulfillment badge "
        "intelligence API with __NEXT_DATA__ Playwright extraction, WAL SQLite caching, WebSocket/SSE streaming, and Excel/CSV/JSON exports."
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
            <head><title>Quark Walmart Intelligence API</title></head>
            <body style='font-family: sans-serif; background: #0b132b; color: white; padding: 40px;'>
                <h1 style='color: #0071dc;'>Quark Walmart Marketplace & Retail Intelligence API</h1>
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
                "service": "Quark Walmart Marketplace & Retail Intelligence API",
                "version": "1.0.0",
                "timestamp": int(time.time()),
                "gateway": "ok",
                "providers": {
                    "database_sqlite_wal": "connected",
                    "live_next_data_playwright_engine": "connected",
                    "supported_categories_count": len(CATEGORY_KEYWORDS),
                    "total_products_indexed": st.get("total_products", 0),
                },
                "supported_parameters": [
                    "query",
                    "category",
                    "marketplace_only",
                    "in_stock_only",
                    "exclude_sponsored",
                    "seller",
                    "min_rating",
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
    marketplace_only = _parse_bool(params.get("marketplace_only"))
    in_stock_only = _parse_bool(params.get("in_stock_only"))
    exclude_sponsored = _parse_bool(params.get("exclude_sponsored"))
    seller = params.get("seller")
    live_mode = _parse_bool(params.get("live"))
    date_val = params.get("date")
    date_from = params.get("date_from")
    date_to = params.get("date_to")

    min_rating = None
    if params.get("min_rating") not in (None, ""):
        try:
            min_rating = float(params.get("min_rating"))
        except Exception:
            min_rating = None

    try:
        limit = max(1, min(100, int(params.get("limit", 10))))
    except Exception:
        limit = 10

    try:
        offset = max(0, int(params.get("offset", 0)))
    except Exception:
        offset = 0

    products: List[Dict[str, Any]] = []
    if not live_mode:
        products = query_products(
            limit=limit,
            offset=offset,
            category=category,
            marketplace_only=marketplace_only,
            in_stock_only=in_stock_only,
            exclude_sponsored=exclude_sponsored,
            seller=seller,
            min_rating=min_rating,
            search=query,
            date=date_val,
            date_from=date_from,
            date_to=date_to,
        )

    is_auto_rotated = False
    active_category = category

    if not products:
        if not query and not category and not marketplace_only and not date_val:
            is_auto_rotated = True
            active_category = random.choice(ROTATING_CATEGORIES)
            products = query_products(limit=limit, offset=offset)

    if not products or live_mode:
        target_kw = query or CATEGORY_KEYWORDS.get(active_category or "", "laptops")
        live_items = await asyncio.to_thread(
            fetch_live_walmart,
            target_kw,
            active_category or "Electronics",
            marketplace_only,
            limit,
            1,
            False,
        )
        if live_items:
            products = live_items

    return {
        "status": "completed",
        "extracted": {
            "result_type": "auto_rotated_products" if is_auto_rotated else "filtered_products",
            "active_category": active_category or "All",
            "marketplace_only": marketplace_only,
            "query": query,
            "date_filter": date_val or (f"{date_from} to {date_to}" if date_from else None),
            "total_results": len(products),
            "results": products[:limit],
        },
    }


@app.api_route("/products", methods=["GET", "POST"])
@app.get("/api/products")
async def products_endpoint(request: Request):
    params = await get_request_params(request)
    category = params.get("category")
    marketplace_only = _parse_bool(params.get("marketplace_only"))
    in_stock_only = _parse_bool(params.get("in_stock_only"))
    exclude_sponsored = _parse_bool(params.get("exclude_sponsored"))
    seller = params.get("seller")
    search = params.get("search") or params.get("query") or params.get("q")
    date_val = params.get("date")

    min_rating = None
    if params.get("min_rating") not in (None, ""):
        try:
            min_rating = float(params.get("min_rating"))
        except Exception:
            min_rating = None

    try:
        limit = max(1, min(500, int(params.get("limit", 50))))
    except Exception:
        limit = 50

    try:
        offset = max(0, int(params.get("offset", 0)))
    except Exception:
        offset = 0

    items = query_products(
        limit=limit,
        offset=offset,
        category=category,
        marketplace_only=marketplace_only,
        in_stock_only=in_stock_only,
        exclude_sponsored=exclude_sponsored,
        seller=seller,
        min_rating=min_rating,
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
        "supported_filters": ["query", "category", "marketplace_only", "in_stock_only", "exclude_sponsored", "seller", "min_rating"],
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
    marketplace_only = _parse_bool(params.get("marketplace_only"))
    in_stock_only = _parse_bool(params.get("in_stock_only"))
    search = params.get("search") or params.get("query")
    date_val = params.get("date")

    try:
        limit = max(1, min(1000, int(params.get("limit", 100))))
    except Exception:
        limit = 100

    items = query_products(
        limit=limit,
        category=category,
        marketplace_only=marketplace_only,
        in_stock_only=in_stock_only,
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
            ws.title = "Walmart Products"
            headers = [
                "ID", "Item ID", "Category", "Product Title", "Price", "Original Price",
                "Rating", "Reviews", "Seller", "Marketplace Seller", "Availability",
                "Fulfillment Badges", "Sponsored", "URL", "Scraped At",
            ]
            ws.append(headers)
            for it in items:
                ws.append([
                    it.get("id", ""),
                    it.get("item_id", ""),
                    it.get("category", ""),
                    it.get("title", ""),
                    it.get("price", ""),
                    it.get("original_price", ""),
                    it.get("rating", ""),
                    it.get("reviews", ""),
                    it.get("seller", ""),
                    it.get("is_marketplace", ""),
                    it.get("availability", ""),
                    it.get("fulfillment_badges", ""),
                    it.get("sponsored", ""),
                    it.get("url", ""),
                    it.get("scraped_at", ""),
                ])
            buf = BytesIO()
            wb.save(buf)
            buf.seek(0)
            return Response(
                content=buf.getvalue(),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"Content-Disposition": f"attachment; filename=walmart_export_{int(time.time())}.xlsx"},
            )
        except Exception:
            fmt = "json"

    if fmt == "csv":
        import csv
        import io
        buf = io.StringIO()
        buf.write("\ufeff")
        fieldnames = [
            "id", "item_id", "category", "title", "price", "original_price",
            "rating", "reviews", "seller", "is_marketplace", "availability",
            "fulfillment_badges", "sponsored", "url", "scraped_at",
        ]
        writer = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for it in items:
            writer.writerow(it)
        return Response(
            content=buf.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f"attachment; filename=walmart_export_{int(time.time())}.csv"},
        )

    return JSONResponse(content={"status": "success", "count": len(items), "data": items})


class ScrapeTriggerRequest(BaseModel):
    query: Optional[str] = "laptops"
    category: Optional[str] = "Electronics"
    marketplace_only: Optional[bool] = False
    limit: Optional[int] = 15


@app.post("/api/scrape")
async def trigger_scrape(req: Optional[ScrapeTriggerRequest] = None):
    kw = (req.query if req and req.query else "laptops")
    cat = (req.category if req and req.category else "Electronics")
    mp = (req.marketplace_only if req and req.marketplace_only is not None else False)
    lim = (req.limit if req and req.limit else 15)
    hub.set_loop(asyncio.get_running_loop())
    items = await asyncio.to_thread(fetch_live_walmart, kw, cat, mp, lim, 1, False)
    for it in items:
        await hub.broadcast_product_item(it)
    return {
        "status": "triggered",
        "message": f"Scraped {len(items)} items for '{kw}'",
        "count": len(items),
    }


@app.websocket("/ws/products")
async def websocket_products_endpoint(websocket: WebSocket):
    hub.set_loop(asyncio.get_running_loop())
    await hub.connect_ws(websocket)
    try:
        init_items = query_products(limit=12)
        await websocket.send_text(json.dumps({
            "event": "connected",
            "message": "Connected to Real-Time Walmart Product Stream",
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


@app.get("/sse/products")
async def sse_products_endpoint(request: Request):
    async def event_generator():
        q: asyncio.Queue = asyncio.Queue()
        hub.sse_queues.add(q)
        try:
            yield f"event: connected\ndata: {json.dumps({'message': 'Connected to SSE Walmart Stream'})}\n\n"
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
    print(f"Starting Quark Walmart Intelligence API on port {port}...")
    uvicorn.run(app, host="0.0.0.0", port=port)
