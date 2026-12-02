# Analyst target history, rebuilt from rating actions

Owner asked (2026-11-30) to have the analyst target history now instead of waiting a year for the desk's own
snapshots (which start 2026-11-17). Owner chose: probe, then history, then an Analysts panel.

Probe on the owner's PC: Yahoo's rating-action history (`yfinance.Ticker.upgrades_downgrades`) has Firm, ToGrade,
FromGrade, Action, priceTargetAction, currentPriceTarget, priorPriceTarget back to 2012 for US tickers
(MSFT 957 actions, 96 % with a target; TSM 107, 76 %). Helsinki tickers return nothing.

## Design

- `ratings.py`
  - `update(tickers)`: fetch each ticker's actions and splits, store `data/ratings/<ticker>.json` (git-ignored).
    Only ticker symbols go out. Empty answers are stored as empty, not errors.
  - `adjust_splits(actions, splits)`: targets dated before a split are divided by its ratio, so they match the
    split-adjusted closes in `data/ohlc_split`.
  - `consensus_at(actions, day, window=365)`: point in time. Each firm's latest action on or before `day` and
    within the window, with a target > 0; mean and median target, number of firms, bullish/neutral/bearish counts
    from the grade words. Nothing after `day` is used.
  - `backfill_rows(ticker, actions, close)`: one row per month (first trading day) in the shape of
    `history.FIELDS`, price = split-adjusted close that day, status "rebuilt"; needs at least 3 firms.
- `forecasts.py`: the target check uses own snapshots plus rebuilt rows for months before the ticker's first own
  snapshot. The note names the source: "rebuilt from Yahoo rating history (n) + own record (m)".
- `update` fetches ratings for the analysis-page tickers.

Caveats shown on the page: only firms that published an action are counted (not identical to Yahoo's consensus),
only today's tickers (survivorship, slightly flattering), US only for now.

Next PR: the Analysts panel on stock pages (consensus split, low/median/mean/high vs price, recent actions with
"target X from Y", 90-day raises vs cuts), from the same files.
