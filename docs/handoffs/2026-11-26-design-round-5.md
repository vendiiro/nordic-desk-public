# Handoff: design round 5 and the daily desk (2026-11-26)

For any agent or person picking up Nordic Desk. Read `AGENTS.md` and `START_HERE.md` first; this file says what one working session did and what is left.

## What was done

### 1. Design round 5 (PR #18, merged into `main`)

- **Spec:** `docs/superpowers/specs/2026-11-26-design-round-5-design.md` (critique table of the pages round 4 did not reach: Ideas, Analysis list, Forecasts, Goal, Allocation).
- **One masthead:** `views/core.py` `masthead(current, meta=None, root="")` is the header of every page (Today, Desk, Impact, Ideas, Analysis index and stock pages, Forecasts, Goal, Allocation, Import). It shows the Nordic Desk mark, `nav()` (which since #17 carries the Aamu/Huurre theme switch) and the price clock when a close is known. `root="../"` for pages in `analysis/`. On the phone the nav is one sideways-scrolling row with a right-edge fade; a small inline script scrolls the current view into sight.
- **Analysis index on the phone** (`views/analysis.py` `_phone_item`, `analysis_index(picker, rows, close)`): each stock with verdict tag, day's move and expected 12 m. Desktop screener: names wrap, ticker shown once when it equals the name.
- **Ideas rows** (`views/cards.py` `idea_row(c, fc, v)`, `cards_page(..., verdicts=)`): verdict tag and held tag from `out/analysis_index.json`; analyst status as a tag. `views/site.py` now renders Ideas after `write_analysis`; `server.build_card_html` passes the same verdicts so a search in `serve` keeps the tags.
- **Small fixes:** Allocation empty-basket sentence (`.card2 .empty { display: block }`), Ideas search box spacing, clock tolerates a missing EUR/USD, searched-stock Analysis pages get the clock (`analysis.write_one`).
- **Tests:** `tests/test_round5.py` (13) plus `test_card_search_keeps_the_verdict_tags` in `tests/test_server.py`. Full suite 691 passed; CI (tests, privacy) green.
- **Process followed:** critique on an invented-data demo → spec → owner's pick (option: masthead + Analysis phone + Ideas) → tests first → build → Playwright check at 1280×800 and 390×844, both themes, no horizontal overflow → fresh review (1 Important, 4 Minor; Important and two Minors fixed) → PR.

### 2. Daily Nordic Desk on the owner's Windows PC (not in the repo)

- Task Scheduler task **"Nordic Desk daily"**, every day at 08:00, current user, only when logged on, runs as soon as possible after a missed start.
- It runs `out\daily-open.cmd` in the local checkout (git-ignored): `uv run --no-sync nordic-desk weekly` (update → build → ideas → plan → site, about 10–25 min), then opens the app window on **port 8766**.
- Why 8766: another local app (Market leaderboard) already serves on 8765, the default of `nordic-desk serve/open`. `Nordic Desk.cmd` still opens 8765, so it shows the wrong app while that one runs.
- Verified 2026-11-26: all refresh steps succeeded with the owner's data and the task opened the window by itself. No repo files were changed on the PC.

## Open items / next steps

1. **Port clash:** make the port configurable (for example `[serve] port` in a config file or an env var) and default `Nordic Desk.cmd` to it, so the shortcut and the daily task agree. Small, test-first.
2. **Remaining design depth:** Forecasts hero, Allocation basket layout, Goal page (round 6 candidates).
3. **Review minors not done:** the Forecasts clock date comes from the newest price among its stocks (fine for US stocks, could show a Helsinki date); `views/aamu.py` `aamu_page` is dead in `site` but still used by `tests/test_views.py`, remove both together.
4. **Demo for screenshots:** build an invented-data site like `tests/conftest.py` `built` (random prices, `config/holdings.example.toml`, a hand-made `cards.json`), run `write_site`, serve `out/.../site` with `python -m http.server`. Never screenshot real holdings.
