# Failures

Real failures and what was done about them. `scripts/run_shadow_validation.py` appends here if validation fails; it has not been run.

## The advisor bought and trimmed the same stock
**What broke:** one ticker got both a TRIM and a BUY action.
**Cause:** the slot that ranks new purchases also ranked large caps the rebalance step was trimming.
**Fix:** that slot takes only mid caps and smaller, and proposed actions drop a buy for anything being trimmed. Tested.

## Overweight holdings showed HOLD
**What broke:** the advisor said trim while the rating said hold.
**Cause:** the stored rating was computed as if nobody held the stock.
**Fix:** the holder's rating is computed when read; the stored score stays shared. Some badges and actions still differ, listed in the README.

## Open: one eval case fails
See `backend/tests/evals/known_failures.yaml`.
