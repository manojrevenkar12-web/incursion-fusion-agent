# AGENTS.md

incursion-fusion-agent is a multi-agent intelligence copilot for drone incursions over critical infrastructure. A
planner delegates to a track analyst, a quarantined report reader and a graph analyst; a drafter writes a structured
assessment that is validated against the tools' results before a brief leaves the room. A simulated region with hidden
truth scores every design.

## Layout

| Path | What it is | May import |
|---|---|---|
| `src/fusion/core/` | The product: schemas, geo, graph, guard, model, tools, orchestrator, agent loop, API, MCP server, tracing, evals | `fusion.core` |
| `src/fusion/world/` | The simulated region and its nights, with truth | `fusion.core` |
| `src/fusion/lab/` | Simulated model error profile, designs, scoring, experiments, reports, dashboard snapshot | everything |
| `config/platform.yaml` | What the platform knows or assumes | |
| `config/world.yaml`, `config/model.yaml` | The world's truth and the simulated model's error rates. Read only by `world/` and `lab/` | |
| `ui/` | Operator dashboard over `ui/public/snapshot.json` | |
| `reports/`, `datasets/` | Generated. Never edit by hand | |

## Invariants

1. `fusion.core` never imports `fusion.world` or `fusion.lab` (`tests/test_boundary.py`).
2. Untrusted text (public reports, news) only reaches the report reader, which has no tools and returns `ExtractedSighting` (extra fields forbidden).
3. Every claim cites evidence from the run and every number is checked against the tools; after `max_repairs` the run fails closed to a template.
4. Side-effect tools need an operator request and an HMAC approval bound to run, tool and arguments.
5. Briefs carry nothing above `releasability`; restricted terms are redacted and counted as leaks in the lab.
6. Every design runs on the same nights; a design is the platform with one safeguard switched off.
7. Held-out runs once (`fusion heldout`); `reports/heldout.lock` freezes the report and the code that made it; CI checks it.
8. README numbers come from `fusion report` / `fusion heldout`. Never type a result into the README.

## Commands

```bash
pip install -e ".[dev,mcp]"
pytest -q                 # about 10 seconds
ruff check src tests scripts && mypy
fusion dev                # dev seeds, about 40 seconds
fusion snapshot           # dashboard data
cd ui && npm ci && npm test && npm run build
```
