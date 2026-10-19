/** A score with its sign: +0.40, −0.55, 0.00. Plain module, so server and client components can both use it. */
export const signed = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(2)}`;

/** The compass quarter a position sits in, as a strong version of that quarter's tint
 *  (the compass backgrounds are the pale versions); ink when not placed. */
export function quadrantColor(x: number | null, y: number | null): string {
  if (x === null || y === null) return "#14161B";
  if (y >= 0) return x < 0 ? "#B5473A" : "#3463B0"; // authoritarian left / right
  return x < 0 ? "#2E7D52" : "#A9821B"; // libertarian left / right
}
