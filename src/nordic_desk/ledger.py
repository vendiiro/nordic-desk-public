"""Forecast ledger: every range the desk shows is written down and later scored against what happened,
so the desk builds its own record (spec 2026-11-25-goal-range-design, idea G).

Rows live in data/ledger/forecasts.jsonl (git-ignored). Quantiles are returns, not euros. One row per kind per ISO week;
per-stock 12-month calls (kind "stock12m", spec 2026-11-25-stock-ledger-design) keep one row per ticker per ISO week.
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import date
from pathlib import Path
from typing import Callable

import pandas as pd

PATH = Path("data/ledger/forecasts.jsonl")
SHOW_FROM = 5  # matured rows before the page shows an own record
STOCK = "stock12m"
WATCH = "watch"  # a weekly watchlist pick, scored against SPY after WATCH_DAYS trading days
WATCH_DAYS = 63


def make_row(made: str, kind: str, days: int, q: dict[str, float], drift: float | None, weights: dict[str, float]) -> dict:
    y, w, _ = date.fromisoformat(made).isocalendar()
    h = hashlib.sha256(json.dumps({t: round(x, 4) for t, x in sorted(weights.items())}).encode()).hexdigest()[:12]
    return {"made": made, "week": f"{y}-W{w:02d}", "kind": kind, "days": int(days), "q": q, "drift": drift,
            "weights": weights, "hash": h, "scored": None}


def read(path=PATH) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write(path, rows: list[dict]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(json.dumps(r, allow_nan=False) + "\n" for r in rows), encoding="utf-8")


def record(path, rows: list[dict]) -> int:
    """Append rows whose kind has no row yet in their week; returns how many were added."""
    old = read(path)
    key = lambda r: (r["kind"], r.get("ticker"), r["week"], r.get("list"))  # noqa: E731
    seen = {key(r) for r in old}
    new = []
    for r in rows:
        if key(r) not in seen:
            seen.add(key(r))
            new.append(r)
    if new:
        _write(path, old + new)
    return len(new)


def pinball(q: dict[str, float], y: float) -> float:
    """Mean quantile (pinball) loss of the stored quantiles for the realised return y."""
    loss = [max(float(t) * (y - x), (float(t) - 1) * (y - x)) for t, x in q.items()]
    return sum(loss) / len(loss)


def score(path, panel: pd.DataFrame) -> int:
    """Score every unscored row whose horizon has passed in the panel; returns how many were scored."""
    rows, done = read(path), 0
    for r in rows:
        if r["scored"] is not None or r["kind"] in (STOCK, WATCH):
            continue
        made = pd.Timestamp(r["made"])
        after = panel.index[panel.index > made]
        before = panel.index[panel.index <= made]
        if len(after) < r["days"] or not len(before) or any(t not in panel for t in r["weights"]):
            continue
        start, end = before[-1], after[r["days"] - 1]
        real = sum(w * (panel.at[end, t] / panel.at[start, t] - 1) for t, w in r["weights"].items())
        lo, hi = min(r["q"].values()), max(r["q"].values())
        r["scored"] = {"end": end.strftime("%Y-%m-%d"), "realised": float(real), "inside": bool(lo <= real <= hi),
                       "pinball": pinball(r["q"], float(real))}
        done += 1
    if done:
        _write(path, rows)
    return done


def summary(rows: list[dict]) -> dict:
    """How many matured ranges held their outer band, overall and per kind."""
    rows = [r for r in rows if r["kind"] not in (STOCK, WATCH)]
    m = [r for r in rows if r.get("scored")]
    by: dict[str, dict] = {}
    for r in m:
        k = by.setdefault(r["kind"], {"matured": 0, "held": 0})
        k["matured"] += 1
        k["held"] += r["scored"]["inside"]
    return {"matured": len(m), "held": sum(r["scored"]["inside"] for r in m), "pending": len(rows) - len(m),
            "show": len(m) >= SHOW_FROM, "by_kind": by, "first": min((r["made"] for r in rows), default=None)}


# ---- per-stock 12-month calls ----

def make_stock_row(made: str, ticker: str, expected: dict, group: str, target: dict | None, currency: str | None, days: int = 252) -> dict:
    """One stock's call as the Forecasts page showed it: expected return (euros), verdict group, analyst target. No amounts."""
    y, w, _ = date.fromisoformat(made).isocalendar()
    return {"made": made, "week": f"{y}-W{w:02d}", "kind": STOCK, "days": int(days), "ticker": ticker, "expected": expected,
            "group": group, "target": target, "currency": currency, "scored": None}


def score_stock(path, eur_close: Callable[[str], pd.Series | None], spy_eur: pd.Series,
                split_close: Callable[[str], pd.Series | None]) -> int:
    """Score stock calls whose horizon has passed: total return in euros against SPY, and the split-only price against
    the analyst target. Only closes up to the check date are used. Returns how many were scored."""
    rows, done = read(path), 0
    for r in rows:
        if r["kind"] != STOCK or r["scored"] is not None:
            continue
        c = eur_close(r["ticker"])
        if c is None:
            continue
        c = c.dropna()
        made = pd.Timestamp(r["made"])
        after, before = c.index[c.index > made], c.index[c.index <= made]
        if len(after) < r["days"] or not len(before):
            continue
        start, end = before[-1], after[r["days"] - 1]
        real = float(c.at[end] / c.at[start] - 1)
        spy = float(spy_eur.asof(end) / spy_eur.asof(start) - 1)
        e = r["expected"]
        reached = r_err = None
        t, s = r.get("target"), split_close(r["ticker"])
        if t and s is not None:
            # split-proof: the price change since the call against the analyst upside, both ratios
            s = s.dropna()
            a, b = (float(s.asof(made)), float(s.asof(end))) if len(s) else (math.nan, math.nan)
            if math.isfinite(a) and math.isfinite(b) and a > 0:
                move = b / a - 1
                reached = bool(move >= t["upside"]) if t.get("upside") is not None else None
                r_err = move - t["realistic"] if t.get("realistic") is not None else None
        call = None if math.isclose(e["combined"], e["anchor"], abs_tol=1e-12) else bool((e["combined"] > e["anchor"]) == (real > spy))
        r["scored"] = {"end": end.strftime("%Y-%m-%d"), "realised": real, "spy": spy, "error": real - e["combined"],
                       "call_right": call, "target_reached": reached, "realistic_error": r_err}
        done += 1
    if done:
        _write(path, rows)
    return done


def _year_on(d: str) -> str:
    x = date.fromisoformat(d)
    try:
        return x.replace(year=x.year + 1).isoformat()
    except ValueError:  # 29 February
        return x.replace(year=x.year + 1, day=28).isoformat()


def independent(checked: list[dict]) -> list[dict]:
    """Per ticker, the checked calls that do not overlap: weekly calls on one stock share most of their year,
    so the next one counts only once the previous counted call has been checked."""
    out, last_end = [], {}
    for r in sorted(checked, key=lambda r: (r["ticker"], r["made"])):
        if r["made"] >= last_end.get(r["ticker"], ""):
            out.append(r)
            last_end[r["ticker"]] = r["scored"]["end"]
    return out


def stock_summary(rows: list[dict], note: str | None = None) -> dict:
    """The desk's own record of its 12-month stock calls, shown from SHOW_FROM non-overlapping checked calls.
    note says why this run saved nothing (for example an open session)."""
    st = [r for r in rows if r["kind"] == STOCK]
    m = [r for r in st if r.get("scored")]
    ind = independent(m)
    pend = [r for r in st if not r.get("scored")]
    calls = [r["scored"]["call_right"] for r in ind if r["scored"]["call_right"] is not None]
    tg = [r["scored"]["target_reached"] for r in ind if r["scored"]["target_reached"] is not None]
    latest: dict[str, dict] = {}
    for r in m:
        if r["ticker"] not in latest or r["made"] > latest[r["ticker"]]["made"]:
            latest[r["ticker"]] = r
    table = [{"ticker": t, "made": r["made"], "expected": r["expected"]["combined"], "realised": r["scored"]["realised"],
              "spy": r["scored"]["spy"], "error": r["scored"]["error"], "call_right": r["scored"]["call_right"],
              "target_reached": r["scored"]["target_reached"]} for t, r in sorted(latest.items())]
    return {"saved": len(st), "pending": len(pend), "checked": len(ind), "checked_all": len(m), "show": len(ind) >= SHOW_FROM,
            "note": note, "first": min((r["made"] for r in st), default=None),
            "first_due": _year_on(min(r["made"] for r in pend)) if pend else None,
            "calls": len(calls), "right": sum(calls),
            "mean_error": sum(r["scored"]["error"] for r in ind) / len(ind) if ind else None,
            "mae": sum(abs(r["scored"]["error"]) for r in ind) / len(ind) if ind else None,
            "targets": {"checked": len(tg), "reached": sum(tg)}, "rows": table}


# ---- weekly watchlist picks (spec 2026-11-27-weekly-watchlists-design, section 5) ----

def make_watch_row(made: str, ticker: str, list_key: str, expected: float | None, days: int = WATCH_DAYS) -> dict:
    """One pick as a watchlist showed it on `made`: ticker, list type and expected 12 m return. No amounts."""
    y, w, _ = date.fromisoformat(made).isocalendar()
    return {"made": made, "week": f"{y}-W{w:02d}", "kind": WATCH, "days": int(days), "ticker": ticker, "list": list_key,
            "expected": expected, "scored": None}


def score_watch(path, eur_close: Callable[[str], pd.Series | None], spy_eur: pd.Series) -> int:
    """Score picks whose horizon has passed: euro total return against SPY over the same days. Only closes up to the check date."""
    rows, done = read(path), 0
    for r in rows:
        if r["kind"] != WATCH or r["scored"] is not None:
            continue
        c = eur_close(r["ticker"])
        if c is None:
            continue
        c = c.dropna()
        made = pd.Timestamp(r["made"])
        after, before = c.index[c.index > made], c.index[c.index <= made]
        if len(after) < r["days"] or not len(before):
            continue
        start, end = before[-1], after[r["days"] - 1]
        real = float(c.at[end] / c.at[start] - 1)
        spy = float(spy_eur.asof(end) / spy_eur.asof(start) - 1)
        r["scored"] = {"end": end.strftime("%Y-%m-%d"), "realised": real, "spy": spy, "excess": real - spy}
        done += 1
    if done:
        _write(path, rows)
    return done


def watch_summary(rows: list[dict]) -> dict:
    """The desk's own record of its watchlist picks, per list type, shown from SHOW_FROM matured picks of that type.
    Picks made in the same week on one list share their market, so the count is of picks, not of independent bets."""
    w = [r for r in rows if r["kind"] == WATCH]
    by: dict[str, dict] = {}
    for r in w:
        k = by.setdefault(r["list"], {"matured": 0, "beat": 0, "pending": 0, "excess": 0.0})
        if r.get("scored"):
            k["matured"] += 1
            k["beat"] += r["scored"]["excess"] > 0
            k["excess"] += r["scored"]["excess"]
        else:
            k["pending"] += 1
    for k in by.values():
        k["mean_excess"] = k.pop("excess") / k["matured"] if k["matured"] else None
        k["show"] = k["matured"] >= SHOW_FROM
    return {"picks": len(w), "first": min((r["made"] for r in w), default=None), "days": WATCH_DAYS, "by_list": by}
