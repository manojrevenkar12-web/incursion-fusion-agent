# SKILLS.md

## Add a data source (for example a counter-drone RF sensor)
1. Add a method to `DataSource` in `core/tools.py` and a `ToolBox` method that returns evidence with ids.
2. Add the tool to the right role in `ROLE_TOOLS` (`core/guard.py`); untrusted sources never go to a role with tools.
3. Use it in the track analyst, add facts to `_facts`, and a test.

## Add an eval case
Add a `Case` to `core/evals.py` with a check written as code, run `pytest tests/test_orchestrator.py`, then
`fusion evals --export` to update the Langfuse dataset.

## Test a real model
`pip install -e ".[llm]"`, set the provider key, `fusion evals --model anthropic/claude-sonnet-4-5 --reps 5`. Set
`LANGFUSE_PUBLIC_KEY`/`LANGFUSE_SECRET_KEY` to see traces.

## Change a threshold
Edit `config/platform.yaml`, run `fusion dev`. Never rerun `fusion heldout`; it is locked.

## Refresh the dashboard
`fusion snapshot`, `cd ui && npm run build`, screenshot to `docs/dashboard.png`.
