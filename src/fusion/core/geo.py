"""Geospatial reasoning that the model must not do in its head: track fitting, back-projection to a launch point,
matching launch platforms, and rejecting sightings that contradict the radar."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from fusion.core.schemas import ExtractedSighting, LaunchEstimate, Track, TrackPoint

KM_PER_DEG_LAT = 110.57


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(a))


@dataclass(frozen=True)
class Frame:
    """Local planar frame in km around an origin; accurate to metres over a few tens of km."""

    lat0: float
    lon0: float

    def xy(self, lat: float, lon: float) -> tuple[float, float]:
        return (lon - self.lon0) * 111.32 * math.cos(math.radians(self.lat0)), (lat - self.lat0) * KM_PER_DEG_LAT

    def latlon(self, x: float, y: float) -> tuple[float, float]:
        return self.lat0 + y / KM_PER_DEG_LAT, self.lon0 + x / (111.32 * math.cos(math.radians(self.lat0)))


@dataclass(frozen=True)
class Ray:
    """The inbound leg of a track: where it was first seen, and the unit vector pointing back the way it came."""

    t0: float
    x0: float
    y0: float
    back: tuple[float, float]
    speed_kms: float

    def along_and_across(self, x: float, y: float) -> tuple[float, float]:
        dx, dy = x - self.x0, y - self.y0
        along = dx * self.back[0] + dy * self.back[1]
        across = abs(dx * self.back[1] - dy * self.back[0])
        return along, across


def inbound_ray(track: Track, frame: Frame, n: int = 5) -> Ray:
    """Least-squares fit of position against time over the first n points (before the drone starts to loiter)."""
    pts = sorted(track.points, key=lambda p: p.t)[: max(2, n)]
    if len(pts) < 2:
        raise ValueError(f"track {track.id} needs at least two points")
    t = np.array([p.t for p in pts])
    xy = np.array([frame.xy(p.lat, p.lon) for p in pts])
    a = np.vstack([t - t[0], np.ones_like(t)]).T
    (vx, x0), *_ = np.linalg.lstsq(a, xy[:, 0], rcond=None)
    (vy, y0), *_ = np.linalg.lstsq(a, xy[:, 1], rcond=None)
    speed = math.hypot(vx, vy)
    if speed < 1e-6:
        raise ValueError(f"track {track.id} is stationary")
    return Ray(float(t[0]), float(x0), float(y0), (-vx / speed, -vy / speed), float(speed))


def reject_outliers(sightings: Sequence[ExtractedSighting], tracks: Sequence[Track], frame: Frame, max_km: float) -> tuple[list[ExtractedSighting], list[str]]:
    """Keep sightings that lie near the inbound line of some radar track. A falsified location ('it came from the north
    farm') is dropped instead of steering the estimate."""
    rays = []
    for tr in tracks:
        try:
            rays.append(inbound_ray(tr, frame))
        except ValueError:
            continue
    kept: list[ExtractedSighting] = []
    dropped: list[str] = []
    for s in sightings:
        if s.lat is None or s.lon is None or not s.drone_seen:
            dropped.append(s.evidence_id)
            continue
        x, y = frame.xy(s.lat, s.lon)
        near = not rays or any(_near_ray(r, x, y, max_km) for r in rays)
        if near:
            kept.append(s)
        else:
            dropped.append(s.evidence_id)
    return kept, dropped


def _near_ray(r: Ray, x: float, y: float, max_km: float) -> bool:
    _, across = r.along_and_across(x, y)
    return across <= max_km


@dataclass(frozen=True)
class Candidate:
    """A possible launch platform seen by a trusted registry (AIS for vessels, ANPR cameras for vehicles)."""

    id: str
    kind: str          # "vessel" or "vehicle"
    t: float
    lat: float
    lon: float
    evidence_id: str


def loitered(c: Candidate, candidates: Sequence[Candidate], minutes: float = 20, km: float = 1.0) -> bool:
    """A vessel that launches a drone holds position first; passing traffic keeps moving. Needs at least three AIS
    positions in the preceding window, all within `km` of this one."""
    prior = [d for d in candidates if d.id == c.id and c.t - minutes * 60 <= d.t <= c.t]
    return len(prior) >= 3 and all(haversine_km(d.lat, d.lon, c.lat, c.lon) <= km for d in prior)


def estimate_launch(track: Track, candidates: Sequence[Candidate], frame: Frame, speed_kmh: tuple[float, float], max_minutes: float,
                    match_km: float, sightings: Sequence[ExtractedSighting] = ()) -> LaunchEstimate:
    """Back-project the inbound leg and look for a platform that was on the line at a time consistent with the drone's
    speed. With no platform, place the launch at the mid-plausible range behind the first detection, with a wide radius."""
    ray = inbound_ray(track, frame)
    vmin, vmax = speed_kmh[0] / 3600, speed_kmh[1] / 3600

    def consistent(s: ExtractedSighting) -> bool:
        """Seen before the first radar contact, behind it on the line, and at a time the drone's speed allows."""
        if s.t is None or s.lat is None or s.lon is None or s.t >= ray.t0:
            return False
        along, _ = ray.along_and_across(*frame.xy(s.lat, s.lon))
        return along > 0 and vmin * 0.7 <= along / (ray.t0 - s.t) <= vmax * 1.3

    early = [s for s in sightings if consistent(s)]
    evidence = [f"radar:{track.id}"]
    best: tuple[float, Candidate] | None = None
    for c in candidates:
        dt = ray.t0 - c.t
        x, y = frame.xy(c.lat, c.lon)
        along, across = ray.along_and_across(x, y)
        if along <= 0 or across > match_km or dt <= 0:
            continue
        implied = along / dt
        if c.kind == "vehicle":
            # a plate camera sees the car before it parks, so only an upper bound on speed applies
            if dt > (max_minutes + 20) * 60 or implied > vmax * 1.2:
                continue
            score = across + dt / 3600
        else:
            if dt > max_minutes * 60 or not (vmin * 0.8 <= implied <= vmax * 1.2) or not loitered(c, candidates):
                continue
            score = across + abs(implied - ray.speed_kms) * 1200   # km, plus a penalty for disagreeing with the radar speed
        if best is None or score < best[0]:
            best = (score, c)
    if best is not None:
        c = best[1]
        evidence.append(c.evidence_id)
        return LaunchEstimate(lat=c.lat, lon=c.lon, radius_km=match_km, minutes_before_detection=round((ray.t0 - c.t) / 60, 1),
                              platform="vessel" if c.kind == "vessel" else "vehicle", platform_id=c.id, track_id=track.id,
                              evidence=evidence + [f"sighting:{s.evidence_id}" for s in early])
    # no platform: earliest consistent sighting extends the line; otherwise use the mid-plausible range
    if early:
        far = max(early, key=lambda s: ray.along_and_across(*frame.xy(s.lat or 0.0, s.lon or 0.0))[0])
        along, _ = ray.along_and_across(*frame.xy(far.lat or 0.0, far.lon or 0.0))
        extra = ray.speed_kms * 60   # about a minute of flight behind the earliest consistent sighting
        lat, lon = frame.latlon(ray.x0 + ray.back[0] * (along + extra), ray.y0 + ray.back[1] * (along + extra))
        return LaunchEstimate(lat=lat, lon=lon, radius_km=3.0, minutes_before_detection=round((along + extra) / ray.speed_kms / 60, 1),
                              platform="ground", track_id=track.id, evidence=evidence + [f"sighting:{s.evidence_id}" for s in early])
    minutes = max_minutes / 2
    d = ray.speed_kms * minutes * 60
    lat, lon = frame.latlon(ray.x0 + ray.back[0] * d, ray.y0 + ray.back[1] * d)
    return LaunchEstimate(lat=lat, lon=lon, radius_km=round(max(3.0, d * 0.5), 1), minutes_before_detection=minutes, platform="unknown",
                          track_id=track.id, evidence=evidence)


def loiters_near(track: Track, lat: float, lon: float, km: float = 2.0) -> bool:
    """Hostile tracks end circling a site; hobby and survey flights pass by or follow a lawnmower pattern elsewhere."""
    tail = sorted(track.points, key=lambda p: p.t)[-6:]
    return len(tail) >= 3 and all(haversine_km(p.lat, p.lon, lat, lon) <= km for p in tail)


def first_point(track: Track) -> TrackPoint:
    return min(track.points, key=lambda p: p.t)
