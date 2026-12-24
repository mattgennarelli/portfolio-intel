# Cost controls

What the code does today.

- **Prompt caching** on the system prompt and per-ticker context (`llm/caching.py`).
- **Model routing** by purpose (`llm/routing.py`).
- **Cost log:** every call writes tokens and cost to `llm_costs` (`llm/cost_tracker.py`).
- **Daily limit:** calls are refused once the day's total reaches `DAILY_LLM_COST_HARD_LIMIT_USD`.

Not wired up: the Batch API wrapper in `llm/batch.py` has no callers.
