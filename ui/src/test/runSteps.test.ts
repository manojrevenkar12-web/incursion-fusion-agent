import { runSteps } from "../features/timeline/runSteps";

test("turns AG-UI events into operator steps, marking blocked tool calls", () => {
  const steps = runSteps([
    { type: "RUN_STARTED" },
    { type: "SUBAGENT_STARTED", subagentRunId: "s1", name: "track_analyst" },
    { type: "TOOL_CALL_START", toolCallId: "t1", toolCallName: "radar_tracks" },
    { type: "TOOL_CALL_RESULT", toolCallId: "t1", content: "ok" },
    { type: "TOOL_CALL_START", toolCallId: "t2", toolCallName: "share_brief" },
    { type: "TOOL_CALL_RESULT", toolCallId: "t2", content: "blocked: needs approval" },
    { type: "SUBAGENT_FINISHED", subagentRunId: "s1", result: { hostile: ["T1"], benign: [] } },
    { type: "STATE_SNAPSHOT" },
    { type: "RUN_FINISHED" },
  ]);
  expect(steps.map((s) => s.label)).toEqual(["Assessment requested", "Track analyst", "radar_tracks", "share_brief", "Assessment validated", "Brief ready"]);
  expect(steps[3].blocked).toBe(true);
  expect(steps[1].detail).toBe("1 hostile, 0 benign");
});
