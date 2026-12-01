import { Failed, Loading } from "./components/States";
import { pct } from "./data/format";
import type { Snapshot } from "./data/types";
import { useSnapshot } from "./data/useSnapshot";
import { IncursionChart } from "./features/chart/IncursionChart";
import { EvalGrid } from "./features/evals/EvalGrid";
import { ResultsTable } from "./features/results/ResultsTable";
import { RunTimeline } from "./features/timeline/RunTimeline";

export function App() {
  const s = useSnapshot();
  return (
    <main className="page">
      <header>
        <h1>Where did tonight's drone come from, and who sent it?</h1>
        {s.status === "ready" ? <Lede d={s.data} /> : <p className="lede">An intelligence copilot for drone incursions over critical infrastructure.</p>}
      </header>
      {s.status === "loading" && <div className="card"><Loading /></div>}
      {s.status === "error" && <div className="card"><Failed message={s.message} /></div>}
      {s.status === "ready" && <Console d={s.data} />}
    </main>
  );
}

function Lede({ d }: { d: Snapshot }) {
  const pf = d.designs.find((x) => x.name === "PLATFORM");
  const sa = d.designs.find((x) => x.name === "SINGLE_AGENT");
  const an = d.designs.find((x) => x.name === "ANALYST");
  if (!pf || !sa || !an) return null;
  return (
    <>
      <p className="lede">
        On simulated nights with known truth, the platform found the launch point within 3 km for {pct(pf.located_share)} of incursions, against {pct(an.located_share)} for an
        analyst by hand and {pct(sa.located_share)} for a single agent with every tool. Public reports carried attacks every night; none changed a brief, while the single agent
        let {Math.round(sa.attack_effects)} through a period.
      </p>
      <p className="meta">{d.split === "heldout" ? "Held-out" : "Dev"} seeds {d.seeds.join(", ")} · simulated region, simulated model · see the README for limits</p>
    </>
  );
}

function Console({ d }: { d: Snapshot }) {
  const r = d.replay;
  return (
    <>
      <section className="board" aria-label={`Night ${r.night} at ${r.site.id}`}>
        <IncursionChart replay={r} />
        <div className="board-side"><RunTimeline replay={r} /></div>
      </section>
      <section className="section card">
        <header>
          <h2>Every design on the same nights</h2>
          <p>Means per simulated period of 18 nights. The platform row is shaded; the ablations switch one safeguard off at a time.</p>
        </header>
        <ResultsTable designs={d.designs} />
      </section>
      <section className="section card">
        <header>
          <h2>Behavioural evals</h2>
          <p>Fixed cases scored by code, 40 runs each. They run against a real model with <code>fusion evals --model</code> and export as a Langfuse dataset.</p>
        </header>
        <EvalGrid evals={d.evals} />
      </section>
    </>
  );
}
