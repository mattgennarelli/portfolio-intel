# Factor methodology

> **Design notes.** Parts describe planned work that is not built. The [README](../README.md) says what is.

How the factor engine works in detail. For decision rationale, see [ADR 002](../ADRs/002-factor-engine-hand-tuned-v0-ml-v1.md).

## Factor groups

Six groups, each composed of multiple sub-factors. Sub-factor scores are combined into group z-scores, group z-scores are combined into a composite z-score, and the composite drives the recommendation bucket.

### Value
| Sub-factor | Direction | Source |
|---|---|---|
| P/E (TTM) | Lower is better | yfinance / FMP |
| P/S (TTM) | Lower is better | yfinance / FMP |
| P/B | Lower is better | yfinance / FMP |
| EV/EBITDA | Lower is better | yfinance / FMP |
| FCF yield (FCF / market cap) | Higher is better | computed |

### Quality
| Sub-factor | Direction | Source |
|---|---|---|
| ROE (TTM) | Higher is better | yfinance / FMP |
| ROA (TTM) | Higher is better | yfinance / FMP |
| Gross margin (TTM) | Higher is better | yfinance / FMP |
| Gross margin trend (3yr slope) | Higher is better | computed |
| Debt / Equity | Lower is better | yfinance / FMP |
| Interest coverage | Higher is better | computed |

### Growth
| Sub-factor | Direction | Source |
|---|---|---|
| Revenue growth (TTM y/y) | Higher is better | yfinance / FMP |
| Revenue growth (3yr CAGR) | Higher is better | computed |
| EPS growth (TTM y/y) | Higher is better | yfinance / FMP |
| FCF growth (TTM y/y) | Higher is better | computed |

### Momentum
| Sub-factor | Direction | Source |
|---|---|---|
| 12-1 month return (excludes most recent month per Jegadeesh-Titman) | Higher is better | computed from prices |
| Price vs 200-day MA | Higher is better | computed |
| 6-month return | Higher is better | computed |

### Sentiment
| Sub-factor | Direction | Source |
|---|---|---|
| Analyst FY1 EPS revision (90d) | Higher is better | Finnhub |
| Price target consensus change (90d) | Higher is better | Finnhub |
| Short interest trend (3-month change) | Lower is better | Finnhub |

### Technical
| Sub-factor | Direction | Source |
|---|---|---|
| RSI(14) | Mean-revert: extreme high or low → negative | computed |
| Distance from 52w high (%) | Smaller distance → positive | computed |
| Distance from 52w low (%) | Larger distance → positive | computed |
| Bollinger band position | Mean-revert | computed |

## Normalization pipeline

For each sub-factor, on the cross-section of the universe at a given date:

1. **Winsorize** at 1st and 99th percentiles within sector (caps extreme outliers without removing them)
2. **Z-score** within sector (mean 0, std 1 per sector — accounts for the fact that sector medians differ structurally; a P/E of 30 is expensive for a bank but normal for a software company). Sectors with fewer than 20 stocks are pooled into one group (`MIN_SECTOR_SIZE`)
3. **Sign-flip** factors where lower is better (P/E, P/S, etc.) so that higher z-score always means "more attractive"

Group score = mean of sub-factor z-scores within the group (handles missing data by averaging available signals).

Composite score = `Σ (group_weight × group_zscore)` where weights live in `factor_weight_versions.weights`.

## v0 hand-tuned weights

Initial weights from `v0_handtuned_2026_05`:

```json
{
  "value": 0.20,
  "quality": 0.20,
  "growth": 0.15,
  "momentum": 0.20,
  "sentiment": 0.15,
  "technical": 0.10
}
```

Rationale:
- Value and quality lead: classical factor literature shows persistent anomalies for both
- Momentum at 0.20: Jegadeesh-Titman 12-1 momentum is one of the most robust empirical findings in equity markets
- Growth weighted lower than value/quality intentionally — high-growth names tend to have priced-in expectations that punish misses
- Sentiment weighted moderately — analyst revisions are a documented leading signal but noisy
- Technical weighted lowest — works best as a confirmation, not a primary signal

These will be tuned during shadow mode validation. See `FAILURES.md` for tuning history once that runs.

## Recommendation bucket assignment

See [recommendation-bucketing.md](./recommendation-bucketing.md).

## Phase 2 ML replacement

XGBoost classifier on the same sub-factor features (no need to re-engineer features), labels = subsequent forward returns vs sector bucketed into recommendation classes, walk-forward validation. SHAP attributions per prediction feed into the LLM synthesis prompt as additional context. The new version writes to `factor_weight_versions` with `version_name='v1_xgb_<date>'`, runs in parallel via shadow mode for at least 4 weeks, and only flips `is_active` after demonstrated alpha vs v0.
