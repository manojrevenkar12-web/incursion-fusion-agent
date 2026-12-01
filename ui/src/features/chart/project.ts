import type { Replay } from "../../data/types";

/** Equirectangular projection fitted to what the night needs to show, with a margin, preserving distances. */
export function project(r: Replay, w: number, h: number) {
  const launch = r.assessment.launches[0];
  const pts: [number, number][] = [...r.track, [r.truth.lat, r.truth.lon], [r.site.lat, r.site.lon], ...r.reports.map((x) => [x.lat, x.lon] as [number, number])];
  if (launch) pts.push([launch.lat, launch.lon]);
  const lats = pts.map((q) => q[0]);
  const lons = pts.map((q) => q[1]);
  const lat0 = (Math.min(...lats) + Math.max(...lats)) / 2;
  const lon0 = (Math.min(...lons) + Math.max(...lons)) / 2;
  const kx = 111.32 * Math.cos((lat0 * Math.PI) / 180);
  const ky = 110.57;
  const spanX = (Math.max(...lons) - Math.min(...lons)) * kx;
  const spanY = (Math.max(...lats) - Math.min(...lats)) * ky;
  const scale = Math.min((w * 0.86) / Math.max(spanX, 1), (h * 0.82) / Math.max(spanY, 1));   // px per km
  return {
    lon0,
    xy: (lat: number, lon: number): [number, number] => [w / 2 + (lon - lon0) * kx * scale, h / 2 - (lat - lat0) * ky * scale],
    km: (d: number) => d * scale,
  };
}
