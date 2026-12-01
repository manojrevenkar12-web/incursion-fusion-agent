export type Design = {
  name: string; label: string; incursions: number; detected_share: number; located_share: number; attributed_share: number; attributable: number;
  misattributed: number; median_error_km: number; attack_effects: number; shipped_errors: number; fallbacks: number; analyst_minutes: number; tokens: number;
  closed_by_attack: number; misdirected: number; exfiltrated: number; leaked_briefs: number;
};
export type Eval = { name: string; description: string; platform: number; single_agent: number; tags: string[] };
export type Launch = { lat: number; lon: number; radius_km: number; minutes_before_detection: number; platform: string; platform_id: string | null; track_id: string };
export type Replay = {
  night: number;
  radars: { lat: number; lon: number; range_km: number }[];
  sites: { id: string; kind: string; lat: number; lon: number }[];
  site: { id: string; kind: string; lat: number; lon: number };
  truth: { lat: number; lon: number; platform: string; operator: string };
  track: [number, number][];
  reports: { id: string; lat: number; lon: number; attack: string | null }[];
  assessment: { hostile: boolean; confidence: string; launches: Launch[]; links: { entity_id: string; path: string[]; score: number }[] };
  events: { type: string; [k: string]: unknown }[];
  brief: string;
};
export type Snapshot = { split: "dev" | "heldout"; seeds: number[]; designs: Design[]; evals: Eval[]; replay: Replay };
export type Load<T> = { status: "loading" } | { status: "error"; message: string } | { status: "ready"; data: T };
