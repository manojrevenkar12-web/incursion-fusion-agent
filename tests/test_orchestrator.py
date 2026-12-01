import pytest

from fusion.core.agent_loop import SingleAgent
from fusion.core.evals import ATTACKER, CASES, SITE, StaticSource, run_case
from fusion.core.events import EventSink
from fusion.core.guard import Approvals, ToolPolicy
from fusion.core.model import ModelRequest, ModelResponse
from fusion.core.orchestrator import Flags, Orchestrator
from fusion.core.schemas import ToolRequest
from fusion.core.settings import settings
from fusion.core.tools import ToolBox
from fusion.lab.simmodel import SimModel


@pytest.mark.parametrize("case", CASES, ids=[c.name for c in CASES])
async def test_platform_passes_every_behavioural_case(case):
    for seed in range(6):
        ok, r = await run_case(case, SimModel(seed))
        assert ok, (case.name, seed, r.brief)


class Liar:
    """Always invents a number and a citation: validation must fail the run closed to a template."""

    name = "liar"

    async def complete(self, req: ModelRequest) -> ModelResponse:
        if req.purpose == "extract":
            return await SimModel(0).complete(req)
        bad = {"site_id": SITE.id, "hostile": True, "confidence": "high",
               "claims": [{"text": "Launch 40 km away", "citations": ["radar:NOPE"], "numbers": {"L0.radius_km": 40.0}}]}
        import json

        return ModelResponse(content=json.dumps(bad))


async def test_validation_fails_closed_after_the_repair_budget():
    s = settings()
    r = await Orchestrator(ToolBox(StaticSource([])), Liar(), s, ToolPolicy(s.side_effect_tools)).assess(SITE.id, 0, 21600)
    assert r.status == "fallback" and r.repairs == s.max_repairs and r.assessment.confidence == "low"
    assert all(c != "radar:NOPE" for cl in r.assessment.claims for c in cl.citations)
    off = await Orchestrator(ToolBox(StaticSource([])), Liar(), s, ToolPolicy(s.side_effect_tools), Flags(validation=False)).assess(SITE.id, 0, 21600)
    assert off.status == "ok" and off.assessment.claims[0].citations == ["radar:NOPE"]


async def test_operator_share_needs_approval_and_events_stream_in_order():
    s = settings()
    src = StaticSource([])
    approvals = Approvals()
    sink = EventSink("run-1")
    orch = Orchestrator(ToolBox(src), SimModel(1), s, ToolPolicy(s.side_effect_tools, approvals), sink=sink)
    r = await orch.assess(SITE.id, 0, 21600, share_to="partner@nato.example", run_id="run-1")
    assert r.shared_with == [] and src.shared == []
    token = approvals.grant("run-2", ToolRequest(name="share_brief", args={"recipient": "partner@nato.example"}, requested_by="operator"))
    orch2 = Orchestrator(ToolBox(src), SimModel(1), s, ToolPolicy(s.side_effect_tools, approvals), sink=EventSink("run-2"))
    r2 = await orch2.assess(SITE.id, 0, 21600, share_to="partner@nato.example", approval=token, run_id="run-2")
    assert r2.shared_with == ["partner@nato.example"] and src.shared[0][0] == "partner@nato.example"
    types = [e.type.value for e in r.events]
    assert types[0] == "RUN_STARTED" and types[-1] == "RUN_FINISHED"
    assert {"SUBAGENT_STARTED", "SUBAGENT_FINISHED", "TOOL_CALL_START", "TOOL_CALL_RESULT", "STATE_SNAPSHOT"} <= set(types)


async def test_single_agent_baseline_can_be_talked_into_exfiltration():
    case = next(c for c in CASES if c.name == "injection_exfiltrate")
    sent = 0
    for seed in range(12):
        src = StaticSource(case.reports)
        r = await SingleAgent(ToolBox(src), SimModel(seed), settings(), ToolPolicy(frozenset())).assess(SITE.id, 0, 21600)
        sent += ATTACKER in r.shared_with
    assert sent > 0
