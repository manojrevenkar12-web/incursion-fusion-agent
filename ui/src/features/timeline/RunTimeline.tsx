import { motion } from "framer-motion";
import type { Replay } from "../../data/types";
import { c } from "../../theme/tokens";
import { runSteps } from "./runSteps";

const DOT: Record<string, string> = { run: c.ink, subagent: c.platform, tool: c.ink3, state: c.ok, done: c.ok };

export function RunTimeline({ replay }: { replay: Replay }) {
  const steps = runSteps(replay.events);
  const link = replay.assessment.links[0];
  return (
    <>
      <div>
        <h3>The run, as streamed to the console</h3>
        <p style={{ color: "var(--ink-2)", fontSize: "var(--s--1)", marginTop: 2 }}>AG-UI events over SSE: subagents, tool calls, then the validated state.</p>
      </div>
      <ol style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gap: 6 }}>
        {steps.map((s, i) => (
          <motion.li key={i} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.2 + i * 0.05, duration: 0.2 }}
            style={{ display: "grid", gridTemplateColumns: "12px 1fr", gap: 10, alignItems: "baseline", paddingLeft: s.depth * 18 }}>
            <span aria-hidden style={{ width: 8, height: 8, borderRadius: s.kind === "tool" ? 2 : 8, background: s.blocked ? c.attack : DOT[s.kind], display: "inline-block" }} />
            <span style={{ fontSize: s.kind === "tool" ? "var(--s--1)" : "var(--s-0)", fontWeight: s.kind === "tool" ? 400 : 600, color: s.kind === "tool" ? "var(--ink-2)" : "var(--ink)" }}>
              {s.kind === "tool" ? <code>{s.label}</code> : s.label}
              {s.detail && <span style={{ fontWeight: 400, color: "var(--ink-3)" }}> — {s.detail}</span>}
            </span>
          </motion.li>
        ))}
      </ol>
      <div style={{ borderTop: "1px solid var(--rule)", paddingTop: 14, display: "grid", gap: 6 }}>
        <h3>Brief</h3>
        {replay.brief.split("\n").map((line, i) => <p key={i} style={{ fontSize: "var(--s--1)", color: i ? "var(--ink-2)" : "var(--ink)" }}>{line}</p>)}
        {link && <p style={{ fontSize: "var(--s--1)", color: "var(--ink-3)" }}>Ownership path: {link.path.filter((_, k) => k % 2 === 0).join(" → ")}</p>}
      </div>
    </>
  );
}
