"""Four published stock screens, computed from statement lines: Piotroski F-Score, Greenblatt's Magic Formula,
the Acquirer's Multiple and the Conservative Formula (compared in Schwartz and Hanauer, SSRN 5043197).

Pure maths on plain dicts. A missing input leaves a signal missing for that stock; nothing is filled in or guessed.
Statements are annual, so a score describes the latest reported year, not a point in time before it was published.
"""
from __future__ import annotations

EXCLUDED_SECTORS = {"Financial Services", "Utilities"}  # Greenblatt leaves these out of the Magic Formula
MIN_CHECKS = 7  # of the nine F-Score checks, at least this many need data


def _ratio(a, b):
    return None if a is None or b in (None, 0) else a / b


def _delta(cur, prev, up: bool = True):
    """True when the ratio moved the right way; None when either side is missing."""
    if cur is None or prev is None:
        return None
    return cur > prev if up else cur < prev


def piotroski(cur: dict, prev: dict) -> dict:
    roa, roa0 = _ratio(cur.get("net_income"), cur.get("assets")), _ratio(prev.get("net_income"), prev.get("assets"))
    lev, lev0 = _ratio(cur.get("ltd"), cur.get("assets")), _ratio(prev.get("ltd"), prev.get("assets"))
    cr, cr0 = _ratio(cur.get("cur_assets"), cur.get("cur_liabs")), _ratio(prev.get("cur_assets"), prev.get("cur_liabs"))
    gm, gm0 = _ratio(cur.get("gross_profit"), cur.get("revenue")), _ratio(prev.get("gross_profit"), prev.get("revenue"))
    at, at0 = _ratio(cur.get("revenue"), cur.get("assets")), _ratio(prev.get("revenue"), prev.get("assets"))
    cfo, ni = cur.get("cfo"), cur.get("net_income")
    checks = {
        "roa_positive": None if roa is None else roa > 0,
        "cfo_positive": None if cfo is None else cfo > 0,
        "roa_up": _delta(roa, roa0),
        "cfo_above_income": None if cfo is None or ni is None else cfo > ni,
        "leverage_down": _delta(lev, lev0, up=False),
        "current_ratio_up": _delta(cr, cr0),
        "no_new_shares": None if cur.get("shares") is None or prev.get("shares") is None else cur["shares"] <= prev["shares"],
        "gross_margin_up": _delta(gm, gm0),
        "asset_turnover_up": _delta(at, at0),
    }
    known = [v for v in checks.values() if v is not None]
    return {"score": sum(known) if len(known) >= MIN_CHECKS else None, "checks": checks, "available": len(known)}


def rank_best_first(values: dict[str, float | None], higher_is_better: bool) -> dict[str, float]:
    """Rank 1 is best; ties share the average of their places; a missing value gets no rank."""
    items = sorted(((k, v) for k, v in values.items() if v is not None), key=lambda kv: -kv[1] if higher_is_better else kv[1])
    out: dict[str, float] = {}
    i = 0
    while i < len(items):
        j = i
        while j + 1 < len(items) and items[j + 1][1] == items[i][1]:
            j += 1
        for k in range(i, j + 1):
            out[items[k][0]] = (i + j) / 2 + 1
        i = j + 1
    return out


def _combine(signals: dict[str, dict[str, float | None]], higher: dict[str, bool]) -> list[tuple[str, float]]:
    """Stocks that have every signal, best (lowest summed rank) first; ties keep ticker order."""
    ranks = {s: rank_best_first(v, higher[s]) for s, v in signals.items()}
    tickers = sorted(set.intersection(*(set(r) for r in ranks.values()))) if ranks else []
    return sorted(((t, sum(ranks[s][t] for s in ranks)) for t in tickers), key=lambda x: x[1])


def magic_formula(rows: dict[str, dict]) -> list[dict]:
    ey, roc = {}, {}
    for t, r in rows.items():
        if r.get("sector") in EXCLUDED_SECTORS:
            continue
        ey[t] = _ratio(r.get("ebit"), r.get("ev"))
        cap = None if r.get("nwc") is None or r.get("nfa") is None else r["nwc"] + r["nfa"]
        roc[t] = _ratio(r.get("ebit"), cap) if cap and cap > 0 else None  # no positive capital base: no return on capital
    ordered = _combine({"ey": ey, "roc": roc}, {"ey": True, "roc": True})
    return [{"ticker": t, "rank_sum": s, "earnings_yield": ey[t], "return_on_capital": roc[t]} for t, s in ordered]


def acquirers_multiple(rows: dict[str, dict]) -> list[dict]:
    mult = {t: _ratio(r.get("ev"), r.get("ebit")) for t, r in rows.items() if (r.get("ebit") or 0) > 0}
    mult = {t: m for t, m in mult.items() if m is not None}
    return [{"ticker": t, "multiple": m} for t, m in sorted(mult.items(), key=lambda kv: (kv[1], kv[0]))]


def conservative_formula(rows: dict[str, dict]) -> list[dict]:
    sig = {k: {t: r.get(k) for t, r in rows.items()} for k in ("vol", "net_payout_yield", "momentum")}
    ordered = _combine(sig, {"vol": False, "net_payout_yield": True, "momentum": True})
    return [{"ticker": t, "rank_sum": s, **{k: rows[t][k] for k in sig}} for t, s in ordered]


# yfinance statement line names -> the short names used above. A line the source does not carry stays None.
LINES = {"income": {"net_income": "Net Income", "revenue": "Total Revenue", "gross_profit": "Gross Profit", "ebit": "EBIT"},
         "balance": {"assets": "Total Assets", "ltd": "Long Term Debt", "cur_assets": "Current Assets",
                     "cur_liabs": "Current Liabilities", "shares": "Ordinary Shares Number", "nfa": "Net PPE"},
         "cash": {"cfo": "Operating Cash Flow"}}


def normalise_statements(income: dict, balance: dict, cash: dict) -> list[dict]:
    """Annual statement frames as {year_end: {line: value}} -> one dict per year, newest first."""
    sources = {"income": income, "balance": balance, "cash": cash}
    ends = sorted(set().union(*(s.keys() for s in sources.values())), reverse=True)
    out = []
    for e in ends:
        row = {"year_end": e}
        for src, names in LINES.items():
            col = sources[src].get(e) or {}
            for short, long in names.items():
                v = col.get(long)
                row[short] = float(v) if v is not None and v == v else None
        out.append(row)
    return out
