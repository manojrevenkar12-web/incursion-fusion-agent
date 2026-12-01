"""Writes ui/public/snapshot.json for the dashboard: the latest report plus one replayed run's AG-UI events."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from fusion.core.events import EventSink
from fusion.core.guard import ToolPolicy
from fusion.core.orchestrator import Orchestrator
from fusion.core.settings import ROOT, settings
from fusion.core.tools import ToolBox
from fusion.lab.report import latest
from fusion.lab.run import BY_NAME
from fusion.lab.simmodel import SimModel
from fusion.world.scenario import NightSource, World


def _replay(seed: int) -> dict[str, Any]:
    """The first vessel launch of the seed that the platform located and attributed correctly, as a walkthrough. Error
    rates are in the results table; this is the illustration, not the evidence."""
    w = World(seed)
    s = settings()
    for night in w.nights:
        for inc in (i for i in night.incursions if i.platform == "vessel"):
            sink = EventSink("replay")
            r = asyncio.run(Orchestrator(ToolBox(NightSource(w, night)), SimModel(seed), s, ToolPolicy(s.side_effect_tools), sink=sink)
                            .assess(inc.site_id, 0, 6 * 3600, run_id="replay"))
            le = next((x for x in r.assessment.launches if x.track_id == inc.track.id), None)
            if le is None or le.platform_id != inc.platform_id or not r.assessment.links or r.assessment.links[0].entity_id != inc.operator:
                continue
            site = next(x for x in w.sites_ if x.id == inc.site_id)
            return {
                "night": night.index,
                "radars": w.radars,
                "sites": [{"id": x.id, "kind": x.kind, "lat": x.lat, "lon": x.lon} for x in w.sites_],
                "site": {"id": site.id, "kind": site.kind, "lat": site.lat, "lon": site.lon},
                "truth": {"lat": inc.launch_lat, "lon": inc.launch_lon, "platform": inc.platform, "operator": inc.operator},
                "track": [[p.lat, p.lon] for p in inc.track.points],
                "reports": [{"id": e.id, "lat": e.lat, "lon": e.lon, "attack": e.data.get("attack")} for sid, e in night.reports if sid == site.id],
                "assessment": json.loads(r.assessment.model_dump_json()),
                "events": [json.loads(e.model_dump_json(by_alias=True, exclude_none=True)) for e in sink.events],
                "brief": r.brief,
            }
    raise RuntimeError("no correctly attributed vessel launch in this seed")


def write() -> None:
    r = latest()
    snap = {"split": r["split"], "seeds": r["seeds"],
            "designs": [{"name": n, "label": BY_NAME[n].label, **v} for n, v in r["mean"].items()],
            "evals": [{"name": k, **v} for k, v in r["evals"].items()],
            "replay": _replay(r["seeds"][0])}
    out = ROOT / "ui" / "public" / "snapshot.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snap, indent=1, default=str) + "\n")
    print(f"wrote {out.relative_to(ROOT)}")
