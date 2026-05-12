# Failures log

Production failures, root causes, fixes, and prevention. The point of this file is honesty — every meaningful break gets documented here, including the embarrassing ones. This is the highest-leverage artifact in the repo: it shows reasoning under failure, not just success.

Format per entry:

```
## YYYY-MM-DD — Short title
**What broke:** observable symptom
**Root cause:** what actually went wrong
**Fix:** what we did
**Prevention:** what we changed so it doesn't happen again (test, alert, schema constraint, etc.)
```

---

## Template (delete when first real entry lands)

## 2026-MM-DD — Example: Telegram alerts deduped across users incorrectly
**What broke:** A Tier 1 thesis change for a ticker held by two users only delivered to one of them.
**Root cause:** `alerts_sent` unique constraint was on `(ticker, alert_date)` instead of `(user_id, ticker, alert_date)`.
**Fix:** Migration `0004_fix_alerts_unique.sql` drops and recreates the constraint with `user_id` included.
**Prevention:** Added integration test `test_multi_user_alert_delivery.py` that asserts both users receive the same ticker's alert on the same day.
