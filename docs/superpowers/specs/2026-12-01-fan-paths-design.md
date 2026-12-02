# Stock-page fan: simulated paths and data checks (design)

Design D from the owner's mockup round (2026-12-01): a path fan on the stock page with end-point bars, a range table,
the analysts' target on the same scale, a Methods tab and a Sources tab. This spec covers the numbers (PR 35, no UI).
The page itself follows in PR 36, the Methods page and Sources tab in PR 37, the consensus history in PR 38.

## Fan paths (`fanpaths.py`)

- 200 paths per horizon (1, 3, 5 years). Each path draws its own daily variance (inverse-gamma) and drift (normal) from the
  normal-inverse-gamma posterior in `fanmodels`, then walks with them. The end values follow the Student t of
  `fanmodels.bayes_gbm`, so picture and numbers agree (tested against 40 000 paths within 3 %).
- Fortnightly steps for one year, monthly for longer: about 24 000 numbers per stock, stored as growth multiples with two
  decimals, about 120 kB in the stock's page.
- Seed = CRC32 of ticker and the desk's date: the same day gives the same paths.
- Probabilities (above today's price, down more than 20 %, above the analysts' median and high, the target's percentile)
  come from the t distribution, not from counting paths, so they do not move with the seed.
- Prior: market anchor 6.5 % a year, volatility 25 %, worth 5 and 1 years of data. Fewer than 252 daily returns sets
  `short_history`, and the page shows a tag.
- Data: five years of daily total-return log returns; price scale from the split-only close, the same scale as the
  analysts' targets.

## Data checks (`datachecks.py`)

Each check returns ok, warn, hidden or na with a reason. A hidden check hides the number and shows why.

| Check | Rule |
|---|---|
| Target near price | low, median, mean, high within 0.2x to 5x of the price |
| Target order | low <= median <= high |
| Same currency | target currency equals the price currency |
| Enough firms | at least 3 |
| Fresh | newest action at most 90 days old (warn) |
| Price matches second source | within 0.5 % (warn; the second source is looked up for the opened stock only, later PR) |
| Own mean vs Yahoo | within 15 % (warn; needs the stored Yahoo summary, later PR) |
| Company: P/E positive, market cap, ROE <= 100 %, financial currency equals price currency | hidden when it fails |

No analyst data (Helsinki listings) is not an error: the page says "no analyst data" and draws no target.

## Not in this PR

UI, the Methods page, the second price source (Alpha Vantage, opened stock only, cached), the Yahoo summary cross-check,
a hand check of ten tickers against Yahoo's site and one other public source.

A research aid, not investment advice.
