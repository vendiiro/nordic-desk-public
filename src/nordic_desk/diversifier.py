"""Rank candidates by how much a small addition would change the risk of the portfolio actually held.

Uses the same risk maths as the Impact page (`risk.portfolio_stats`, past-year sample covariance, today's weights held fixed).
The rank is by change in volatility only; expected return is shown elsewhere and never mixed into one score.
A candidate that would push the technology share above the cap (or higher while already above it) sorts after the rest.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .risk import asset_view, portfolio_stats

MIN_DAYS = 120  # return days shared with the held stocks and the market; fewer is too little to measure


def rank_diversifiers(panel: pd.DataFrame, values: dict[str, float], cash: float, tech: set[str], candidates: list[str],
                      amount: float, tech_max: float | None = None, market: str = "SPY") -> dict:
    held = list(values)
    base_cols = [*held, market]
    base = portfolio_stats(panel[base_cols].dropna(), values, cash, tech, market)
    ranked, skipped = [], []
    for t in dict.fromkeys(candidates):
        if t in values:
            skipped.append({"ticker": t, "reason": "already held"})
            continue
        if t not in panel.columns:
            skipped.append({"ticker": t, "reason": "no prices"})
            continue
        sub = panel[[*base_cols, t]].dropna()
        if len(sub) - 1 < MIN_DAYS:
            skipped.append({"ticker": t, "reason": f"history too short ({max(len(sub) - 1, 0)} shared days, need {MIN_DAYS})"})
            continue
        before = portfolio_stats(sub[base_cols], values, cash, tech, market)  # same days as the candidate, so the change is fair
        after = portfolio_stats(sub, {**values, t: amount}, cash, tech, market)
        corr = asset_view(sub, t, after)["corr"]
        cap = None if tech_max is None else max(tech_max, before.tech)
        ranked.append({
            "ticker": t, "vol_after": after.vol, "d_vol": after.vol - before.vol,
            "worst_after": after.worst, "d_worst": after.worst - before.worst,
            "enb_after": after.enb, "d_enb": after.enb - before.enb,
            "tech_after": after.tech, "over_cap": cap is not None and after.tech > cap + 1e-9,
            "corr": None if corr is None or not math.isfinite(corr) else corr, "days": len(sub) - 1,
        })
    ranked.sort(key=lambda r: (r["over_cap"], r["d_vol"]))
    return {"ranked": ranked, "skipped": skipped, "amount": amount,
            "base": {"vol": base.vol, "worst": base.worst, "enb": base.enb, "tech": base.tech}}
