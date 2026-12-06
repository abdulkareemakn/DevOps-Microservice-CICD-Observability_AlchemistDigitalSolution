import os
import tempfile
from pathlib import Path

import httpx
import pytest

_db_dir = tempfile.mkdtemp(prefix="library-tests-")
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{Path(_db_dir) / 'test.db'}"
os.environ.pop("REDIS_URL", None)


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client(monkeypatch):
    import main
    from app import cache
    from app.db.session import engine
    from app.models import Base

    monkeypatch.setattr(cache, "client", None)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    transport = httpx.ASGITransport(app=main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        yield http
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
def make_book(client):
    counter = iter(range(1, 1000))

    async def create(**overrides):
        payload = {"title": f"Book {next(counter)}", "author": "Author"} | overrides
        response = await client.post("/api/books", json=payload)
        assert response.status_code == 201, response.text
        return response.json()

    return create


@pytest.fixture
def make_member(client):
    counter = iter(range(1, 1000))

    async def create(**overrides):
        n = next(counter)
        payload = {"name": f"Member {n}", "email": f"m{n}@example.com"} | overrides
        response = await client.post("/api/members", json=payload)
        assert response.status_code == 201, response.text
        return response.json()

    return create
