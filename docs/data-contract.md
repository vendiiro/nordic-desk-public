# Data contract: `out/desk.json`, `out/aamu.json` and `out/goal.json`

Written by `nordic-desk build`. The front end reads these files. Fractions are plain numbers (0.123 = 12.3%); money is in euros unless the key says `usd`; dates are `YYYY-MM-DD`. All three files are git-ignored because they hold real holdings.

The test `tests/test_build.py` checks that the top-level keys below are exactly the keys in each file.

## desk.json

- `meta`: `close` (last US close used), `built` (UTC timestamp), `holdings_as_of`, `eurusd` (USD per EUR at `close`), `source`, `skipped` (watchlist tickers left out for lack of a year of prices).
- `watchlist`: list, one row per watchlist ticker: `ticker`, `held` (bool), `last_usd`, `d1`, `w1`, `m1`, `m3`, `m6`, `ytd`, `y1`, `hi_usd`, `lo_usd`, `pos` (0 to 1 in the 52-week closing range), `vol` (21-day, annualised), `mdd` (worst fall over the year), `beta` (to SPY, in USD), `spark` (last 64 closes, USD).
- `detail`: object keyed by ticker: `dates`, `close_usd` (last 253 closes), `spy_scaled` (SPY scaled to the stock's first close), `facts` (`name`, `sector`, `industry`, `market_cap` USD, `pe_trailing`, `pe_forward`, `dividend_yield` in percent, `earnings` date; any may be null; `{}` when Yahoo gave nothing).
- `compare`: `dates`, `series` (ticker to list, rebased to 100 at the first date), `spy` (same for SPY).
- `portfolio`: `value` (positions revalued at `close` plus cash and unmodelled), `value_report` (sum at the report date), `cost` (positions only, no cash), `unrealised` (`value` − `cost` − cash), `cash`, `vol`, `beta`, `worst`, `ret`, `tech`, `enb`, `history` (`dates`, `value`: today's positions valued over the window), `spy_history` (same money in SPY, in euros).
- `impact`: `window` (`start`, `end`), `holdings` (list sorted by risk share: `name`, `ticker`, `note`, `value`, `weight`, `risk`, `vol`, `corr`, `down`, `ret`, `tech`), `unmodelled` (list of `name`, `value`; counted as zero return), `candidates` (list of `ticker`, `vol`, `corr`, `down`, `ret`), `scenarios` (list; adds: `id` = `add-<ticker>-<amount>`, `kind`, `ticker`, `amount`, `own_risk`; sells: `id` = `sell-<ticker>`, `kind`, `ticker`, `name`, `amount`; both: `vol`, `beta`, `worst`, `ret`, `tech`, `enb`, `total`).
- `lookthrough`: funds opened up into their published top holdings (Yahoo; `holdings_from` in `config/instruments.toml` names a stand-in fund): `top` (up to five, largest first: `key`, `name`, `share`, `direct`, `via_funds`, all shares of the portfolio), `not_broken_down` (share in funds outside their published top holdings or without data), `no_data` (held tickers without holdings data), `source`.
- `forecast`: next 21 trading days with today's positions: `horizon_days`, `sigma_daily` and `vol_ann` (EWMA, lambda 0.94), `value`, `low` and `high` (95% range in euros), `backtest` (`n` days, `hits`, `rate`, `expected` 0.05, `p_value` Kupiec, `start`) over all history the holdings share.
- `record`: `null` without `--record`; otherwise `dates`, `value`, `deposits`, `twr` (growth of 1), `spy` (SPY in euros, growth of 1 on the same dates), `vol_1y` (weekly, annualised over the last 52 weeks).

## aamu.json

- `meta`: same as in desk.json.
- `portfolio`: `value`, `overnight` (euros), `overnight_pct`, `since_cost_pct`, `fx_effect_1d` (part of the overnight move that came from EUR/USD).
- `spy_overnight`: SPY's last daily return in euros.
- `movers`: `up` and `down`, three watchlist rows each (`ticker`, `d1`, `last_usd`).
- `tiles`: list per watchlist ticker: `ticker`, `last_usd`, `y1`, `rebased` (one year, 100 at the start, all on one scale).

## goal.json

Written by `build` from `goalrange.build_goal` (spec `docs/superpowers/specs/2026-11-25-goal-range-design.md`). Values are in euros, fractions plain.

- `available`: false when only excluded test positions are held; then only `why` follows.
- `close`, `value` (today's total, including cash and excluded positions), `excluded`, `goals_file` (whether `config/goals.local.toml` was read).
- `history_start`, `history_end`, `history_years`: the common daily history the paths are drawn from.
- `drift` (stated yearly return of the invested part), `invested` (share of the value in modelled positions; the paths centre on `invested` × `drift` because cash earns 0%), `sensitivity` (0.02), `n_paths`, `block` (days per block), `horizon_years`.
- `start_value` (`value` + lump), `monthly`, `lump`, `contributions` (money put in by each year end, start value included).
- `years`: list per year: `year`, `date`, `p5`, `p25`, `p50`, `p75`, `p95` (value with savings), `growth` (quantiles of the return without new money, keyed `"0.05"` to `"0.95"`).
- `goal`: null without a target; else `target`, `year`, `years_ahead`, `note` (why the chance is missing), `prob`, `prob_low`, `prob_high` (drift −2 / +2 points), `monthly_50`, `monthly_75` (monthly saving for an even and a three-in-four chance).
- `drawdown`: `limit`, `prob_exceed`, `p50`, `p95` (largest fall of the invested value along the way, savings removed).
- `anchor`: SPY's yearly return in euros over the stored history (`rate`, `from`, `to`), for reference only.
- `backtest`: null under four years of history; else `n`, `inside_90`, `inside_50`, `p_90`, `p_50` (Kupiec), `n_independent`, `start`, `end`.
- `ledger`: `matured`, `held`, `pending`, `show` (from 5 matured rows), `by_kind`, `first`; per-stock `stock12m` rows are left out. Rows are in `data/ledger/forecasts.jsonl`.

## forecasts.json: `ledger`

Written by `site` (`forecasts._ledger`, spec `docs/superpowers/specs/2026-11-25-stock-ledger-design.md`); null when no ledger path is given.

- Rows of kind `stock12m` in `data/ledger/forecasts.jsonl`, one per ticker per ISO week, saved only on a full close: `made`, `week`, `days` (252), `ticker`, `expected` (`anchor`, `analyst`, `signal`, `combined`, `pieces`, euros), `group` (verdict group), `target` (`target_mean`, `price` in the listing currency, `upside`, `realistic`) or null, `currency`, `scored`.
- `scored`: `end`, `realised` and `spy` (total return in euros), `error` (realised − combined), `call_right` (beat-SPY call: combined above the anchor matches realised above SPY; null when combined equals the anchor), `target_reached` (split-only price change from `made` to `end` at least the analyst upside, so splits do not matter; null without a target or prices), `realistic_error` (that change minus `realistic`).
- Rows are saved only for stocks with no bar after SPY's last close, and only on a full close.
- Summary key `ledger`: `saved`, `pending`, `checked` (non-overlapping: a stock's next call counts once its previous counted call was checked), `checked_all`, `show` (from 5 non-overlapping checked), `note` (`"open session"` when this run saved nothing for that reason), `first`, `first_due` (earliest running call plus a year), `calls` (non-overlapping calls with a direction), `right`, `mean_error`, `mae`, `targets` (`checked`, `reached`), `rows` (latest checked call per ticker: `ticker`, `made`, `expected`, `realised`, `spy`, `error`, `call_right`, `target_reached`).

## Method notes

- Risk weights use the holdings values from the Nordnet report date; `portfolio.value` revalues the same positions at `close`. The risk window is the 252 daily returns ending at `close`.
- Watchlist metrics are in USD (log returns for `vol` and `beta`); portfolio risk is in euros with simple returns.

## cards.json

Written by `nordic-desk card` and `nordic-desk ideas` (merged on each run).

- `meta`: `close`, `built`, `default_amount` (the amount selected when the page opens, from `card_default` in `config/target.toml`).
- `groups`: `diversify`, `growth`, `searched`, each a list of tickers.
- `cards`: object keyed by ticker: `name`, `sector`, `industry`, `currency`, `type` (`EQUITY` or `ETF`), `size` (`large`, `mid`, `small` or null), `market_cap`, `results` (list of `year`, `revenue`, `net_income`, listing currency), `price` (`dates`, `close`, `spy_scaled`, `ret`, `worst_fall`; up to 5 years), `analysts` (`count`, `rating_share`, `target_mean`, `target_low`, `target_high`, `upside`, `buy_below`, `sell_above`, `status`), `impact` (null or `corr`, `down`, `before`, `expected_before` {`value`, `covered`}, `amounts` keyed by the amounts in `card_amounts` (`config/target.toml`; default "500", "1000", "2500", "5000") with `vol`, `beta`, `worst`, `enb`, `tech`, `expected`, `own_risk`), `impact_note`.
- `lookthrough` on each card (null when the portfolio comparison is not available): funds looked through with their published top holdings (Yahoo). `focus` (company keys: the candidate itself, or for a fund the three companies it adds most money to), `names` (key to name), `before` (key to portfolio share now), `amounts` (amount to {key: share after}), `not_broken_down` (share of the portfolio in funds outside their published top holdings, or in funds without holdings data), `no_data` (held tickers with no holdings data). Company keys are Yahoo symbols; only listings and share classes in `SAME_COMPANY` (`lookthrough.py`) are joined (`ASML.AS` is `ASML`, `GOOG` is `GOOGL`), so different companies that share a base symbol stay apart.
- `brief` on each card (null until `nordic-desk brief <ticker>` has run; saved in `data/news/briefs/`): `ticker`, `name`, `model`, `written`, `cost_usd`, `range` (first and last article date, or null), `what` and `for` / `against` (up to three each) as {`text`, `sources`: article ids}, `events` ({`date`, `text`, `sources`}), `tone` (`positive`, `neutral`, `negative` article counts), `articles` (`id`, `url`, `title`, `date`, `sites`). AI-written and unchecked: it never enters any number on the card.
- `errors`: ticker to message for tickers that could not be built.
- Each card also has `price_note` (why there is no chart) and `history` (null on the first run; otherwise `since` date, `target` change of the mean target, `rating_points` change of the buy share in points, `status_before`).
- `alerts` in cards.json and the file `out/alerts.json`: cards from the latest run whose status became "below buy threshold" or "above sell threshold" since the previous snapshot (`ticker`, `name`, `now`, `before`).
- Snapshots: `data/analysts_history.csv`, one row per ticker and day (git-ignored).

## allocation.json

Written by `site` from `allocation.write_allocation` (spec `docs/superpowers/specs/2026-11-25-allocation-design.md`). Fractions plain, amounts in euros.

- `available`; when false `why` and possibly `left_out` follow.
- `close` (last full close), `holdings_as_of`, `window` (`start`, `end`, `days` of daily euro returns), `shrinkage` (Ledoit–Wolf), `settings` (`delta`, `weight` (share of the way one view moves its stock), `cash_rate`, `years`, `tech_max`), `amounts`, `notes` (cap that cannot hold, optimiser fallback).
- `rows`, one per modelled holding or idea: `ticker`, `group` (`held` or `idea`), `tech`, `now`, `target` (weights of the modelled set, summing to 1), `buy` (euros per amount, keyed by the amount as text), `would_sell` (euros to reach the target, shown only), `view` (Forecasts `expected.combined` or null), `prior` (market-implied excess return plus `cash_rate`, a total return like the views), `posterior` (Black–Litterman return), `risk_now`/`risk_target` (share of the portfolio's variance, summing to 1), `sens` (target weight with no views, with the views at `weight`, and fully trusted; null where the optimiser failed).
- `prior_from`: per ticker `market cap`, `median` (no cap) or `equal` (no caps at all).
- `left_out`: `ticker`, `why` (under a year of prices, no euro prices, price did not move).
- Holdings weights use `impact.holdings[].value_now` (revalued to the close; new in `desk.json`); market caps are converted to euros.
- `facts`: `vol_now`, `vol_after` (per amount), `vol_targets`, `ret_now`, `ret_after`, `ret_targets`, `tech_now`, `tech_after` (share of the whole portfolio incl. cash), `cash_share` (cash, unmodelled holdings and the crypto test positions).
  Also `has_holdings` (false when only ideas are modelled: the page then shows the targets alone), `top_risk_now`, `top_risk_target` (largest single risk share) and `tech_target` (technology share of the target weights).
- `sensitivity.weights`: the three view weights behind `rows[].sens`.
- `map`: `stocks` (`ticker`, `vol`, `ret` = posterior), `portfolios.now`/`portfolios.targets` and `after` (per amount) as `vol`/`ret`, `frontier` (best mixes over a range of risk aversion, sorted by `vol`).
- `history`: weekly `dates`, `now` and `targets` (growth of one euro with today's and the target weights over `window`), `dd_now`, `dd_targets` (fall from the previous high, the deepest day of each week), `worst_now`, `worst_targets` (largest fall from a previous high). The first date is the close before the first return. Looks back with today's targets: shown as such.
- `takeaways`: one sentence each for `risk`, `views`, `map`, `history`, from the numbers above.
- Round 3 (your edits): `rows[]` also carry `sector` (fundamentals, else the Ideas card, else `Other`), `state` (`removed`, `fixed`, `locked`, `added` or empty), `reason` (view · risk effect · gap to target), `model_buy` (the model's own split per amount; `buy` is the split after your edits) and `after` (weight per amount after your split).
- `edits` (`drop`, `lock`, `fixed` {ticker: euros}, `sectors`, `add`) from git-ignored `config/allocation.local.toml`; `edit_notes` per amount (what your edits change against the model's split, scaled-down locks, cash left over); `sectors` (sorted, for the filter chips); `settings.lock_min` (a lock buys at least this share of the amount).
- `facts.model_vol_after`, `facts.model_ret_after` and `map.model_after` give the model's split next to yours. `refreshed` is the last `nordic-desk weekly` date from `out/refreshed.json` (or null); `amount` is the amount last asked for in `serve`.
- Round 4 (basket): `basket` ({ticker: euros}, from `[basket]` in `config/allocation.local.toml`) and `total`; the basket's numbers are at amount = `total` (every basket amount fixed, nothing else bought: edit `only`). `facts.top_now` and `facts.top_after` (per amount) give the largest single weight as `ticker`, `w`.

