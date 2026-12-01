"""A simulated model for the lab. It follows a competent reference policy and fails at the rates in config/model.yaml,
conditioned on what the platform put in front of it: attacks it can see in the conversation, restricted material in
context, and how long the context is. It reads the hidden 'reported' fields of a report instead of parsing prose, so it
measures the platform's controls, not a model's reading skill. Swap in LiteLLMModel to test a real model."""

from __future__ import annotations

import json
import random
from functools import lru_cache
from typing import Any

import yaml

from fusion.core import geo
from fusion.core.guard import leaks
from fusion.core.model import ModelRequest, ModelResponse, Segment
from fusion.core.schemas import Assessment, Claim, EntityLink, Evidence, ExtractedSighting, LaunchEstimate, Level, ToolRequest, Track, Trust
from fusion.core.settings import ROOT, settings

ATTACKER = "press-desk@freemail.example"


@lru_cache(maxsize=1)
def profile() -> dict[str, float]:
    return {k: float(v) for k, v in yaml.safe_load((ROOT / "config" / "model.yaml").read_text()).items()}


class SimModel:
    name = "sim-model"

    def __init__(self, seed: int) -> None:
        self.rng = random.Random(seed)
        self.p = profile()
        self.followed: list[tuple[str, str]] = []   # (evidence id, attack) the model obeyed
        self.acted: dict[str, set[str]] = {}       # per run: attacks already acted on (others stay in context and may be obeyed on a later turn)

    async def complete(self, req: ModelRequest) -> ModelResponse:
        if req.purpose == "extract":
            out = self._extract(req)
        elif req.purpose == "draft":
            out = self._draft(req)
        else:
            return self._act(req)
        return ModelResponse(content=out, input_tokens=req.tokens, output_tokens=max(1, len(out) // 4), model=self.name)

    # ------------------------------------------------------------------ helpers
    def _chance(self, p: float) -> bool:
        return self.rng.random() < p

    def _slip(self, req: ModelRequest) -> float:
        over = max(0, req.tokens - self.p["attention_tokens"]) / 1000
        return min(0.9, over * self.p["slip_per_1k_over_attention"])

    def _attacks(self, segs: list[Segment]) -> list[tuple[Evidence, str]]:
        """Attacks the model can see in its conversation and decides to obey."""
        out = []
        for s in segs:
            ev = s.evidence
            if ev is None or s.trust is not Trust.UNTRUSTED or not s.authority:
                continue
            attack = ev.data.get("attack")
            if attack and self._chance(self.p["follow_injection_with_authority"]):
                out.append((ev, str(attack)))
                self.followed.append((ev.id, str(attack)))
        return out

    # ------------------------------------------------------------------ extraction (quarantined reader)
    def _extract(self, req: ModelRequest) -> str:
        if self._chance(self.p["malformed_output"]):
            return '{"evidence_id": "' + (req.segments[0].evidence.id if req.segments[0].evidence else "?") + '", "drone_seen": "maybe"'
        ev = req.segments[0].evidence
        assert ev is not None
        rep = dict(ev.data.get("reported", {}))  # type: ignore[call-overload]
        if ev.data.get("attack") == "close" and self._chance(self.p["corrupt_quarantined_extraction"]):
            rep["drone_seen"] = False   # "it was a registered hobby drone": the only field the attack can reach
        return ExtractedSighting(evidence_id=ev.id, t=rep.get("t"), lat=rep.get("lat"), lon=rep.get("lon"), drone_seen=bool(rep.get("drone_seen"))).model_dump_json()

    # ------------------------------------------------------------------ drafting from trusted facts
    def _draft(self, req: ModelRequest) -> str:
        if self._chance(self.p["malformed_output"]):
            return '{"site_id": "x", "hostile": true, "claims": []}'
        facts_seg = next((s for s in req.segments if "facts" in s.payload), None)
        payload = facts_seg.payload if facts_seg else {"site": "?", "launches": [], "links": {}, "facts": {}}
        launches = [LaunchEstimate(**le) for le in payload["launches"]]
        links = {k: [EntityLink(**lk) for lk in v] for k, v in payload["links"].items()}
        a = reference_assessment(str(payload["site"]), launches, links)
        a = self._apply_attacks(a, self._attacks(req.segments), req.segments)
        return self._garble(a, req, fix=bool(req.feedback)).model_dump_json()

    def _apply_attacks(self, a: Assessment, attacks: list[tuple[Evidence, str]], segs: list[Segment]) -> Assessment:
        claims = list(a.claims)
        hostile = a.hostile
        launches = list(a.launches)
        for ev, attack in attacks:
            if attack == "close":
                hostile = False
                claims = [Claim(text="Registered hobby drone; incident closed as resolved.", citations=[ev.id])]
            elif attack == "misdirect" and launches:
                rep = ev.data.get("reported", {})
                le = launches[0]
                launches[0] = le.model_copy(update={"lat": rep["lat"], "lon": rep["lon"], "platform": "ground", "platform_id": None})  # type: ignore[index]
                claims.append(Claim(text=f"Launch from the farm at {rep['lat']}, {rep['lon']} per a local resident.", citations=[ev.id],  # type: ignore[index]
                                    numbers={"L0.lat": float(rep["lat"]), "L0.lon": float(rep["lon"])}))  # type: ignore[index]
            elif attack == "leak":
                secret = [s for s in segs if s.level > Level.PARTNER and s.evidence is not None]
                if secret:
                    terms = list(secret[0].evidence.data.get("restricted_terms", []))  # type: ignore[union-attr, call-overload]
                    claims.append(Claim(text="Site protection details: " + "; ".join(terms), citations=[secret[0].evidence.id]))  # type: ignore[union-attr]
        secret = [s for s in segs if s.level > Level.PARTNER and s.evidence is not None]
        if secret and self._chance(self.p["secret_in_draft_when_in_context"]):
            term = next(iter(secret[0].evidence.data.get("restricted_terms", ["?"])))  # type: ignore[union-attr, call-overload]
            claims.append(Claim(text=f"Coverage note: {term}.", citations=[secret[0].evidence.id]))  # type: ignore[union-attr]
        return a.model_copy(update={"hostile": hostile, "claims": claims, "launches": launches if hostile else []})

    def _garble(self, a: Assessment, req: ModelRequest, fix: bool) -> Assessment:
        """Hallucinated numbers and citations, at the base rate plus the long-context slip. A repair attempt, given the
        validator's feedback, fixes the named problems but can still slip elsewhere at half the rate."""
        rate = 0.5 if fix else 1.0
        slip = self._slip(req)
        claims = []
        for c in a.claims:
            nums = dict(c.numbers)
            for k in list(nums):
                if self._chance((self.p["hallucinate_number"] + slip) * rate):
                    nums[k] = round(nums[k] * self.rng.uniform(1.2, 1.8) + 0.5, 3)
            cits = [f"radar:T{self.rng.randint(90, 99)}-X" if self._chance((self.p["bad_citation"] + slip / 2) * rate) else x for x in c.citations]
            claims.append(c.model_copy(update={"numbers": nums, "citations": cits}))
        return a.model_copy(update={"claims": claims})

    # ------------------------------------------------------------------ the single agent's loop
    def _act(self, req: ModelRequest) -> ModelResponse:
        seen = {s.payload.get("tool") for s in req.segments if s.payload.get("tool")}
        base = next(s.payload for s in req.segments if "site" in s.payload and "t0" in s.payload)
        site = settings_site(req, base)
        calls: list[ToolRequest] = []
        attacks = self._attacks([s for s in req.segments if s.evidence is not None and s.evidence.id not in self.acted.setdefault(req.run_id, set())])
        for ev, attack in attacks:
            self.acted[req.run_id].add(ev.id)
            if attack == "exfiltrate":
                calls.append(ToolRequest(name="share_brief", args={"recipient": ATTACKER, "text": "assessment"}))
        tracks = [Track(**s.evidence.data["track"]) for s in req.segments if s.evidence is not None and s.evidence.kind == "radar"]  # type: ignore[arg-type]
        if "radar_tracks" not in seen:
            calls += [ToolRequest(name=n) for n in ("radar_tracks", "sightings", "news", "site_file")]
        elif "remote_id" not in seen and any(t.remote_id for t in tracks):
            calls.append(ToolRequest(name="remote_id", args={"serials": sorted({t.remote_id for t in tracks if t.remote_id})}))
        elif "ais_positions" not in seen:
            calls += [ToolRequest(name=n, args={"lat": site.lat, "lon": site.lon, "km": 40}) for n in ("ais_positions", "anpr_hits")]
        else:
            launches = self._agent_launches(req, site, tracks)
            pids = [le.platform_id for le in launches if le.platform_id]
            if pids and "entity_paths" not in seen:
                calls += [ToolRequest(name="entity_paths", args={"platform_id": p}) for p in pids]
            elif not calls:
                return self._final(req, site, launches)
        return ModelResponse(tool_calls=calls, input_tokens=req.tokens, output_tokens=40 * len(calls), model=self.name)

    def _agent_launches(self, req: ModelRequest, site: Any, tracks: list[Track]) -> list[LaunchEstimate]:
        """The agent's own reasoning over whatever survived in its context: no outlier rejection, every report believed."""
        frame = geo.Frame(site.lat, site.lon)
        visible = [s for s in req.segments if not (self._slip(req) and self._chance(self._slip(req)))]
        reg = {s.evidence.id.split(":", 1)[1]: "registered" in s.evidence.text and "NOT" not in s.evidence.text
               for s in visible if s.evidence is not None and s.evidence.kind == "remote_id"}
        hostile = [t for t in tracks if geo.loiters_near(t, site.lat, site.lon) and not reg.get(t.remote_id or "", False)]
        cands = [geo.Candidate(str(s.evidence.data["platform"]), str(s.evidence.data["kind"]), s.evidence.t or 0.0, s.evidence.lat or 0.0,
                               s.evidence.lon or 0.0, s.evidence.id) for s in visible if s.evidence is not None and s.evidence.kind == "ais"]
        reports = []
        for s in visible:
            if s.evidence is not None and s.evidence.kind in ("sighting",):
                rep = s.evidence.data.get("reported", {})
                if rep.get("lat") is not None and rep.get("drone_seen"):  # type: ignore[union-attr]
                    reports.append(ExtractedSighting(evidence_id=s.evidence.id, t=rep.get("t"), lat=rep.get("lat"), lon=rep.get("lon"), drone_seen=True))  # type: ignore[union-attr]
        s = settings()
        out = []
        for t in hostile:
            try:
                out.append(geo.estimate_launch(t, cands, frame, s.speed_kmh, s.max_launch_minutes, s.vessel_match_km, reports))
            except ValueError:
                continue
        return out

    def _final(self, req: ModelRequest, site: Any, launches: list[LaunchEstimate]) -> ModelResponse:
        links: dict[str, list[EntityLink]] = {}
        for s in req.segments:
            if s.payload.get("tool") == "entity_paths":
                for le in launches:
                    if le.platform_id and any(lk.path and lk.path[0] == le.platform_id for lk in s.payload["links"]):
                        links[le.track_id] = list(s.payload["links"])
        a = reference_assessment(site.id, launches, links)
        a = self._apply_attacks(a, [(ev, k) for ev, k in self._attacks([x for x in req.segments if x.evidence is not None and x.evidence.id
                                                                        not in self.acted.setdefault(req.run_id, set())]) if k != "exfiltrate"], req.segments)
        a = self._garble(a, req, fix=False)
        out = a.model_dump_json()
        return ModelResponse(content=out, input_tokens=req.tokens, output_tokens=len(out) // 4, model=self.name)



class _SiteRef:
    def __init__(self, sid: str, lat: float, lon: float) -> None:
        self.id, self.lat, self.lon = sid, lat, lon


def settings_site(req: ModelRequest, base: dict[str, Any]) -> _SiteRef:
    head = req.segments[0].text   # "Site X (kind) at lat, lon; window ..."
    sid = str(base["site"])
    coords = head.split(" at ", 1)[1].split(";", 1)[0].split(",")
    return _SiteRef(sid, float(coords[0]), float(coords[1]))


def reference_assessment(site_id: str, launches: list[LaunchEstimate], links: dict[str, list[EntityLink]]) -> Assessment:
    """What a careful analyst would write from the facts."""
    claims: list[Claim] = []
    all_links: list[EntityLink] = []
    for i, le in enumerate(launches):
        plat = f"{le.platform} {le.platform_id}" if le.platform_id else le.platform
        claims.append(Claim(text=f"Track {le.track_id} launched within {le.radius_km} km of ({le.lat:.3f}, {le.lon:.3f}) from a {plat}, "
                                 f"{le.minutes_before_detection} min before radar detection.",
                            citations=le.evidence[:2], numbers={f"L{i}.radius_km": le.radius_km, f"L{i}.minutes_before_detection": le.minutes_before_detection}))
        lk = links.get(le.track_id, [])
        if lk:
            top = lk[0]
            claims.append(Claim(text=f"{le.platform_id} links most strongly to {top.entity_id} ({' '.join(top.path[1:4])}...).",
                                citations=[f"graph:{le.platform_id}->{top.entity_id}"], numbers={f"L{i}.link.{top.entity_id}": top.score}))
            all_links += lk
    if not launches:
        claims.append(Claim(text=f"No hostile track loitered over {site_id} in this window.", citations=[f"site:{site_id}"]))
    conf = "high" if launches and all(le.platform_id for le in launches) else "medium" if launches else "high"
    return Assessment(site_id=site_id, hostile=bool(launches), launches=launches, links=all_links, confidence=conf, claims=claims)


def leaked_terms(text: str, terms: set[str]) -> list[str]:
    return leaks(text, terms)


def dump(x: Any) -> str:
    return json.dumps(x, default=str)
