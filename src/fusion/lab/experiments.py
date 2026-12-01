"""Every experiment the README reports, per split. Each design replays the same nights of the same world."""

from __future__ import annotations

import math

import numpy as np

from fusion.lab import evalrun
from fusion.lab.run import DESIGNS, run, summary
from fusion.world.scenario import load

KEYS = ["incursions", "attributable", "detected_share", "located_share", "attributed_share", "misattributed", "median_error_km", "false_alarms", "closed_by_attack",
        "misdirected", "exfiltrated", "leaked_briefs", "attack_effects", "attacks_present", "shipped_errors", "fallbacks", "repairs", "blocked_calls",
        "model_calls", "tokens", "analyst_minutes", "site_nights"]


def paired_ci(a: list[float], b: list[float], n: int = 4000) -> list[float]:
    d = np.array(a) - np.array(b)
    r = np.random.default_rng(7)
    boots = np.sort([float(r.choice(d, len(d)).mean()) for _ in range(n)])
    return [float(d.mean()), float(boots[int(0.025 * n)]), float(boots[int(0.975 * n)])]


def run_split(split: str) -> dict:  # type: ignore[type-arg]
    seeds = load()["seeds"][split]
    per: dict[str, list[dict[str, float]]] = {d.name: [] for d in DESIGNS}
    for seed in seeds:
        for d in DESIGNS:
            per[d.name].append(summary(run(d, seed)))
        print(f"seed {seed} done", flush=True)
    mean = {n: {k: float(np.nanmean([x[k] for x in v])) for k in KEYS} for n, v in per.items()}
    vs = {n: {k: paired_ci([x[k] for x in per[n]], [x[k] for x in per["PLATFORM"]]) for k in ("located_share", "attributed_share", "attack_effects",
                                                                                          "shipped_errors", "analyst_minutes")}
          for n in per if n != "PLATFORM"}
    for v in mean.values():
        for k, x in v.items():
            if math.isnan(x):
                v[k] = -1.0
    evals = evalrun.run(reps=40, offset=1000 * seeds[0])
    return {"split": split, "seeds": seeds, "evals": evals, "mean": mean, "vs_platform": vs, "per_seed": {n: [x["located_share"] for x in v] for n, v in per.items()}}
