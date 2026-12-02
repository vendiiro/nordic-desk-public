# Design round 5: the pages round 4 did not reach

Date: 2026-11-26. Branch `design-round-5`, off `main` (round 4, PR #8, is merged).

## Scope

Round 4 reworked Today, Desk, Impact, Compare and the single-stock Analysis page. Round 5 covers the rest:
Ideas (`cards.html`), the Analysis screener (`analysis/index.html`), Forecasts, Goal and Allocation, plus the
one thing every page shares, the masthead.

Open PR #17 (themes and the app opener) edits `core.page()`, `core.nav()`, `today.py` and `site.py`. This round
stays out of those lines so the two can merge in either order: a new `masthead()` helper calls `nav()` instead of
changing it, and `today.py` is left alone (it already has the right masthead).

## Critique (invented-data demo, 1280 × 800 and 390 × 844)

| Page | Finding | Severity |
| --- | --- | --- |
| All but Goal, Allocation, Today | Masthead says "Huurre", the old look name, not the product name Nordic Desk. | High: brand |
| Ideas, Analysis, Forecasts, Allocation | No status line (US close, New York open, EUR/USD); each page builds its own header. | Medium: consistency |
| All, phone | Nav wraps to two rows and pushes content down about 120 px. | Medium |
| Analysis screener, phone | A bare link list: no verdict, no move. The phone sees nothing the desktop table knows. | High |
| Analysis screener, phone | Name equal to ticker shows twice ("AAPL AAPL"), a round-4 bug fixed elsewhere but not here. | Low |
| Analysis screener, desktop | Long names cut to "Nordnet Suom…" while the table has room. | Low |
| Ideas | Search panel leaves about 60 px of empty box under the chips. | Low |
| Ideas | Rows do not use the screener's language: no verdict tag, no held tag, status as loose text. | Medium |
| Ideas, phone | Group tabs run off the right edge with no hint they scroll. | Medium |
| Forecasts | Header line says "built 2026-11-26" instead of the price close and refresh state the other pages show. | Low |
| Allocation | Empty basket text breaks after the amount and leaves a lone full stop on its own line. | Low |
| Allocation | Ticker chips in the mono face read as code, unlike the chips elsewhere. | Low |

## Design

1. **One masthead.** `core.masthead(current, meta=None, root="")` returns the header: "Nordic Desk" mark linking
   home, `nav(current)` with paths prefixed by `root` (Analysis pages sit one folder down), and `clock(meta)` when
   a meta is known. Every page except Today uses it. On the phone the nav is one row that scrolls sideways with a
   fade at the right edge, and the current tab is scrolled into view.
2. **Analysis screener on the phone:** the verdict list. Rows grouped as before (Holdings, Watchlist, Ideas), each
   row a 44 px+ link with name, ticker (once), the verdict tag, the one-day move and expected 12 m. Desktop table:
   names wrap to two lines instead of cutting, ticker shown once when it equals the name.
3. **Ideas in the screener language:** each row gets the verdict tag from `analysis_index.json` and a held tag
   when owned; the coverage status becomes a neutral tag. The search panel shrinks to its content. Group tabs
   scroll in one row on the phone with the same fade as the nav.
4. **Small fixes:** Forecasts header shows the close date like the other pages; Allocation empty basket is one
   sentence; Allocation chips use the body face with the ticker in mono only for the symbol.

Every number stays computed in Python. No new data, no new calls out.

## Tests (written first)

- `masthead()` names Nordic Desk, marks the current tab, prefixes paths with `root`, includes the clock only with meta.
- No page in the demo site carries the word "Huurre" in its masthead.
- Analysis index phone list carries a verdict tag per row and shows a ticker once when it equals the name.
- Ideas rows carry the verdict tag and a held tag when verdicts are passed; still render without them.
- Allocation empty basket sentence has no lone full stop.

## Verification

Invented-data demo site, Playwright at 1280 × 800 and 390 × 844: no horizontal page overflow, nav on one row
on the phone, screenshots compared before and after. Privacy: the diff holds no holdings values.
