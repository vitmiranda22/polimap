/** A score with its sign: +0.40, −0.55, 0.00. Plain module, so server and client components can both use it. */
export const signed = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(2)}`;
