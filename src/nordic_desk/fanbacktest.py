"""Does the fan's 10 % to 90 % band hold about 80 % of what happened?

For every month-start in a price history the model is fitted on the daily returns up to that day only (five years at most),
its 10th, 50th and 90th percentile growth over the next 252 trading days are taken, and the growth that really followed
is compared with them. The Bayesian GBM (the desk's prior) and a plain GBM fitted on the same window are scored side by side.

Read it with care: the starting months overlap (a year-long outcome is shared by twelve of them), so the effective number
of independent tests is far smaller than `n`; the tickers are today's, so past winners are over-represented; and a
bull market makes every upward forecast look good. A research aid, not investment advice.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from . import prices
from .fanmodels import DAY, Prior, bayes_gbm, gbm

HORIZON = DAY
STEP = 21          # a new origin about every month
MIN_HISTORY = DAY  # a year of returns before the first forecast
WINDOW = 5 * DAY
QS = (0.1, 0.5, 0.9)
PRIOR = Prior(drift=math.log(1.065), vol=0.25, drift_years=5.0, vol_years=1.0)  # the same one the stock page uses


def backtest(close: pd.Series, prior: Prior = PRIOR, horizon: int = HORIZON, step: int = STEP) -> list[dict]:
    """One row per origin: the two models' quantiles (growth multiples) and the growth that followed."""
    c = close.dropna()
    lr = np.log(c).diff().to_numpy()
    rows = []
    for i in range(MIN_HISTORY, len(c) - horizon, step):
        past = lr[max(1, i - WINDOW + 1): i + 1]  # returns up to and including day i, never later
        if len(past) < MIN_HISTORY - 1:
            continue
        sd = float(np.std(past, ddof=1)) * math.sqrt(DAY)
        rows.append({"origin": c.index[i].strftime("%Y-%m-%d"), "end": c.index[i + horizon].strftime("%Y-%m-%d"),
                     "history_days": int(len(past)),
                     "bayes": {str(k): v for k, v in bayes_gbm(past, prior, horizon / DAY, QS).items()},
                     "plain": {str(k): v for k, v in gbm(float(past.mean()) * DAY, sd, horizon / DAY, QS).items()},
                     "realised": float(c.iloc[i + horizon] / c.iloc[i])})
    return rows


def _pin(q: float, pred: float, y: float) -> float:
    d = math.log(y) - math.log(pred)
    return max(q * d, (q - 1) * d)


def summary(rows: list[dict], model: str) -> dict:
    """Share inside the 10-90 band (80 % is right), share below and above it, and the mean pinball loss on log growth."""
    n = len(rows)
    if not n:
        return {"n": 0, "coverage": None, "below": None, "above": None, "pinball": None}
    lo = sum(r["realised"] < r[model]["0.1"] for r in rows)
    hi = sum(r["realised"] > r[model]["0.9"] for r in rows)
    pin = np.mean([sum(_pin(q, r[model][str(q)], r["realised"]) for q in QS) / len(QS) for r in rows])
    return {"n": n, "coverage": 1 - (lo + hi) / n, "below": lo / n, "above": hi / n, "pinball": float(pin)}


def run(tickers: list[str], root: Path = prices.ROOT, prior: Prior = PRIOR) -> dict:
    """The score per ticker and for all of them pooled. Tickers with under two years of prices are skipped."""
    per, pooled = {}, []
    for t in tickers:
        rows = backtest(prices.load(t, root), prior)
        if rows:
            per[t] = {m: summary(rows, m) for m in ("bayes", "plain")}
            pooled += rows
    return {"per_ticker": per, "pooled": {m: summary(pooled, m) for m in ("bayes", "plain")},
            "tickers": sorted(per), "horizon_days": HORIZON, "step_days": STEP,
            "note": "Monthly origins overlap, so the effective sample is much smaller than n; today's tickers flatter the result."}


def page_summary(res: dict | None) -> dict | None:
    """The few numbers the stock page's Methods tab quotes, from a `run` result (or None when there is none)."""
    if not res or not res.get("pooled", {}).get("bayes", {}).get("n"):
        return None
    b, p = res["pooled"]["bayes"], res["pooled"]["plain"]
    return {"n": b["n"], "stocks": len(res["tickers"]), "coverage": b["coverage"], "below": b["below"], "above": b["above"],
            "plain_coverage": p["coverage"], "pinball": b["pinball"], "plain_pinball": p["pinball"]}
