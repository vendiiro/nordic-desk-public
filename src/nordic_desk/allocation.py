"""Allocation page data: target weights by Black–Litterman on Ledoit–Wolf covariance, and a buy-only split of new money
towards them (spec docs/superpowers/specs/2026-11-25-allocation-design.md). Returns and values in euros.

shortcut: views are absolute 12-month expected returns from the Forecasts page; each view's uncertainty is set so that
an isolated view moves its stock a fixed share of the way (the view weight). With He–Litterman's Omega = diag(tau P Sigma P')
tau cancels out of the mean and every view moves half way, so the weight is the honest knob. Scaling it by the ledger's
own record waits for a year of checked calls.
"""
from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

YEAR = 252
EDITS_PATH = Path("config/allocation.local.toml")  # the owner's edits: git-ignored, kept between runs
NO_EDITS = {"drop": [], "lock": [], "fixed": {}, "sectors": [], "add": []}
TICKER = re.compile(r"^[A-Z0-9.^=-]{1,15}$")
SECTOR = re.compile(r"^[A-Za-z &,-]{1,40}$")


def load_edits(path=EDITS_PATH) -> dict:
    """The owner's saved edits; missing file or keys mean no edits."""
    p = Path(path)
    d = tomllib.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return {"drop": list(d.get("drop", [])), "lock": list(d.get("lock", [])), "fixed": {k: int(v) for k, v in (d.get("fixed") or {}).items()},
            "sectors": list(d.get("sectors", [])), "add": list(d.get("add", []))}


def save_edits(e: dict, path=EDITS_PATH) -> None:
    q = json.dumps
    fixed = ", ".join(f"{q(k)} = {int(v)}" for k, v in e.get("fixed", {}).items())
    Path(path).write_text("# Allocation page edits (written by the page; delete the file to start from the model's suggestion)\n"
                          + "".join(f"{k} = [{', '.join(q(x) for x in e.get(k, []))}]\n" for k in ("drop", "lock", "sectors", "add"))
                          + f"fixed = {{ {fixed} }}\n", encoding="utf-8")


AMOUNT = re.compile(r"[0-9]{1,7}")
MAX_EUR = 1_000_000
MAX_ITEMS = 30  # each unknown ticker is fetched from Yahoo, so a basket stays small


def load_basket(path=EDITS_PATH) -> dict[str, int]:
    """The owner's basket {ticker: euros} from the [basket] table; a missing file means an empty basket."""
    p = Path(path)
    d = tomllib.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    out = {}
    for k, v in (d.get("basket") or {}).items():  # a hand-edited file: skip what the page would not have written
        t = str(k).strip().upper()
        if TICKER.match(t) and isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= MAX_EUR:
            out[t] = v
    return out


def save_basket(b: dict[str, int], path=EDITS_PATH) -> None:
    rows = "".join(f"{json.dumps(t)} = {int(a)}\n" for t, a in b.items())
    Path(path).write_text("# Allocation basket (written by the page; Clear empties it)\n[basket]\n" + rows, encoding="utf-8")


def parse_basket(query: dict) -> dict[str, int]:
    """The basket from the page's query (?basket=AAA:800,BBB:700). A bad ticker or an amount outside 1..1 000 000 raises ValueError."""
    out = {}
    for item in [x.strip() for x in ((query.get("basket") or [""])[0]).split(",") if x.strip()]:
        t, _, a = item.partition(":")
        t = t.strip().upper()
        a = a.strip()
        if not TICKER.match(t):
            raise ValueError(f"not a ticker: {t[:20]}")
        if not AMOUNT.fullmatch(a) or not 1 <= int(a) <= MAX_EUR:
            raise ValueError(f"not an amount for {t}: {a[:12]}")
        out[t] = int(a)
    if len(out) > MAX_ITEMS:
        raise ValueError(f"at most {MAX_ITEMS} stocks in the basket")
    if sum(out.values()) > MAX_EUR:
        raise ValueError("the basket adds up to more than €1 000 000")
    return out


def parse_edits(query: dict) -> dict:
    """Edits from the page's query (?drop=A,B&lock=C&fixed=D:500&sectors=Health&add=E). Bad tickers or sectors raise ValueError;
    an amount that is not a positive whole number is skipped."""
    one = lambda k: [x.strip() for x in ((query.get(k) or [""])[0]).split(",") if x.strip()]  # noqa: E731

    def tick(x):
        t = x.upper()
        if not TICKER.match(t):
            raise ValueError(f"not a ticker: {x[:20]}")
        return t

    fixed = {}
    for item in one("fixed"):
        t, _, a = item.partition(":")
        if re.fullmatch(r"[0-9]{1,7}", a) and int(a) > 0:
            fixed[tick(t)] = int(a)
    sectors = one("sectors")
    if any(not SECTOR.match(x) for x in sectors):
        raise ValueError("not a sector")
    return {"drop": [tick(x) for x in one("drop")], "lock": [tick(x) for x in one("lock")], "fixed": fixed, "sectors": sectors,
            "add": [tick(x) for x in one("add")]}


def ledoit_wolf(X: np.ndarray) -> tuple[np.ndarray, float]:
    """Shrink the sample covariance of daily returns X (days × stocks) towards constant correlation
    (Ledoit & Wolf 2004, "Honey, I shrunk the sample covariance matrix"). Returns (covariance, shrinkage)."""
    X = np.asarray(X, dtype=float)
    T, N = X.shape
    Y = X - X.mean(axis=0)
    S = Y.T @ Y / T
    sd = np.sqrt(np.diag(S))
    if N == 1:
        return S, 0.0
    corr = S / np.outer(sd, sd)
    rbar = (corr.sum() - N) / (N * (N - 1))
    F = rbar * np.outer(sd, sd)
    np.fill_diagonal(F, np.diag(S))
    Y2 = Y ** 2
    pi_mat = Y2.T @ Y2 / T - S ** 2
    pi_hat = pi_mat.sum()
    theta = (Y ** 3).T @ Y / T - np.diag(S)[:, None] * S  # theta[i, j] = mean((y_i^2 - s_ii)(y_i y_j - s_ij))
    rho_off = rbar * np.outer(1 / sd, sd) * theta  # sqrt(s_jj / s_ii) * theta[i, j]; the two halves of the paper's sum are equal
    np.fill_diagonal(rho_off, 0.0)
    rho = np.diag(pi_mat).sum() + rho_off.sum()
    gamma = ((F - S) ** 2).sum()
    d = float(np.clip((pi_hat - rho) / gamma / T, 0.0, 1.0)) if gamma > 0 else 0.0
    return d * F + (1 - d) * S, d


def implied_returns(cov: np.ndarray, w: np.ndarray, delta: float) -> np.ndarray:
    """Returns at which the weights w are the best mix for risk aversion delta: pi = delta Sigma w."""
    return delta * cov @ w


def posterior(pi: np.ndarray, cov: np.ndarray, views: dict[int, float], weight: float) -> np.ndarray:
    """Black–Litterman mean with one absolute view per listed stock. Omega = diag(P Sigma P') (1 - weight) / weight,
    so a view on its own moves its stock `weight` of the way from the prior (0 < weight <= 1)."""
    if not views:
        return pi.copy()
    idx = list(views)
    P = np.zeros((len(idx), len(pi)))
    P[np.arange(len(idx)), idx] = 1.0
    q = np.array([views[i] for i in idx])
    omega = np.diag(np.diag(P @ cov @ P.T)) * (1 - weight) / weight
    return pi + cov @ P.T @ np.linalg.solve(P @ cov @ P.T + omega, q - P @ pi)


def target_weights(mu: np.ndarray, cov: np.ndarray, delta: float, tech: np.ndarray, tech_max: float) -> np.ndarray:
    """Maximise w'mu - delta/2 w'Sigma w: long only, weights sum to 1, technology share at most tech_max (when reachable)."""
    n = len(mu)
    cap = tech_max if (~tech).any() else 1.0
    obj = lambda w: -(w @ mu - delta / 2 * w @ cov @ w) * 1e2  # noqa: E731  scaled so the solver sees a slope
    grad = lambda w: -(mu - delta * cov @ w) * 1e2  # noqa: E731
    cons = [{"type": "eq", "fun": lambda w: w.sum() - 1, "jac": lambda w: np.ones(n)}]
    if tech.any():
        cons.append({"type": "ineq", "fun": lambda w: cap - w[tech].sum(), "jac": lambda w: -tech.astype(float)})
    res = minimize(obj, np.full(n, 1 / n), jac=grad, method="SLSQP", bounds=[(0, 1)] * n, constraints=cons,
                   options={"ftol": 1e-12, "maxiter": 1000})
    if not res.success or not np.isfinite(res.x).all():
        raise ValueError(f"target optimiser: {res.message}")
    w = np.clip(res.x, 0, None)
    return w / w.sum()


def _fill(v, target, amount, lo, hi, V):
    """Fallback inside the bounds: the minimums, then the gaps below target in proportion, then any room left."""
    x = lo.copy()
    for want in (np.clip(target * (V + amount) - v - lo, 0, None), hi - lo):
        room = np.minimum(want, hi - x)
        left = amount - x.sum()
        if left <= 1e-9 or room.sum() <= 0:
            continue
        x += room * min(1.0, left / room.sum())
    return x


def buy_only(v: np.ndarray, target: np.ndarray, amount: float, tech: np.ndarray, tech_max: float, other: float,
             lo: np.ndarray | None = None, hi: np.ndarray | None = None) -> np.ndarray:
    """Purchases x >= 0 adding up to amount that bring the modelled weights closest to target (least squares);
    the technology share of the whole portfolio (other = cash and unmodelled) is not raised above the cap when another choice exists.
    lo/hi bound each purchase (the owner's locks, fixed amounts and removals); the caller keeps sum(lo) <= amount <= sum(hi)."""
    n, V = len(v), v.sum()
    if lo is not None or hi is not None:
        lo = np.zeros(n) if lo is None else np.asarray(lo, float)
        hi = np.full(n, amount) if hi is None else np.asarray(hi, float)
        free = hi - lo
        x0 = lo + (amount - lo.sum()) * free / free.sum() if free.sum() > 0 else lo.copy()
        total = V + other + amount
        cap = max(tech_max, v[tech].sum() / total) if (~tech).any() else 1.0
        obj = lambda x: 1e4 * (((v + x) / (V + amount) - target) ** 2).sum()  # noqa: E731
        grad = lambda x: 1e4 * 2 * ((v + x) / (V + amount) - target) / (V + amount)  # noqa: E731
        cons = [{"type": "eq", "fun": lambda x: (x.sum() - amount) / amount}]
        if tech.any() and (lo[tech].sum() + v[tech].sum()) / total <= cap + 1e-9:
            cons.append({"type": "ineq", "fun": lambda x: cap - (v[tech].sum() + x[tech].sum()) / total})
        res = minimize(obj, x0, jac=grad, method="SLSQP", bounds=list(zip(lo, hi)), constraints=cons, options={"ftol": 1e-14, "maxiter": 1000})
        x = res.x if res.success and np.isfinite(res.x).all() else _fill(v, target, amount, lo, hi, V)
        return np.clip(x, lo, hi)
    total = V + other + amount
    tech_now = v[tech].sum()
    cap = max(tech_max, tech_now / total) if (~tech).any() else 1.0
    obj = lambda x: 1e4 * (((v + x) / (V + amount) - target) ** 2).sum()  # noqa: E731
    grad = lambda x: 1e4 * 2 * ((v + x) / (V + amount) - target) / (V + amount)  # noqa: E731
    cons = [{"type": "eq", "fun": lambda x: (x.sum() - amount) / amount}]
    if tech.any():
        cons.append({"type": "ineq", "fun": lambda x: cap - (tech_now + x[tech].sum()) / total})
    res = minimize(obj, np.full(n, amount / n), jac=grad, method="SLSQP", bounds=[(0, amount)] * n, constraints=cons,
                   options={"ftol": 1e-14, "maxiter": 1000})
    if not res.success or not np.isfinite(res.x).all():  # fall back to filling the gaps below target in proportion
        gap = np.clip(target * (V + amount) - v, 0, None)
        return gap / gap.sum() * amount if gap.sum() > 0 else np.full(n, amount / n)
    x = np.clip(res.x, 0, None)
    return x * amount / x.sum() if x.sum() > 0 else x


def _whole_euros(x: np.ndarray, amount: float, keep: np.ndarray | None = None) -> list[float]:
    r = np.round(x)
    if r.sum() and r.sum() != amount:  # rounding: the remainder goes to the largest free buy so the split adds up
        bought = r > 0  # never a stock with no buy: it may be removed or outside the chosen sectors
        free = bought & ~keep if keep is not None and (bought & ~keep).any() else bought
        r[int(np.argmax(np.where(free, r, -np.inf)))] += amount - r.sum()
    return [float(a) for a in r]


def _top(keep: list[str], w: np.ndarray) -> dict:
    i = int(np.argmax(w)) if len(w) else 0
    return {"ticker": keep[i] if len(w) and w[i] > 0 else None, "w": float(w[i]) if len(w) else 0.0}


def risk_shares(w: np.ndarray, cov: np.ndarray) -> np.ndarray:
    """Each stock's share of the portfolio variance, w_i (Sigma w)_i / w'Sigma w; they add up to 1."""
    var = float(w @ cov @ w)
    return w * (cov @ w) / var if var > 0 else np.zeros_like(w)


def _growth(R: pd.DataFrame, w: np.ndarray, start: pd.Timestamp) -> pd.Series:
    """Growth of 1 euro held at constant weights w (rebalanced daily), from the close before the first return (start)."""
    g = (1 + R.to_numpy() @ w).cumprod()
    return pd.Series(np.concatenate([[1.0], g]), index=R.index.insert(0, start))


def _drawdown(g: pd.Series) -> np.ndarray:
    return (g / g.cummax() - 1).to_numpy()


def _worst(g: pd.Series) -> float:
    return float((g / g.cummax() - 1).min())


def _pp(x: float) -> str:
    return f"{abs(x) * 100:.1f} points"


def takeaways(rows: list[dict], facts: dict, hist: dict) -> dict[str, str]:
    """One plain sentence under each chart, from the numbers only (no promise wording)."""
    held = facts.get("has_holdings", True)
    by_now = sorted(rows, key=lambda r: -r["risk_now"])
    top2 = [r for r in by_now[:2] if r["risk_now"] > 0] if held else []
    top_t = max(r["risk_target"] for r in rows) * 100
    risk = (f"{' and '.join(r['ticker'] for r in top2)} {'carry' if len(top2) > 1 else 'carries'} "
            f"{sum(r['risk_now'] for r in top2) * 100:.0f}% of the risk today; at the targets the largest single share is {top_t:.0f}%.") if top2 else \
        f"At the targets the largest single share of the risk is {top_t:.0f}%."
    sens = [(r["ticker"], [x for x in r["sens"] if x is not None]) for r in rows]
    spread = sorted(((max(v) - min(v), t) for t, v in sens if len(v) > 1), reverse=True)
    steady = [t for d, t in spread if d < 0.06]
    swing = [(d, t) for d, t in spread if d >= 0.10][:2]
    if all(r["view"] is None for r in rows):
        views = "No 12-month views yet, so the targets are the neutral market weights and trust in the views changes nothing."
    elif not spread:
        views = "Only one level of trust in the views could be solved, so their effect cannot be shown."
    else:
        views = (("Steady whatever the views: " + ", ".join(sorted(steady)) + ". " if steady else "")
                 + (f"Most driven by the views: {' and '.join(t for _, t in swing)}, up to {swing[0][0] * 100:.0f} points apart; "
                    "question these first." if swing else "No target moves more than 10 points between no views and full trust in them."))
    dv, dr = facts["vol_targets"] - facts["vol_now"], facts["ret_targets"] - facts["ret_now"]
    if not held:
        mp = (f"At the targets the model expects {facts['vol_targets'] * 100:.1f}% volatility and {facts['ret_targets'] * 100:+.1f}% return; "
              "there are no holdings to compare with, and both are model estimates.")
        hs = (f"Looking back, the target mix fell {abs(hist['worst_targets']) * 100:.0f}% at worst. The targets were set with "
              "today’s views, so this flatters them.")
        return {"risk": risk, "views": views, "map": mp, "history": hs}
    mp = (f"The targets {'cut' if dv < 0 else 'add'} {_pp(dv)} of expected volatility and {'add' if dr >= 0 else 'cut'} {_pp(dr)} "
          "of expected return; both are model estimates.")
    hs = (f"Looking back, the target mix fell {abs(hist['worst_targets']) * 100:.0f}% at worst and today’s weights "
          f"{abs(hist['worst_now']) * 100:.0f}%. The targets were set with today’s views, so this flatters them.")
    return {"risk": risk, "views": views, "map": mp, "history": hs}


def build_allocation(panel: pd.DataFrame, values: dict[str, float], cash: float, other: float, ideas: list[str], tech: set[str],
                     expected: dict[str, float], mcap: dict[str, float | None], amounts: list[int], tech_max: float,
                     delta: float, weight: float, cash_rate: float, years: int, close: str, edits: dict | None = None,
                     sectors: dict[str, str] | None = None, lock_min: float = 0.1) -> dict:
    """Everything the Allocation page shows, from euro closes (panel), holdings values at the close and the Forecasts expected
    returns. cash: cash in the account (with holdings the desk does not model); other: positions counted like cash."""
    p = panel[panel.index <= pd.Timestamp(close)].iloc[-(years * YEAR + 1):]
    left_out, keep = [], []
    for t in dict.fromkeys([*values, *ideas]):
        if t not in p:
            left_out.append({"ticker": t, "why": "no euro prices"})
        elif p[t].notna().sum() < YEAR - 5:  # a few holidays short of a year still counts as a year
            left_out.append({"ticker": t, "why": "under a year of prices"})
        elif p[t].dropna().pct_change().std() == 0:
            left_out.append({"ticker": t, "why": "price did not move"})
        else:
            keep.append(t)
    R = p[keep].dropna().pct_change().iloc[1:] if keep else pd.DataFrame()
    if not keep or len(R) < YEAR - 5:
        why = ("No holding or idea has a year of euro prices." if not keep
               else "The holdings and ideas do not share a year of prices, so their risk cannot be measured together.")
        return {"available": False, "why": why, "left_out": left_out}
    other += sum(v for t, v in values.items() if t not in keep)  # held but not modelled: like cash for the weights
    cov, shrink = ledoit_wolf(R.to_numpy())
    cov = cov * YEAR
    v = np.array([values.get(t, 0.0) for t in keep])
    V = v.sum()
    caps = {t: mcap.get(t) for t in keep if mcap.get(t)}
    med = float(np.median(list(caps.values()))) if caps else 1.0
    prior_from = {t: "market cap" if t in caps else ("median" if caps else "equal") for t in keep}
    w_mkt = np.array([caps.get(t, med) for t in keep])
    w_mkt = w_mkt / w_mkt.sum()
    # market-implied excess return plus the cash rate: the same total-return level as the Forecasts views
    pi = implied_returns(cov, w_mkt, delta) + cash_rate
    mu = posterior(pi, cov, {i: expected[t] for i, t in enumerate(keep) if expected.get(t) is not None}, weight)
    is_tech = np.array([t in tech for t in keep], dtype=bool)
    notes = []
    if is_tech.all():
        notes.append(f"Every modelled stock counts as technology, so the {tech_max:.0%} cap cannot hold.")
    try:
        tgt = target_weights(mu, cov, delta, is_tech, tech_max)
    except ValueError:
        tgt = w_mkt
        notes.append("The optimiser did not settle, so the targets shown are the neutral market-cap weights.")
    now = v / V if V > 0 else np.zeros(len(keep))
    vol = lambda w: float(np.sqrt(w @ cov @ w))  # noqa: E731
    amounts = [int(a) for a in amounts if a > 0]
    e = {**NO_EDITS, **(edits or {})}
    sectors = sectors or {}
    sec = [sectors.get(t) or "Other" for t in keep]
    drop = np.array([t in e["drop"] for t in keep])
    lock = np.array([t in e["lock"] for t in keep])
    fixed = np.array([float(e["fixed"].get(t, 0)) for t in keep])
    outside = np.array([bool(e["sectors"]) and s_ not in e["sectors"] for s_ in sec])
    if e.get("only"):  # a basket: the fixed amounts and nothing else
        outside = fixed == 0
    afters = {}
    buys, model_buys, vol_after, ret_after, tech_after, m_vol, m_ret, m_after, edit_notes = {}, {}, {}, {}, {}, {}, {}, {}, {}
    whole = V + other + cash
    for a in amounts:
        k, A = str(a), float(a)
        xm = buy_only(v, tgt, A, is_tech, tech_max, other + cash)
        model_buys[k] = _whole_euros(xm, a)
        notes_a = []
        hi = np.where(drop, 0.0, A)
        hi = np.where(outside & ~lock & (fixed == 0), 0.0, hi)
        lo = np.where(lock & ~drop, lock_min * A, 0.0)
        fx = (fixed > 0) & ~drop
        lo, hi = np.where(fx, np.minimum(fixed, A), lo), np.where(fx, np.minimum(fixed, A), hi)
        for t in [t for t, f_, x_ in zip(keep, fixed, fx) if x_ and f_ > A]:
            notes_a.append(f"The €{e['fixed'][t]:.0f} typed for {t} is more than the amount, so it is capped at €{a}.")
        if lo.sum() > A + 1e-9:
            notes_a.append(f"Your fixed amounts and locks add up to more than the amount, so they are scaled down to €{a}.")
            hi = np.where(lo > 0, lo * A / lo.sum(), hi)
            lo = lo * A / lo.sum()
        spend = min(A, hi.sum())
        if spend < A - 0.5:
            notes_a.append(f"Your edits leave room for only €{spend:.0f}; the rest stays as cash.")
        edited = bool(drop.any() or lock.any() or fx.any() or outside.any())
        x = buy_only(v, tgt, spend, is_tech, tech_max, other + cash + A - spend, lo, hi) if edited and spend > 0 else (xm if not edited else np.zeros(len(keep)))
        buys[k] = _whole_euros(x, round(spend), fx) if edited else model_buys[k]
        xb = np.array(buys[k])
        w = (v + xb) / (V + A)  # same base as the model's split: money left over stays as cash at cash_rate
        wm = (v + xm) / (V + A)
        afters[k] = w
        vol_after[k], ret_after[k] = vol(w), float(w @ mu) + cash_rate * (A - xb.sum()) / (V + A)
        m_vol[k], m_ret[k] = vol(wm), float(wm @ mu)
        m_after[k] = {"vol": m_vol[k], "ret": m_ret[k]}
        tech_after[k] = float((v[is_tech].sum() + xb[is_tech].sum()) / (whole + a))
        if edited and np.abs(xb - np.array(model_buys[k])).max() >= 1:
            dv, dr = vol_after[k] - m_vol[k], ret_after[k] - m_ret[k]
            notes_a.append(f"Your edits {'add' if dv >= 0 else 'cut'} {abs(dv) * 100:.1f} pp of expected volatility and "
                           f"{'add' if dr >= 0 else 'cut'} {abs(dr) * 100:.1f} pp of expected return against the model’s own split.")
        edit_notes[k] = notes_a
    # what if the views are wrong: targets with no views, as used, and fully trusted
    views = {i: expected[t] for i, t in enumerate(keep) if expected.get(t) is not None}
    sens_w = [0.0, weight, 1.0]
    sens = []
    for c in sens_w:
        if c == weight:
            sens.append(tgt)
            continue
        try:
            sens.append(target_weights(pi if c == 0 else posterior(pi, cov, views, c), cov, delta, is_tech, tech_max))
        except (ValueError, np.linalg.LinAlgError):
            sens.append(np.full(len(keep), np.nan))
    r_now, r_tgt = risk_shares(now, cov), risk_shares(tgt, cov)
    base_w = now if V > 0 else tgt
    marg = (cov @ base_w) / float(base_w @ cov @ base_w) if float(base_w @ cov @ base_w) > 0 else np.ones(len(keep))

    def reason(i, t):
        view = f"View {expected[t] * 100:+.0f}%" if expected.get(t) is not None else "No view"
        risk = "lowers risk" if marg[i] < 0.9 else "adds risk" if marg[i] > 1.1 else "neutral for risk"
        return f"{view} · {risk} · {(tgt[i] - now[i]) * 100:+.0f} pp vs its target".replace("-", "−")

    def state(i, t):
        return ("removed" if drop[i] else "fixed" if fixed[i] > 0 else "locked" if lock[i] else
                "added" if t in e["add"] and t not in values else "")

    rows = [{"ticker": t, "group": "held" if t in values else "idea", "tech": bool(is_tech[i]), "now": float(now[i]),
             "sector": sec[i], "state": state(i, t), "reason": reason(i, t), "model_buy": {k: b[i] for k, b in model_buys.items()},
             "after": {k: float(w_[i]) for k, w_ in afters.items()},
             "target": float(tgt[i]), "buy": {k: b[i] for k, b in buys.items()}, "would_sell": float(max(0.0, now[i] - tgt[i]) * V),
             "view": expected.get(t), "prior": float(pi[i]), "posterior": float(mu[i]),
             "risk_now": float(r_now[i]), "risk_target": float(r_tgt[i]),
             "sens": [None if not np.isfinite(x[i]) else float(x[i]) for x in sens]} for i, t in enumerate(keep)]
    rows.sort(key=lambda r: -r["target"])
    # return against risk: each stock, the portfolios, and the best mixes for a range of risk aversion
    front = []
    for dl in np.geomspace(0.5, 40, 16):
        try:
            w = target_weights(mu, cov, float(dl), is_tech, tech_max)
        except ValueError:
            continue
        front.append({"vol": vol(w), "ret": float(w @ mu)})
    front.sort(key=lambda p: p["vol"])
    mp = {"stocks": [{"ticker": t, "vol": float(np.sqrt(cov[i, i])), "ret": float(mu[i])} for i, t in enumerate(keep)],
          "portfolios": {"now": {"vol": vol(now), "ret": float(now @ mu)}, "targets": {"vol": vol(tgt), "ret": float(tgt @ mu)}},
          "after": {k: {"vol": vol_after[k], "ret": ret_after[k]} for k in vol_after}, "model_after": m_after, "frontier": front}
    start = p[keep].dropna().index[0]  # the close before the first return: where 1 euro starts
    g_now, g_tgt = _growth(R, now, start), _growth(R, tgt, start)
    pick = list(range(len(g_now) - 1, -1, -5))[::-1]
    pick = ([0] if pick[0] != 0 else []) + pick
    # weekly points; the drawdown keeps the deepest day of each week so the chart shows the same trough as the sentence
    dd_n, dd_t = _drawdown(g_now), _drawdown(g_tgt)
    wk = lambda dd: [float(dd[0])] + [float(dd[a + 1:b + 1].min()) for a, b in zip(pick, pick[1:])]  # noqa: E731
    hist = {"dates": [g_now.index[i].strftime("%Y-%m-%d") for i in pick], "now": [float(g_now.iloc[i]) for i in pick],
            "targets": [float(g_tgt.iloc[i]) for i in pick], "dd_now": wk(dd_n), "dd_targets": wk(dd_t),
            "worst_now": _worst(g_now), "worst_targets": _worst(g_tgt)}
    out = {"available": True, "close": close, "rows": rows, "left_out": left_out, "prior_from": prior_from, "shrinkage": shrink,
            "notes": notes,
            "window": {"start": R.index[0].strftime("%Y-%m-%d"), "end": R.index[-1].strftime("%Y-%m-%d"), "days": len(R)},
            "sensitivity": {"weights": sens_w}, "map": mp, "history": hist,
            "facts": {"top_now": _top(keep, now), "top_after": {k: _top(keep, w_) for k, w_ in afters.items()},
                      "has_holdings": bool(V > 0), "top_risk_now": float(r_now.max()), "top_risk_target": float(r_tgt.max()),
                      "tech_target": float(tgt[is_tech].sum()), "vol_now": vol(now), "vol_after": vol_after, "vol_targets": vol(tgt), "ret_now": float(now @ mu),
                      "ret_after": ret_after, "ret_targets": float(tgt @ mu), "tech_after": tech_after,
                      "model_vol_after": m_vol, "model_ret_after": m_ret,
                      "tech_now": float(v[is_tech].sum() / whole) if whole else 0.0,
                      "cash_share": float((cash + other) / whole) if whole else 0.0},
            "amounts": amounts, "edits": e, "edit_notes": edit_notes, "sectors": sorted(set(sec)),
            "settings": {"delta": delta, "weight": weight, "cash_rate": cash_rate, "years": years, "tech_max": tech_max, "lock_min": lock_min}}
    out["takeaways"] = takeaways(rows, out["facts"], hist)
    return out


def write_allocation(out_dir, desk: dict, fc: dict, cards_doc: dict | None, price_root=None, fund_root=None,
                     instruments_path="config/instruments.toml", target_path="config/target.toml", edits_path=EDITS_PATH,
                     edits: dict | None = None, amount: int | None = None, fetch_added=None, basket: dict | None = None) -> dict:
    """Allocation data for the site from desk.json (holdings), forecasts.json (views, ideas) and the price store; writes out/allocation.json.
    edits: the owner's edits (default: the saved file); amount: one more amount to compute (the page's typed amount);
    fetch_added(ticker): fetches a stock the owner added (prices and fundamentals into the caches) and returns its Forecasts payload."""
    import json
    from pathlib import Path

    from . import fundamentals, prices
    from .analysis_config import load as load_cfg
    from .build import market_close
    from .cards import AMOUNTS, load_card_amounts
    from .config import load_instruments
    from .eur import currency_of, eur_closes
    from .forecast import EXCLUDE  # the owner's crypto test positions: counted like cash, as in the risk models

    price_root, fund_root = Path(price_root or prices.ROOT), Path(fund_root or fundamentals.ROOT)
    amounts = list(load_card_amounts(target_path)[0]) if Path(target_path).exists() else list(AMOUNTS)
    tech_max = 0.5
    if Path(target_path).exists():
        import tomllib
        tech_max = float(tomllib.loads(Path(target_path).read_text(encoding="utf-8")).get("tech_max", 0.5))
    cfg = load_cfg().allocation
    basket = load_basket(edits_path) if basket is None else dict(basket)
    total = int(sum(basket.values()))
    if edits is None:  # round 4: the page sends a basket; its amounts are fixed and nothing else is bought
        edits = {**NO_EDITS, "fixed": basket, "only": True, "add": list(basket)}
        amount = total or amount
    else:
        edits = {**NO_EDITS, **edits}
    if amount and int(amount) > 0 and int(amount) not in amounts:
        amounts = [*amounts, int(amount)]
    hold = (desk.get("impact") or {}).get("holdings") or []
    now_value = lambda r: float(r.get("value_now", r["value"]))  # noqa: E731  at the close, not the report date
    values = {r["ticker"]: now_value(r) for r in hold if r["ticker"] not in EXCLUDE}
    test_value = sum(now_value(r) for r in hold if r["ticker"] in EXCLUDE)
    tech = {r["ticker"] for r in hold if r.get("tech")}
    cards = (cards_doc or {}).get("cards") or {}
    cards = cards if isinstance(cards, dict) else {c["ticker"]: c for c in cards}
    tech |= {t for t, c in cards.items() if c.get("sector") == "Technology"}
    ideas = [s["ticker"] for s in fc.get("subjects") or [] if "idea" in (s.get("groups") or []) and s["ticker"] not in values]
    searched = {t for t in edits["add"] if t not in values and t not in ideas}  # added through the search, not held nor an Idea
    expected = {t: e["combined"] for t, e in (fc.get("expected") or {}).items()}
    seen_path = Path(out_dir) / "allocation_added.json"  # views of added stocks from their last fetch, for runs without the server
    try:
        seen = json.loads(seen_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        seen = {}
    for t in edits["add"]:  # stocks the owner added: fetched on demand (ticker only), then candidates like the Ideas cards
        if fetch_added is not None and t not in values and t not in ideas:
            try:
                e = ((fetch_added(t) or {}).get("fc") or {}).get("expected") or {}
                if e.get("combined") is not None:
                    seen[t] = e["combined"]
            except Exception:  # noqa: BLE001  shown as left out (no prices) instead of failing the page
                pass
        if seen.get(t) is not None:
            expected.setdefault(t, seen[t])
        if t not in values and t not in ideas:
            ideas.append(t)
    out = {"available": False, "why": "No modelled holdings or ideas with a year of euro prices."}
    if values or ideas:
        inst = load_instruments(instruments_path) if Path(instruments_path).exists() else {}
        eurusd = prices.load("EURUSD=X", price_root)
        cols, cur = {}, {}
        for t in [*values, *ideas]:
            cur[t] = currency_of(t, fund_root, inst)
            c = eur_closes(prices.load(t, price_root), cur[t], eurusd)
            if c is not None and not c.dropna().empty:
                cols[t] = c
        fx = float(eurusd.dropna().iloc[-1]) if not eurusd.dropna().empty else None

        def cap_eur(t):  # Yahoo gives market cap in the quote currency
            m = (fundamentals.load_fundamentals(t, fund_root) or {}).get("marketCap") or (cards.get(t) or {}).get("market_cap")
            if not m:
                return None
            return m if cur.get(t) == "EUR" else (m / fx if cur.get(t) == "USD" and fx else None)

        def sector(t):
            return (fundamentals.load_fundamentals(t, fund_root) or {}).get("sector") or (cards.get(t) or {}).get("sector") or "Other"

        if cols:
            portfolio = desk.get("portfolio") or {}
            out = build_allocation(pd.DataFrame(cols).sort_index(), values, float(portfolio.get("cash", 0.0)), test_value, ideas, tech,
                                   expected, {t: cap_eur(t) for t in cols},
                                   amounts, tech_max, cfg.risk_aversion, cfg.view_weight, cfg.cash_rate, cfg.years,
                                   market_close(price_root), edits=edits, sectors={t: sector(t) for t in cols},
                                   lock_min=cfg.lock_min)
            if out["available"]:
                ref = Path(out_dir, "refreshed.json")
                out["refreshed"] = json.loads(ref.read_text(encoding="utf-8")).get("date") if ref.exists() else None
                out["amount"] = int(amount) if amount else None
                out["holdings_as_of"] = (desk.get("meta") or {}).get("holdings_as_of")
                out["basket"], out["total"] = basket, total
                for r in out["rows"]:
                    r["searched"] = r["ticker"] in searched
    Path(out_dir, "allocation.json").write_text(json.dumps(out, allow_nan=False), encoding="utf-8")
    if edits["add"]:
        seen_path.write_text(json.dumps({t: seen[t] for t in edits["add"] if t in seen}), encoding="utf-8")
    return out
