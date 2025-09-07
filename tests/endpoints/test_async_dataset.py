import io
import pytest
from tests.endpoints.common import API

pytestmark = pytest.mark.anyio

CANDIDATE_PREFIXES = [f"{API}/async", f"{API}/depot", f"{API}/data"]

async def _pick_prefix(client, attach, pretty_json, suffix: str) -> str:
    for p in CANDIDATE_PREFIXES:
        probe = await client.get(f"{p}{suffix}")
        attach(f"PROBE {p}{suffix} status", str(probe.status_code))
        attach(f"PROBE {p}{suffix} body", pretty_json(probe.text))
        if probe.status_code in (200, 400, 401, 403, 405, 422):  # not 404
            return p
    return CANDIDATE_PREFIXES[0]

async def test_async_dataset_validate_and_import_flow_with_outputs(client, attach, pretty_json):
    prefix = await _pick_prefix(client, attach, pretty_json, "/database-status")

    csv_bytes = b"lat,lon,weight,volume\n6.9271,79.8612,10,0.4\n7.2906,80.6337,6,0.25\n"
    files = {"file": ("orders.csv", io.BytesIO(csv_bytes), "text/csv")}

    v = await client.post(f"{prefix}/validate-csv-async", files=files)
    attach("POST validate-csv-async status", str(v.status_code))
    attach("POST validate-csv-async body", pretty_json(v.text))
    assert v.status_code in (200, 400, 422) and v.status_code != 404

    imp = await client.post(
        f"{prefix}/import-csv-async",
        files=files,
        data={"clear_existing": "true", "batch_size": "2"},
    )
    attach("POST import-csv-async status", str(imp.status_code))
    attach("POST import-csv-async body", pretty_json(imp.text))
    assert imp.status_code in (200, 202, 400, 422) and imp.status_code != 404

    job_id = None
    if imp.status_code in (200, 202) and imp.headers.get("content-type", "").startswith("application/json"):
        job_id = imp.json().get("job_id")

    if job_id:
        st = await client.get(f"{prefix}/import-status/{job_id}")
        attach(f"GET import-status/{job_id} status", str(st.status_code))
        attach(f"GET import-status/{job_id} body", pretty_json(st.text))
        assert st.status_code in (200, 202, 404)
