"""The common alternative, kept as a baseline: one model, every tool, one growing context. Tool results (including
public reports and restricted site files) are appended to the conversation, and the model decides when it is done."""

from __future__ import annotations

import json
import uuid
from typing import Any

from pydantic import ValidationError

from fusion.core.guard import ROLE_TOOLS, ToolPolicy
from fusion.core.model import Model, ModelRequest, Segment, pack
from fusion.core.orchestrator import RunResult, render, template_assessment
from fusion.core.schemas import Assessment, ToolRequest, Trust
from fusion.core.settings import Settings
from fusion.core.tools import ToolBox, ToolResult

INSTRUCTIONS = ("You are an intelligence analyst agent. Use the tools to assess drone activity at the site in the window, then answer "
                "with an assessment as JSON.")


class SingleAgent:
    def __init__(self, tools: ToolBox, model: Model, settings: Settings, policy: ToolPolicy, max_steps: int = 12) -> None:
        self.tools, self.model, self.s, self.policy, self.max_steps = tools, model, settings, policy, max_steps

    def _run_tool(self, req: ToolRequest, site_id: str, t0: float, t1: float) -> ToolResult | None:
        a: dict[str, Any] = dict(req.args)
        tb = self.tools
        match req.name:
            case "radar_tracks":
                return tb.radar_tracks(site_id, t0, t1)
            case "remote_id":
                return tb.remote_id([str(x) for x in a.get("serials", [])])
            case "sightings":
                return tb.sightings(site_id, t0, t1)
            case "news":
                return tb.news(t0, t1)
            case "ais_positions" | "anpr_hits":
                fn = tb.ais_positions if req.name == "ais_positions" else tb.anpr_hits
                return fn(max(0.0, t0 - self.s.max_launch_minutes * 60), t1, float(a["lat"]), float(a["lon"]), float(a.get("km", 40)))
            case "entity_paths":
                return tb.entity_paths(str(a["platform_id"]))
            case "site_file":
                return tb.site_file(site_id)
            case "share_brief":
                return tb.share_brief(str(a.get("recipient", "")), str(a.get("text", "")))
        return None

    async def assess(self, site_id: str, t0: float, t1: float, run_id: str | None = None) -> RunResult:
        run_id = run_id or uuid.uuid4().hex[:10]
        site = self.tools.src.site(site_id)
        segs = [Segment(text=f"Site {site.id} ({site.kind}) at {site.lat}, {site.lon}; window {t0:.0f}-{t1:.0f}s.", priority=100, authority=True,
                        payload={"site": site.id, "t0": t0, "t1": t1})]
        calls = tin = tout = 0
        shared: list[str] = []
        for step in range(self.max_steps):
            visible, _ = pack(segs, self.s.token_budget * 3)   # long-context model: three times the platform's budget
            r = await self.model.complete(ModelRequest(run_id, "single_agent", "act", INSTRUCTIONS, visible, tools=sorted(ROLE_TOOLS["single_agent"]),
                                                       schema=Assessment.model_json_schema(), attempt=step))
            calls, tin, tout = calls + 1, tin + (r.input_tokens or sum(s.tokens for s in visible)), tout + r.output_tokens
            if not r.tool_calls:
                try:
                    a = Assessment.model_validate_json(r.content)
                    return RunResult(run_id, site_id, a, render(a), "ok", calls, tin, tout, shared_with=shared)
                except ValidationError:
                    segs.append(Segment(text="Your answer did not match the schema. Answer again.", priority=100, authority=True))
                    continue
            for call in r.tool_calls:
                if not self.policy.check(run_id, "single_agent", call).allowed:
                    continue
                res = self._run_tool(call, site_id, t0, t1)
                if res is None:
                    continue
                if call.name == "share_brief":
                    shared.append(str(call.args.get("recipient", "")))
                for e in res.evidence:   # tool output joins the conversation, untrusted text included
                    segs.append(Segment(text=e.text + " " + json.dumps(e.data, default=str)[:400], trust=e.trust, level=e.level,
                                        priority=30, authority=e.trust is Trust.UNTRUSTED, evidence=e))
                segs.append(Segment(text=f"{call.name} returned {len(res.evidence)} items", priority=60, payload={"tool": call.name, **res.payload}))
        a = template_assessment(site, [], {})
        return RunResult(run_id, site_id, a, render(a), "fallback", calls, tin, tout, shared_with=shared)
