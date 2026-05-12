"""Pydantic Thesis schema — validates LLM output before persistence."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator


class Citation(BaseModel):
    type: str = Field(..., description="sec_filing | news | earnings_transcript | analyst_report")
    url: str | None = None
    excerpt: str | None = None
    published_at: str | None = None

    @field_validator("type")
    @classmethod
    def _check_type(cls, v: str) -> str:
        allowed = {"sec_filing", "news", "earnings_transcript", "analyst_report"}
        if v not in allowed:
            raise ValueError(f"citation type must be one of {allowed}")
        return v


class Thesis(BaseModel):
    headline: str = Field(..., min_length=20, max_length=300)
    bull_case: str = Field(..., min_length=40)
    bear_case: str = Field(..., min_length=40)
    narrative: str = Field(..., min_length=200, max_length=4000)
    thesis_break_conditions: list[str] = Field(..., min_length=1)
    what_changed_since_last: str | None = None
    llm_disagreement: str | None = None
    key_metrics: dict[str, Any] = Field(default_factory=dict)
    citations: list[Citation]

    @field_validator("headline")
    @classmethod
    def _word_count(cls, v: str) -> str:
        words = len(v.split())
        if not (10 <= words <= 40):
            raise ValueError(f"headline should be 10-40 words; got {words}")
        return v

    @field_validator("thesis_break_conditions")
    @classmethod
    def _conditions_specific(cls, v: list[str]) -> list[str]:
        for cond in v:
            if len(cond.split()) < 5:
                raise ValueError(f"thesis_break_condition too vague: {cond!r}")
        return v
