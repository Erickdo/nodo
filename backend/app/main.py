"""Aplicación FastAPI (API REST + SSE)."""
import time
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.routes import router
from app.config import get_settings
from app.db import SessionLocal, engine
from app.log import get_logger, setup_logging
from app.redis_client import get_redis
from app.updates import current_version
from app.security import apply_security_headers

setup_logging()
log = get_logger("api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.ai_http = httpx.AsyncClient(timeout=get_settings().ai_timeout_seconds)
    yield
    await app.state.ai_http.aclose()
    await engine.dispose()


settings = get_settings()
app = FastAPI(
    title=f"{settings.portal_name} API",
    description="Technology News & Intelligence — The World of Technology, in Real Time. Developed by NexTech 360.",
    version=current_version(),
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_methods=["GET", "POST", "PATCH"],
                   allow_headers=["*"])
app.add_middleware(GZipMiddleware, minimum_size=1024)


@app.middleware("http")
async def access_log(request: Request, call_next):
    start = time.monotonic()
    response = await call_next(request)
    if request.url.path != "/api/v1/stream":
        log.info("request", method=request.method, path=request.url.path, status=response.status_code,
                 ms=int((time.monotonic() - start) * 1000))
    apply_security_headers(request.url.path, response.headers)
    return response


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("unhandled_error", path=request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Error interno"})


@app.get("/health")
async def health():
    checks = {}
    try:
        async with SessionLocal() as s:
            await s.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:  # noqa: BLE001
        checks["database"] = f"error: {exc.__class__.__name__}"
    try:
        await get_redis().ping()
        checks["redis"] = "ok"
    except Exception as exc:  # noqa: BLE001
        checks["redis"] = f"error: {exc.__class__.__name__}"
    ok = all(v == "ok" for v in checks.values())
    return JSONResponse(status_code=200 if ok else 503, content={"status": "ok" if ok else "degraded", **checks})


app.include_router(router)
