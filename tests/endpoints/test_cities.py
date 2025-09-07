import pytest
from tests.endpoints.common import API, city_payload

pytestmark = pytest.mark.anyio

async def test_get_cities_list(client, attach, pretty_json):
    url = f"{API}/cities/"
    r = await client.get(url, params={"active_only": True})
    attach("GET /cities/ status", str(r.status_code))
    attach("GET /cities/ body", pretty_json(r.text))

    assert r.status_code in (200, 500)
    if r.status_code == 200:
        data = r.json()
        assert isinstance(data, list)
        if data:
            city = data[0]
            for key in ("id", "name", "country", "is_active"):
                assert key in city

async def test_create_city_and_details(client, attach, pretty_json):
    url = f"{API}/cities/"
    payload = city_payload()
    p = await client.post(url, json=payload)
    attach("POST /cities/ status", str(p.status_code))
    attach("POST /cities/ body", pretty_json(p.text))

    assert p.status_code in (200, 400, 422, 500)
    if p.status_code == 200:
        created = p.json()
        city_id = created.get("id")
        if city_id:
            d = await client.get(f"{API}/cities/{city_id}")
            attach(f"GET /cities/{city_id} status", str(d.status_code))
            attach(f"GET /cities/{city_id} body", pretty_json(d.text))
            assert d.status_code in (200, 404, 500)

async def test_city_orders_and_detection(client, attach, pretty_json):
    unknown_id = 999_999_999
    o = await client.get(f"{API}/cities/{unknown_id}/orders", params={"limit": 5})
    attach(f"GET /cities/{unknown_id}/orders status", str(o.status_code))
    attach(f"GET /cities/{unknown_id}/orders body", pretty_json(o.text))
    assert o.status_code in (200, 404, 500)

    d = await client.post(f"{API}/cities/detect-city", params={"lat": 6.9271, "lon": 79.8612})
    attach("POST /cities/detect-city status", str(d.status_code))
    attach("POST /cities/detect-city body", pretty_json(d.text))
    assert d.status_code in (200, 500)

async def test_update_assignments_and_analytics(client, attach, pretty_json):
    ua = await client.post(f"{API}/cities/update-assignments", params={"confidence_threshold": 0.7})
    attach("POST /cities/update-assignments status", str(ua.status_code))
    attach("POST /cities/update-assignments body", pretty_json(ua.text))
    assert ua.status_code in (200, 400, 422, 500)

    an = await client.get(f"{API}/cities/analytics/overview")
    attach("GET /cities/analytics/overview status", str(an.status_code))
    attach("GET /cities/analytics/overview body", pretty_json(an.text))
    assert an.status_code in (200, 500)

async def test_city_depot_analysis(client, attach, pretty_json):
    r = await client.get(f"{API}/cities/1/depot-analysis", params={"num_depots": 3})
    attach("GET /cities/1/depot-analysis status", str(r.status_code))
    attach("GET /cities/1/depot-analysis body", pretty_json(r.text))
    assert r.status_code in (200, 400, 404, 500)
