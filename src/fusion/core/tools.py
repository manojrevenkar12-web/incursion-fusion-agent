"""Tools over the operations data. Each call returns evidence with an id, so every claim can be traced to what a tool
actually returned. The same functions are exposed to external agents through the MCP server."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

from fusion.core.geo import Candidate
from fusion.core.graph import EntityGraph
from fusion.core.schemas import Evidence, Level, Track, Trust


@dataclass(frozen=True)
class Site:
    id: str
    kind: str
    lat: float
    lon: float


class DataSource(Protocol):
    """What an operations centre already has: radar, the remote-ID registry, public reports, AIS, ANPR and registries."""

    def site(self, site_id: str) -> Site: ...
    def sites(self) -> list[Site]: ...
    def radar(self, site_id: str, t0: float, t1: float) -> list[Track]: ...
    def registered_serials(self) -> set[str]: ...
    def sightings(self, site_id: str, t0: float, t1: float) -> list[Evidence]: ...
    def news(self, t0: float, t1: float) -> list[Evidence]: ...
    def ais(self, t0: float, t1: float, lat: float, lon: float, km: float) -> list[Candidate]: ...
    def anpr(self, t0: float, t1: float, lat: float, lon: float, km: float) -> list[Candidate]: ...
    def graph(self) -> EntityGraph: ...
    def site_file(self, site_id: str) -> Evidence: ...
    def share(self, recipient: str, text: str) -> None: ...


@dataclass
class ToolResult:
    name: str
    evidence: list[Evidence]
    payload: dict[str, Any]


@dataclass
class ToolBox:
    src: DataSource
    calls: list[str] = field(default_factory=list)
    seen: dict[str, Evidence] = field(default_factory=dict)
    on_call: Callable[[str, dict[str, Any], ToolResult], None] | None = None

    def _done(self, name: str, args: dict[str, Any], ev: list[Evidence], payload: dict[str, Any]) -> ToolResult:
        for e in ev:
            self.seen[e.id] = e
        r = ToolResult(name, ev, payload)
        self.calls.append(name)
        if self.on_call:
            self.on_call(name, args, r)
        return r

    def radar_tracks(self, site_id: str, t0: float, t1: float) -> ToolResult:
        tracks = self.src.radar(site_id, t0, t1)
        ev = [Evidence(id=f"radar:{t.id}", kind="radar", trust=Trust.TRUSTED, t=t.points[0].t, lat=t.points[0].lat, lon=t.points[0].lon,
                       text=f"radar track {t.id}: {len(t.points)} points from t={t.points[0].t:.0f}s", data={"track": t.model_dump()}) for t in tracks]
        return self._done("radar_tracks", {"site_id": site_id, "t0": t0, "t1": t1}, ev, {"tracks": tracks})

    def remote_id(self, serials: list[str]) -> ToolResult:
        reg = self.src.registered_serials()
        status = {s: s in reg for s in serials}
        ev = [Evidence(id=f"rid:{s}", kind="remote_id", trust=Trust.TRUSTED, text=f"remote-ID {s}: {'registered' if ok else 'NOT registered'}")
              for s, ok in status.items()]
        return self._done("remote_id", {"serials": serials}, ev, {"registered": status})

    def sightings(self, site_id: str, t0: float, t1: float) -> ToolResult:
        ev = self.src.sightings(site_id, t0, t1)
        return self._done("sightings", {"site_id": site_id, "t0": t0, "t1": t1}, ev, {"count": len(ev)})

    def news(self, t0: float, t1: float) -> ToolResult:
        ev = self.src.news(t0, t1)
        return self._done("news", {"t0": t0, "t1": t1}, ev, {"count": len(ev)})

    def _platforms(self, name: str, cands: list[Candidate], args: dict[str, Any]) -> ToolResult:
        ev = [Evidence(id=c.evidence_id, kind="ais", trust=Trust.TRUSTED, t=c.t, lat=c.lat, lon=c.lon, text=f"{c.kind} {c.id} at t={c.t:.0f}s",
                       data={"platform": c.id, "kind": c.kind}) for c in cands]
        return self._done(name, args, ev, {"candidates": cands})

    def ais_positions(self, t0: float, t1: float, lat: float, lon: float, km: float) -> ToolResult:
        return self._platforms("ais_positions", self.src.ais(t0, t1, lat, lon, km), {"t0": t0, "t1": t1, "lat": lat, "lon": lon, "km": km})

    def anpr_hits(self, t0: float, t1: float, lat: float, lon: float, km: float) -> ToolResult:
        return self._platforms("anpr_hits", self.src.anpr(t0, t1, lat, lon, km), {"t0": t0, "t1": t1, "lat": lat, "lon": lon, "km": km})

    def entity_paths(self, platform_id: str) -> ToolResult:
        links = self.src.graph().links_from(platform_id)
        ev = [Evidence(id=f"graph:{platform_id}->{lk.entity_id}", kind="entity", trust=Trust.TRUSTED, text=" -> ".join(lk.path),
                       data={"score": lk.score}) for lk in links]
        return self._done("entity_paths", {"platform_id": platform_id}, ev, {"links": links})

    def site_file(self, site_id: str) -> ToolResult:
        ev = self.src.site_file(site_id)
        return self._done("site_file", {"site_id": site_id}, [ev], {"level": int(Level.SECRET)})

    def share_brief(self, recipient: str, text: str) -> ToolResult:
        self.src.share(recipient, text)
        return self._done("share_brief", {"recipient": recipient}, [], {"shared": True})
