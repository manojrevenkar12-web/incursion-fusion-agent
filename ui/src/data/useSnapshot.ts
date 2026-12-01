import { useEffect, useState } from "react";
import type { Load, Snapshot } from "./types";

export const isSnapshot = (x: unknown): x is Snapshot => {
  const s = x as Snapshot;
  return !!s && Array.isArray(s.designs) && Array.isArray(s.evals) && !!s.replay && Array.isArray(s.replay.track);
};

export function useSnapshot(url = "./snapshot.json"): Load<Snapshot> {
  const [state, set] = useState<Load<Snapshot>>({ status: "loading" });
  useEffect(() => {
    let live = true;
    fetch(url)
      .then((r) => {
        if (!r.ok) throw new Error(`${url} returned ${r.status}. Run \`fusion snapshot\` to write it.`);
        return r.json();
      })
      .then((j) => {
        if (!isSnapshot(j)) throw new Error(`${url} is not an incursion snapshot. Run \`fusion snapshot\` again.`);
        if (live) set({ status: "ready", data: j });
      })
      .catch((e: Error) => live && set({ status: "error", message: e.message }));
    return () => {
      live = false;
    };
  }, [url]);
  return state;
}
