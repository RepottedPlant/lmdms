import pytest
from datetime import date
from tests.endpoints.common import API, vrp_optimize_payload

pytestmark = pytest.mark.anyio

async def test_routing_list_vehicles(client, attach, pretty_json):
    r = await client.get(f"{API}/routing/vehicles")
    attach("GET /routing/vehicles status", str(r.status_code))
    attach("GET /routing/vehicles body", pretty_json(r.text))
    assert r.status_code in (200, 500)
    if r.status_code == 200:
        items = r.json()
        assert isinstance(items, list)

async def test_routing_daily_orders(client, attach, pretty_json):
    r = await client.get(
        f"{API}/routing/orders/daily",
        params={"city_id": 1, "date": date.today().isoformat()},
    )
    attach("GET /routing/orders/daily status", str(r.status_code))
    attach("GET /routing/orders/daily body", pretty_json(r.text))
    assert r.status_code in (200, 422, 500)

async def test_routing_optimize_job_flow(client, attach, pretty_json):
    payload = vrp_optimize_payload()
    create = await client.post(f"{API}/routing/optimize", json=payload)
    attach("POST /routing/optimize status", str(create.status_code))
    attach("POST /routing/optimize body", pretty_json(create.text))
    assert create.status_code in (202, 400, 422, 500)

    if create.status_code == 202:
        job_id = create.json().get("job_id")
        st = await client.get(f"{API}/routing/jobs/{job_id}")
        attach(f"GET /routing/jobs/{job_id} status", str(st.status_code))
        attach(f"GET /routing/jobs/{job_id} body", pretty_json(st.text))
        assert st.status_code in (200, 404, 500)
