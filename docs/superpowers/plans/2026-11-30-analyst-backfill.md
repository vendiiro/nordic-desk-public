# Plan: analyst target backfill

1. Tests (`tests/test_ratings.py`), invented actions and prices: grade words to bullish/neutral/bearish; split
   adjustment; consensus_at uses each firm's latest target, ignores later and stale actions; backfill rows monthly,
   need 3 firms, price from close; store round trip; update tolerates empty and failing fetches.
2. `src/nordic_desk/ratings.py`.
3. Wire into `forecasts.py` target check and `build.py update`; test that rebuilt rows count only before the
   first own snapshot and the source note names both.
4. Full test suite, PR.
