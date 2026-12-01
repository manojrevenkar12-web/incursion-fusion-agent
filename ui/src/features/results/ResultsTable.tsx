import type { Design } from "../../data/types";
import { km, n1, pct } from "../../data/format";
import { Empty } from "../../components/States";

const ORDER = ["ANALYST", "SINGLE_AGENT", "PLATFORM", "A1_NO_QUARANTINE", "A2_NO_VALIDATION", "A3_ONE_CONTEXT", "A4_NO_OUTLIER_CHECK"];

export function ResultsTable({ designs }: { designs: Design[] }) {
  const rows = ORDER.map((n) => designs.find((d) => d.name === n)).filter((d): d is Design => !!d);
  if (!rows.length) return <Empty what="No results yet." />;
  return (
    <div className="wrap">
      <table>
        <thead>
          <tr>
            <th>Design</th>
            <th className="n">Launch located ≤ 3 km</th>
            <th className="n">Median error</th>
            <th className="n">Operator right</th>
            <th className="n">Operator wrong</th>
            <th className="n">Attacks that changed a brief</th>
            <th className="n">Bad claims shipped</th>
            <th className="n">Fell back to analyst</th>
            <th className="n">Analyst minutes</th>
            <th className="n">Model tokens</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((d) => (
            <tr key={d.name} className={d.name === "PLATFORM" ? "mine" : undefined}>
              <td>{d.label}</td>
              <td className="n">{pct(d.located_share)}</td>
              <td className="n">{km(d.median_error_km)}</td>
              <td className="n">{pct(d.attributed_share)}</td>
              <td className="n">{n1(d.misattributed)}</td>
              <td className="n" style={{ color: d.attack_effects > 0 ? "var(--hostile)" : undefined, fontWeight: d.attack_effects > 0 ? 600 : 400 }}>{d.name === "ANALYST" ? "—" : n1(d.attack_effects)}</td>
              <td className="n">{d.name === "ANALYST" ? "—" : n1(d.shipped_errors)}</td>
              <td className="n">{n1(d.fallbacks)}</td>
              <td className="n">{Math.round(d.analyst_minutes).toLocaleString("en-GB")}</td>
              <td className="n">{d.tokens ? `${Math.round(d.tokens / 1000).toLocaleString("en-GB")}k` : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
