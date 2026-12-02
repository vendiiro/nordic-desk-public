"""Simulated price paths for the stock page's fan: 200 Bayesian GBM paths, their quantile band, the end-point histogram
and the chance of passing a level (today's price, the analysts' target).

Each path first draws its own volatility and drift from what the model has learned (the normal-inverse-gamma posterior of
`fanmodels`), then walks with them. A short history therefore spreads the paths wider, and a long one ends close to plain
GBM. The end points follow exactly the Student t that `fanmodels.bayes_gbm` gives, so the picture and the numbers agree;
the probabilities come from that t, not from counting paths, so they do not wobble with the seed.

Past data only; a research aid, not investment advice.
"""
from __future__ import annotations

import math
import zlib

import numpy as np

from .fanmodels import DAY, Prior, bayes_gbm, posterior, predictive

HORIZONS = (1, 3, 5)
QS = (0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95)
# The prior the desk gives every stock: the market's expected return, a typical volatility, and how many years of data
# those guesses are worth. Evidence beats them after a few years; with a short history they hold the fan together.
MARKET_DRIFT = 0.065   # yearly simple return, the desk's market anchor
PRIOR_VOL = 0.25
DRIFT_YEARS = 5.0
VOL_YEARS = 1.0
SHORT_DAYS = DAY  # less than a year of returns counts as a short history


def steps_for(years: float) -> int:
    """Fortnightly steps for one year, monthly for longer horizons: enough to look like a path, small to store
    (200 paths over 1, 3 and 5 years are about 24 000 numbers, around 100 kB in the stock's page)."""
    return int(round(26 * years)) if years <= 1 else int(round(12 * years))


def seed_for(ticker: str, day: str) -> int:
    """Same ticker and day, same paths: the page does not change on every rebuild, and the tests repeat."""
    return zlib.crc32(f"{ticker}|{day}".encode())


def simulate(lr: np.ndarray, prior: Prior, years: float, n: int = 200, seed: int = 0) -> np.ndarray:
    """`n` paths of growth multiples (value / value now), shape (n, steps + 1), each starting at 1."""
    lr = np.asarray(lr, dtype=float)
    p = posterior(lr, prior)  # also checks that the returns are finite
    if years <= 0 or n < 1:
        raise ValueError("the horizon and the number of paths must be > 0")
    rng = np.random.default_rng(seed)
    steps = steps_for(years)
    dt = years * DAY / steps
    s2 = p.b / rng.gamma(p.a, size=n)                    # daily variance, inverse-gamma
    mu = rng.normal(p.m, np.sqrt(s2 / p.kappa))          # daily drift given that variance
    inc = rng.normal(mu[:, None] * dt, np.sqrt(s2 * dt)[:, None], size=(n, steps))
    return np.exp(np.concatenate([np.zeros((n, 1)), np.cumsum(inc, axis=1)], axis=1))


def summary(paths: np.ndarray, qs=QS) -> dict[float, np.ndarray]:
    """The quantile of the paths at every step."""
    return {q: np.quantile(paths, q, axis=0) for q in qs}


def end_histogram(paths: np.ndarray, bins: int = 28, lo: float | None = None, hi: float | None = None) -> dict:
    """Counts of the end values in equal-width bins (growth multiples)."""
    e = paths[:, -1]
    counts, edges = np.histogram(e, bins=bins, range=(e.min() if lo is None else lo, e.max() if hi is None else hi))
    return {"edges": edges.tolist(), "counts": counts.tolist()}


def example_paths(paths: np.ndarray, qs=(0.1, 0.5, 0.9)) -> list[dict]:
    """The paths whose end value sits at the 10th, 50th and 90th percentile of the ends."""
    order = np.argsort(paths[:, -1])
    return [{"q": q, "path": paths[order[min(int(len(order) * q), len(order) - 1)]]} for q in qs]


def prob_above(lr: np.ndarray, prior: Prior, years: float, level: float) -> float:
    """Chance, by the model, that the value after `years` is above `level` times today's (a growth multiple)."""
    if level <= 0:
        raise ValueError("the level must be > 0")
    return float(1 - predictive(lr, prior, years).cdf(math.log(level)))


def target_percentile(lr: np.ndarray, prior: Prior, years: float, level: float) -> float:
    """Where `level` (a growth multiple) sits in the model's distribution: 0.71 means the model puts 71 % below it."""
    return 1 - prob_above(lr, prior, years, level)


def _r(x, k=4):
    return [round(float(v), k) for v in x]


def fan_block(lr: np.ndarray, prior: Prior, price: float, analyst: dict | None, years=HORIZONS, n: int = 200, seed: int = 0) -> dict:
    """Everything the stock page draws for one stock, in price units and JSON-ready.
    `analyst` is {"low", "median", "high"} in the same currency as `price`, or None."""
    lr = np.asarray(lr, dtype=float)
    out = {"n": n, "price": price, "history_days": int(len(lr)), "short_history": len(lr) < SHORT_DAYS,
           "prior": {"drift": prior.drift, "vol": prior.vol, "drift_years": prior.drift_years, "vol_years": prior.vol_years},
           "horizons": {}}
    for y in years:
        paths = simulate(lr, prior, y, n=n, seed=seed + y)
        q = bayes_gbm(lr, prior, y, QS)
        band = summary(paths, QS)
        ends = paths[:, -1]
        lo, hi = float(np.quantile(ends, 0.005)), float(np.quantile(ends, 0.995))
        stats = {f"p{int(k * 100):02d}": q[k] for k in QS if k != 0.5} | {"median": q[0.5],
                 "above_now": prob_above(lr, prior, y, 1.0), "down20": 1 - prob_above(lr, prior, y, 0.8),
                 "above_target": None, "target_percentile": None, "above_high": None}
        if analyst and price:
            m = analyst["median"] / price
            stats["above_target"] = prob_above(lr, prior, y, m)
            stats["target_percentile"] = 1 - stats["above_target"]
            stats["above_high"] = prob_above(lr, prior, y, analyst["high"] / price)
        out["horizons"][str(y)] = {
            "steps": paths.shape[1] - 1,
            "paths": [_r(p, 2) for p in paths],  # growth multiples; the page multiplies by `price`
            "q": {str(k): _r(band[k] * price, 2) for k in QS},
            "end": {"median": q[0.5] * price, "p10": q[0.1] * price, "p90": q[0.9] * price},
            "examples": [{"q": e["q"], "path": _r(e["path"] * price, 2)} for e in example_paths(paths)],
            "hist": {**end_histogram(paths, 28, lo, hi), "scale": price},
            "stats": {k: (None if v is None else float(v)) for k, v in stats.items()}}
    return out
