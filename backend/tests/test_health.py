import pytest
from sqlalchemy.exc import OperationalError

import main
from app.db.session import get_session

pytestmark = pytest.mark.anyio


class UnreachableSession:
    async def execute(self, *_args, **_kwargs):
        raise OperationalError("SELECT 1", {}, ConnectionRefusedError())


@pytest.fixture
def database_down():
    async def session():
        yield UnreachableSession()

    main.app.dependency_overrides[get_session] = session
    yield
    main.app.dependency_overrides.pop(get_session, None)


async def test_health_reports_checks_uptime_and_memory(client):
    response = await client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["instance"]
    assert body["checks"] == {"database": "ok", "redis": "disabled"}
    assert body["uptime_seconds"] >= 0
    assert body["memory_rss_bytes"] is None or body["memory_rss_bytes"] > 0


async def test_health_returns_503_when_database_is_unreachable(client, database_down):
    response = await client.get("/api/health")

    assert response.status_code == 503
    assert response.json()["status"] == "down"
    assert response.json()["checks"]["database"] == "down"


async def test_liveness_stays_up_when_database_is_unreachable(client, database_down):
    response = await client.get("/api/health/live")

    assert response.status_code == 200
