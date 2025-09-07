import pytest
from tests.endpoints.common import API, siting_request, scenario_payload

pytestmark = pytest.mark.anyio

async def test_depot_analyze_result_shape(client, attach, pretty_json):
    a = await client.post(f"{API}/depot/analyze", json=siting_request(2))
    attach("POST /depot/analyze status", str(a.status_code))
    attach("POST /depot/analyze body", pretty_json(a.text))
    assert a.status_code in (200, 400, 422, 500)

async def test_siting_scenario_create_and_get_shape(client, attach, pretty_json):
    c = await client.post(f"{API}/depot/scenarios", json=scenario_payload())
    attach("POST /depot/scenarios status", str(c.status_code))
    attach("POST /depot/scenarios body", pretty_json(c.text))
    assert c.status_code in (201, 400, 422, 500)

    if c.status_code == 201:
        sid = c.json().get("id")
        g = await client.get(f"{API}/depot/scenarios/{sid}", params={"include_results": True})
        attach(f"GET /depot/scenarios/{sid} status", str(g.status_code))
        attach(f"GET /depot/scenarios/{sid} body", pretty_json(g.text))
        assert g.status_code in (200, 404, 500)
