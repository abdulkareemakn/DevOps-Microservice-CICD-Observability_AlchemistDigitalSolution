import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.config import settings

logger = logging.getLogger(__name__)

PREFIX = "library:"

client: Redis | None = (
    Redis.from_url(settings.redis_url, socket_timeout=1, socket_connect_timeout=1)
    if settings.redis_url
    else None
)


async def cached(key: str, load: Callable[[], Awaitable[Any]]) -> Any:
    if client is None:
        return await load()
    try:
        hit = await client.get(PREFIX + key)
        if hit is not None:
            return json.loads(hit)
    except RedisError:
        logger.warning("Redis read failed for %s; serving from database", key)
        return await load()

    value = await load()
    try:
        await client.set(PREFIX + key, json.dumps(value), ex=settings.cache_ttl_seconds)
    except RedisError:
        logger.warning("Redis write failed for %s", key)
    return value


async def invalidate() -> None:
    if client is None:
        return
    try:
        keys = [key async for key in client.scan_iter(match=PREFIX + "*")]
        if keys:
            await client.delete(*keys)
    except RedisError:
        logger.warning("Redis invalidation failed; entries expire by TTL")
