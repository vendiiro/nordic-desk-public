# Exposure, screens and diversifier search: design

Status: draft, 2026-12-02. A research aid, not investment advice. Source of numbers: each page names its own.

## Goal

Find candidates with well-documented stock-selection methods, then order them by how they would change the risk of the
portfolio the user actually holds. The portfolio comes from the existing holdings import (Nordnet PDF/CSV), so the same
steps work for anyone who imports a file; nothing here is tied to one person's holdings.

## Parts

1. **Exposure** (`exposure.py`): concentration on top of `lookthrough.look_through`: effective number of positions
   (1 / sum of squared shares), largest company, top-3 share, sector shares. Money a fund does not break down is reported
   separately and never spread. Sectors come from `fundamentals` data.
2. **Screens** (`screens.py`, later PR): Piotroski F-Score, Greenblatt Magic Formula, Acquirer's Multiple and Conservative
   Formula, computed from `fundamentals.py` inputs. The four are the ones compared in Schwartz and Hanauer (SSRN 5043197).
3. **Diversifier search** (`diversifier.py`, later PR): for each candidate, the change in portfolio volatility and maximum
   drawdown from adding a small amount (marginal risk contribution). Ranked after the screens, with the expected return
   shown separately, not mixed into one score.

## Data limits for the screens

`screens.py` is pure maths on statement lines (net income, cash flow, assets, long-term debt, current assets and
liabilities, shares, gross profit, revenue, EBIT, net PPE). Yahoo's annual statements reach back about four years, so the
screens can score today's candidates, but a point-in-time backtest of them needs a longer statement history (for example
SEC filings). Until then a score is a research aid for the latest reported year, and the validation below is not claimed.

## Validation

- Point in time: fundamentals only after their release date; no look-ahead.
- Walk-forward with the rules fixed before the run; report deflated Sharpe and an FDR correction when several screens or
  combinations are tried. Report weak or reversed results too.
- Sensitivity to start date, rebalance interval, portfolio size and candidate count.
- Known limits: survivorship bias, Yahoo is unofficial, no analyst source for Helsinki, fund top holdings cover only the
  published top 10.

## Privacy

Only tickers leave the machine. No holdings values, amounts or account numbers in tracked files, tests, docs or commit
messages; tests use invented values.

## Order of work

1. `exposure.py` with tests (this PR), then an Analysis-page panel after a mockup.
2. `screens.py` and a `nordic-desk screens` command.
3. `diversifier.py` and a "Diversifiers" list on the Ideas page.
4. Validation run on the owner's machine and a Methods-page row.

## Open questions

- Which concentration measure leads the panel: effective positions or correlation groups?
- How strict the technology cap is when looked through funds.
- Broker formats other than Nordnet need an import profile; which ones matter first?
