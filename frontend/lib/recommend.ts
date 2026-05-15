// Mirror of backend/src/portfolio_intel/factors/recommend.py:bucket_for_zscore.
// Used to re-evaluate the bucket client-side when live prices update drift.
// Keep in sync with the Python version.

export const DRIFT_OVERWEIGHT_PP = 5.0;
export const DRIFT_UNDERWEIGHT_PP = -1.0;

export function bucketForZscore(
  z: number | null,
  opts: { held: boolean; driftPp: number | null },
): string {
  if (z == null) return "WATCH";
  const { held, driftPp } = opts;

  if (!held) {
    if (z > 1.5) return "STRONG_BUY";
    if (z > 0.75) return "BUY";
    if (z > -0.25) return "HOLD";
    return "AVOID";
  }

  if (z > 1.5) return "STRONG_BUY";
  if (z > 0.75) return "BUY";
  if (z > 0.25) {
    if (driftPp != null && driftPp < DRIFT_UNDERWEIGHT_PP) return "ADD";
    return "HOLD";
  }
  if (z > -0.25) {
    if (driftPp != null && driftPp > DRIFT_OVERWEIGHT_PP) return "TRIM";
    return "HOLD";
  }
  if (z > -0.75) {
    if (driftPp != null && driftPp < 0) return "HOLD";
    return "TRIM";
  }
  if (z > -1.5) return "SELL";
  return "STRONG_SELL";
}
