"""Assemble a ``ModelPortfolio`` from a ``CompositionSpec`` by filling each slot.

This is the DB-aware glue. Queries:
  - For broad_core: filter `tickers` to known broad ETFs (`BROAD_CORE_TICKERS`)
    and pick the most recent factor score.
  - For sector_growth: filter `tickers` to ETFs in the slot's sector hint.
  - For individual_core / individual_upside: scoped factor_scores rows, joined to
    tickers for cap bucket + sector.
  - For defensive: defensive ETFs + defensive sectors.

A single user-id-scoped query pre-fetches the universe candidate pool — held
tickers are *included* in this pool so the diff engine can later distinguish
"already owned" from "new pick".
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from ..composition.framework import CompositionSpec, Slot
from ..factors.recommend import NO_BUY_RATINGS
from .rank import (
    SlotPick,
    rank_for_broad_core,
    rank_for_defensive,
    rank_for_individual_core,
    rank_for_individual_upside,
    rank_for_sector_growth,
)


@dataclass(frozen=True)
class FilledSlot:
    """A composition slot together with the concrete picks chosen to fill it."""

    slot: Slot
    picks: tuple[SlotPick, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "slot": self.slot.to_dict(),
            "picks": [
                {
                    "ticker": p.ticker,
                    "score_rank": p.score_rank,
                    "composite_zscore": p.composite_zscore,
                    "reasoning": p.reasoning,
                    "latest_close": p.latest_close,
                    "recommendation": p.raw.get("recommendation"),
                }
                for p in self.picks
            ],
        }


@dataclass(frozen=True)
class ModelPortfolio:
    """The full model portfolio: composition + concrete fills + held flags."""

    spec: CompositionSpec
    filled_slots: tuple[FilledSlot, ...]
    held_tickers: frozenset[str]
    notes: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "spec": self.spec.to_dict(),
            "filled_slots": [fs.to_dict() for fs in self.filled_slots],
            "held_tickers": sorted(self.held_tickers),
            "notes": list(self.notes),
        }


def _fetch_universe_pool() -> list[dict[str, Any]]:
    """Latest factor score + ticker metadata + latest close.

    We only return rows with a usable ``latest_close`` — there's no point
    recommending a ticker we can't price. The universe is ~3k rows so the
    LATERAL is cheap.
    """
    from ..db.client import get_db
    sql = """
        SELECT
          fs.ticker, fs.composite_zscore, fs.recommendation, fs.confidence,
          fs.value_score, fs.quality_score, fs.growth_score,
          fs.momentum_score, fs.sentiment_score, fs.technical_score,
          fs.raw_features,
          t.name, t.sector, t.industry, t.market_cap_value,
          t.market_cap_bucket, t.is_etf, t.theme_weights,
          lc.close AS latest_close,
          lc.date  AS latest_close_date
        FROM (
          SELECT DISTINCT ON (ticker) ticker, composite_zscore, recommendation, confidence,
            value_score, quality_score, growth_score, momentum_score, sentiment_score, technical_score,
            raw_features
          FROM factor_scores ORDER BY ticker, computed_at DESC
        ) fs
        JOIN tickers t ON t.ticker = fs.ticker
        LEFT JOIN LATERAL (
          SELECT close, date FROM prices_daily
          WHERE ticker = fs.ticker AND close IS NOT NULL AND close <> 'NaN'::float8
          ORDER BY date DESC LIMIT 1
        ) lc ON TRUE
        WHERE t.in_universe = TRUE
          AND lc.close IS NOT NULL
    """
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


def _held_tickers_for_user(user_id: UUID) -> frozenset[str]:
    from ..db.client import get_db
    sql = """
        SELECT DISTINCT p.ticker
        FROM positions p
        JOIN accounts a ON a.id = p.account_id
        WHERE a.user_id = %s AND p.shares > 0
    """
    with get_db() as conn, conn.cursor() as cur:
        cur.execute(sql, (str(user_id),))
        return frozenset(r["ticker"] for r in cur.fetchall())


def fill_slot(slot: Slot, pool: list[dict[str, Any]]) -> tuple[SlotPick, ...]:
    """Dispatch a slot to its category-specific ranker. Pure given the pool."""
    if slot.kind == "broad_core":
        return tuple(rank_for_broad_core(pool, picks_wanted=slot.picks_wanted or 1))
    if slot.kind == "sector_growth":
        return tuple(rank_for_sector_growth(pool, sector_hint=slot.sector_hint, picks_wanted=slot.picks_wanted or 1))
    if slot.kind == "individual_core":
        return tuple(rank_for_individual_core(pool, picks_wanted=slot.picks_wanted or 4))
    if slot.kind == "individual_upside":
        return tuple(rank_for_individual_upside(pool, picks_wanted=slot.picks_wanted or 3))
    if slot.kind == "defensive":
        return tuple(rank_for_defensive(pool, picks_wanted=slot.picks_wanted or 2))
    return ()  # cash, unknown — no picks


def fill_composition(
    spec: CompositionSpec,
    *,
    user_id: UUID | None = None,
    pool: list[dict[str, Any]] | None = None,
) -> ModelPortfolio:
    """Fill each slot in ``spec`` against the live universe (or a provided pool).

    Args:
        spec: composition spec produced by ``composition.compose``.
        user_id: when provided, the held-tickers set is loaded for the user.
        pool: optional pre-fetched candidate pool (used by tests).
    """
    pool = list(pool) if pool is not None else _fetch_universe_pool()
    # Every slot pick, gap buy and "alternative" comes from this pool.
    pool = [r for r in pool if r.get("recommendation") not in NO_BUY_RATINGS]
    held: frozenset[str] = frozenset()
    if user_id is not None:
        try:
            held = _held_tickers_for_user(user_id)
        except Exception:
            held = frozenset()

    notes: list[str] = []
    filled: list[FilledSlot] = []
    used_tickers: set[str] = set()

    for slot in spec.slots:
        if slot.kind == "cash":
            filled.append(FilledSlot(slot=slot, picks=()))
            continue
        # Exclude tickers we already used to fill earlier slots, so we don't double-pick.
        scoped_pool = [r for r in pool if (r.get("ticker") or "") not in used_tickers]
        picks = fill_slot(slot, scoped_pool)
        for p in picks:
            used_tickers.add(p.ticker)
        filled.append(FilledSlot(slot=slot, picks=picks))
        if not picks and slot.kind not in {"cash"}:
            notes.append(f"slot {slot.kind} ({slot.sector_hint or '-'}) had no candidates")

    return ModelPortfolio(
        spec=spec,
        filled_slots=tuple(filled),
        held_tickers=held,
        notes=tuple(notes),
    )
