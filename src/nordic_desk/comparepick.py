"""Extra stocks for the Desk's Compare chart: held stocks that are not on the desk watchlist, and this week's watchlist picks.

Pure reading of cached prices; nothing leaves the machine. Lines are in dollars like the rest of the chart (euro-quoted stocks use EURUSD).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from . import prices
from .config import load_instruments
from .stocks import WINDOW, rebased, stock_stats
from .watchlists import currency_of

MIN_DAYS = WINDOW + 2


def extend_compare(desk: dict, watchlists: dict | None, price_root: Path | None = None,
                   instruments_path: str = "config/instruments.toml") -> dict:
    """Add held and weekly-pick stocks to desk["compare"]: series (rebased to 100), stats, tags ("held" and list keys), lists (key -> label and tickers with prices).
    Stocks without enough prices, or quoted in a currency other than USD or EUR, are left out."""
    c = desk["compare"]
    c.setdefault("stats", {})
    c.setdefault("tags", {})
    on_desk = set(c["series"])
    tags: dict[str, list[str]] = {}
    for h in desk.get("impact", {}).get("holdings", []):
        if h["ticker"] not in on_desk:
            tags.setdefault(h["ticker"], []).append("held")
    lists = {k: {"label": v["label"], "tickers": []} for k, v in ((watchlists or {}).get("lists") or {}).items()}
    for k, lst in ((watchlists or {}).get("lists") or {}).items():
        for t in lst.get("tickers", []):
            if t not in on_desk:
                tags.setdefault(t, [])
                if k not in tags[t]:
                    tags[t].append(k)
    c["lists"] = lists  # one entry per weekly list, in tab order; tickers filled below once their prices are found
    if not tags:
        return desk
    root = price_root or prices.ROOT
    end = pd.Timestamp(desk["meta"]["close"])
    cut = lambda s: s[s.index <= end]
    spy, fx = cut(prices.load("SPY", root)), cut(prices.load("EURUSD=X", root))
    dates = pd.to_datetime(c["dates"])
    cur = {i.ticker: i.currency for i in load_instruments(instruments_path).values()}
    for t, tg in tags.items():
        ccy = cur.get(t) or currency_of(t)
        s = cut(prices.load(t, root))
        if ccy not in ("USD", "EUR") or len(s) < MIN_DAYS:
            continue
        if ccy == "EUR":
            s = s * fx.reindex(fx.index.union(s.index)).sort_index().ffill().reindex(s.index)
        s = s.dropna()
        if len(s) < MIN_DAYS:
            continue
        aligned = s.reindex(s.index.union(dates)).sort_index().ffill().bfill().reindex(dates)
        c["series"][t] = rebased(aligned, len(dates) - 1)
        c["stats"][t] = stock_stats(s, spy)
        c["tags"][t] = tg
        for k in tg:
            if k in lists:
                lists[k]["tickers"].append(t)
    return desk


def correlations(series: dict[str, list[float]], spy: list[float]) -> dict[str, dict[str, float | None]]:
    """Correlation of daily returns over the chart's year for every pair, SPY included (as "SPY"). None when a line is flat."""
    import numpy as np

    rets = {t: np.diff(np.log(np.asarray(v, dtype=float))) for t, v in {**series, "SPY": spy}.items()}
    out: dict[str, dict[str, float | None]] = {}
    for a, ra in rets.items():
        out[a] = {}
        for b, rb in rets.items():
            n = min(len(ra), len(rb))
            x, y = ra[-n:], rb[-n:]
            out[a][b] = float(np.corrcoef(x, y)[0, 1]) if n > 2 and x.std() > 0 and y.std() > 0 else None
    return out
