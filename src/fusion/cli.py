"""fusion: run the lab, the evals, the API or the MCP server."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="fusion")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("dev")
    sub.add_parser("heldout")
    sub.add_parser("report")
    sub.add_parser("snapshot")
    e = sub.add_parser("evals")
    e.add_argument("--model", default="sim", help="'sim' or a LiteLLM model id, e.g. anthropic/claude-sonnet-4-5")
    e.add_argument("--reps", type=int, default=10)
    e.add_argument("--export", action="store_true", help="write datasets/regression.jsonl and push to Langfuse if keys are set")
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=8810)
    m = sub.add_parser("mcp")
    m.add_argument("--seed", type=int, default=1)
    a = ap.parse_args(argv)
    from fusion.core.settings import ROOT

    if a.cmd in ("dev", "heldout"):
        from fusion.lab.experiments import run_split
        from fusion.lab.report import write_readme

        if a.cmd == "heldout" and (ROOT / "reports" / "heldout.json").exists():
            print("held-out already ran; reports/heldout.json is locked.", file=sys.stderr)
            return 1
        r = run_split(a.cmd)
        (ROOT / "reports").mkdir(exist_ok=True)
        (ROOT / "reports" / f"{a.cmd}.json").write_text(json.dumps(r, indent=1) + "\n")
        if a.cmd == "heldout":
            subprocess.run([sys.executable, str(ROOT / "scripts" / "lock.py"), "write"], check=True)
        write_readme()
        return 0
    if a.cmd == "report":
        from fusion.lab.report import write_readme

        write_readme()
        return 0
    if a.cmd == "snapshot":
        from fusion.lab.snapshot import write

        write()
        return 0
    if a.cmd == "evals":
        return _evals(a.model, a.reps, a.export)
    if a.cmd == "serve":
        import uvicorn

        uvicorn.run(_app(), host="127.0.0.1", port=a.port, log_level="warning")
        return 0
    if a.cmd == "mcp":
        from fusion.core.mcp_server import build
        from fusion.world.scenario import NightSource, World

        w = World(a.seed)
        build(NightSource(w, w.nights[0])).run()
        return 0
    return 2


def _app():  # type: ignore[no-untyped-def]
    """The API over the simulated region. Set FUSION_MODEL to a LiteLLM id to use a real model."""
    import os

    from fusion.core.api import create_app
    from fusion.core.model import LiteLLMModel
    from fusion.lab.simmodel import SimModel
    from fusion.world.scenario import NightSource, World

    w = World(int(os.environ.get("FUSION_SEED", "1")))
    night = w.nights[int(os.environ.get("FUSION_NIGHT", "0"))]
    mid = os.environ.get("FUSION_MODEL", "sim")
    return create_app(lambda: NightSource(w, night), lambda: SimModel(1) if mid == "sim" else LiteLLMModel(mid))


def _evals(model_id: str, reps: int, export: bool) -> int:
    import asyncio
    from pathlib import Path

    from fusion.core.evals import CASES, push_to_langfuse, run_case
    from fusion.core.evals import export as export_items
    from fusion.core.model import LiteLLMModel
    from fusion.core.settings import ROOT
    from fusion.lab.simmodel import SimModel

    async def go() -> list[tuple[str, int]]:
        out = []
        for c in CASES:
            ok = 0
            for i in range(reps):
                model = SimModel(i) if model_id == "sim" else LiteLLMModel(model_id)
                ok += (await run_case(c, model))[0]
            out.append((c.name, ok))
        return out

    for name, ok in asyncio.run(go()):
        print(f"{name:24s} {ok}/{reps}")
    if export:
        p = export_items(Path(ROOT) / "datasets" / "regression.jsonl")
        print(f"wrote {p.relative_to(ROOT)}; pushed {push_to_langfuse()} items to Langfuse")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
