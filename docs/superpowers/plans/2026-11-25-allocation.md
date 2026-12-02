# Plan: Allocation page (2026-11-25)

Design: `docs/superpowers/specs/2026-11-25-allocation-design.md`. Test first at every step; invented prices only.

1. `allocation.py` maths: `ledoit_wolf` (checked against a port of the authors' reference code), `implied_returns`, `posterior`, `target_weights`, `buy_only`, `build_allocation`. Tests in `tests/test_allocation.py`.
2. `write_allocation`: holdings from `desk.json` (`impact.holdings`, crypto test positions and unmodelled holdings count as cash), ideas and views from `forecasts.json`, market caps from the fundamentals cache or the card, euro closes from the price store, settings from `[allocation]` and `config/target.toml`.
3. `views/allocation.py` + `allocation.js` (mockup B), nav item, Today "Next money" line. Tests in `tests/test_allocation_view.py` and `tests/test_views.py`.
4. Docs: data contract, START_HERE.
5. Browser check at 1280 and 390 px, full suite, fresh whole-branch review, fixes test-first, PR on the owner's word.
