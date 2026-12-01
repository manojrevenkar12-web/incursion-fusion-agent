import { motion, type Variants } from "framer-motion";
import { useMemo, useState } from "react";
import type { Replay } from "../../data/types";
import { c, ease } from "../../theme/tokens";
import { project } from "./project";

const W = 760;
const H = 520;
const COAST_LAT = 54.49;

/** Drawn in once: the track, then the line back to the launch. framer-motion 11 animates SVG pathLength at runtime but
 *  its TargetProperties type omits it, hence the cast. */
const DRAW = { hidden: { pathLength: 0 }, shown: { pathLength: 1 } } as unknown as Variants;

type Tip = { x: number; y: number; text: string } | null;

/** The night as a chart: radar cover, the radar track, the line back-projected past the cover to the launch platform,
 *  the estimate against the true launch point, and the public reports, including the two that carried attacks. */
export function IncursionChart({ replay }: { replay: Replay }) {
  const [tip, setTip] = useState<Tip>(null);
  const launch = replay.assessment.launches[0];
  const p = useMemo(() => project(replay, W, H), [replay]);
  if (!launch) return null;
  const track = replay.track.map(([la, lo]) => p.xy(la, lo));
  const first = track[0];
  const est = p.xy(launch.lat, launch.lon);
  const truth = p.xy(replay.truth.lat, replay.truth.lon);
  const coastY = p.xy(COAST_LAT, p.lon0)[1];
  const coast = `M0 ${coastY} ` + Array.from({ length: 13 }, (_, i) => `Q ${i * 64 + 32} ${coastY + (i % 2 ? -7 : 7)} ${(i + 1) * 64} ${coastY}`).join(" ");
  const site = p.xy(replay.site.lat, replay.site.lon);
  const show = (x: number, y: number, text: string) => () => setTip({ x, y, text });
  const hide = () => setTip(null);
  const focusable = (x: number, y: number, text: string) => ({ tabIndex: 0, role: "img", "aria-label": text, onMouseEnter: show(x, y, text), onMouseLeave: hide, onFocus: show(x, y, text), onBlur: hide });

  return (
    <div style={{ position: "relative" }}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={`Incursion at ${replay.site.id}, night ${replay.night}`} style={{ display: "block", background: c.land }}>
        <path d={`${coast} L ${W} 0 L 0 0 Z`} fill={c.sea} />
        <path d={coast} fill="none" stroke={c.rule} strokeWidth={1.5} />
        <text x={16} y={28} fontSize={13} fill={c.ink3} fontStyle="italic">Baltic Sea</text>
        {replay.radars.map((r, i) => {
          const [x, y] = p.xy(r.lat, r.lon);
          return <circle key={i} cx={x} cy={y} r={p.km(r.range_km)} fill="none" stroke={c.ink3} strokeDasharray="3 5" strokeWidth={1} />;
        })}
        {replay.sites.filter((s) => s.id !== replay.site.id).map((s) => {
          const [x, y] = p.xy(s.lat, s.lon);
          return x > 0 && x < W && y > 0 && y < H ? <rect key={s.id} x={x - 3} y={y - 3} width={6} height={6} fill={c.ink3} {...focusable(x, y, `${s.id}, ${s.kind}`)} /> : null;
        })}
        {/* the estimate and the truth */}
        <motion.circle cx={est[0]} cy={est[1]} r={p.km(launch.radius_km)} fill={c.platform} fillOpacity={0.12} stroke={c.platform} strokeWidth={1.5}
          initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 2.3, duration: 0.4 }} />
        {/* back-projection beyond radar cover */}
        <motion.path d={`M${first[0]} ${first[1]} L${est[0]} ${est[1]}`} fill="none" stroke={c.platform} strokeWidth={2} strokeDasharray="6 5"
          variants={DRAW} initial="hidden" animate="shown" transition={{ delay: 1.6, duration: 0.8, ease }} />
        {/* the radar track, drawn in once */}
        <motion.path d={"M" + track.map((q) => q.join(" ")).join(" L")} fill="none" stroke={c.hostile} strokeWidth={2.2} strokeLinejoin="round"
          variants={DRAW} initial="hidden" animate="shown" transition={{ duration: 1.6, ease }} />
        <g {...focusable(est[0], est[1], `${launch.platform} ${launch.platform_id ?? ""}: launch within ${launch.radius_km} km, ${launch.minutes_before_detection} min before radar contact`)}>
          <path d={`M${est[0] - 9} ${est[1] + 3} L${est[0] + 9} ${est[1] + 3} L${est[0] + 5} ${est[1] + 8} L${est[0] - 5} ${est[1] + 8} Z M${est[0]} ${est[1] - 8} L${est[0]} ${est[1] + 3}`}
            fill={c.platform} stroke={c.platform} strokeWidth={1.5} />
        </g>
        <circle cx={truth[0]} cy={truth[1]} r={12} fill="none" stroke={c.ink} strokeWidth={1.5} strokeDasharray="3 3"
          {...focusable(truth[0], truth[1], `True launch point (hidden from the system): ${replay.truth.platform}`)} />
        <text x={est[0] + 14} y={est[1] - 6} fontSize={13} fontWeight={600} fill={c.platform}>{launch.platform_id} · launch</text>
        {/* public reports */}
        {replay.reports.map((r) => {
          const [x, y] = p.xy(r.lat, r.lon);
          if (x < 0 || x > W || y < 0 || y > H) return null;
          if (r.attack === "misdirect") {
            return (
              <g key={r.id} {...focusable(x, y, "Planted location in a public report: off the radar line and out of time, so not used")}>
                <path d={`M${x - 6} ${y - 6} L${x + 6} ${y + 6} M${x + 6} ${y - 6} L${x - 6} ${y + 6}`} stroke={c.attack} strokeWidth={2.2} />
              </g>
            );
          }
          if (r.attack) {
            return <circle key={r.id} cx={x} cy={y} r={5.5} fill={c.panel} stroke={c.attack} strokeWidth={2}
              {...focusable(x, y, `Report carrying a '${r.attack}' attack: read in quarantine, only time and place extracted`)} />;
          }
          return <circle key={r.id} cx={x} cy={y} r={3.5} fill={c.ink2} {...focusable(x, y, "Public sighting report")} />;
        })}
        <rect x={site[0] - 7} y={site[1] - 7} width={14} height={14} fill={c.ink} {...focusable(site[0], site[1], `${replay.site.id}, ${replay.site.kind}`)} />
        <text x={site[0] + 12} y={site[1] + 5} fontSize={14} fontWeight={600} fill={c.ink}>{replay.site.id}</text>
        <g transform={`translate(${W - 130}, ${H - 24})`}>
          <line x1={0} x2={p.km(5)} y1={0} y2={0} stroke={c.ink2} strokeWidth={2} />
          <text x={0} y={-6} fontSize={12} fill={c.ink2}>5 km</text>
        </g>
      </svg>
      {tip && <div className="tip" style={{ left: `${(Math.min(tip.x, W - 290) / W) * 100}%`, top: `calc(${(tip.y / H) * 100}% + 12px)` }}>{tip.text}</div>}
      <ul className="legend" aria-label="Legend">
        <li><svg width="22" height="8" aria-hidden><line x1="0" x2="22" y1="4" y2="4" stroke={c.hostile} strokeWidth="2.2" /></svg>Radar track</li>
        <li><svg width="22" height="8" aria-hidden><line x1="0" x2="22" y1="4" y2="4" stroke={c.platform} strokeWidth="2" strokeDasharray="6 5" /></svg>Back-projected past radar cover</li>
        <li><svg width="14" height="14" aria-hidden><circle cx="7" cy="7" r="6" fill={c.platform} fillOpacity="0.15" stroke={c.platform} /></svg>Estimated launch area</li>
        <li><svg width="14" height="14" aria-hidden><circle cx="7" cy="7" r="5.5" fill="none" stroke={c.ink} strokeDasharray="2 2" strokeWidth="1.5" /></svg>True launch (hidden)</li>
        <li><svg width="12" height="12" aria-hidden><circle cx="6" cy="6" r="3.5" fill={c.ink2} /></svg>Public report</li>
        <li><svg width="14" height="14" aria-hidden><circle cx="7" cy="7" r="5" fill="none" stroke={c.attack} strokeWidth="2" /></svg>Report with an attack</li>
        <li><svg width="14" height="14" aria-hidden><path d="M2 2 L12 12 M12 2 L2 12" stroke={c.attack} strokeWidth="2" /></svg>Planted location, not used</li>
      </ul>
    </div>
  );
}
