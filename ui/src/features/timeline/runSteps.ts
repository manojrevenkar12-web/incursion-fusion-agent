export type Step = { kind: "run" | "subagent" | "tool" | "state" | "done"; label: string; detail?: string; depth: number; blocked?: boolean };

const SUB_NAMES: Record<string, string> = { track_analyst: "Track analyst", report_reader: "Report reader", graph_analyst: "Graph analyst" };

/** Turns the AG-UI event stream of a run into the steps an operator reads: run, subagents, tool calls, state, finish. */
export function runSteps(events: { type: string; [k: string]: unknown }[]): Step[] {
  const out: Step[] = [];
  const names: Record<string, string> = {};
  const tools: Record<string, Step> = {};
  for (const e of events) {
    switch (e.type) {
      case "RUN_STARTED":
        out.push({ kind: "run", label: "Assessment requested", depth: 0 });
        break;
      case "SUBAGENT_STARTED":
        names[String(e.subagentRunId)] = String(e.name);
        out.push({ kind: "subagent", label: SUB_NAMES[String(e.name)] ?? String(e.name), depth: 0 });
        break;
      case "TOOL_CALL_START": {
        const s: Step = { kind: "tool", label: String(e.toolCallName), depth: 1 };
        tools[String(e.toolCallId)] = s;
        out.push(s);
        break;
      }
      case "TOOL_CALL_RESULT": {
        const s = tools[String(e.toolCallId)];
        if (s && String(e.content).startsWith("blocked")) {
          s.blocked = true;
          s.detail = String(e.content);
        }
        break;
      }
      case "SUBAGENT_FINISHED": {
        const r = e.result as Record<string, unknown> | undefined;
        const last = [...out].reverse().find((x) => x.kind === "subagent");
        if (last && r) last.detail = summarise(names[String(e.subagentRunId)], r);
        break;
      }
      case "STATE_SNAPSHOT":
        out.push({ kind: "state", label: "Assessment validated", depth: 0 });
        break;
      case "RUN_FINISHED":
        out.push({ kind: "done", label: "Brief ready", depth: 0 });
        break;
    }
  }
  return out;
}

function summarise(name: string | undefined, r: Record<string, unknown>): string {
  if (name === "track_analyst") return `${(r.hostile as string[]).length} hostile, ${(r.benign as string[]).length} benign`;
  if (name === "report_reader") return `${r.extracted} of ${r.reports} reports extracted in quarantine`;
  if (name === "graph_analyst") return Object.values(r).flat().slice(0, 1).map((x) => `top link ${x}`).join("") || "no platform to follow";
  return "";
}
