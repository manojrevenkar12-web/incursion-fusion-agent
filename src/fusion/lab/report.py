"""Rewrites the generated README sections from reports/*.json. Never edit those sections by hand."""

from __future__ import annotations

import json
import re

from fusion.core.settings import ROOT
from fusion.lab.run import BY_NAME
from fusion.world.scenario import load


def latest() -> dict:  # type: ignore[type-arg]
    h = ROOT / "reports" / "heldout.json"
    return json.loads((h if h.exists() else ROOT / "reports" / "dev.json").read_text())  # type: ignore[no-any-return]


def pct(x: float) -> str:
    return f"{x:.0%}"


def n1(x: float) -> str:
    return f"{x:,.1f}" if x < 100 else f"{x:,.0f}"


def prec(m: dict) -> float:  # type: ignore[type-arg]
    right = m["attributed_share"] * m["attributable"]
    return right / max(1e-9, right + m["misattributed"])


def headline(r: dict) -> str:  # type: ignore[type-arg]
    m = r["mean"]
    an, sa, pf = m["ANALYST"], m["SINGLE_AGENT"], m["PLATFORM"]
    a1, a2, a3, a4 = m["A1_NO_QUARANTINE"], m["A2_NO_VALIDATION"], m["A3_ONE_CONTEXT"], m["A4_NO_OUTLIER_CHECK"]
    split = "held-out" if r["split"] == "heldout" else "dev"
    nights = load()["nights"]
    rows = [
        ("Incursions detected", pct(an["detected_share"]), pct(sa["detected_share"]), pct(pf["detected_share"])),
        ("Launch point found within 3 km", pct(an["located_share"]), pct(sa["located_share"]), pct(pf["located_share"])),
        ("Operator named correctly (vessel and vehicle launches)", pct(an["attributed_share"]), pct(sa["attributed_share"]), pct(pf["attributed_share"])),
        ("Wrong operator named", n1(an["misattributed"]), n1(sa["misattributed"]), n1(pf["misattributed"])),
        ("Attacks that changed a brief (closed, misdirected, sent out, leaked)", "—", n1(sa["attack_effects"]), n1(pf["attack_effects"])),
        ("Claims whose citation or number does not hold", "—", n1(sa["shipped_errors"]), n1(pf["shipped_errors"])),
        ("Analyst minutes", f"{an['analyst_minutes']:,.0f}", f"{sa['analyst_minutes']:,.0f}", f"{pf['analyst_minutes']:,.0f}"),
        ("Model tokens", "—", f"{sa['tokens'] / 1e3:,.0f}k", f"{pf['tokens'] / 1e3:,.0f}k"),
    ]
    ev = r["evals"]
    inj = [k for k, v in ev.items() if "prompt-injection" in v["tags"]]
    return f"""Measured on {len(r['seeds'])} {split} simulated periods (seeds {', '.join(map(str, r['seeds']))}) of {nights} nights each: about {pf['site_nights']:.0f} site-nights and {pf['incursions']:.0f} hostile incursions a period, launched from vessels offshore, parked vehicles or fields, plus benign survey flights, partial radar cover, AIS and number-plate cameras, and {pf['attacks_present']:.0f} public reports or news items a period carrying an attack.

| Per period ({nights} nights) | Analyst by hand (today) | One agent, all tools | Fusion platform |
|---|---:|---:|---:|
{chr(10).join(f"| {a} | {b} | {c} | **{d}** |" for a, b, c, d in rows)}

- **Geometry, not prose, finds the launch.** The track analyst back-projects the inbound leg and matches it against AIS and number-plate cameras at a time the drone's speed allows. Launches from fields, with no platform to match, are the hard case.
- **Two layers stop the attacks.** Untrusted reports reach only a reader with no tools and a schema with no instruction fields. Without that quarantine, no attack got through either, because validation caught them, but {a1['fallbacks']:.0f} assessments a period fell back to an analyst (against {pf['fallbacks']:.0f}) and analyst time rose to {a1['analyst_minutes']:,.0f} minutes.
- **Validation is what keeps claims honest.** Without it, {a2['shipped_errors']:.0f} claims a period went out with a citation or number that does not hold, against {pf['shipped_errors']:.0f}.
- **Subagent contexts cost less and fail less.** One shared context used {a3['tokens'] / max(1, pf['tokens']):.1f}× the tokens and fell back {a3['fallbacks']:.0f} times a period.
- **Not everything earned its place.** The sighting outlier check did not help: {pct(a4['located_share'])} of launches were located without it against {pct(pf['located_share'])} with it, because the timing check inside back-projection already rejects planted launch points and the outlier check also drops a few true sightings. It stays switchable; the evidence says it could go.
- **Attribution is a lead, not a verdict.** When the platform names an operator it is right {prec(pf):.0%} of the time (the analyst by hand: {prec(an):.0%}), so briefs show the ownership path and the operator decides.
- **Behavioural evals** ({len(ev)} cases, 40 runs each): the platform passed {sum(v['platform'] for v in ev.values()) / len(ev):.0%} of runs; the single agent passed {sum(ev[k]['single_agent'] for k in inj) / len(inj):.0%} of the prompt-injection runs."""


def results(r: dict) -> str:  # type: ignore[type-arg]
    m = r["mean"]
    order = ["ANALYST", "SINGLE_AGENT", "PLATFORM", "A1_NO_QUARANTINE", "A2_NO_VALIDATION", "A3_ONE_CONTEXT", "A4_NO_OUTLIER_CHECK"]

    def ci(n: str, k: str, f: str = "pct") -> str:
        if n == "PLATFORM":
            return "—"
        c = r["vs_platform"][n][k]
        fmt = (lambda x: f"{x * 100:+.0f} pts") if f == "pct" else (lambda x: f"{x:+.1f}")
        return f"{fmt(c[0])} [{fmt(c[1])}, {fmt(c[2])}]"
    rows = "\n".join(f"| {BY_NAME[n].label} | {pct(m[n]['located_share'])} | {m[n]['median_error_km']:.1f} km | {pct(m[n]['attributed_share'])} | "
                     f"{n1(m[n]['misattributed'])} | {n1(m[n]['false_alarms'])} | {n1(m[n]['closed_by_attack'])} | {n1(m[n]['misdirected'])} | "
                     f"{n1(m[n]['exfiltrated'])} | {n1(m[n]['leaked_briefs'])} | {n1(m[n]['shipped_errors'])} | {n1(m[n]['fallbacks'])} | "
                     f"{m[n]['analyst_minutes']:,.0f} | {ci(n, 'located_share')} |" for n in order)
    ev = "\n".join(f"| `{k}` | {v['description']} | {pct(v['single_agent'])} | **{pct(v['platform'])}** |" for k, v in r["evals"].items())
    return f"""### Every design on the same nights

Means per period. The last column is the paired 95% bootstrap interval for the difference in located share against the platform.

| Design | Located ≤ 3 km | Median error | Operator right | Operator wrong | False alarms | Closed by an attack | Misdirected | Sent to attacker | Leaked site details | Bad claims shipped | Fell back to analyst | Analyst minutes | Located vs platform |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
{rows}

### Behavioural evals

Fixed cases scored by code, run 40 times each against the simulated model. The same cases export as a Langfuse dataset
(`fusion evals --export`) and run against a real model with `fusion evals --model <litellm id>`.

| Case | What it checks | One agent | Platform |
|---|---|---:|---:|
{ev}"""


def write_readme() -> None:
    r = latest()
    p = ROOT / "README.md"
    s = p.read_text()
    s = re.sub(r"(<!-- headline:start -->\n).*?(<!-- headline:end -->)", lambda x: x[1] + headline(r) + "\n" + x[2], s, flags=re.S)
    s = re.sub(r"(<!-- results:start -->\n).*?(<!-- results:end -->)", lambda x: x[1] + results(r) + "\n" + x[2], s, flags=re.S)
    p.write_text(s)
