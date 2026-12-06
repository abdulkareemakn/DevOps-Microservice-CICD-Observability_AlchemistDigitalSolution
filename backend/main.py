import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from app import cache
from app.config import settings
from app.db.seed import seed_demo_data
from app.db.session import engine
from app.models import Base
from app.routers import books, health, loans, members, summary

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
    # Demo-friendly schema creation. Swap for Alembic migrations in production.
    # Failures are logged but do not stop liveness so readiness can report them.
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        await seed_demo_data()
    except Exception:
        logger.exception("Database initialization failed; readiness will report unavailable")
    yield
    await engine.dispose()
    if cache.client is not None:
        await cache.client.aclose()


app = FastAPI(
    title=settings.app_name,
    description=settings.app_description,
    version=settings.app_version,
    debug=settings.debug,
    lifespan=lifespan,
)

if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


@app.middleware("http")
async def invalidate_cache_on_write(request: Request, call_next) -> Response:
    response = await call_next(request)
    if request.method in WRITE_METHODS and response.status_code < 400:
        await cache.invalidate()
    return response


Instrumentator(
    excluded_handlers=["/metrics", "/api/health/live"],
).instrument(app).expose(app, include_in_schema=False)

app.include_router(health.router)
app.include_router(books.router)
app.include_router(members.router)
app.include_router(loans.router)
app.include_router(summary.router)


@app.get("/api", include_in_schema=False)
async def api_root() -> dict[str, str]:
    return {"name": settings.app_name, "version": settings.app_version, "docs": "/docs"}
