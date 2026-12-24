"""Pure category-specific ranking functions.

Each function takes a list of scored ticker rows (dicts shaped like those
returned by ``db.repositories.factor_scores.top_buy_candidates`` or
``get_latest_score``) and returns a ranked sub-list of ``SlotPick`` entries
appropriate to the slot kind.

No DB, no side effects — these functions are easy to test against synthetic
candidate lists.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# Curated broad-market ETF candidates. Stable preference order; ``rank_for_broad_core``
# returns whichever appears first in the candidate list, falling back to VTI.
BROAD_CORE_TICKERS: tuple[str, ...] = ("VTI", "VOO", "VT", "SPY", "IVV")

# Sectors that lean "defensive" in PM parlance.
DEFENSIVE_SECTORS: frozenset[str] = frozenset({
    "Utilities",
    "Consumer Staples",
    "Health Care",
})

# Tickers we treat as canonical defensive ETFs even if their sector field is unset.
DEFENSIVE_ETFS: tuple[str, ...] = ("XLU", "XLP", "XLV", "VYM", "SCHD", "DGRO", "USMV", "SPLV")


@dataclass(frozen=True)
class SlotPick:
    """A concrete pick for a slot.

    Args:
        ticker: ticker symbol.
        score_rank: 1-indexed position inside the slot.
        composite_zscore: composite z, copied through from factor_scores.
        latest_close: latest close from prices_daily — None if unavailable
            (in which case the pick should be filtered out upstream).
        reasoning: short rationale specific to the slot kind.
        raw: the underlying row passed in (kept opaque so callers can render it).
    """

    ticker: str
    score_rank: int
    composite_zscore: float | None
    reasoning: str
    raw: dict[str, Any]
    latest_close: float | None = None


def _z(row: dict[str, Any]) -> float:
    v = row.get("composite_zscore")
    try:
        return float(v) if v is not None else 0.0
    except (TypeError, ValueError):
        return 0.0


def _f(v: Any) -> float | None:
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _is_etf(row: dict[str, Any]) -> bool:
    return bool(row.get("is_etf"))


def _market_cap_bucket(row: dict[str, Any]) -> str:
    return str(row.get("market_cap_bucket") or "").lower()


def rank_for_broad_core(candidates: list[dict[str, Any]], *, picks_wanted: int = 1) -> list[SlotPick]:
    """Prefer the BROAD_CORE_TICKERS allow-list in canonical order.

    Falls back to the highest-z broad ETF in ``candidates`` if no allow-listed
    ticker is present.
    """
    by_ticker = {(r.get("ticker") or "").upper(): r for r in candidates}
    picks: list[SlotPick] = []
    seen: set[str] = set()
    rank = 1
    for tk in BROAD_CORE_TICKERS:
        row = by_ticker.get(tk)
        if row and tk not in seen:
            picks.append(SlotPick(
                ticker=tk,
                score_rank=rank,
                composite_zscore=_f(row.get("composite_zscore")),
                reasoning="canonical broad-market ETF",
                raw=row,
                latest_close=_f(row.get("latest_close")),
            ))
            seen.add(tk)
            rank += 1
            if len(picks) >= picks_wanted:
                return picks
    # Fallback — any broad-looking ETF row, ranked by z.
    fallback = sorted([r for r in candidates if _is_etf(r) and r.get("ticker", "") not in seen], key=_z, reverse=True)
    for row in fallback:
        if len(picks) >= picks_wanted:
            break
        picks.append(SlotPick(
            ticker=row["ticker"],
            score_rank=rank,
            composite_zscore=_f(row.get("composite_zscore")),
            reasoning="broad-equity fallback (no canonical hit)",
            raw=row,
            latest_close=_f(row.get("latest_close")),
        ))
        rank += 1
    return picks


def rank_for_sector_growth(
    candidates: list[dict[str, Any]],
    *,
    sector_hint: str | None,
    picks_wanted: int = 1,
) -> list[SlotPick]:
    """Pick the highest-z ETFs whose sector matches the hint (case-insensitive).

    Match rules (any of the below qualifies):
      1. ``tickers.sector`` field matches the hint (some ETFs have this populated).
      2. Ticker is the canonical SPDR for that sector per ``SECTOR_ETF_MAP``.
         This catches XLK/XLE/XLF/etc. whose ``sector`` column is null in our
         `tickers` table — a data-hygiene issue that we route around in code.

    If ``sector_hint`` is None, falls back to highest-z ETFs irrespective of sector.
    """
    # Local import keeps this module DB-free for unit tests.
    from ..constants import SECTOR_ETF_MAP

    etfs = [r for r in candidates if _is_etf(r)]
    if sector_hint:
        h = sector_hint.strip().lower()
        canonical_etf_ticker = SECTOR_ETF_MAP.get(sector_hint)
        matches = [
            r for r in etfs
            if str(r.get("sector") or "").strip().lower() == h
            or (canonical_etf_ticker and (r.get("ticker") or "").upper() == canonical_etf_ticker.upper())
        ]
    else:
        matches = list(etfs)
    matches.sort(key=_z, reverse=True)
    picks: list[SlotPick] = []
    for i, row in enumerate(matches[:picks_wanted], start=1):
        reason = f"sector ETF for {sector_hint}" if sector_hint else "sector ETF (no hint)"
        picks.append(SlotPick(
            ticker=row["ticker"],
            score_rank=i,
            composite_zscore=_f(row.get("composite_zscore")),
            reasoning=reason,
            raw=row,
            latest_close=_f(row.get("latest_close")),
        ))
    return picks


def rank_for_individual_core(
    candidates: list[dict[str, Any]],
    *,
    picks_wanted: int = 4,
) -> list[SlotPick]:
    """Large/mega-cap individual stocks, highest composite z first."""
    stocks = [
        r for r in candidates
        if not _is_etf(r) and _market_cap_bucket(r) in {"mega", "large"}
    ]
    stocks.sort(key=_z, reverse=True)
    return [
        SlotPick(
            ticker=row["ticker"],
            score_rank=i,
            composite_zscore=_f(row.get("composite_zscore")),
            reasoning=f"large/mega-cap, composite z {_z(row):+.2f}",
            raw=row,
            latest_close=_f(row.get("latest_close")),
        )
        for i, row in enumerate(stocks[:picks_wanted], start=1)
    ]


def rank_for_individual_upside(
    candidates: list[dict[str, Any]],
    *,
    picks_wanted: int = 3,
) -> list[SlotPick]:
    """Speculative growth picks: mid, small and micro caps, by growth + momentum.

    Score = 1.0 × growth + 1.0 × momentum + 0.5 × composite_z. Ranks the result.
    Lower-confidence by design — these are the bets, not the foundation.
    """
    # Same size rule the diff engine uses to file a holding under this slot, so
    # that buying a pick actually fills it.
    stocks = [
        r for r in candidates
        if not _is_etf(r) and _market_cap_bucket(r) in {"mid", "small", "micro"}
    ]
    def score(r: dict[str, Any]) -> float:
        growth = _f(r.get("growth_score")) or 0.0
        mom = _f(r.get("momentum_score")) or 0.0
        z = _z(r)
        return growth + mom + 0.5 * z
    ranked = sorted(stocks, key=score, reverse=True)
    picks: list[SlotPick] = []
    for i, row in enumerate(ranked[:picks_wanted], start=1):
        picks.append(SlotPick(
            ticker=row["ticker"],
            score_rank=i,
            composite_zscore=_f(row.get("composite_zscore")),
            reasoning=(
                f"upside: growth {_f(row.get('growth_score')):+.2f}, "
                f"momentum {_f(row.get('momentum_score')):+.2f}"
                if _f(row.get("growth_score")) is not None and _f(row.get("momentum_score")) is not None
                else "upside candidate"
            ),
            raw=row,
            latest_close=_f(row.get("latest_close")),
        ))
    return picks


def rank_for_defensive(
    candidates: list[dict[str, Any]],
    *,
    picks_wanted: int = 2,
) -> list[SlotPick]:
    """Low-vol / dividend / defensive sector tilt.

    Prefers ETFs flagged in DEFENSIVE_ETFS, then any ticker in a defensive sector,
    ranking by composite z within each group.
    """
    by_ticker = {(r.get("ticker") or "").upper(): r for r in candidates}
    picks: list[SlotPick] = []
    seen: set[str] = set()
    # 1) canonical defensive ETFs in stable order
    for tk in DEFENSIVE_ETFS:
        row = by_ticker.get(tk)
        if row and tk not in seen:
            picks.append(SlotPick(
                ticker=tk,
                score_rank=len(picks) + 1,
                composite_zscore=_f(row.get("composite_zscore")),
                reasoning="canonical defensive ETF",
                raw=row,
                latest_close=_f(row.get("latest_close")),
            ))
            seen.add(tk)
            if len(picks) >= picks_wanted:
                return picks
    # 2) anything in DEFENSIVE_SECTORS, by z desc
    by_sector = [
        r for r in candidates
        if str(r.get("sector") or "") in DEFENSIVE_SECTORS and (r.get("ticker") or "") not in seen
    ]
    by_sector.sort(key=_z, reverse=True)
    for row in by_sector:
        if len(picks) >= picks_wanted:
            break
        picks.append(SlotPick(
            ticker=row["ticker"],
            score_rank=len(picks) + 1,
            composite_zscore=_f(row.get("composite_zscore")),
            reasoning=f"defensive sector ({row.get('sector')})",
            raw=row,
            latest_close=_f(row.get("latest_close")),
        ))
    return picks
