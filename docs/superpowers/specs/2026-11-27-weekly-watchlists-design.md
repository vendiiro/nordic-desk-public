# Weekly watchlists (design draft, 2026-11-27)

Goal: the Desk watchlist refreshes every week from the owner's interests, and the owner can pick a watchlist type per week or month. Candidates are ranked for expected return per unit of portfolio risk. Research aid, not investment advice; every list says where its numbers come from.

## 1. Interests (what the owner wants to see)
`config/interests.local.toml` (git-ignored, copy `config/interests.example.toml`):
- `themes`: names with a weight 1-3, each mapped to a ticker list in tracked `config/themes.toml` (e.g. ai-chips, nordic-industrials, healthcare, defensives, dividend, energy).
- `regions`: US, Nordic, Europe. `exclude`: tickers never shown.
- `risk`: max stock volatility, tech cap (default from `config/target.toml`), max correlation to the portfolio.
No holdings values are stored here, only preferences.

## 2. Candidate pool
Theme lists plus `universe.py` symbols matching the regions, plus the existing Ideas cards. Only tickers go out to data sources.

## 3. Scoring (fixed rules, point in time, thresholds in `config/analysis.toml`)
For each candidate, using only data up to the desk's market close:
- Return side: `forecasts.py` expected return, verdict group, realistic analyst target.
- Risk side (reusing `risk.py` and `allocation.py`): own volatility, bad-day correlation to the portfolio, Ledoit-Wolf correlation to holdings, and the change in portfolio volatility from adding one `step` (500 EUR), with the tech cap enforced.
- Score = interest weight x (expected return / marginal volatility), reduced when correlation to the portfolio is high. Candidates over the risk limits are dropped, not penalised.
- Each pick carries its reasons in plain words ("lowers volatility 0.3 pp, 0.2 correlation, theme: healthcare").
- Hysteresis: a name stays on the list until it falls below rank N+5, so lists do not churn weekly.

## 4. Watchlist types (recipes = filter + sort, in `config/watchlists.toml`)
| Type | Cadence | Idea |
|---|---|---|
| Diversifiers | weekly | biggest fall in portfolio volatility from adding one step (was: lowest correlation), tolerable return |
| Growth with room | weekly | best expected return per risk inside the tech cap |
| Quiet quality | monthly | low volatility, steady verdicts, analyst target realistic |
| Nordic watch | monthly | region = Nordic, ranked by the score |
| Theme of the month | monthly | one interest theme, rotating or chosen |
The owner picks the active types and a cadence per type; Desk shows the chosen lists.

## 5. Refresh and history
- New `nordic-desk watchlists` step in the weekly run: `update` -> `watchlists` -> `build` -> `ideas` -> `plan` -> `site`. A failing step does not stop the rest (as now).
- Writes `out/watchlists.json` and a dated snapshot `data/watchlists/YYYY-Www.json` (git-ignored).
- Past picks are scored later against SPY with the existing ledger, so the page can show honestly whether the recipe worked. No look-ahead.

## 6. Pages
- Desk: the watchlist block shows the active list with the PR 24 sparklines, a type switcher and "updated <date>".
- Ideas: one tab per type with the reasons. Mockups come before the build (laptop 1280 px first).

## 7. Build order
tests-first: scoring functions -> recipes -> snapshot/hysteresis -> CLI + weekly step -> Desk/Ideas views -> ledger scoring.

## Decided
- Interests are defined by the owner in `config/interests.local.toml` (themes + risk limits); not derived from holdings (owner's pick, 2026-11-27).

## Still open (defaults used unless the owner says otherwise)
- First types: Diversifiers, Growth with room, Theme of the month.
- Shown on Desk (active list) and Ideas (tab per type), after mockups.
