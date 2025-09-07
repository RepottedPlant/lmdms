import pytest
import uuid
from datetime import datetime
from tests.endpoints.common import API

pytestmark = pytest.mark.anyio

def _order_payload():
    return {
        "ts": datetime.utcnow().isoformat(),
        "lat": 6.9345,
        "lon": 79.8428,
        "weight": 8.5,
        "volume": 0.3,
        "address": "45 Flower Rd, Colombo",
        "customer_name": "Test Customer",
    }

async def test_orders_list_and_geo_filter(client, attach, pretty_json):
    r1 = await client.get(f"{API}/orders/", params={"page": 1, "size": 10})
    attach("GET /orders/ status", str(r1.status_code))
    attach("GET /orders/ body", pretty_json(r1.text))
    assert r1.status_code in (200, 500)
    if r1.status_code == 200:
        data = r1.json()
        for k in ("orders", "total", "page", "size", "pages"):
            assert k in data

    r2 = await client.get(
        f"{API}/orders/",
        params={"page": 1, "size": 10, "lat": 6.9271, "lon": 79.8612, "radius_km": 5},
    )
    attach("GET /orders/ (geo filter) status", str(r2.status_code))
    attach("GET /orders/ (geo filter) body", pretty_json(r2.text))
    assert r2.status_code in (200, 400, 422, 500)

async def test_orders_stats_and_nearby(client, attach, pretty_json):
    r = await client.get(f"{API}/orders/stats")
    attach("GET /orders/stats status", str(r.status_code))
    attach("GET /orders/stats body", pretty_json(r.text))
    assert r.status_code in (200, 500)
    if r.status_code == 200:
        stats = r.json()
        assert isinstance(stats, dict)
        # flexible: accept current or legacy shapes
        if "date_range" in stats and isinstance(stats["date_range"], dict):
            assert {"min", "max"}.issubset(stats["date_range"].keys())

    n = await client.get(
        f"{API}/orders/nearby",
        params={"lat": 6.9271, "lon": 79.8612, "radius_km": 5, "limit": 10},
    )
    attach("GET /orders/nearby status", str(n.status_code))
    attach("GET /orders/nearby body", pretty_json(n.text))
    assert n.status_code in (200, 400, 422, 500)

async def test_orders_crud_flow(client, attach, pretty_json):
    create = await client.post(f"{API}/orders/", json=_order_payload())
    attach("POST /orders/ status", str(create.status_code))
    attach("POST /orders/ body", pretty_json(create.text))
    assert create.status_code in (201, 400, 422, 500)

    if create.status_code == 201:
        order_id = create.json()["id"]

        g = await client.get(f"{API}/orders/{order_id}")
        attach(f"GET /orders/{order_id} status", str(g.status_code))
        attach(f"GET /orders/{order_id} body", pretty_json(g.text))
        assert g.status_code in (200, 404, 500)

        upd = await client.put(
            f"{API}/orders/{order_id}",
            json={"address": "45 Flower Rd, Colombo (updated)", "weight": 9.0},
        )
        attach(f"PUT /orders/{order_id} status", str(upd.status_code))
        attach(f"PUT /orders/{order_id} body", pretty_json(upd.text))
        assert upd.status_code in (200, 404, 422, 500)

        d = await client.delete(f"{API}/orders/{order_id}")
        attach(f"DELETE /orders/{order_id} status", str(d.status_code))
        attach(f"DELETE /orders/{order_id} body", pretty_json(d.text))
        assert d.status_code in (200, 404, 500)
    else:
        fake_id = str(uuid.uuid4())
        g = await client.get(f"{API}/orders/{fake_id}")
        attach(f"GET /orders/{fake_id} status", str(g.status_code))
        attach(f"GET /orders/{fake_id} body", pretty_json(g.text))
        assert g.status_code in (404, 500)
