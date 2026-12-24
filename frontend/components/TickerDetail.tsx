import Link from "next/link";
import { RecommendationBadge } from "./RecommendationBadge";
import { Help, STOCK_RATING_HELP, ThesisDisclaimer } from "./Explainers";

type FactorScore = {
  computed_at: string;
  model_version: string | null;
  value_score: number | null;
  quality_score: number | null;
  growth_score: number | null;
  momentum_score: number | null;
  sentiment_score: number | null;
  technical_score: number | null;
  composite_score: number | null;
  composite_zscore: number | null;
  recommendation: string | null;
  confidence: number | null;
  raw_features: Record<string, number | null | Record<string, number | null>> | null;
};

type TickerInfo = {
  ticker: string;
  name: string | null;
  sector: string | null;
  industry: string | null;
  market_cap_bucket: string | null;
  market_cap_value: number | null;
  is_etf: boolean;
  theme_weights: Record<string, number> | null;
};

type Position = {
  id: string;
  account_id: string;
  shares: number;
  cost_basis: number | null;
  realized_gain: number | null;
  target_weight_pct: number | null;
  acquired_at: string | null;
} | null;

type PeerStats = Record<string, { median: number; n: number }>;

type Detail = {
  ticker: string;
  info: TickerInfo;
  latest_score: FactorScore | null;
  latest_fundamentals: { fiscal_period: string; fiscal_year: number; reported_at: string; data: Record<string, any>; source: string } | null;
  peer_stats?: PeerStats;
  prices: { date: string; close: number }[];
  latest_close: number | null;
  returns_pct: { "1d": number | null; "5d": number | null; "1m": number | null; "6m": number | null; "12m": number | null };
  position: Position;
};

type Thesis = {
  ticker: string;
  headline: string | null;
  narrative: string | null;
  generated_at: string | null;
} | null;

function fmtUsd(x: number | null | undefined, digits = 2) {
  if (x == null) return "—";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(x);
}

function fmtPct(x: number | null | undefined, digits = 2) {
  if (x == null) return "—";
  return `${x >= 0 ? "+" : ""}${x.toFixed(digits)}%`;
}

function pctColor(x: number | null | undefined): string {
  if (x == null) return "text-text-muted";
  return x > 0 ? "text-accent-green" : x < 0 ? "text-accent-red" : "text-text";
}

function fmtMcap(value: number | null): string {
  if (value == null) return "—";
  if (value >= 1e12) return `$${(value / 1e12).toFixed(2)}T`;
  if (value >= 1e9) return `$${(value / 1e9).toFixed(2)}B`;
  if (value >= 1e6) return `$${(value / 1e6).toFixed(2)}M`;
  return `$${value.toLocaleString()}`;
}

function FactorRow({
  group,
  subfactorKeys,
  value,
  rawFeatures,
  peerStats,
}: {
  group: GroupKey;
  subfactorKeys: string[];
  value: number | null;
  rawFeatures: Record<string, number | null>;
  peerStats: PeerStats;
}) {
  const meta = GROUP_META[group];
  const v = value == null ? null : Math.max(-3, Math.min(3, Number(value)));
  const pct = v == null ? 0 : (Math.abs(v) / 3) * 50;
  const color = v == null ? "bg-bg-subtle" : v > 0 ? "bg-accent-green" : v < 0 ? "bg-accent-red" : "bg-text-muted";
  const subfactors = subfactorKeys.map((k) => [k, SUBFACTOR_META[k]] as const).filter(([, m]) => m);
  return (
    <details className="group border-b border-white/5 last:border-b-0">
      <summary className="flex cursor-pointer list-none items-center gap-3 py-2 hover:bg-white/[0.02] [&::-webkit-details-marker]:hidden">
        <span className="w-2 text-text-muted transition-transform group-open:rotate-90">›</span>
        <div className="w-20 text-xs uppercase text-text-muted">{meta.label}</div>
        <div className="relative h-2 flex-1 rounded bg-bg-subtle">
          <div className="absolute left-1/2 top-0 h-2 w-px bg-white/30" />
          {v != null && (
            <div
              className={`absolute top-0 h-2 ${color}`}
              style={{
                left: v >= 0 ? "50%" : `${50 - pct}%`,
                width: `${pct}%`,
              }}
            />
          )}
        </div>
        <div className="w-12 text-right font-mono text-xs">{v == null ? "—" : v.toFixed(2)}</div>
      </summary>
      <div className="ml-5 mt-1 rounded border-l border-white/10 bg-bg-subtle/30 px-3 py-2">
        <p className="mb-2 text-[11px] leading-relaxed text-text-muted">{meta.desc}</p>
        <p className="mb-3 text-[10px] text-text-muted/70">
          Each row shows this ticker&apos;s raw value vs the median across {meta.label.toLowerCase()} peers in the same
          sector. Beats-peers (taking metric direction into account) is green, lags-peers is red. The group z averages
          how far better/worse each subfactor is than its sector cohort.
        </p>
        <div className="space-y-2">
          {subfactors.map(([sfKey, m]) => {
            const raw = rawFeatures?.[sfKey];
            const peer = peerStats[sfKey];
            const median = peer?.median;
            const rawNum = raw == null ? null : Number(raw);
            // Beat = better than peer median, accounting for direction
            let tone: "green" | "red" | "muted" = "muted";
            if (rawNum != null && median != null) {
              const beats = m.lowerBetter ? rawNum < median : rawNum > median;
              tone = beats ? "green" : "red";
            }
            const valueClass = tone === "green" ? "text-accent-green" : tone === "red" ? "text-accent-red" : "text-text";
            return (
              <div key={sfKey} className="grid grid-cols-[1fr_auto] gap-x-3 border-b border-white/5 pb-2 last:border-b-0 last:pb-0">
                <div>
                  <div className="text-xs">{m.label}</div>
                  <div className="mt-0.5 text-[10px] leading-snug text-text-muted">{m.desc}</div>
                </div>
                <div className="self-start text-right">
                  <div className={`font-mono text-xs ${valueClass}`}>
                    {rawNum == null ? "—" : m.fmt(rawNum)}
                  </div>
                  <div className="font-mono text-[10px] text-text-muted">
                    {median == null
                      ? "no peer data"
                      : `sector ${m.fmt(median)} · n=${peer!.n}`}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </details>
  );
}

type GroupKey =
  | "value"
  | "quality"
  | "growth"
  | "momentum"
  | "sentiment"
  | "technical"
  | "yield"
  | "liquidity"
  | "performance"
  | "risk";

const SUBFACTOR_META: Record<
  string,
  { label: string; group: GroupKey; fmt: (x: number) => string; lowerBetter?: boolean; desc: string }
> = {
  pe_ttm: { label: "P/E (TTM)", group: "value", fmt: (x) => x.toFixed(2), lowerBetter: true, desc: "Price ÷ trailing 12-month earnings. Lower = cheaper per dollar of profit." },
  ps_ttm: { label: "P/S (TTM)", group: "value", fmt: (x) => x.toFixed(2), lowerBetter: true, desc: "Price ÷ trailing 12-month sales. Lower = cheaper per dollar of revenue." },
  pb: { label: "P/B", group: "value", fmt: (x) => x.toFixed(2), lowerBetter: true, desc: "Price ÷ book value (net assets) per share. Lower = trading closer to liquidation value." },
  ev_ebitda: { label: "EV/EBITDA", group: "value", fmt: (x) => x.toFixed(2), lowerBetter: true, desc: "Enterprise value ÷ operating cash earnings. Capital-structure-neutral cousin of P/E." },
  fcf_yield: { label: "FCF yield", group: "value", fmt: (x) => `${(x * 100).toFixed(2)}%`, desc: "Free cash flow ÷ market cap. The cash-generation analog of an earnings yield." },

  roe: { label: "ROE", group: "quality", fmt: (x) => `${(x * 100).toFixed(2)}%`, desc: "Return on equity — net income ÷ shareholder equity. How well capital is being put to work." },
  roa: { label: "ROA", group: "quality", fmt: (x) => `${(x * 100).toFixed(2)}%`, desc: "Return on assets — net income ÷ total assets. Less sensitive to leverage than ROE." },
  gross_margin: { label: "Gross margin", group: "quality", fmt: (x) => `${(x * 100).toFixed(1)}%`, desc: "Gross profit ÷ revenue. Pricing power and cost efficiency before overhead." },
  gross_margin_trend_3yr: { label: "Gross margin trend (3y)", group: "quality", fmt: (x) => `${(x * 100).toFixed(2)}pp`, desc: "Percentage-point change in gross margin over 3 years. Expanding margins = strengthening business." },
  debt_to_equity: { label: "Debt / Equity", group: "quality", fmt: (x) => x.toFixed(2), lowerBetter: true, desc: "Total debt ÷ shareholder equity. Lower = less financial risk if business turns down." },
  interest_coverage: { label: "Interest coverage", group: "quality", fmt: (x) => x.toFixed(2), desc: "Operating income ÷ interest expense. How many times over the company can cover interest payments." },

  revenue_growth_ttm: { label: "Revenue growth (TTM)", group: "growth", fmt: (x) => `${(x * 100).toFixed(1)}%`, desc: "Year-over-year revenue growth over the trailing twelve months." },
  revenue_cagr_3yr: { label: "Revenue CAGR (3y)", group: "growth", fmt: (x) => `${(x * 100).toFixed(1)}%`, desc: "Compound annual revenue growth over the last 3 years. Smooths out one-off years." },
  eps_growth_ttm: { label: "EPS growth (TTM)", group: "growth", fmt: (x) => `${(x * 100).toFixed(1)}%`, desc: "Year-over-year earnings-per-share growth over the trailing twelve months." },
  fcf_growth_ttm: { label: "FCF growth (TTM)", group: "growth", fmt: (x) => `${(x * 100).toFixed(1)}%`, desc: "Year-over-year free cash flow growth — often a cleaner growth signal than reported EPS." },

  return_12_1: { label: "12-1mo return", group: "momentum", fmt: (x) => `${(x * 100).toFixed(1)}%`, desc: "Price return over the last 12 months, excluding the most recent month (avoids short-term mean-reversion noise)." },
  price_vs_200ma: { label: "Price vs 200-day MA", group: "momentum", fmt: (x) => `${(x * 100).toFixed(1)}%`, desc: "How far above (or below) the 200-day moving average the stock trades. Positive = uptrend." },
  return_6m: { label: "6m return", group: "momentum", fmt: (x) => `${(x * 100).toFixed(1)}%`, desc: "Total price return over the past 6 months." },

  analyst_eps_revision_90d: { label: "Analyst EPS revisions (90d)", group: "sentiment", fmt: (x) => `${x >= 0 ? "+" : ""}${(x * 100).toFixed(1)}%`, desc: "Net change in consensus EPS estimates over 90 days. Upward revisions = analysts getting more bullish." },
  pt_change_90d: { label: "Price target change (90d)", group: "sentiment", fmt: (x) => `${x >= 0 ? "+" : ""}${(x * 100).toFixed(1)}%`, desc: "Change in the average analyst price target over 90 days." },
  short_interest_trend: { label: "Short interest trend", group: "sentiment", fmt: (x) => `${x >= 0 ? "+" : ""}${(x * 100).toFixed(1)}%`, lowerBetter: true, desc: "Change in shares sold short. Rising short interest = more bears taking a position against the name." },

  rsi_14: { label: "RSI (14d)", group: "technical", fmt: (x) => x.toFixed(1), desc: "Relative Strength Index over 14 days. Above 70 is conventionally overbought, below 30 oversold." },
  distance_52w_high: { label: "From 52w high", group: "technical", fmt: (x) => `${(x * 100).toFixed(1)}%`, desc: "How far below the 52-week high the stock trades. Closer to 0 = nearer the high (often bullish)." },
  distance_52w_low: { label: "From 52w low", group: "technical", fmt: (x) => `${(x * 100).toFixed(1)}%`, desc: "How far above the 52-week low the stock trades. Higher = stronger recovery from recent bottom." },
  bollinger_position: { label: "Bollinger position", group: "technical", fmt: (x) => x.toFixed(2), desc: "Where price sits inside its Bollinger Bands. 0 = lower band, 1 = upper band; near edges suggests range extremes." },

  // ETF subfactors
  dividend_yield: { label: "Yield", group: "yield", fmt: (x) => `${(x * 100).toFixed(2)}%`, desc: "Trailing 12-month distribution yield. Income paid out to holders as a % of NAV." },
  aum: { label: "AUM", group: "liquidity", fmt: (x) => x >= 1e12 ? `$${(x / 1e12).toFixed(2)}T` : x >= 1e9 ? `$${(x / 1e9).toFixed(2)}B` : `$${(x / 1e6).toFixed(1)}M`, desc: "Assets under management. Bigger funds tend to have tighter spreads, lower closure risk, and more stable tracking." },
  avg_dollar_volume: { label: "Avg $ volume", group: "liquidity", fmt: (x) => x >= 1e9 ? `$${(x / 1e9).toFixed(2)}B` : x >= 1e6 ? `$${(x / 1e6).toFixed(1)}M` : `$${x.toFixed(0)}`, desc: "Average daily dollar volume traded. Higher = easier to enter/exit without moving the price." },
  three_year_avg_return: { label: "3-yr avg return", group: "performance", fmt: (x) => `${(x * 100).toFixed(1)}%`, desc: "Annualized total return over the past 3 years. The long-term track record." },
  volatility_1y: { label: "Volatility (1y)", group: "risk", fmt: (x) => `${(x * 100).toFixed(1)}%`, lowerBetter: true, desc: "Annualized standard deviation of daily returns over the past year. Lower = smoother ride." },
  max_drawdown_1y: { label: "Max drawdown (1y)", group: "risk", fmt: (x) => `${(x * 100).toFixed(1)}%`, lowerBetter: true, desc: "Worst peak-to-trough decline over the past year. A −20% reading means the fund fell 20% from its high before recovering." },
};

const GROUP_META: Record<GroupKey, { label: string; desc: string }> = {
  value: { label: "Value", desc: "How cheap the stock is — earnings, sales, book, and cash-flow multiples vs sector peers." },
  quality: { label: "Quality", desc: "Profitability and balance-sheet strength — return on capital, margins, leverage." },
  growth: { label: "Growth", desc: "Trajectory of revenue, earnings, and free cash flow over recent periods." },
  momentum: { label: "Momentum", desc: "Price trend — has the stock been outperforming over 6–12 months?" },
  sentiment: { label: "Sentiment", desc: "Forward-looking signals from analyst estimates, price targets, and short positioning." },
  technical: { label: "Technical", desc: "Where the stock sits within its recent trading range and short-term oscillators." },
  yield: { label: "Yield", desc: "Income generated for holders as a percentage of NAV." },
  liquidity: { label: "Liquidity", desc: "How easy is the fund to trade — total assets and daily dollar volume." },
  performance: { label: "Performance", desc: "Total return vs the rest of the ETF cohort over multiple horizons." },
  risk: { label: "Risk", desc: "Volatility and worst-case drawdown over the past year." },
};

const STOCK_GROUPS: Array<{ group: GroupKey; subfactors: string[]; scoreKey: keyof FactorScore }> = [
  { group: "value", scoreKey: "value_score", subfactors: ["pe_ttm", "ps_ttm", "pb", "ev_ebitda", "fcf_yield"] },
  { group: "quality", scoreKey: "quality_score", subfactors: ["roe", "roa", "gross_margin", "gross_margin_trend_3yr", "debt_to_equity", "interest_coverage"] },
  { group: "growth", scoreKey: "growth_score", subfactors: ["revenue_growth_ttm", "revenue_cagr_3yr", "eps_growth_ttm", "fcf_growth_ttm"] },
  { group: "momentum", scoreKey: "momentum_score", subfactors: ["return_12_1", "price_vs_200ma", "return_6m"] },
  { group: "sentiment", scoreKey: "sentiment_score", subfactors: ["analyst_eps_revision_90d", "pt_change_90d", "short_interest_trend"] },
  { group: "technical", scoreKey: "technical_score", subfactors: ["rsi_14", "distance_52w_high", "distance_52w_low", "bollinger_position"] },
];

const ETF_GROUPS: Array<{ group: GroupKey; subfactors: string[] }> = [
  { group: "yield", subfactors: ["dividend_yield"] },
  { group: "liquidity", subfactors: ["aum", "avg_dollar_volume"] },
  { group: "performance", subfactors: ["three_year_avg_return", "return_12_1"] },
  { group: "risk", subfactors: ["volatility_1y", "max_drawdown_1y"] },
];


type BucketBand = { label: string; min: number; max: number; tone: "green" | "red" | "muted" | "blue" };

const NON_HELD_BANDS: BucketBand[] = [
  { label: "AVOID", min: -3, max: -0.25, tone: "red" },
  { label: "HOLD", min: -0.25, max: 0.75, tone: "muted" },
  { label: "BUY", min: 0.75, max: 1.5, tone: "green" },
  { label: "STRONG BUY", min: 1.5, max: 3, tone: "green" },
];

const HELD_BANDS: BucketBand[] = [
  { label: "STRONG SELL", min: -3, max: -1.5, tone: "red" },
  { label: "SELL", min: -1.5, max: -0.75, tone: "red" },
  { label: "TRIM", min: -0.75, max: -0.25, tone: "red" },
  { label: "HOLD", min: -0.25, max: 0.75, tone: "muted" },
  { label: "BUY", min: 0.75, max: 1.5, tone: "green" },
  { label: "STRONG BUY", min: 1.5, max: 3, tone: "green" },
];

function toneToBg(tone: BucketBand["tone"]): string {
  if (tone === "green") return "bg-accent-green/20";
  if (tone === "red") return "bg-accent-red/20";
  if (tone === "blue") return "bg-accent-blue/20";
  return "bg-white/5";
}

function RecommendationScale({ z, held }: { z: number | null; held: boolean }) {
  const bands = held ? HELD_BANDS : NON_HELD_BANDS;
  const SPAN_MIN = -3;
  const SPAN_MAX = 3;
  const span = SPAN_MAX - SPAN_MIN;
  const clampedZ = z == null ? null : Math.max(SPAN_MIN, Math.min(SPAN_MAX, z));
  const markerLeft = clampedZ == null ? null : ((clampedZ - SPAN_MIN) / span) * 100;
  return (
    <div>
      <div className="relative h-6 w-full overflow-hidden rounded border border-white/10">
        {bands.map((b) => {
          const left = ((b.min - SPAN_MIN) / span) * 100;
          const width = ((b.max - b.min) / span) * 100;
          return (
            <div
              key={b.label}
              className={`absolute top-0 flex h-full items-center justify-center text-[9px] uppercase tracking-wide text-text-muted ${toneToBg(b.tone)}`}
              style={{ left: `${left}%`, width: `${width}%` }}
            >
              <span className="truncate px-1">{b.label}</span>
            </div>
          );
        })}
        {markerLeft != null && (
          <div
            className="absolute top-0 h-full w-px bg-white shadow-[0_0_4px_rgba(255,255,255,0.7)]"
            style={{ left: `${markerLeft}%` }}
          />
        )}
      </div>
      <div className="mt-1 flex justify-between font-mono text-[9px] text-text-muted">
        <span>−3</span>
        <span>−1.5</span>
        <span>−0.75</span>
        <span>−0.25</span>
        <span>0.75</span>
        <span>1.5</span>
        <span>3</span>
      </div>
    </div>
  );
}

type FundField = { key: string; label: string; fmt?: (x: number) => string };

const FUND_FIELDS: FundField[] = [
  { key: "pe_ttm", label: "P/E (TTM)" },
  { key: "ps_ttm", label: "P/S (TTM)" },
  { key: "pb", label: "P/B" },
  { key: "ev_ebitda", label: "EV/EBITDA" },
  { key: "fcf_yield", label: "FCF yield", fmt: (x) => `${(x * 100).toFixed(2)}%` },
  { key: "roe", label: "ROE", fmt: (x) => `${(x * 100).toFixed(2)}%` },
  { key: "roa", label: "ROA", fmt: (x) => `${(x * 100).toFixed(2)}%` },
  { key: "gross_margin", label: "Gross margin", fmt: (x) => `${(x * 100).toFixed(1)}%` },
  { key: "debt_to_equity", label: "Debt / Equity" },
  { key: "revenue_growth", label: "Rev growth (TTM)", fmt: (x) => `${(x * 100).toFixed(1)}%` },
  { key: "earnings_growth", label: "EPS growth (TTM)", fmt: (x) => `${(x * 100).toFixed(1)}%` },
];

const fmtAUM = (x: number) => {
  if (x >= 1e9) return `$${(x / 1e9).toFixed(2)}B`;
  if (x >= 1e6) return `$${(x / 1e6).toFixed(1)}M`;
  return `$${x.toFixed(0)}`;
};

const ETF_FUND_FIELDS: FundField[] = [
  { key: "category", label: "Category" },
  { key: "fund_family", label: "Fund family" },
  { key: "total_assets", label: "AUM", fmt: fmtAUM },
  { key: "yield", label: "Distribution yield", fmt: (x) => `${(x * 100).toFixed(2)}%` },
  { key: "expense_ratio", label: "Expense ratio", fmt: (x) => `${(x * 100).toFixed(2)}%` },
  { key: "three_year_avg_return", label: "3y avg return", fmt: (x) => `${(x * 100).toFixed(2)}%` },
  { key: "five_year_avg_return", label: "5y avg return", fmt: (x) => `${(x * 100).toFixed(2)}%` },
  { key: "ytd_return", label: "YTD return", fmt: (x) => `${(x * 100).toFixed(2)}%` },
  { key: "beta_3y", label: "Beta (3y)" },
  { key: "avg_dollar_volume", label: "Avg daily $ vol", fmt: fmtAUM },
];

export function TickerDetail({ detail, thesis }: { detail: Detail; thesis: Thesis }) {
  const { info, latest_score, latest_fundamentals, latest_close, returns_pct, position } = detail;
  const peerStats: PeerStats = detail.peer_stats ?? {};
  // FCF yield is not stored; derive it the same way the value factor does.
  const stored = latest_fundamentals?.data ?? {};
  const fund =
    stored.fcf != null && stored.market_cap
      ? { ...stored, fcf_yield: Number(stored.fcf) / Number(stored.market_cap) }
      : stored;

  const returnDollars =
    position && position.cost_basis != null && latest_close != null
      ? (latest_close - position.cost_basis) * position.shares
      : null;
  const returnPct =
    position && position.cost_basis != null && latest_close != null && position.cost_basis > 0
      ? ((latest_close - position.cost_basis) / position.cost_basis) * 100
      : null;
  const marketValue = position && latest_close != null ? position.shares * latest_close : null;

  return (
    <div className="space-y-6">
      <div>
        <div className="flex flex-wrap items-baseline gap-3">
          <h1 className="font-mono text-2xl font-semibold">{info.ticker}</h1>
          {info.is_etf && (
            <span className="rounded bg-white/5 px-1.5 text-[10px] uppercase text-text-muted">ETF</span>
          )}
          <span className="text-sm text-text-muted">{info.name ?? "—"}</span>
        </div>
        <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-text-muted">
          {info.sector && <span>{info.sector}</span>}
          {info.industry && <span>· {info.industry}</span>}
          {info.market_cap_value != null && <span>· mcap {fmtMcap(info.market_cap_value)}</span>}
          {info.market_cap_bucket && (
            <span className="rounded bg-white/5 px-1.5 uppercase">{info.market_cap_bucket}</span>
          )}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-6">
        <div className="rounded border border-white/10 bg-bg-card p-3">
          <div className="text-[10px] uppercase text-text-muted">Last close</div>
          <div className="mt-1 font-mono text-lg">{fmtUsd(latest_close)}</div>
        </div>
        {(["1d", "5d", "1m", "6m", "12m"] as const).map((k) => (
          <div key={k} className="rounded border border-white/10 bg-bg-card p-3">
            <div className="text-[10px] uppercase text-text-muted">{k} return</div>
            <div className={`mt-1 font-mono text-lg ${pctColor(returns_pct[k])}`}>
              {fmtPct(returns_pct[k])}
            </div>
          </div>
        ))}
      </div>

      {position && (
        <div className="rounded border border-white/10 bg-bg-card p-4">
          <div className="mb-2 text-xs font-semibold uppercase text-text-muted">Your position</div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5 text-sm">
            <div>
              <div className="text-[10px] uppercase text-text-muted">Shares</div>
              <div className="font-mono">{Number(position.shares).toLocaleString()}</div>
            </div>
            <div>
              <div className="text-[10px] uppercase text-text-muted">Cost basis</div>
              <div className="font-mono">{fmtUsd(position.cost_basis)}</div>
            </div>
            <div>
              <div className="text-[10px] uppercase text-text-muted">Market value</div>
              <div className="font-mono">{fmtUsd(marketValue)}</div>
            </div>
            <div>
              <div className="text-[10px] uppercase text-text-muted">Return</div>
              <div className={`font-mono ${pctColor(returnDollars)}`}>
                {returnDollars == null
                  ? "—"
                  : `${returnDollars >= 0 ? "+" : "−"}$${Math.abs(returnDollars).toLocaleString("en-US", {
                      minimumFractionDigits: 2,
                      maximumFractionDigits: 2,
                    })} (${fmtPct(returnPct, 1)})`}
              </div>
            </div>
            <div>
              <div className="text-[10px] uppercase text-text-muted">Target weight</div>
              <div className="font-mono">
                {position.target_weight_pct == null ? "—" : `${Number(position.target_weight_pct).toFixed(1)}%`}
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded border border-white/10 bg-bg-card p-4">
          <div className="mb-3 flex items-center justify-between">
            <div className="text-xs font-semibold uppercase text-text-muted">Factor scores</div>
            {latest_score?.recommendation && (
              <span className="flex items-center gap-2 text-xs text-text-muted">
                Stock rating
                <RecommendationBadge value={latest_score.recommendation} shareDelta={null} />
              </span>
            )}
          </div>
          {latest_score ? (
            <>
              <Help text={STOCK_RATING_HELP} />
              <div className="mb-3 flex items-baseline gap-2">
                <div className="text-[10px] uppercase text-text-muted">Composite z</div>
                <div className={`font-mono text-2xl ${pctColor(Number(latest_score.composite_zscore))}`}>
                  {latest_score.composite_zscore == null ? "—" : Number(latest_score.composite_zscore).toFixed(2)}
                </div>
                {latest_score.confidence != null && (
                  <div className="ml-auto text-xs text-text-muted">
                    confidence {Number(latest_score.confidence).toFixed(2)}
                  </div>
                )}
              </div>
              <div className="mb-4">
                <RecommendationScale
                  z={latest_score.composite_zscore == null ? null : Number(latest_score.composite_zscore)}
                  held={position != null}
                />
                <div className="mt-1 text-[10px] text-text-muted">
                  {position
                    ? "Held-position thresholds — TRIM/ADD also depend on drift vs target weight."
                    : "Unheld-position thresholds."}
                </div>
              </div>
              <div className="mb-2 text-[10px] text-text-muted">Click a factor to see its inputs.</div>
              {info.is_etf
                ? ETF_GROUPS.map(({ group, subfactors }) => {
                    const etfGroups = (latest_score.raw_features?.["_etf_groups"] as Record<string, number | null>) ?? {};
                    const groupVal = etfGroups[group];
                    return (
                      <FactorRow
                        key={group}
                        group={group}
                        subfactorKeys={subfactors}
                        value={groupVal == null ? null : Number(groupVal)}
                        rawFeatures={(latest_score.raw_features ?? {}) as Record<string, number | null>}
                        peerStats={peerStats}
                      />
                    );
                  })
                : STOCK_GROUPS.map(({ group, scoreKey, subfactors }) => (
                    <FactorRow
                      key={group}
                      group={group}
                      subfactorKeys={subfactors}
                      value={latest_score[scoreKey] == null ? null : Number(latest_score[scoreKey])}
                      rawFeatures={(latest_score.raw_features ?? {}) as Record<string, number | null>}
                      peerStats={peerStats}
                    />
                  ))}
              <div className="mt-3 text-[10px] text-text-muted">
                {latest_score.model_version ?? ""} · scored{" "}
                {new Date(latest_score.computed_at).toLocaleString()}
              </div>
            </>
          ) : (
            <p className="text-sm text-text-muted">No factor score yet.</p>
          )}
        </div>

        <div className="rounded border border-white/10 bg-bg-card p-4">
          <div className="mb-3 text-xs font-semibold uppercase text-text-muted">
            {info.is_etf ? "Fund profile" : "Fundamentals"}
          </div>
          {latest_fundamentals ? (
            <>
              <div className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
                {(info.is_etf ? ETF_FUND_FIELDS : FUND_FIELDS).map(({ key, label, fmt }) => {
                  const raw = fund[key];
                  const val =
                    raw == null || raw === ""
                      ? "—"
                      : fmt && typeof raw === "number"
                        ? fmt(raw)
                        : typeof raw === "number"
                          ? raw.toFixed(2)
                          : String(raw);
                  return (
                    <div key={key} className="flex justify-between border-b border-white/5 py-1">
                      <span className="text-text-muted">{label}</span>
                      <span className="font-mono">{val}</span>
                    </div>
                  );
                })}
              </div>
              <div className="mt-3 text-[10px] text-text-muted">
                {latest_fundamentals.fiscal_period} {latest_fundamentals.fiscal_year} ·{" "}
                {latest_fundamentals.source} ·{" "}
                {new Date(latest_fundamentals.reported_at).toLocaleDateString()}
              </div>
            </>
          ) : (
            <p className="text-sm text-text-muted">No fundamentals on file.</p>
          )}
        </div>
      </div>

      <div className="rounded border border-white/10 bg-bg-card p-4">
        <div className="mb-2 flex items-center justify-between">
          <div className="text-xs font-semibold uppercase text-text-muted">Thesis</div>
          <Link href={`/thesis/${info.ticker}`} className="text-xs text-text-muted hover:text-accent-blue">
            history →
          </Link>
        </div>
        {thesis?.headline ? (
          <div className="space-y-2 text-sm leading-relaxed">
            <p className="font-medium">{thesis.headline}</p>
            <p className="whitespace-pre-wrap">{thesis.narrative}</p>
            <ThesisDisclaimer />
          </div>
        ) : (
          <p className="text-sm text-text-muted">No current thesis.</p>
        )}
        {thesis?.generated_at && (
          <div className="mt-3 text-[10px] text-text-muted">
            generated {new Date(thesis.generated_at).toLocaleString()}
          </div>
        )}
      </div>
    </div>
  );
}
