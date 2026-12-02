# Analysts panel on stock pages

Owner asked for a panel modelled on Perplexity Finance's analysis tab (2026-11-30), from the rating actions that
`ratings.py` stores.

- Ratings card: the year's grade split as Bullish / Neutral / Bearish (each firm's latest grade; the desk never
  prints buy/sell words), target range bar (low to high, median and price marked, with a key) and low, median,
  mean, high, price now.
- Recent actions card: the last 8 actions in the year, date, firm, side, "target X from Y", upside vs price; on
  phones the date and "from Y" hide. Line under it: last 90 days' raises and cuts, upgrades and downgrades.
- Note: source (Yahoo Finance rating history), firms without an action in the year are missing, link to the
  Forecasts page for how often targets were met; not investment advice.
- No panel when the ticker has no stored actions (Helsinki listings today).
- Targets are split-adjusted to match the split-adjusted latest close.
