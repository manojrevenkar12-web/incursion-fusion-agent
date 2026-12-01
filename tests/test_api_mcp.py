import json

from fastapi.testclient import TestClient

from fusion.core.api import create_app
from fusion.core.evals import SITE, StaticSource
from fusion.lab.simmodel import SimModel


def client():
    src = StaticSource([])
    return TestClient(create_app(lambda: src, lambda: SimModel(3)))


def test_assess_streams_ag_ui_events_over_sse():
    c = client()
    assert c.get("/health").json()["sites"] == [SITE.id]
    with c.stream("POST", "/v1/assess", json={"site_id": SITE.id, "t0": 0, "t1": 21600}) as r:
        assert r.headers["content-type"].startswith("text/event-stream")
        events = [json.loads(line[6:]) for line in r.iter_lines() if line.startswith("data: ")]
    types = [e["type"] for e in events]
    assert types[0] == "RUN_STARTED" and types[-1] == "RUN_FINISHED"
    snap = next(e for e in events if e["type"] == "STATE_SNAPSHOT")["snapshot"]
    assert snap["hostile"] is True and snap["launches"][0]["platform_id"] == "V-1"
    assert c.post("/v1/assess", json={"site_id": "NOPE", "t0": 0, "t1": 10}).status_code == 404
    assert c.post("/v1/assess", json={"site_id": SITE.id, "t0": 10, "t1": 5}).status_code == 422
    assert "fusion_events_total" in c.get("/metrics").text


async def test_mcp_server_lists_read_only_tools_and_answers():
    from fusion.core.mcp_server import build

    server = build(StaticSource([]))
    names = {t.name for t in await server.list_tools()}
    assert names == {"radar_tracks", "sightings", "entity_paths", "launch_estimates"}
    assert not names & {"share_brief", "site_file"}
