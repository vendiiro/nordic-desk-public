"""Forecast fans for one stock, fund or portfolio: plain GBM and a Bayesian GBM.

Both return the growth multiple (value at horizon / value now) at the asked quantiles.

GBM: daily log returns are normal with a fixed yearly drift and volatility, so the log growth over T years is
normal with mean drift*T and standard deviation vol*sqrt(T).

Bayesian GBM: the drift and the volatility are unknown. A normal-inverse-gamma prior centres them on an anchor
(the desk's market anchor or expected return) with a strength counted in years of pseudo-data, the daily log
returns update it, and the predictive log growth over T years is a Student t. Short histories therefore give
wider fans and a drift pulled to the anchor; long histories end close to plain GBM. No sampling is needed.

A research aid, not investment advice: the fan shows a model's spread, not what will happen.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import stats

DAY = 252


@dataclass(frozen=True)
class Prior:
    drift: float          # yearly log drift the fan centres on without data
    vol: float            # yearly volatility expected without data
    drift_years: float    # strength of the drift anchor, in years of data
    vol_years: float      # strength of the volatility guess, in years of data


@dataclass(frozen=True)
class Posterior:
    drift: float          # yearly log drift after the data
    vol: float            # yearly volatility (posterior mean of the variance, square-rooted)
    m: float              # daily mean location
    kappa: float          # days of evidence on the mean
    a: float              # inverse-gamma shape
    b: float              # inverse-gamma scale (daily variance units)


def _check(qs) -> None:
    if not all(0 < q < 1 for q in qs):
        raise ValueError("quantiles must lie between 0 and 1")


def gbm(drift: float, vol: float, years: float, qs) -> dict[float, float]:
    """Growth multiples at the quantiles for yearly log drift and volatility over `years`."""
    if vol < 0 or years <= 0:
        raise ValueError("volatility must be >= 0 and the horizon > 0")
    _check(qs)
    sd = vol * math.sqrt(years)
    return {q: math.exp(drift * years + sd * stats.norm.ppf(q)) for q in qs}


def posterior(lr: np.ndarray, prior: Prior) -> Posterior:
    """Normal-inverse-gamma update of daily log returns `lr`."""
    lr = np.asarray(lr, dtype=float)
    if not np.all(np.isfinite(lr)):
        raise ValueError("returns must be finite")
    if prior.vol <= 0 or prior.drift_years <= 0 or prior.vol_years <= 0:
        raise ValueError("prior volatility and strengths must be > 0")
    m0, k0 = prior.drift / DAY, prior.drift_years * DAY
    a0 = prior.vol_years * DAY / 2 + 1          # so the prior mean variance equals vol**2 / DAY
    b0 = (a0 - 1) * prior.vol ** 2 / DAY
    n = len(lr)
    if n == 0:
        kn, mn, an, bn = k0, m0, a0, b0
    else:
        xbar = float(lr.mean())
        ss = float(((lr - xbar) ** 2).sum())
        kn = k0 + n
        mn = (k0 * m0 + n * xbar) / kn
        an = a0 + n / 2
        bn = b0 + ss / 2 + k0 * n * (xbar - m0) ** 2 / (2 * kn)
    return Posterior(drift=mn * DAY, vol=math.sqrt(bn / (an - 1) * DAY), m=mn, kappa=kn, a=an, b=bn)


def predictive(lr: np.ndarray, prior: Prior, years: float):
    """The Student t of the log growth over `years`, after the data. Its quantiles feed `bayes_gbm`; its cdf gives the
    chance of beating a level (`fanpaths.prob_above`)."""
    if years <= 0:
        raise ValueError("the horizon must be > 0")
    p = posterior(lr, prior)
    t = years * DAY
    return stats.t(df=2 * p.a, loc=p.m * t, scale=math.sqrt(p.b / p.a * (t + t * t / p.kappa)))


def bayes_gbm(lr: np.ndarray, prior: Prior, years: float, qs) -> dict[float, float]:
    """Growth multiples at the quantiles from the Bayesian GBM's predictive distribution over `years`."""
    _check(qs)
    dist = predictive(lr, prior, years)
    return {q: math.exp(dist.ppf(q)) for q in qs}
