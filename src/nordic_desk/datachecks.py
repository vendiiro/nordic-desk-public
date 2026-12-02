"""Checks on the numbers a page shows from outside sources: analysts' targets, prices and company data.

Each check says ok, warn (shown with a note), hidden (the number is not shown, and why) or na (nothing to compare with).
A number that fails is hidden rather than guessed. The checks never fetch anything; they judge what was fetched.
Where a check compares two sources, the second one is looked up by ticker only (crosscheck.py), and only on the same day.
"""
from __future__ import annotations

from datetime import date

NEAR_LOW, NEAR_HIGH = 0.2, 5.0     # a target outside 0.2x to 5x of the price is almost always a split or currency slip
MIN_FIRMS = 3
STALE_DAYS = 90
PRICE_TOL = 0.005                  # two sources should agree on the price within half a percent
OWN_MEAN_TOL = 0.15                # the mean of the single actions vs Yahoo's summary; time windows explain small gaps


def _c(name: str, status: str, reason: str = "") -> dict:
    return {"name": name, "status": status, "reason": reason}


def _num(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) and v == v and v > 0 else None


def analyst_checks(price: float | None, price_ccy: str | None, target: dict | None, firms: int, last_action: str | None,
                   today: date, other_price: float | None = None, own_mean: float | None = None, price_date: str | None = None,
                   other_date: str | None = None) -> dict:
    """Judge an analyst summary. `target` has low, median, mean, high and currency. Returns {"show", "reason", "checks"}."""
    if not target or not any(_num(target.get(k)) for k in ("low", "median", "mean", "high")):
        return {"show": False, "reason": "no analyst data", "checks": []}
    cs = []
    vals = {k: _num(target.get(k)) for k in ("low", "median", "mean", "high")}
    p = _num(price)

    if p is None:
        cs.append(_c("Target near price", "hidden", "no price to compare with"))
    else:
        far = [k for k, v in vals.items() if v and not NEAR_LOW <= v / p <= NEAR_HIGH]
        cs.append(_c("Target near price", "hidden", f"{', '.join(far)} outside {NEAR_LOW:g}x to {NEAR_HIGH:g}x of the price") if far
                  else _c("Target near price", "ok"))

    lo, md, hi = vals["low"], vals["median"], vals["high"]
    bad = (lo and hi and lo > hi) or (md and lo and md < lo) or (md and hi and md > hi)
    cs.append(_c("Target order", "hidden", "low, median and high are not in order") if bad else _c("Target order", "ok"))

    tc = target.get("currency")
    cs.append(_c("Same currency", "hidden", f"target in {tc}, price in {price_ccy}") if tc and price_ccy and tc != price_ccy
              else _c("Same currency", "ok" if tc and price_ccy else "na", "" if tc and price_ccy else "currency not stated"))

    cs.append(_c("Enough firms", "hidden", f"{firms} firms; at least {MIN_FIRMS} are needed for a consensus") if firms < MIN_FIRMS
              else _c("Enough firms", "ok"))

    if last_action:
        age = (today - date.fromisoformat(last_action)).days
        cs.append(_c("Fresh", "warn", f"newest action {age} days old (limit {STALE_DAYS})") if age > STALE_DAYS else _c("Fresh", "ok"))
    else:
        cs.append(_c("Fresh", "na", "no dated action"))

    o = _num(other_price)
    if o is None or p is None:
        cs.append(_c("Price matches second source", "na", "no second source looked up"))
    elif price_date and other_date and price_date != other_date:
        cs.append(_c("Price matches second source", "na", f"the second source quotes {other_date}, the stored close is {price_date}: not comparable until the data is updated"))
    else:
        d = abs(p / o - 1)
        cs.append(_c("Price matches second source", "warn", f"{d * 100:.1f} % apart") if d > PRICE_TOL else _c("Price matches second source", "ok"))

    m, om = _num(target.get("mean")), _num(own_mean)
    if m is None or om is None:
        cs.append(_c("Own mean vs Yahoo", "na", "needs both"))
    else:
        d = abs(om / m - 1)
        cs.append(_c("Own mean vs Yahoo", "warn", f"{d * 100:.0f} % apart; the time windows differ") if d > OWN_MEAN_TOL else _c("Own mean vs Yahoo", "ok"))

    bad_names = [c["name"] for c in cs if c["status"] == "hidden"]
    return {"show": not bad_names, "reason": "; ".join(c["reason"] for c in cs if c["status"] == "hidden"), "checks": cs}


def fundamentals_checks(f: dict, pe: float | None = None) -> list[dict]:
    """Company numbers that cannot be right are hidden; the page then says why instead of showing them.
    `f` is the cached company facts (marketCap, returnOnEquity, currency, financial_currency); `pe` is today's P/E."""
    mc, roe = f.get("marketCap"), f.get("returnOnEquity")
    out = [_c("P/E positive", "hidden", "negative or missing earnings") if not _num(pe) else _c("P/E positive", "ok"),
           _c("Market cap", "hidden", "zero or missing") if not _num(mc) else _c("Market cap", "ok"),
           _c("ROE plausible", "hidden", f"{roe * 100:.0f} % is not a usable return on equity") if roe is not None and abs(roe) > 1.0 else _c("ROE plausible", "ok")]
    cur, fin = f.get("currency"), f.get("financial_currency")
    out.append(_c("Financial currency", "hidden", f"price in {cur}, accounts in {fin}; ratios are not compared") if cur and fin and cur != fin
               else _c("Financial currency", "ok"))
    return out
