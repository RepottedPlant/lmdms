# tests/services/test_jsprit_client.py
import pytest
import asyncio

from app.services.jsprit_client import (
    JspritClient, Order, Depot, VehicleType,
    Location, VRPConstraints, OptimizationConfig
)

pytestmark = pytest.mark.anyio("asyncio")


# ----- tiny fake aiohttp machinery -----

class DummyResponse:
    def __init__(self, status: int, json_data=None, text_data=""):
        self.status = status
        self._json = json_data
        self._text = text_data

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def json(self):
        return self._json

    async def text(self):
        return self._text


class DummySession:
    """
    Match aiohttp interface we use: .get/.post return async context managers.
    You can pass callables to compute a response dynamically from url/payload.
    """
    def __init__(self, get_map=None, post_map=None):
        self._get_map = get_map or {}
        self._post_map = post_map or {}
        self.closed = False

    async def close(self):
        self.closed = True

    def _resolve(self, mapping, url, *, json=None):
        entry = mapping.get(url)
        if callable(entry):
            return entry(url, json)
        return entry or DummyResponse(404, {"status": "NOT_FOUND"})

    def get(self, url):
        return self._resolve(self._get_map, url)

    def post(self, url, json=None, headers=None):
        return self._resolve(self._post_map, url, json=json)


# ----- common sample payloads -----

ORDERS = [
    Order(id="o1", location=Location(lat=1, lng=2), demand={"weight": 10, "volume": 0.2}),
]
DEPOTS = [Depot(id="d1", location=Location(lat=1.1, lng=2.2))]
VEHS = [VehicleType(type_id="van", capacity={"weight": 1000, "volume": 8.0})]


# ----- tests -----

async def test_health_check_ok(monkeypatch):
    async def ensure_session(self):
        return DummySession(get_map={"http://x/api/v1/vrp/health": DummyResponse(200)})

    monkeypatch.setattr(JspritClient, "_ensure_session", ensure_session)
    c = JspritClient(base_url="http://x/api/v1/vrp")
    assert await c.health_check() is True


async def test_health_check_fail(monkeypatch):
    async def ensure_session(self):
        return DummySession(get_map={"http://x/api/v1/vrp/health": DummyResponse(500)})

    monkeypatch.setattr(JspritClient, "_ensure_session", ensure_session)
    c = JspritClient(base_url="http://x/api/v1/vrp")
    assert await c.health_check() is False


async def test_optimize_sync_success(monkeypatch):
    async def ensure_session(self):
        return DummySession(post_map={
            "http://x/api/v1/vrp/optimize/sync": DummyResponse(200, {"solution": {"routes": []}})
        })

    monkeypatch.setattr(JspritClient, "_ensure_session", ensure_session)
    c = JspritClient(base_url="http://x/api/v1/vrp")
    out = await c.optimize_vrp_sync(ORDERS, DEPOTS, VEHS, VRPConstraints(), OptimizationConfig())
    assert "solution" in out


async def test_optimize_sync_error_raises(monkeypatch):
    async def ensure_session(self):
        return DummySession(post_map={
            "http://x/api/v1/vrp/optimize/sync": DummyResponse(500, text_data="boom")
        })

    monkeypatch.setattr(JspritClient, "_ensure_session", ensure_session)
    c = JspritClient(base_url="http://x/api/v1/vrp")
    with pytest.raises(Exception):
        await c.optimize_vrp_sync(ORDERS, DEPOTS, VEHS)


async def test_optimize_async_accepted(monkeypatch):
    async def ensure_session(self):
        return DummySession(post_map={
            "http://x/api/v1/vrp/optimize": DummyResponse(202, {"status": "PENDING", "job_id": "J1"})
        })

    monkeypatch.setattr(JspritClient, "_ensure_session", ensure_session)
    c = JspritClient(base_url="http://x/api/v1/vrp")
    out = await c.optimize_vrp_async(ORDERS, DEPOTS, VEHS)
    assert out["status"] == "PENDING" and out["job_id"] == "J1"


async def test_get_job_status_paths(monkeypatch):
    async def ensure_session(self):
        return DummySession(get_map={
            "http://x/api/v1/vrp/jobs/J1": DummyResponse(200, {"status": "COMPLETED", "result": {}}),
            "http://x/api/v1/vrp/jobs/missing": DummyResponse(404),
        })

    monkeypatch.setattr(JspritClient, "_ensure_session", ensure_session)
    c = JspritClient(base_url="http://x/api/v1/vrp")
    ok = await c.get_job_status("J1")
    missing = await c.get_job_status("missing")
    assert ok["status"] == "COMPLETED"
    assert missing["status"] == "NOT_FOUND"


async def test_wait_for_completion_happy_path(monkeypatch):
    # speed up polling
    async def fast_sleep(_): pass
    monkeypatch.setattr(asyncio, "sleep", fast_sleep)

    calls = {"n": 0}

    def job_status_factory(url, _json):
        calls["n"] += 1
        if calls["n"] < 3:
            return DummyResponse(200, {"status": "PENDING"})
        return DummyResponse(200, {"status": "COMPLETED", "result": {"routes": []}})

    async def ensure_session(self):
        return DummySession(get_map={"http://x/api/v1/vrp/jobs/J1": job_status_factory})

    monkeypatch.setattr(JspritClient, "_ensure_session", ensure_session)
    c = JspritClient(base_url="http://x/api/v1/vrp")
    res = await c.wait_for_completion("J1", max_wait_seconds=1, check_interval=0)
    assert res["status"] == "COMPLETED"
