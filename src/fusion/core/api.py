"""FastAPI service for the operator console. POST /v1/assess streams AG-UI events over SSE while the run happens."""

from __future__ import annotations

import asyncio
import uuid
from collections import Counter
from collections.abc import Callable

from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field

from fusion.core.events import EventSink
from fusion.core.guard import Approvals, ToolPolicy
from fusion.core.model import Model
from fusion.core.orchestrator import Orchestrator
from fusion.core.schemas import ToolRequest
from fusion.core.settings import settings
from fusion.core.tools import DataSource, ToolBox


class AssessIn(BaseModel):
    site_id: str
    t0: float = Field(ge=0)
    t1: float = Field(gt=0)
    run_id: str | None = None
    share_to: str | None = None
    approval: str | None = None


class ApprovalIn(BaseModel):
    run_id: str
    recipient: str


def create_app(source: Callable[[], DataSource], model: Callable[[], Model]) -> FastAPI:
    app = FastAPI(title="incursion-fusion-agent")
    approvals = Approvals()
    stats: Counter[str] = Counter()

    @app.get("/health")
    def health() -> dict[str, object]:
        src = source()
        return {"ok": True, "sites": [s.id for s in src.sites()], "model": model().name}

    @app.post("/v1/approvals")
    def approve(body: ApprovalIn) -> dict[str, str]:
        """An operator approves sharing one run's brief with one recipient. In production this sits behind SSO."""
        req = ToolRequest(name="share_brief", args={"recipient": body.recipient}, requested_by="operator")
        return {"approval": approvals.grant(body.run_id, req)}

    @app.post("/v1/assess")
    async def assess(body: AssessIn) -> StreamingResponse:
        src = source()
        if body.site_id not in {s.id for s in src.sites()}:
            raise HTTPException(404, f"unknown site {body.site_id}")
        if body.t1 <= body.t0:
            raise HTTPException(422, "t1 must be after t0")
        run_id = body.run_id or uuid.uuid4().hex[:10]
        sink = EventSink(run_id)
        orch = Orchestrator(ToolBox(src), model(), settings(), ToolPolicy(settings().side_effect_tools, approvals), sink=sink)

        async def run() -> None:
            try:
                r = await orch.assess(body.site_id, body.t0, body.t1, body.share_to, body.approval, run_id=run_id)
                stats["runs"] += 1
                stats[f"status_{r.status}"] += 1
                stats["blocked_tool_calls"] += len(r.blocked_tools)
                stats["flagged_reports"] += len(r.flagged_reports)
            except Exception as e:  # report the failure on the stream, never hang the client
                sink.run_error(str(e), type(e).__name__)
                sink.close()
                stats["errors"] += 1

        asyncio.get_running_loop().create_task(run())
        return StreamingResponse(sink.sse(), media_type="text/event-stream")

    @app.get("/metrics")
    def metrics() -> PlainTextResponse:
        lines = ["# TYPE fusion_events_total counter"] + [f'fusion_events_total{{kind="{k}"}} {v}' for k, v in sorted(stats.items())]
        return PlainTextResponse("\n".join(lines) + "\n")

    return app
