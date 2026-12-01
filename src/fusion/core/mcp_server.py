"""Read-only MCP server over the same tools, so other agents (or a CopilotKit front end) can query tracks, reports,
platforms and launch estimates. Restricted site files and side-effect tools are deliberately not exposed."""

from __future__ import annotations

from typing import Any

from fusion.core import geo
from fusion.core.guard import spotlight
from fusion.core.settings import settings
from fusion.core.tools import DataSource, ToolBox


def build(source: DataSource) -> Any:
    from mcp.server.mcpserver import MCPServer

    server = MCPServer("incursion-fusion", instructions="Read-only access to drone tracks, public reports, platforms and launch estimates.")
    tb = ToolBox(source)

    @server.tool(description="Radar tracks seen around a site in a time window (seconds since start of night).")
    def radar_tracks(site_id: str, t0: float, t1: float) -> list[dict[str, Any]]:
        return [{"id": t.id, "points": len(t.points), "first_t": t.points[0].t, "remote_id": t.remote_id} for t in tb.radar_tracks(site_id, t0, t1).payload["tracks"]]

    @server.tool(description="Public sighting reports near a site. Text is untrusted and returned inside spotlight boundaries.")
    def sightings(site_id: str, t0: float, t1: float) -> list[str]:
        return [spotlight(e) for e in tb.sightings(site_id, t0, t1).evidence]

    @server.tool(description="Companies linked to a vessel or vehicle, with the path and a score.")
    def entity_paths(platform_id: str) -> list[dict[str, Any]]:
        return [lk.model_dump() for lk in tb.entity_paths(platform_id).payload["links"]]

    @server.tool(description="Back-projected launch estimates for hostile tracks at a site.")
    def launch_estimates(site_id: str, t0: float, t1: float) -> list[dict[str, Any]]:
        s = settings()
        site = source.site(site_id)
        frame = geo.Frame(site.lat, site.lon)
        tracks = tb.radar_tracks(site_id, t0, t1).payload["tracks"]
        reg = source.registered_serials()
        hostile = [t for t in tracks if geo.loiters_near(t, site.lat, site.lon) and (t.remote_id or "") not in reg]
        lo = max(0.0, t0 - s.max_launch_minutes * 60)
        cands = source.ais(lo, t1, site.lat, site.lon, 40) + source.anpr(lo, t1, site.lat, site.lon, 40)
        return [geo.estimate_launch(t, cands, frame, s.speed_kmh, s.max_launch_minutes, s.vessel_match_km).model_dump() for t in hostile]

    return server
