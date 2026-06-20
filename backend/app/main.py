"""FastAPI application factory.

Wires CORS, rate limiting, structured logging, global error handling,
database init + demo seeding, and all routers.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.core.config import settings
from app.core.deps import limiter
from app.core.logging import configure_logging, get_logger
from app.db.base import init_db

log = get_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    init_db()
    if settings.seed_on_startup:
        try:
            from app.services.seeding import seed_if_empty

            seed_if_empty()
        except Exception as exc:  # pragma: no cover - seeding is best-effort
            log.warning("seed_failed", error=str(exc))
    log.info("startup_complete", environment=settings.environment)
    yield
    log.info("shutdown")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Multi-agent Customer Data Platform & Marketing Intelligence Suite.",
        lifespan=lifespan,
    )

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        log.error("unhandled_exception", path=str(request.url), error=str(exc))
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "error": str(exc)},
        )

    @app.get("/health", tags=["system"])
    async def health():
        return {"status": "ok", "service": settings.app_name}

    # Routers
    from app.api import (
        analytics,
        auth,
        campaign,
        customers,
        dashboard,
        insights,
        predictions,
        reports,
        run,
        search,
        segments,
    )

    app.include_router(run.router)
    app.include_router(auth.router)
    app.include_router(customers.router)
    app.include_router(segments.router)
    app.include_router(predictions.router)
    app.include_router(campaign.router)
    app.include_router(analytics.router)
    app.include_router(dashboard.router)
    app.include_router(insights.router)
    app.include_router(search.router)
    app.include_router(reports.router)

    return app


app = create_app()
