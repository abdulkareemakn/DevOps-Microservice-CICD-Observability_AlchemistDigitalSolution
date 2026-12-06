import os
import socket
import time

from fastapi import APIRouter, Response, status
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import cache
from app.config import settings
from app.db.session import SessionDep

router = APIRouter(prefix="/api/health", tags=["health"])

STARTED_AT = time.monotonic()


def _memory_rss_bytes() -> int | None:
    try:
        with open("/proc/self/statm") as statm:
            return int(statm.read().split()[1]) * os.sysconf("SC_PAGE_SIZE")
    except (OSError, ValueError, IndexError):
        return None


async def _database_status(session) -> str:
    try:
        await session.execute(text("SELECT 1"))
    except (SQLAlchemyError, OSError):
        return "down"
    return "ok"


async def _redis_status() -> str:
    if cache.client is None:
        return "disabled"
    try:
        await cache.client.ping()
    except (RedisError, OSError):
        return "down"
    return "ok"


@router.get("")
async def health(session: SessionDep, response: Response) -> dict:
    database = await _database_status(session)
    redis = await _redis_status()

    if database != "ok":
        overall = "down"
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    elif redis == "down":
        overall = "degraded"
    else:
        overall = "ok"

    return {
        "status": overall,
        "instance": socket.gethostname(),
        "version": settings.app_version,
        "uptime_seconds": round(time.monotonic() - STARTED_AT, 1),
        "memory_rss_bytes": _memory_rss_bytes(),
        "checks": {"database": database, "redis": redis},
    }


@router.get("/live")
async def liveness() -> dict[str, str]:
    return {"status": "ok"}
