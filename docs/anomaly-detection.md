# Anomaly detection

> **Design notes.** Parts describe planned work that is not built. The [README](../README.md) says what is.

How Tier 3 universe scanning works. See [ADR 003](../ADRs/003-three-tier-monitoring.md) for the broader monitoring architecture.

## Signals tracked per ticker

| Signal | Source | Baseline window | Threshold (initial) |
|---|---|---|---|
| Daily price return | yfinance EOD | 60 trading days | \|z\| > 3 |
| Daily volume vs avg | yfinance EOD | 60 trading days | z > 3 (only positive) |
| News article count (24h) | Finnhub | 60 days rolling | z > 2.5 |
| Filing 8-K (any) | EDGAR | n/a — categorical | always fires |
| Filing 10-Q/10-K | EDGAR | n/a — categorical | always fires |
| Insider transaction (Form 4) | EDGAR | n/a — categorical | C-suite + >5% holdings fires |

Phase 2 adds:

| Signal | Source | Baseline window | Threshold |
|---|---|---|---|
| Reddit mention count | ApeWisdom | 90 days | z > 3 |
| GDELT mention volume | GDELT | 90 days | z > 3 |
| Google Trends search index | pytrends | 90 days | z > 2.5 |

## Baseline maintenance

`tier3_baselines` table holds incremental statistics per `(ticker, metric, window_days)`:
- `mean`, `stdev`
- `computed_at` timestamp

The universe scan job updates baselines on each run using a rolling window — old observations are dropped, new ones added. This is implemented as a recompute (cheap with 60 observations) rather than a true incremental algorithm.

## Z-score calculation

For each ticker × metric on each scan:

```
observed = current value of metric
mean, stdev = lookup from tier3_baselines
z = (observed - mean) / stdev   if stdev > 0 else 0
```

Edge cases:
- New tickers with < window_days of history: skip until baseline is established
- Zero-variance windows (illiquid names): skip
- Earnings days produce predictable price/volume spikes — these are not "anomalies" in the surprise sense. Earnings dates are tagged in `events` and the anomaly scanner suppresses price/volume z-score firing within ±1 day of an earnings event

## Promotion logic

A ticker is promoted from Tier 3 → Tier 2 when in a single scan it accumulates ≥2 distinct anomaly types from the set `{price_anomaly_up, price_anomaly_down, volume_anomaly, news_spike, filing_8k}`.

Promotion writes:
- `ticker_tiers (user_id, account_id, ticker, tier='watchlist', promoted_reason='<reason string>', expires_at=now()+30d)`
- An `anomaly_scans` row with `promoted_to_tier_2 = true`
- Schedules a Tier 2 thesis generation (synchronous, Sonnet 4.6, no Batch — user should see it within minutes)

## Threshold tuning

Initial thresholds are guesses. Real production data is required to tune. The tuning process:

1. Run scanner for 2-4 weeks at initial thresholds, log all anomaly firings
2. Review anomalies vs subsequent material events: was the anomaly predictive?
3. Adjust thresholds:
   - Too many false positives → raise threshold (e.g., z>3 → z>3.5)
   - Too many false negatives (real events missed) → lower threshold or add signal
4. Document threshold changes in `FAILURES.md` if they were prompted by a missed event

The script `scripts/tune_anomaly_thresholds.py` produces a precision/recall report against logged events.

## Why z-score, not absolute thresholds

Stocks have wildly different volatility profiles. A 5% move on KO is a 4σ event; on DEME it's typical. Per-ticker z-scoring normalizes for this. Absolute thresholds would either over-fire on volatile names or miss meaningful moves on quiet names.

## Phase 2: same architecture, more signals

Social mention-volume signals plug into the same baseline maintenance, z-score computation, and promotion logic. The only changes are the source data and the per-signal threshold. See [ADR 007](../ADRs/007-anomaly-trigger-content-fetch.md) for the content-fetch trigger pattern.
