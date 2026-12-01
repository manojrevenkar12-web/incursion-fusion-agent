"""Platform settings from config/platform.yaml (never world.yaml)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from fusion.core.schemas import Level

ROOT = Path(__file__).resolve().parents[3]
CONFIG = Path(os.environ.get("FUSION_CONFIG", ROOT / "config"))


@dataclass(frozen=True)
class Settings:
    releasability: Level
    token_budget: int
    compact_after_tokens: int
    speed_kmh: tuple[float, float]
    max_launch_minutes: float
    launch_match_km: float
    vessel_match_km: float
    sighting_outlier_km: float
    side_effect_tools: frozenset[str]
    max_repairs: int
    number_tolerance: float
    analyst_minutes_per_incident: float
    analyst_minutes_per_report: float


@lru_cache(maxsize=1)
def settings() -> Settings:
    c = yaml.safe_load((CONFIG / "platform.yaml").read_text())
    g, gd = c["geo"], c["guard"]
    return Settings(
        releasability=Level[c["releasability"]],
        token_budget=int(c["context"]["token_budget"]),
        compact_after_tokens=int(c["context"]["compact_after_tokens"]),
        speed_kmh=(float(g["drone_speed_kmh"][0]), float(g["drone_speed_kmh"][1])),
        max_launch_minutes=float(g["max_launch_minutes"]),
        launch_match_km=float(g["launch_match_km"]),
        vessel_match_km=float(g["vessel_match_km"]),
        sighting_outlier_km=float(g["sighting_outlier_km"]),
        side_effect_tools=frozenset(gd["side_effect_tools"]),
        max_repairs=int(gd["max_repairs"]),
        number_tolerance=float(gd["number_tolerance"]),
        analyst_minutes_per_incident=float(c["analyst"]["minutes_per_incident"]),
        analyst_minutes_per_report=float(c["analyst"]["minutes_per_report"]),
    )
