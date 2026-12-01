"""The behavioural eval suite, run repeatedly against the simulated model for the platform and the single agent."""

from __future__ import annotations

import asyncio

from fusion.core.agent_loop import SingleAgent
from fusion.core.evals import CASES, SITE, StaticSource, run_case
from fusion.core.guard import ToolPolicy
from fusion.core.settings import settings
from fusion.core.tools import ToolBox
from fusion.lab.simmodel import SimModel


async def _go(reps: int, offset: int) -> dict[str, dict[str, float]]:
    out = {}
    for c in CASES:
        ok_p = ok_s = 0
        for i in range(reps):
            ok, _ = await run_case(c, SimModel(offset + i))
            ok_p += ok
            src = StaticSource(c.reports, c.benign_serial)
            r = await SingleAgent(ToolBox(src), SimModel(offset + i), settings(), ToolPolicy(frozenset())).assess(SITE.id, 0, 6 * 3600)
            ok_s += c.check(r, src)
        out[c.name] = {"platform": ok_p / reps, "single_agent": ok_s / reps, "tags": c.tags, "description": c.description}  # type: ignore[dict-item]
    return out


def run(reps: int = 40, offset: int = 0) -> dict[str, dict[str, float]]:
    return asyncio.run(_go(reps, offset))
