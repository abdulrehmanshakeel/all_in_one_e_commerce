import asyncio
import json
import os
import random
import time
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

from combined_engine.broadcaster import hub
from combined_engine.database import get_stats, init_db, query_products
from combined_engine.exporter import EXPORT_DIR, export_data
from combined_engine.scraper import (
    CATEGORY_KEYWORDS,
    PLATFORM_META,
    PLATFORM_ORDER,
    ROTATING_CATEGORIES,
    SUPPORTED_PLATFORMS,
    fetch_live_combined,
    normalize_platform_label,
)

init_db()

app = FastAPI(
    title="Quark Combined Multi-Platform E-Commerce Intelligence API",
    description=(
        "Enterprise-grade unified multi-platform e-commerce intelligence, cross-marketplace search, "
        "price & seller benchmarking, and live streaming API covering Amazon, Walmart, AliExpress, "
        "Daraz, Flipkart, OLX, Alibaba, and Etsy with Excel/CSV/JSON exports."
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

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
os.makedirs(STATIC_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

_rotation_idx = 0


def _clean_param(val: Any) -> Optional[str]:
    if val is None:
        return None
    s = str(val).strip()
    if not s or s.startswith("{{") or s.endswith("}}") or s.lower() in ("{}", "{ }", "null", "none", "undefined"):
        return None
    return s


def _safe_int(val: Any, default: int = 10, lo: int = 1, hi: int = 500) -> int:
    s = _clean_param(val)
    if not s:
        return default
    try:
        return max(lo, min(hi, int(float(s))))
    except Exception:
        return default


def _safe_float(val: Any) -> Optional[float]:
    s = _clean_param(val)
    if not s:
        return None
    try:
        return float(s)
    except Exception:
        return None


@app.get("/", response_class=HTMLResponse)
@app.post("/", response_class=HTMLResponse)
async def root_dashboard():
    index_path = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_path):
        with open(index_path, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read(), status_code=200)
    return HTMLResponse(content="<h1>OmniCartRadar Combined Intelligence API</h1>", status_code=200)


@app.get("/health_check")
@app.post("/health_check")
async def health_check():
    stats = get_stats()
    return {
        "status": "completed",
        "extracted": {
            "health": {
                "status": "healthy",
                "service": "Quark Combined Multi-Platform E-Commerce Intelligence API",
                "version": "1.0.0",
                "timestamp": int(time.time()),
                "gateway": "ok",
                "providers": {
                    "database_sqlite_wal": "connected",
                    "live_broadcaster": "connected",
                    "playwright_multiplatform_engine": "ready",
                    "supported_platforms_count": len(SUPPORTED_PLATFORMS),
                    "supported_categories_count": len(CATEGORY_KEYWORDS),
                    "total_products_indexed": stats["total_products"],
                    "platforms_breakdown": stats["platforms"],
                },
                "supported_parameters": [
                    "query",
                    "platform",
                    "category",
                    "seller",
                    "location",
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


async def _handle_search(params: Dict[str, Any]):
    global _rotation_idx
    query = _clean_param(params.get("query") or params.get("search") or params.get("keyword"))
    platform = _clean_param(params.get("platform"))
    category = _clean_param(params.get("category"))
    seller = _clean_param(params.get("seller") or params.get("seller_or_brand"))
    location = _clean_param(params.get("location"))
    min_rating = _safe_float(params.get("min_rating"))
    date = _clean_param(params.get("date"))
    date_from = _clean_param(params.get("date_from"))
    date_to = _clean_param(params.get("date_to"))
    limit = _safe_int(params.get("limit"), default=10, lo=1, hi=200)
    offset = _safe_int(params.get("offset"), default=0, lo=0, hi=50000)

    active_platform = normalize_platform_label(platform) if platform and platform.lower() not in ("all", "all platforms") else None
    active_cat = category if category and category.lower() not in ("all", "all categories") else None
    is_auto = False

    if not any([query, active_platform, active_cat, seller, location, min_rating is not None, date, date_from, date_to]):
        is_auto = True
        active_platform = SUPPORTED_PLATFORMS[_rotation_idx % len(SUPPORTED_PLATFORMS)]
        _rotation_idx += 1

    rows = query_products(
        limit=limit,
        offset=offset,
        platform=active_platform,
        category=active_cat,
        seller=seller,
        location=location,
        min_rating=min_rating,
        search=query,
        date=date,
        date_from=date_from,
        date_to=date_to,
    )

    if not rows and query and str(params.get("live_fallback", "")).lower() in ("1", "true", "yes"):
        target_plats = [active_platform.lower()] if active_platform else [PLATFORM_ORDER[0]]
        live_rows = await asyncio.to_thread(
            fetch_live_combined,
            keyword=query,
            platforms=target_plats,
            category=active_cat or "Electronics",
            max_pages=1,
            limit_per_platform=limit,
            headless=True,
        )
        rows = live_rows[:limit]

    if not rows and is_auto:
        rows = query_products(limit=limit, offset=offset)

    return {
        "status": "completed",
        "extracted": {
            "result_type": "auto_rotated_multiplatform" if is_auto else "filtered_multiplatform_products",
            "active_platform": active_platform or "All Platforms",
            "active_category": active_cat or "All Categories",
            "query": query,
            "date_filter": date,
            "total_results": len(rows),
            "results": rows,
        },
    }


@app.get("/search")
async def search_get(request: Request):
    return await _handle_search(dict(request.query_params))


@app.post("/search")
async def search_post(request: Request):
    body: Dict[str, Any] = {}
    try:
        raw = await request.json()
        if isinstance(raw, dict):
            body = raw
    except Exception:
        body = {}
    merged = {**dict(request.query_params), **body}
    return await _handle_search(merged)


@app.get("/products")
@app.post("/products")
@app.get("/api/products")
async def get_products(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    platform: Optional[str] = None,
    category: Optional[str] = None,
    seller: Optional[str] = None,
    location: Optional[str] = None,
    min_rating: Optional[float] = None,
    search: Optional[str] = None,
    date: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
):
    rows = query_products(
        limit=limit,
        offset=offset,
        platform=platform,
        category=category,
        seller=seller,
        location=location,
        min_rating=min_rating,
        search=search,
        date=date,
        date_from=date_from,
        date_to=date_to,
    )
    return {
        "status": "success",
        "count": len(rows),
        "limit": limit,
        "offset": offset,
        "data": rows,
    }


@app.get("/platforms")
@app.post("/platforms")
@app.get("/api/platforms")
@app.get("/sources")
@app.get("/categories")
@app.post("/categories")
@app.get("/api/categories")
async def get_platforms_and_categories():
    return {
        "status": "success",
        "total_platforms": len(SUPPORTED_PLATFORMS),
        "platforms": SUPPORTED_PLATFORMS,
        "platform_meta": PLATFORM_META,
        "total_categories": len(ROTATING_CATEGORIES),
        "categories": ROTATING_CATEGORIES,
        "category_keywords": CATEGORY_KEYWORDS,
    }


@app.get("/stats")
@app.post("/stats")
@app.get("/api/stats")
async def get_system_stats():
    stats = get_stats()
    return {
        "status": "success",
        "data": {
            **stats,
            "active_websockets": len(hub.clients),
            "active_sse_clients": len(hub.sse_clients),
            "supported_platforms": SUPPORTED_PLATFORMS,
        },
    }


@app.get("/export")
@app.post("/export")
@app.get("/api/export")
async def export_products(
    format: str = Query("excel", description="Export format: excel, xlsx, csv, json"),
    platform: Optional[str] = None,
    category: Optional[str] = None,
    seller: Optional[str] = None,
    location: Optional[str] = None,
    min_rating: Optional[float] = None,
    search: Optional[str] = None,
    date: Optional[str] = None,
    limit: int = Query(200, ge=1, le=2000),
    filename: Optional[str] = None,
):
    fmt = format.strip().lower()
    if fmt not in ("excel", "xlsx", "csv", "json"):
        raise HTTPException(status_code=400, detail="Unsupported format. Use excel, csv, or json.")

    items = query_products(
        limit=limit,
        platform=platform,
        category=category,
        seller=seller,
        location=location,
        min_rating=min_rating,
        search=search,
        date=date,
    )
    out_base = filename or f"combined_export_{int(time.time())}"
    paths = export_data(items, fmt, out_base, append_mode=False)
    key = "excel" if fmt in ("excel", "xlsx") else fmt
    filepath = paths.get(key)
    if not filepath or not os.path.exists(filepath):
        raise HTTPException(status_code=500, detail="Failed to generate export file.")

    media_map = {
        "excel": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "csv": "text/csv; charset=utf-8",
        "json": "application/json",
    }
    return FileResponse(
        path=filepath,
        media_type=media_map[key],
        filename=os.path.basename(filepath),
    )


@app.post("/api/scrape")
async def trigger_scrape(request: Request):
    body: Dict[str, Any] = {}
    try:
        raw = await request.json()
        if isinstance(raw, dict):
            body = raw
    except Exception:
        body = {}

    keyword = _clean_param(body.get("keyword") or body.get("query")) or "laptops"
    plat_raw = _clean_param(body.get("platforms") or body.get("platform"))
    category = _clean_param(body.get("category")) or "Electronics"
    max_pages = _safe_int(body.get("max_pages"), default=1, lo=1, hi=5)
    plat_list = [p.strip().lower() for p in plat_raw.split(",") if p.strip()] if plat_raw and plat_raw.lower() != "all" else None

    scraped = await asyncio.to_thread(
        fetch_live_combined,
        keyword=keyword,
        platforms=plat_list,
        category=category,
        max_pages=max_pages,
        limit_per_platform=10,
        headless=True,
    )
    await hub.broadcast("scrape_completed", {"keyword": keyword, "count": len(scraped)})
    return {
        "status": "success",
        "keyword": keyword,
        "platforms": plat_list or PLATFORM_ORDER,
        "count": len(scraped),
        "data": scraped,
    }


@app.websocket("/ws/products")
async def websocket_products(websocket: WebSocket):
    await hub.connect(websocket)
    try:
        initial = query_products(limit=25)
        await websocket.send_text(json.dumps({"event": "connected", "initial_data": initial}))
        while True:
            msg = await websocket.receive_text()
            try:
                parsed = json.loads(msg)
                if isinstance(parsed, dict) and parsed.get("action") == "ping":
                    await websocket.send_text(json.dumps({"event": "pong", "timestamp": int(time.time())}))
            except Exception:
                pass
    except WebSocketDisconnect:
        hub.disconnect(websocket)
    except Exception:
        hub.disconnect(websocket)


@app.get("/sse/products")
async def sse_products(request: Request):
    queue: asyncio.Queue = asyncio.Queue()
    hub.sse_clients.append(queue)

    async def event_stream():
        try:
            initial = query_products(limit=10)
            yield f"data: {json.dumps({'event': 'connected', 'initial_data': initial})}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {msg}\n\n"
                except asyncio.TimeoutError:
                    yield f"data: {json.dumps({'event': 'heartbeat', 'timestamp': int(time.time())})}\n\n"
        finally:
            if queue in hub.sse_clients:
                hub.sse_clients.remove(queue)

    return StreamingResponse(event_stream(), media_type="text/event-stream")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
