# Weekly watchlists: plan (2026-11-27)

Design: `docs/superpowers/specs/2026-11-27-weekly-watchlists-design.md`. Test-first, invented prices only. Build on top of PR 24 once merged.

1. `interests.py`: load `config/interests.local.toml` (example file tracked), validate themes/risk limits. Tests: missing file gives defaults, bad theme name is reported.
2. `config/themes.toml` and `config/watchlists.toml` (recipes); loader tests.
3. `watchlist_score.py`: marginal volatility of adding one step, correlation and bad-day correlation to the portfolio (reuse `risk.py`, `allocation.ledoit_wolf`), score and reasons. Tests with invented series: a low-correlation stock outranks a clone of a holding; risk-limit breach is dropped; tech cap respected; no look-ahead (data after the close date is ignored).
4. Recipes and hysteresis: ranking per type, names stay until below rank N+5. Tests for churn.
5. Snapshot writer: `out/watchlists.json` and `data/watchlists/YYYY-Www.json`; `nordic-desk watchlists` CLI; `watchlists` step in `WEEKLY` after `update`; failing step does not stop the run.
6. Mockups (two options, 1280 px first) for Desk block and Ideas tabs; owner picks.
7. Views: Desk block with sparklines and type switcher, Ideas tabs, "updated" date and not-advice wording.
8. Ledger scoring of past picks against SPY.
9. Whole-branch review, fix Critical/Important findings test-first, PR.
