export function pct(x: number | null | undefined, digits = 2) {
  if (x == null) return "—";
  return `${(x * 100).toFixed(digits)}%`;
}

export function zsig(x: number | null | undefined) {
  if (x == null) return "—";
  return x.toFixed(2);
}

export function usd(x: number | null | undefined) {
  if (x == null) return "—";
  return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(x);
}
