# Allocation page: target weights and buy-only split (design, 2026-11-25)

Status: approved by the owner 2026-11-25. Layout redesigned the same day at the owner's request (see "Page, round 2"): the first build (mockup B) read poorly and lacked charts that support or question the allocation. Follows the forecast ideation doc (step 2 after goals and the ledger) and the owner's picks of 2026-11-25:

1. Both: target weights for the whole portfolio, and a buy-only split of new money towards them. Sells are shown, never recommended.
2. Universe: holdings plus Ideas cards (the same set as `nordic-desk plan`).
3. No per-stock weight cap. The technology cap from `config/target.toml` (`tech_max`, 50%) stays.
4. A new Allocation page, linked from Today.

## Why

`plan.py` today splits new money to lower volatility only: it ignores what the desk expects from each stock. The Forecasts page has a 12-month expected return per stock, and the ledger now records how good those numbers are. Black–Litterman joins the two: it starts from a neutral market view and tilts it only as far as the desk's own views are trusted.

## Method

All returns in euros, total return, daily data up to the last full close (`last_full_close`), never later.

1. **Covariance: Ledoit–Wolf shrinkage** (Ledoit & Wolf 2004, constant-correlation target) of up to 3 years of daily returns, at least 1 year; annualised ×252. A stock with less than a year of prices is left out and listed with the reason. Written in numpy (no new dependency).
2. **Neutral prior: market-implied returns** π = δ Σ w_mkt + cash rate (2%, so the prior sits on the views' total-return level), with w_mkt the market-cap weights of the universe (`marketCap` from the fundamentals cache, converted to euros). A ticker without a market cap (funds, ETFs) gets the median cap of the rest. δ = 2.5 (config, `[allocation] risk_aversion` in `config/analysis.toml`).
3. **Views: one absolute view per stock**, the Forecasts page's `expected.combined` (12-month expected return). Uncertainty Ω = diag(P Σ Pᵀ)·(1 − c)/c, so one view on its own moves its stock the view weight c (0.5) of the way. (Review 2026-11-25: with He–Litterman's Ω = diag(τPΣPᵀ) τ cancels out of the mean, so τ was not a real setting.) A stock without an expected return has no view and keeps the prior.
4. **Posterior returns** μ_BL by the standard Black–Litterman formula.
5. **Target weights**: maximise wᵀμ_BL − δ/2 · wᵀΣw over the invested part, long only, weights sum to 1, technology share ≤ `tech_max`. SLSQP from scipy, like `optimise_allocation`. Cash is left out of the weights and stated beside them.
6. **Buy-only split of new money A**: choose purchases x ≥ 0 with Σx = A that bring the weights after the purchase closest to the targets (least squares on weights), technology share not raised above the cap. Precomputed for the amounts in `card_amounts` (1,000–5,000 €), so the page script only picks a set.
7. **Shown, not recommended**: the sells it would take to reach the targets fully, as a muted column with a line saying the desk does not suggest selling (taxes, costs, and the model's own error).

## Page: `allocation.html`

Layout: mockup B. Content:

- Headline: where the next money goes for the selected amount (amount selector, default `card_default`).
- Table: stock, now %, target %, difference (pp), buy € for the amount, "would sell" (muted), view used (expected 12 m) and prior. Holdings and Ideas marked; sortable headers like the screener.
- Facts row: expected volatility and expected return of the portfolio now, after the purchase, and at the targets; technology share against the cap.
- A concentration note when one stock's target is above 25%: there is no per-stock cap by the owner's choice, so the page says it plainly.
- Method and caveats: shrinkage, the neutral prior, how much the views move it (τ), that views come from the Forecasts page and that the desk's own record of them starts in about a year (link to the ledger block). Source line and "not investment advice". No promise wording.
- Today page: one line with the top buy for the default amount and a link.
- Checked at 1280 and 390 px.

## Page, round 2 (owner's picks 2026-11-25)

All four charts, layout A (one question per section) with B's four now → target numbers on top:

- Lead sentence for the selected amount, then four numbers now → target: expected volatility, expected return, largest share of risk, technology (of the modelled weights).
- 1. Where does the next money go? Amount selector, buy bars, and the volatility, return and technology after this buy.
- 2. What would change? Weights now → target and share of the portfolio's risk now → target (paired bars).
- 3. Is it worth it? Expected return against risk (stocks, the best mixes, now / after / targets) and the last years with today's and the target weights, with the fall from each high. The history is labelled as looking back with today's targets.
- 4. What if the views are wrong? Target weight with no views, halfway (used) and fully trusted views per stock; the concentration note.
- Each chart has one plain sentence from the numbers (`takeaways`). The full table and the method sit in collapsed sections.

## Round 3: you steer the candidates (owner's picks 2026-11-25, brainstorm after PR 13)

Layout (owner's pick from mockups A–E): **D**, in the tone of the Forecasts page. A hero with the add box, the euro amount, a one-line summary and four now → after facts; below it the candidate list on the left and, beside it and sticky, the weights chart (now, after this buy, target tick) and the return–risk map (now, your split, the model's split, targets). Risk shares, history and the views chart sit in one collapsed section under them. On a phone everything stacks.

The owner looked at round 2 with real data and asked for a new brainstorm. Picks, in order:

1. **Main job:** where the next money goes, and the owner steers it, not only the model.
2. **Model suggests, you edit:** the model proposes candidates and a split; the owner can **remove** a stock (never bought), **lock** one (always gets part of the money) or **add** one (search), and the split is recomputed.
3. **Candidates:** holdings + Ideas cards + anything found with the US search from PR 13, with **sector filter buttons** (only buys in the chosen sectors; holdings outside them still count for the weights and risk).
4. **Why:** a short reason on every candidate row (its 12-month view, what it does to risk, the gap to its target), with the four round-2 charts below, all following the edits.
5. **Edits remembered** in a local git-ignored file (`config/allocation.local.toml`), with a "Reset to the model's suggestion" button.

### Weekly refresh (owner's pick)

Ideas cards and the candidates refresh once a week by themselves: a `nordic-desk weekly` command runs `update` → `build` → `ideas` → `plan` → `site` in order, and a Windows Task Scheduler entry (set up with a documented one-line `schtasks` command, not by the desk itself) runs it weekly. The Allocation and Ideas pages show the date of the last refresh and say when it is over 8 days old.

### How it works

- `site` still writes the default (no edits applied, or the saved edits applied) into `allocation.html`, so the page shows something without the server.
- `serve` adds `/api/allocation` (GET, `X-Desk` header as the other routes): query `drop`, `lock`, `add` (tickers), `sectors`; it validates tickers, applies the edits to the same `build_allocation`, saves them to `config/allocation.local.toml`, and returns the same JSON as `allocation.json`. `reset=1` clears the file. An added stock is fetched like `/api/stock` (only the ticker goes out) and needs a year of prices, else it is listed under "left out" with the reason.
- **Remove**: the stock gets no buy; a held one keeps its weight (sells are still only shown). **Lock**: the stock gets at least 10% of the amount (`[allocation] lock_min`), even if the model would give it nothing; the page says when a lock pulls the split away from the targets. **Sectors**: buys only in chosen sectors; the targets are still computed for the whole set, so the page can say what the filter costs.
- Sectors from the fundamentals cache (`sector`), "Other" when missing; holdings flagged tech keep the tech cap as now.
- The page script only sends the edits and redraws: every number still comes from Python and is tested.

### Page

1. Lead sentence and the four now → target numbers (as round 2).
2. **Candidates:** sector buttons, search box, then one row per candidate: ticker, sector, buy for the amount, a one-line reason ("view +12%, lowers risk, 9 pp under target"), and Remove / Lock buttons. Removed ones fold into a "Removed (n)" line that can bring them back. "Reset to the model's suggestion" under the list.
3. Amount selector and the buy bars.
4. The round-2 charts (what would change, is it worth it, what if the views are wrong), following the edits, with a note when the edits move the split away from the model's targets ("your locks add 0.4 pp of volatility").
5. All numbers and method, collapsed.

### Tests (first)

Edits applied in `build_allocation` (drop gives no buy, lock gets at least `lock_min`, sector filter limits buys, add with too short a history is left out), edits file round trip and reset, `/api/allocation` validation and header check, view rows with reasons and buttons, no promise wording.

## Code

- `allocation.py`: `ledoit_wolf(returns)`, `implied_returns(cov, w_mkt, delta)`, `posterior(pi, cov, views, tau)`, `target_weights(mu, cov, delta, tech_mask, tech_max)`, `buy_only(values, targets, amount, tech_mask, tech_max)`, `build_allocation(...)` writing `out/allocation.json`.
- `views/allocation.py` + a small `allocation.js` (picks the amount set, sorts); `views/site.py` adds the page and the nav item; `views/today.py` the line.
- `config/analysis.toml` `[allocation]`: `risk_aversion = 2.5`, `view_weight = 0.5`, `cash_rate = 0.02`, `years = 3`.
- Holdings weights at the close (`value_now`, added to `desk.json`), not the report date. Nothing modelled, or no shared year of prices: the page says so instead of failing.
- `docs/data-contract.md`: `allocation.json`.

## Tests (invented prices only, written first)

- Ledoit–Wolf: shrinkage between 0 and 1; result symmetric positive definite; a known small case against a hand calculation.
- Implied returns reproduce π = δΣw; with no views the posterior equals π and the targets equal the market weights (when the tech cap does not bind).
- A positive view on one stock raises its target; a higher τ moves it further.
- Targets: long only, sum 1, tech share ≤ cap; with the cap binding, it sits at the cap.
- Buy-only: no negative purchase, sums to the amount, moves every weight towards its target, never raises tech above the cap when another choice exists.
- Point in time: prices after the close are not used.
- Privacy: tests use example holdings only; no real values in tracked files.
- View: sections, amount sets, "would sell" marked as not suggested, concentration note above 25%, not-advice line, no promise words.

## Not in this round

Scaling Ω by the ledger's measured error (needs a year of checked calls), stress tests, rebalancing bands, taxes and fees.

## Round 4: a basket and what it does (owner's picks 2026-11-25, after the round-3 preview)

The round-3 page was too broad to be useful. The owner wants one simple thing: see how the portfolio changes when stocks are added.

Owner's picks (multiple-choice cards):
1. **A basket**: several stocks, each with a euro amount. The page shows their combined effect.
2. **Four numbers + one chart**: expected volatility, expected return (12 m), technology share and largest weight, each now → after; one chart of stock weights now and after the basket.
3. **The model on one button**: the basket starts empty; "Fill with the model's split" puts the model's buy-only split of the default amount (Ideas card amount, €2 000 unless set) into it, and the owner edits from there. Nothing else of the model shows.
4. **Picking**: buttons for the owner's holdings ("Yours") and Ideas, plus a search for any US stock or ETF (the universe list from PR 13).
5. **Layout B** (mockups `/mnt/project-files/mockups/allocation/v4/`): "Add to the basket" and "Your basket" on the left; "What the basket does to your portfolio" on the right, sticky while scrolling. On a phone they stack.

Gone from the page: target weights, reasons, lock/remove, sector chips, risk-share, history, views and return–risk charts, the numbers table and the method text. The maths in `allocation.py` stays (the fill button and the four numbers use it); the round-3 edit options stay inside `build_allocation` but the page no longer sends them.

### Numbers

- A basket is `{ticker: euros}`. Its effect is `build_allocation` with every basket amount fixed and nothing else bought (edit `only`), at amount = basket total.
- Now → after, as before: volatility and expected return of the modelled holdings (Black–Litterman returns; money not spent counts as cash), technology share of the whole account including cash, largest single weight with its ticker.
- Weights chart: every holding and basket stock, now and after, sorted by the weight after; basket stocks show "+€amount".
- A searched stock is fetched on demand (ticker only) like round 3 and labelled "searched"; if it lacks a year of euro prices its row says so and its euros count as cash in the numbers. A basket holds at most 30 stocks and €1 000 000.
- Empty basket: the four numbers show today only and the chart shows today's weights; the lead says to add stocks or use the button.

### Storage and server

- The basket is saved in git-ignored `config/allocation.local.toml` as a `[basket]` table; "Clear" empties it.
- `nordic-desk serve` route `/api/allocation?basket=T:800,U:700` recomputes, saves and returns the page data; a bad ticker or amount (not 1..1 000 000 euros) is 400. Without the server the page shows the saved basket and says editing needs `nordic-desk serve`.
- The Today page's "Next money" line keeps showing the model's split (`model_buy`), not the basket.

### Not doing

- Sells, per-stock caps, target weights on the page. Backtests of the basket.
