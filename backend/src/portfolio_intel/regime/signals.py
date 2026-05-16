"""Deterministic regime classification from broad-market + sector ETF prices.

Three primary signals:

  - broad_trend:    SPY 200d momentum + 50d momentum sign agreement → up / neutral / down
  - vol_regime:     trailing 30d realized vol vs trailing 252d realized vol → low / normal / high
  - sector_momentum: per-sector 90d return ranked across sectors → top / mid / bottom

Composite regime label:
  - risk_on    : broad up + vol not-high
  - neutral    : everything else not matching the other two
  - defensive  : broad down OR vol high

The point of bucketing is stability — downstream layers (composition framework,
action triggers) should not whipsaw on a single close-to-close move. Buckets only
flip on multi-day persistent shifts.

Defaults: when we don't have enough history to compute a signal, fall back to
``neutral`` for the regime and an empty sector ranking. This guarantees the
composition layer always has something to plan against.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from ..constants import SECTOR_ETF_MAP


BROAD_MARKET_TICKER = "SPY"

# Subset of SPDR sector ETFs we use for sector momentum. Mirrors SECTOR_ETF_MAP
# but expressed as an ordered list because we want stable ordering in outputs.
SECTOR_ETFS: tuple[str, ...] = (
    "XLK",   # Information Technology
    "XLF",   # Financials
    "XLV",   # Health Care
    "XLY",   # Consumer Discretionary
    "XLP",   # Consumer Staples
    "XLE",   # Energy
    "XLI",   # Industrials
    "XLB",   # Materials
    "XLU",   # Utilities
    "XLRE",  # Real Estate
    "XLC",   # Communication Services
)

# Window sizes (trading days). Approximations — the price history we pull will
# include weekends/holidays so we ask for calendar days and let the input series
# decide which closes survive.
SHORT_MOMENTUM_DAYS = 50
LONG_MOMENTUM_DAYS = 200
VOL_SHORT_DAYS = 30
VOL_LONG_DAYS = 252
SECTOR_MOMENTUM_DAYS = 90

# Bucketing thresholds (chosen to be deliberately wide so the regime label
# doesn't flicker day-to-day; tune in shadow validation later).
VOL_HIGH_RATIO = 1.30      # 30d realized vol is >30% above 1y realized vol
VOL_LOW_RATIO = 0.75       # 30d realized vol is <75% of 1y realized vol
BROAD_NEUTRAL_BAND = 0.02  # |momentum| within 2% counts as neutral


@dataclass(frozen=True)
class SectorMomentum:
    """Single-sector momentum entry inside a regime snapshot."""

    ticker: str            # e.g. "XLK"
    sector: str            # e.g. "Information Technology"
    return_pct: float | None  # 90d return as a percent (e.g. 4.5 for +4.5%)
    rank: int              # 1-indexed rank within `sectors` (1 = strongest)
    bucket: str            # "top" | "mid" | "bottom"


@dataclass(frozen=True)
class RegimeSnapshot:
    """Frozen, serializable regime view consumed by composition + action layers."""

    as_of: date
    regime: str                          # "risk_on" | "neutral" | "defensive"
    broad_trend: str                     # "up" | "neutral" | "down"
    broad_50d_return_pct: float | None
    broad_200d_return_pct: float | None
    vol_regime: str                      # "low" | "normal" | "high"
    vol_ratio: float | None              # 30d vol / 1y vol
    sectors: tuple[SectorMomentum, ...]  # sorted strongest → weakest, may be empty
    notes: tuple[str, ...] = field(default_factory=tuple)  # human-readable explanation

    def to_dict(self) -> dict[str, Any]:
        return {
            "as_of": self.as_of.isoformat(),
            "regime": self.regime,
            "broad_trend": self.broad_trend,
            "broad_50d_return_pct": self.broad_50d_return_pct,
            "broad_200d_return_pct": self.broad_200d_return_pct,
            "vol_regime": self.vol_regime,
            "vol_ratio": self.vol_ratio,
            "sectors": [
                {
                    "ticker": s.ticker,
                    "sector": s.sector,
                    "return_pct": s.return_pct,
                    "rank": s.rank,
                    "bucket": s.bucket,
                }
                for s in self.sectors
            ],
            "notes": list(self.notes),
        }

    @property
    def sector_buckets(self) -> dict[str, str]:
        """{sector_name: bucket} — convenience for composition layer."""
        return {s.sector: s.bucket for s in self.sectors}


def default_regime_snapshot(as_of: date | None = None) -> RegimeSnapshot:
    """Sensible neutral default when no price data is available.

    The composition framework calls this when the DB has no usable history yet —
    keeps the rest of the system functional.
    """
    return RegimeSnapshot(
        as_of=as_of or date.today(),
        regime="neutral",
        broad_trend="neutral",
        broad_50d_return_pct=None,
        broad_200d_return_pct=None,
        vol_regime="normal",
        vol_ratio=None,
        sectors=(),
        notes=("default regime — insufficient price history",),
    )


def _close_series(history: Any) -> list[tuple[date, float]]:
    """Normalize a yfinance/prices-repo DataFrame to ``[(date, close)]``.

    Accepts the pandas DataFrame returned by ``db.repositories.prices.get_history``.
    Returns an empty list when the frame is empty or has no close column.
    """
    try:
        import pandas as pd  # noqa: F401
    except ImportError:  # pragma: no cover
        return []
    if history is None:
        return []
    if hasattr(history, "empty") and history.empty:
        return []
    if "close" not in getattr(history, "columns", []):
        return []
    out: list[tuple[date, float]] = []
    for idx, row in history.iterrows():
        c = row.get("close")
        if c is None:
            continue
        try:
            cf = float(c)
        except (TypeError, ValueError):
            continue
        if math.isnan(cf) or cf <= 0:
            continue
        d = idx if isinstance(idx, date) else None
        if d is None:
            try:
                d = idx.date()
            except Exception:
                continue
        out.append((d, cf))
    return out


def _trailing_return_pct(series: list[tuple[date, float]], window_days: int) -> float | None:
    """Return percent change from the close ~window_days ago to the most recent close.

    Picks the earliest close on/after ``last_date - window_days`` so we are robust
    to missing days. Returns None when fewer than ~half the window's days are present.
    """
    if len(series) < 2:
        return None
    last_date, last_close = series[-1]
    cutoff = last_date - timedelta(days=window_days)
    base: tuple[date, float] | None = None
    for d, c in series:
        if d >= cutoff:
            base = (d, c)
            break
    if base is None or base[1] <= 0 or base[0] == last_date:
        return None
    # Require at least half the window in actual closes; this guards against
    # tiny histories producing a "return" off a single point.
    closes_in_window = sum(1 for d, _ in series if d >= cutoff)
    if closes_in_window < max(5, window_days // 4):
        return None
    return (last_close - base[1]) / base[1] * 100.0


def _realized_vol(series: list[tuple[date, float]], window_days: int) -> float | None:
    """Annualized realized volatility of daily log returns over the last ``window_days`` calendar days.

    Returns None if too little data. Annualization factor 252 trading days.
    """
    if len(series) < 5:
        return None
    last_date = series[-1][0]
    cutoff = last_date - timedelta(days=window_days)
    closes = [(d, c) for d, c in series if d >= cutoff]
    if len(closes) < 5:
        return None
    rets: list[float] = []
    prev = closes[0][1]
    for _, c in closes[1:]:
        if prev <= 0 or c <= 0:
            prev = c
            continue
        rets.append(math.log(c / prev))
        prev = c
    if len(rets) < 5:
        return None
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / max(len(rets) - 1, 1)
    return math.sqrt(var) * math.sqrt(252.0)


def _bucket_broad_trend(short_ret: float | None, long_ret: float | None) -> str:
    """50d + 200d sign agreement; neutral band suppresses flicker on near-zero moves."""
    if short_ret is None or long_ret is None:
        return "neutral"
    s_thresh = BROAD_NEUTRAL_BAND * 100  # convert pct to absolute
    if short_ret > s_thresh and long_ret > s_thresh:
        return "up"
    if short_ret < -s_thresh and long_ret < -s_thresh:
        return "down"
    return "neutral"


def _bucket_vol_regime(short_vol: float | None, long_vol: float | None) -> tuple[str, float | None]:
    if short_vol is None or long_vol is None or long_vol <= 0:
        return "normal", None
    ratio = short_vol / long_vol
    if ratio >= VOL_HIGH_RATIO:
        return "high", ratio
    if ratio <= VOL_LOW_RATIO:
        return "low", ratio
    return "normal", ratio


def classify_regime(broad_trend: str, vol_regime: str) -> str:
    """Composite regime label from the two macro signals."""
    if broad_trend == "down" or vol_regime == "high":
        return "defensive"
    if broad_trend == "up" and vol_regime != "high":
        return "risk_on"
    return "neutral"


def _sector_bucket(rank: int, total: int) -> str:
    """Top third / middle / bottom third by 90d return."""
    if total <= 0:
        return "mid"
    third = max(1, total // 3)
    if rank <= third:
        return "top"
    if rank > total - third:
        return "bottom"
    return "mid"


def compute_regime_snapshot(
    *,
    broad_history: Any,
    sector_histories: dict[str, Any],
    as_of: date | None = None,
) -> RegimeSnapshot:
    """Compute a RegimeSnapshot from price histories.

    Args:
        broad_history: pandas DataFrame for ``BROAD_MARKET_TICKER`` (SPY) with at
            least a ``close`` column and date index. The shape returned by
            ``db.repositories.prices.get_history`` works directly.
        sector_histories: ``{ticker: DataFrame}`` for sector ETFs (SECTOR_ETFS).
        as_of: defaults to the most recent date in broad_history, or today.

    Returns:
        RegimeSnapshot. Falls back to neutral defaults wherever a signal can't
        be computed from the available history.
    """
    broad = _close_series(broad_history)
    short_ret = _trailing_return_pct(broad, SHORT_MOMENTUM_DAYS)
    long_ret = _trailing_return_pct(broad, LONG_MOMENTUM_DAYS)
    short_vol = _realized_vol(broad, VOL_SHORT_DAYS)
    long_vol = _realized_vol(broad, VOL_LONG_DAYS)
    broad_trend = _bucket_broad_trend(short_ret, long_ret)
    vol_regime, vol_ratio = _bucket_vol_regime(short_vol, long_vol)
    regime = classify_regime(broad_trend, vol_regime)

    # Sector momentum: rank by 90d return desc, then label top/mid/bottom thirds.
    ticker_to_sector = {v: k for k, v in SECTOR_ETF_MAP.items()}
    raw: list[tuple[str, str, float | None]] = []
    for sector_ticker in SECTOR_ETFS:
        hist = sector_histories.get(sector_ticker)
        ret = _trailing_return_pct(_close_series(hist), SECTOR_MOMENTUM_DAYS)
        raw.append((sector_ticker, ticker_to_sector.get(sector_ticker, sector_ticker), ret))
    rankable = [r for r in raw if r[2] is not None]
    rankable.sort(key=lambda r: r[2], reverse=True)
    sectors: list[SectorMomentum] = []
    total = len(rankable)
    for rank, (tk, sec, ret) in enumerate(rankable, start=1):
        sectors.append(
            SectorMomentum(
                ticker=tk,
                sector=sec,
                return_pct=ret,
                rank=rank,
                bucket=_sector_bucket(rank, total),
            )
        )
    # Sectors with no data appear after the ranked ones, with rank=0, bucket=mid
    for tk, sec, ret in raw:
        if ret is None:
            sectors.append(SectorMomentum(ticker=tk, sector=sec, return_pct=None, rank=0, bucket="mid"))

    snapshot_date = as_of or (broad[-1][0] if broad else date.today())

    notes: list[str] = []
    if not broad:
        notes.append("no SPY history — broad trend defaulted to neutral")
    if total == 0:
        notes.append("no sector ETF history — sector momentum unavailable")

    return RegimeSnapshot(
        as_of=snapshot_date,
        regime=regime,
        broad_trend=broad_trend,
        broad_50d_return_pct=short_ret,
        broad_200d_return_pct=long_ret,
        vol_regime=vol_regime,
        vol_ratio=vol_ratio,
        sectors=tuple(sectors),
        notes=tuple(notes),
    )
