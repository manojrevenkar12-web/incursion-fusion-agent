export const pct = (x: number) => `${Math.round(x * 100)}%`;
export const n1 = (x: number) => (x >= 100 ? Math.round(x).toLocaleString("en-GB") : x.toFixed(1));
export const km = (x: number) => `${x.toFixed(1)} km`;
