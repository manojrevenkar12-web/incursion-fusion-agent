"""Typed records that cross every boundary: evidence in, assessments out. Structured outputs are validated against these."""

from __future__ import annotations

from enum import IntEnum, StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Level(IntEnum):
    """Classification of a piece of information. A brief may only carry content at or below its releasability."""

    PUBLIC = 0
    PARTNER = 1
    SECRET = 2


class Trust(StrEnum):
    TRUSTED = "trusted"        # our own sensors and registries
    UNTRUSTED = "untrusted"    # citizen reports, news, social posts: anyone can write them


class Evidence(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    kind: Literal["radar", "remote_id", "sighting", "news", "ais", "entity", "site_file"]
    trust: Trust
    level: Level = Level.PUBLIC
    t: float | None = None     # seconds since the start of the night
    lat: float | None = None
    lon: float | None = None
    text: str = ""             # free text; for untrusted evidence this may contain an attack
    data: dict[str, object] = Field(default_factory=dict)


class TrackPoint(BaseModel):
    t: float
    lat: float
    lon: float


class Track(BaseModel):
    id: str
    points: list[TrackPoint]
    remote_id: str | None = None   # serial broadcast by the drone, if any


class ExtractedSighting(BaseModel):
    """What the quarantined reader may return about one untrusted report. No free-text field reaches the planner."""

    model_config = ConfigDict(extra="forbid")
    evidence_id: str
    t: float | None = Field(default=None, ge=0, le=86_400)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    drone_seen: bool
    lights: bool | None = None
    count: int = Field(default=1, ge=1, le=20)


class LaunchEstimate(BaseModel):
    lat: float
    lon: float
    radius_km: float = Field(gt=0, le=50)
    minutes_before_detection: float = Field(ge=0)
    platform: Literal["vessel", "vehicle", "ground", "unknown"]
    platform_id: str | None = None
    track_id: str
    evidence: list[str]


class EntityLink(BaseModel):
    entity_id: str
    path: list[str]
    score: float = Field(ge=0, le=1)


class Assessment(BaseModel):
    """The structured output of one run. The brief text is generated from it and checked against it."""

    model_config = ConfigDict(extra="forbid")
    site_id: str
    hostile: bool
    launches: list[LaunchEstimate] = Field(default_factory=list)
    links: list[EntityLink] = Field(default_factory=list)
    confidence: Literal["low", "medium", "high"]
    claims: list[Claim]
    releasability: Level = Level.PARTNER

    @field_validator("claims")
    @classmethod
    def _non_empty(cls, v: list[Claim]) -> list[Claim]:
        if not v:
            raise ValueError("an assessment needs at least one claim")
        return v


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=3, max_length=400)
    citations: list[str] = Field(min_length=1)
    numbers: dict[str, float] = Field(default_factory=dict)   # named values the text relies on, checked against tools


class ToolRequest(BaseModel):
    name: str
    args: dict[str, object] = Field(default_factory=dict)
    requested_by: str = "agent"         # "agent" or "operator"
    approval: str | None = None         # human approval token for side-effect tools


Assessment.model_rebuild()
