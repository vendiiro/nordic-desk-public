# Plan: short display names

1. Tests first: `tests/test_names.py` (legal forms, fund noise, overrides, never empty).
2. `src/nordic_desk/names.py` and `config/names.toml`.
3. View tests: Analysis row and phone list show the short name with the full name as `title`; name link has an
   ellipsis; Ideas card shows the short name.
4. Apply in views: analysis, cards, huurre (Desk watch), forecasts, today.
5. Browser check 1280 and 390 px; full test suite.
