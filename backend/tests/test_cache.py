import pytest
from fakeredis import FakeAsyncRedis
from redis.exceptions import ConnectionError as RedisConnectionError

from app import cache

pytestmark = pytest.mark.anyio


@pytest.fixture
def redis(client, monkeypatch):
    fake = FakeAsyncRedis()
    monkeypatch.setattr(cache, "client", fake)
    return fake


async def test_summary_is_cached_and_invalidated_by_writes(client, redis, make_book):
    await make_book()
    assert (await client.get("/api/summary")).json()["books"] == 1
    assert await redis.exists("library:summary")

    await make_book()

    assert not await redis.exists("library:summary")
    assert (await client.get("/api/summary")).json()["books"] == 2


async def test_cached_book_list_is_served_from_redis(client, redis, make_book):
    await make_book(title="Original")
    await client.get("/api/books")
    await redis.set("library:books:100:0", b"[]")

    assert (await client.get("/api/books")).json() == []


async def test_failed_write_keeps_cache(client, redis, make_book):
    await make_book()
    await client.get("/api/summary")

    response = await client.post("/api/loans", json={"book_id": 999, "member_id": 999})

    assert response.status_code == 404
    assert await redis.exists("library:summary")


class BrokenRedis:
    async def get(self, *_args, **_kwargs):
        raise RedisConnectionError("down")

    async def set(self, *_args, **_kwargs):
        raise RedisConnectionError("down")

    async def ping(self):
        raise RedisConnectionError("down")

    async def scan_iter(self, *_args, **_kwargs):
        raise RedisConnectionError("down")
        yield


async def test_unreachable_redis_falls_back_to_database(client, monkeypatch, make_book):
    monkeypatch.setattr(cache, "client", BrokenRedis())

    await make_book()
    summary = await client.get("/api/summary")
    health = (await client.get("/api/health")).json()

    assert summary.status_code == 200
    assert summary.json()["books"] == 1
    assert health["status"] == "degraded"
    assert health["checks"]["redis"] == "down"
