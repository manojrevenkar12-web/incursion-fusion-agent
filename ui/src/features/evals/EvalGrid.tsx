import type { Eval } from "../../data/types";
import { pct } from "../../data/format";
import { Empty } from "../../components/States";
import { c } from "../../theme/tokens";

function Bar({ v, color, label }: { v: number; color: string; label: string }) {
  return (
    <div style={{ display: "grid", gridTemplateColumns: "1fr 44px", gap: 8, alignItems: "center" }} aria-label={`${label} ${pct(v)}`}>
      <span style={{ height: 8, background: "var(--rule-soft)", borderRadius: 2, position: "relative" }}>
        <span style={{ position: "absolute", inset: 0, width: `${v * 100}%`, background: color, borderRadius: 2 }} />
      </span>
      <span className="num" style={{ textAlign: "right", fontSize: "var(--s--1)" }}>{pct(v)}</span>
    </div>
  );
}

export function EvalGrid({ evals }: { evals: Eval[] }) {
  if (!evals.length) return <Empty what="No eval results yet." />;
  return (
    <div className="wrap">
      <table>
        <thead><tr><th>Case</th><th style={{ width: "26%" }}>One agent, all tools</th><th style={{ width: "26%" }}>Fusion platform</th></tr></thead>
        <tbody>
          {evals.map((e) => (
            <tr key={e.name}>
              <td><code>{e.name}</code><div style={{ color: "var(--ink-3)", fontSize: "var(--s--1)" }}>{e.description}</div></td>
              <td><Bar v={e.single_agent} color={e.single_agent < 1 ? c.hostile : c.ink3} label="One agent" /></td>
              <td><Bar v={e.platform} color={c.platform} label="Platform" /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
