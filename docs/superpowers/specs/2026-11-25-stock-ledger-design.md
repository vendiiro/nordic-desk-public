# Per-stock forecast ledger (design, 2026-11-25)

Status: approved by the owner 2026-11-25; layout is mockup B (four fact tiles + table). Follows `2026-11-25-goal-range-design.md` (idea G) and the owner's picks of 2026-11-25:

1. Ledger before allocation.
2. Each run saves the 12-month expected return, the verdict group, and the analyst target with its "realistic" estimate.
3. The record shows as one new block on the Forecasts page.

## Why

The Forecasts page shows a 12-month expected return per stock (`expected.combine`: half SPY anchor, half the mean of the analyst and signal pieces). Nothing yet checks those numbers against what happened. The allocation work that comes next will lean on them, so the desk should start keeping its own record now. The first rows mature in about a year; until then the block says so.

## What is saved

`ledger.py` already holds portfolio range rows (`kind` = goal range kinds, one per ISO week). This adds a second kind, `stock12m`, in the same file `data/ledger/forecasts.jsonl` (git-ignored).

One row per ticker per ISO week:

| field | meaning |
|---|---|
| `made`, `week`, `kind`, `days` | as today; `kind = "stock12m"`, `days = 252` |
| `ticker` | the stock (new field; absent on old rows) |
| `expected` | `combined`, `anchor`, `analyst`, `signal` from `expected.combine`, as returns in euros |
| `group` | verdict group on `made` (`today[t]["group"]`) |
| `target` | `target_mean`, `price` (both in the stock's quote currency), `upside`, `realistic` |
| `currency` | quote currency of `target` |
| `scored` | `null` until scored |

No amounts, holdings or weights in these rows. Tickers only.

- Dedup key becomes `(kind, ticker, week)`; old rows read with `ticker = None`, so the goal rows behave as before.
- Rows are written only when the build date is the last full close (the same `record` guard the goal ledger uses), so a mid-day run never stores a half day.
- Only tickers in `expected` (USD or EUR quoted, not excluded) get a row.

## Scoring (point in time)

A row is scored when 252 trading days have passed after `made`, using only closes up to that end date.

- `realised`: total return in euros over those 252 days (the same EUR panel as the expected return).
- `spy`: SPY total return in euros over the same days.
- `error = realised − expected.combined`.
- `call_right`: the row expected the stock to beat the SPY anchor (`combined > anchor`) and it did (`realised > spy`), or expected not to and it did not.
- `target_reached`: the split-only price change from `made` to the end date is at least the analyst upside (a ratio, so a split in between does not matter).
- `realistic_error` = that price change − `realistic`.
- `call_right` is null when the expected return equals the anchor (no direction).

No look-ahead: the expected value, group and target come from the row as stored; scoring never recomputes them.

## Overlap

Weekly calls on one stock share most of their year. The headline figures count a stock's next call only after its previous counted call was checked; the table still shows each stock's latest checked call. Review finding, 2026-11-25.

## Forecasts page block

New section after "Expected return, 12 months": **"Our 12-month calls, checked"**.

- Until 5 rows have matured (`SHOW_FROM`): a designed empty state. It says how many calls are saved, the first date, and when the first ones mature. No table.
- After that, a headline line: calls checked, share where the beat-SPY call was right, mean error and mean absolute error of the expected return, and how often the analyst target was reached.
- A table, one row per ticker (latest matured call): made, expected, realised, error, vs SPY, call right, target reached. Currency stated in each column header. Sortable headers in the screener table language.
- Source and caveat line: these are the desk's own past numbers, few calls carry little weight, not investment advice. No promise wording.
- Checked at 1280 px and 390 px.

Layout: mockup B, the page's existing `.facts` row (checked, beat-SPY right, typical miss, analyst target reached) above the table. Error and vs-SPY columns are percentage points.

## Code

- `ledger.py`: `make_stock_row`, key with `ticker`, `score_stock(path, eur_panel, spy_eur, load_close)`, `stock_summary(rows)`.
- `forecasts.py`: after `expected` is built, record `stock12m` rows (guarded), score matured ones, put `stock_summary` into `forecasts.json` as `ledger`.
- `views/forecasts.py`: `_ledger(d)` section; `forecasts.js` only sorts and formats.
- `docs/data-contract.md`: the new row kind and the `ledger` key.

## Tests (invented prices only, written first)

- Row has every field and no amount or weight field.
- Dedup per `(kind, ticker, week)`; two tickers in one week both saved; old goal rows still dedup by week.
- Not recorded when the build date is not a full close.
- Scoring waits for 252 days; scores realised, spy, error, call_right, target_reached on a hand-checked series.
- Scoring uses only closes up to the end date (a later price spike does not change the score).
- Summary counts and `show` flip at 5 matured rows.
- View: empty state text before 5 rows, table and headline after, currency in headers, not-advice line present.

## Not in this round

Weighting the expected return by its own record (that belongs to the allocation design), a per-stock line on the Analysis page, and charts of the record over time.
