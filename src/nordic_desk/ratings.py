"""Analyst rating actions (firm, grade, target "X from Y") and a target history rebuilt from them.

Yahoo keeps each firm's rating actions back to about 2012 for US stocks (none for Helsinki listings). From them the
desk rebuilds, point in time, the consensus target on the first trading day of each month: each firm's latest
target from the year before that day, nothing after it. Those rows feed the same 12-month target check as the
desk's own snapshots, so the check has years of evidence now instead of after a year.

Stored per ticker in data/ratings/<ticker>.json (git-ignored). Only ticker symbols go out.
Caveats: only firms that published an action count, and only today's tickers (slightly flattering).
"""
from __future__ import annotations

import json
import math
import os
import statistics
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

import pandas as pd

ROOT = Path("data/ratings")
WINDOW = 365
MIN_FIRMS = 3

_BULL = {"buy", "strong buy", "outperform", "overweight", "positive", "accumulate", "market outperform",
         "sector outperform", "add", "long-term buy", "conviction buy", "top pick", "speculative buy"}
_NEUTRAL = {"hold", "neutral", "equal-weight", "equal weight", "market perform", "sector perform", "peer perform",
            "in-line", "sector weight", "perform", "mixed", "fair value"}
_BEAR = {"sell", "strong sell", "underperform", "underweight", "reduce", "negative", "market underperform",
         "sector underperform"}


def side(grade: str | None) -> str | None:
    g = (grade or "").strip().lower()
    return "bull" if g in _BULL else "neutral" if g in _NEUTRAL else "bear" if g in _BEAR else None


def _num(v) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) and x > 0 else None


def yf_fetch(ticker: str) -> tuple[list[dict], list[dict]]:
    import yfinance as yf
    tk = yf.Ticker(ticker)
    d = tk.upgrades_downgrades
    acts = []
    if d is not None and not d.empty:
        for ts, r in d.iterrows():
            acts.append({"date": pd.Timestamp(ts).strftime("%Y-%m-%d"), "firm": str(r.get("Firm") or ""),
                         "to": str(r.get("ToGrade") or ""), "from": str(r.get("FromGrade") or ""),
                         "action": str(r.get("Action") or ""), "pt_action": str(r.get("priceTargetAction") or ""),
                         "target": _num(r.get("currentPriceTarget")), "prior": _num(r.get("priorPriceTarget"))})
    s = tk.splits
    splits = [{"date": pd.Timestamp(ts).strftime("%Y-%m-%d"), "ratio": float(v)} for ts, v in s.items() if v and v > 0] \
        if s is not None else []
    return acts, splits


def update(tickers: list[str], root: Path = ROOT,
           fetch: Callable[[str], tuple[list[dict], list[dict]]] = yf_fetch) -> dict[str, str]:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    status = {}
    for t in tickers:
        try:
            acts, splits = fetch(t)
        except Exception as e:  # one bad ticker must not stop the run
            status[t] = f"error: {e}"
            continue
        path = root / f"{t.replace('^', '_').replace('=', '_')}.json"
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"actions": sorted(acts, key=lambda a: a["date"]), "splits": splits}), encoding="utf-8")
        os.replace(tmp, path)
        status[t] = "ok" if acts else "none"
    return status


def load(ticker: str, root: Path = ROOT) -> tuple[list[dict], list[dict]]:
    path = Path(root) / f"{ticker.replace('^', '_').replace('=', '_')}.json"
    if not path.exists():
        return [], []
    d = json.loads(path.read_text(encoding="utf-8"))
    return d.get("actions", []), d.get("splits", [])


def adjust_splits(actions: list[dict], splits: list[dict]) -> list[dict]:
    """Targets set before a split, divided by its ratio, to match split-adjusted closes."""
    out = []
    for a in actions:
        f = 1.0
        for s in splits:
            if a["date"] < s["date"]:
                f *= s["ratio"]
        out.append({**a, "target": a["target"] / f if _num(a.get("target")) else None,
                    "prior": a["prior"] / f if _num(a.get("prior")) else None})
    return out


def consensus_at(actions: list[dict], day: str, window: int = WINDOW) -> dict:
    """Each firm's latest target on or before `day`, within `window` days: mean, median, firms, grade sides."""
    start = (date.fromisoformat(day) - timedelta(days=window)).isoformat()
    latest: dict[str, dict] = {}
    for a in sorted(actions, key=lambda a: a["date"]):
        if start <= a["date"] <= day and _num(a.get("target")):
            latest[a["firm"]] = a
    ts = [a["target"] for a in latest.values()]
    sides = [side(a.get("to")) for a in latest.values()]
    return {"n": len(ts), "mean": statistics.fmean(ts) if ts else None, "median": statistics.median(ts) if ts else None,
            "low": min(ts) if ts else None, "high": max(ts) if ts else None,
            "bull": sides.count("bull"), "neutral": sides.count("neutral"), "bear": sides.count("bear")}


def backfill_rows(ticker: str, actions: list[dict], close: pd.Series) -> list[dict]:
    """Monthly rows (first trading day) in history.FIELDS shape, from the point-in-time consensus."""
    c = close.dropna()
    if c.empty or not actions:
        return []
    firsts = c.groupby(c.index.to_period("M")).head(1)
    rows = []
    for ts, price in firsts.items():
        day = ts.strftime("%Y-%m-%d")
        k = consensus_at(actions, day)
        if k["n"] < MIN_FIRMS:
            continue
        n_rated = k["bull"] + k["neutral"] + k["bear"]
        rows.append({"date": day, "ticker": ticker, "price": float(price), "target_mean": k["mean"],
                     "target_low": k["low"], "target_high": k["high"], "n_analysts": k["n"],
                     "rating_share": k["bull"] / n_rated if n_rated else None, "status": "rebuilt"})
    return rows


def merge_rebuilt(own: list[dict], rebuilt: list[dict]) -> list[dict]:
    """Own snapshots, plus rebuilt rows dated before each ticker's first own snapshot."""
    first: dict[str, str] = {}
    for r in own:
        first[r["ticker"]] = min(first.get(r["ticker"], r["date"]), r["date"])
    return list(own) + [r for r in rebuilt if r["date"] < first.get(r["ticker"], "9999")]


def panel(actions: list[dict], price: float | None, today: str, window: int = WINDOW, show: int = 8, trend_days: int = 90) -> dict | None:
    """What a stock page shows: the year's consensus, recent actions with "target X from Y", and the last 90 days' direction."""
    start = (date.fromisoformat(today) - timedelta(days=window)).isoformat()
    year = sorted((a for a in actions if start <= a["date"] <= today), key=lambda a: a["date"])
    if not year:
        return None
    k = consensus_at(year, today, window)
    grade: dict[str, str | None] = {}
    for a in year:
        if side(a.get("to")):
            grade[a["firm"]] = side(a.get("to"))
    sides = list(grade.values())
    up = (lambda t: t / price - 1 if t and price else None)
    since = (date.fromisoformat(today) - timedelta(days=trend_days)).isoformat()
    last = [a for a in year if a["date"] >= since]
    pt = [(a.get("pt_action") or "").lower() for a in last]
    return {**k, "bull": sides.count("bull"), "neutral": sides.count("neutral"), "bear": sides.count("bear"),
            "price": price, "upside_median": up(k["median"]), "upside_mean": up(k["mean"]),
            "recent": [{"date": a["date"], "firm": a["firm"], "grade": a.get("to") or "", "side": side(a.get("to")),
                        "target": _num(a.get("target")), "prior": _num(a.get("prior")), "upside": up(_num(a.get("target")))}
                       for a in reversed(year[-show:])],
            "trend": {"raises": sum(p.startswith("raise") for p in pt), "cuts": sum(p.startswith("lower") for p in pt),
                      "upgrades": sum((a.get("action") or "") == "up" for a in last),
                      "downgrades": sum((a.get("action") or "") == "down" for a in last), "days": trend_days}}


def panel_for(ticker: str, close: pd.Series, root: Path = ROOT) -> dict | None:
    """The panel for one ticker from its stored actions, against its latest split-adjusted close."""
    acts, splits = load(ticker, root)
    c = close.dropna()
    if not acts or c.empty:
        return None
    return panel(adjust_splits(acts, splits), float(c.iloc[-1]), c.index[-1].strftime("%Y-%m-%d"))


def consensus_history(actions: list[dict], close: pd.Series) -> list[dict]:
    """Monthly consensus (mean, low, high, firms) with whether the price reached the mean target 12 months later.
    `met12` is None until a year has passed. Each month uses only the actions up to that day."""
    c = close.dropna()
    out = []
    for r in backfill_rows("", actions, c):
        end = (date.fromisoformat(r["date"]) + timedelta(days=365)).isoformat()
        met = None
        if c.index[-1].strftime("%Y-%m-%d") >= end:
            later = c[c.index >= pd.Timestamp(end)]
            met = bool(later.iloc[0] >= r["target_mean"]) if len(later) else None
        out.append({"date": r["date"], "mean": r["target_mean"], "low": r["target_low"], "high": r["target_high"],
                    "n": r["n_analysts"], "price": r["price"], "met12": met})
    return out


def consensus_for(ticker: str, close: pd.Series, root: Path = ROOT, weeks: int = 156) -> dict | None:
    """What a stock page draws under the fan: the monthly consensus history and the weekly price for the same years."""
    acts, splits = load(ticker, root)
    c = close.dropna()
    if not acts or len(c) < 60:
        return None
    rows = consensus_history(adjust_splits(acts, splits), c)
    if not rows:
        return None
    w = c.resample("W-FRI").last().dropna().iloc[-weeks:]
    rows = [r for r in rows if r["date"] >= w.index[0].strftime("%Y-%m-%d")]  # only the months the chart can show
    if not rows:
        return None
    return {"rows": rows, "price": {"d": [i.strftime("%Y-%m-%d") for i in w.index], "v": [round(float(v), 4) for v in w.values]}}
