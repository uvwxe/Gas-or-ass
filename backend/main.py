"""Gas or Ass API: FastAPI app. See docs/API.md for the contract."""
from __future__ import annotations

import asyncio
import contextlib
import logging
from typing import Optional

import httpx
from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from chains import detect_kind
from config import Settings
from db import Database
from models import CheckRequest, CheckResponse, DetectRequest, DetectResponse, RecentItem
from service import run_check

VERSION = "2.0.0"
log = logging.getLogger("gasorass")
logging.getLogger("httpx").setLevel(logging.WARNING)  # httpx logs full URLs at INFO


def client_ip(request: Request, trust_proxy: bool) -> str:
    if trust_proxy:
        xff = request.headers.get("x-forwarded-for", "")
        parts = [p.strip() for p in xff.split(",") if p.strip()]
        if parts:
            return parts[-1]  # entry appended by our own trusted proxy
    return request.client.host if request.client else "unknown"


async def _maintenance(db: Database):
    while True:
        await asyncio.sleep(3600)
        try:
            await db.purge()
        except Exception as e:
            log.error("purge failed: %s", type(e).__name__)


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    settings = settings or Settings.from_env()

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI):
        db = Database(settings.database_path)
        await db.open()
        app.state.db = db
        app.state.settings = settings
        app.state.client = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.http_timeout_seconds),
            headers={"User-Agent": "gas-or-ass/2.0", "Accept": "application/json"},
            limits=httpx.Limits(max_connections=50, max_keepalive_connections=10),
            follow_redirects=True)
        task = asyncio.create_task(_maintenance(db))
        try:
            yield
        finally:
            task.cancel()
            await app.state.client.aclose()
            await db.close()

    app = FastAPI(title="Gas or Ass", version=VERSION, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware, allow_origins=list(settings.cors_origins), allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"], expose_headers=["Retry-After"])

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError):
        parts = []
        for err in exc.errors():
            loc = ".".join(str(x) for x in err.get("loc", ()) if x not in ("body", "query", "path"))
            parts.append(f"{loc}: {err.get('msg')}" if loc else str(err.get("msg")))
        return JSONResponse({"detail": "; ".join(parts) or "Invalid request."}, status_code=400)

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        log.error("unhandled %s on %s", type(exc).__name__, request.url.path)
        return JSONResponse({"detail": "Internal server error."}, status_code=500)

    async def _check(request: Request, address: str, chain: Optional[str], refresh: bool):
        s = request.app.state
        return await run_check(client=s.client, db=s.db, settings=s.settings, address=address, chain=chain,
                               refresh=refresh, ip=client_ip(request, s.settings.trust_proxy))

    @app.get("/health")
    async def health():
        return {"status": "ok", "version": VERSION}

    @app.post("/detect", response_model=DetectResponse)
    async def detect(body: DetectRequest):
        addr = body.address.strip()
        kind = detect_kind(addr)
        return DetectResponse(address=addr, kind=kind, valid=kind is not None)

    @app.post("/check", response_model=CheckResponse)
    async def check_post(request: Request, body: CheckRequest):
        return await _check(request, body.address, body.chain, body.refresh)

    @app.get("/check/{chain}/{address}", response_model=CheckResponse)
    async def check_get(request: Request, chain: str, address: str, refresh: bool = Query(False)):
        return await _check(request, address, chain, refresh)

    @app.get("/recent", response_model=list[RecentItem])
    async def recent(request: Request, limit: int = Query(20, ge=1, le=100)):
        return await request.app.state.db.recent_list(limit)

    return app


app = create_app()
