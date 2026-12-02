# Plan: per-stock forecast ledger (2026-11-25)

Design: `docs/superpowers/specs/2026-11-25-stock-ledger-design.md`. Test first at every step; invented prices only.

1. `ledger.py`: `make_stock_row`, dedup key `(kind, ticker, week)`, `score_stock` (EUR total return vs SPY, split-only price vs target, closes up to the check date only), `stock_summary`. Goal `score` and `summary` skip `stock12m` rows. Tests in `tests/test_ledger.py`.
2. `forecasts.py`: `build_forecasts(..., ledger_path=None, now=None)`; `_ledger` records on a full close only, scores, and adds `ledger` to `forecasts.json`. `write_forecasts` defaults the path to `data/ledger/forecasts.jsonl` beside the price root. Tests in `tests/test_forecasts.py`.
3. `views/forecasts.py`: section `#ledger` after the expected-return block: empty state, `.facts` row, sortable table (`forecasts.js` sorts by `data-v`). Tests in `tests/test_forecasts_view.py`.
4. Docs: `docs/data-contract.md`, `START_HERE.md`.
5. Browser check at 1280 and 390 px (no horizontal scroll, sorting works), full test suite, fresh whole-branch review, fix Critical/Important findings test-first, PR on the owner's word.
