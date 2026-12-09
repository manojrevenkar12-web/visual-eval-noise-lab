export const pct = (v: number, digits = 1) => `${(100 * v).toFixed(digits)}%`;

export function signed(v: number, digits = 1): string {
  const t = Math.abs(v).toFixed(digits);
  const s = Number(t) === 0 ? "" : v > 0 ? "+" : "−";
  return `${s}${t}`;
}

export const skillName = (s: string) => s.replace(/_/g, " ");

export const eur = (v: number) => `€${Math.round(v).toLocaleString("en")}`;
