"""Phase 2: triggered content fetch (TwitterAPI.io tweets, Reddit threads, YouTube transcripts)."""

from __future__ import annotations

from typing import Any

from ..data.twitter_client import TwitterClient


def fetch_for_ticker(ticker: str, limit: int = 100) -> dict[str, Any]:
    twitter = TwitterClient()
    tweets = twitter.search_tweets(f'"{ticker}" stock', limit=limit)
    return {"ticker": ticker, "tweets": tweets}
