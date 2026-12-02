import math

import numpy as np
import pytest

from nordic_desk.fanmodels import Prior, bayes_gbm, gbm, posterior

QS = (0.1, 0.5, 0.9)
DAY = 252


def returns(mu_year, vol_year, days, seed=1):
    rng = np.random.default_rng(seed)
    return rng.normal(mu_year / DAY, vol_year / math.sqrt(DAY), days)


def test_gbm_median_and_symmetric_log_band():
    f = gbm(0.07, 0.2, 1.0, QS)
    assert f[0.5] == pytest.approx(math.exp(0.07))
    assert math.log(f[0.9]) - 0.07 == pytest.approx(0.07 - math.log(f[0.1]))
    assert math.log(f[0.9]) - 0.07 == pytest.approx(1.2815516 * 0.2, rel=1e-6)


def test_gbm_band_grows_with_square_root_of_time():
    one, four = gbm(0.0, 0.2, 1.0, QS), gbm(0.0, 0.2, 4.0, QS)
    assert math.log(four[0.9]) == pytest.approx(2 * math.log(one[0.9]))


def test_no_data_gives_prior_centre():
    prior = Prior(drift=0.06, vol=0.2, drift_years=5, vol_years=1)
    f = bayes_gbm(np.array([]), prior, 1.0, QS)
    assert f[0.5] == pytest.approx(math.exp(0.06), rel=1e-9)


def test_drift_shrinks_to_anchor_and_less_with_more_data():
    prior = Prior(drift=0.06, vol=0.2, drift_years=5, vol_years=1)
    short = posterior(returns(0.40, 0.2, DAY, seed=2), prior)
    long = posterior(returns(0.40, 0.2, 20 * DAY, seed=2), prior)
    raw_short = returns(0.40, 0.2, DAY, seed=2).mean() * DAY
    assert 0.06 < short.drift < raw_short
    assert abs(short.drift - 0.06) < abs(long.drift - 0.06)


def test_long_history_and_weak_prior_match_plain_gbm():
    r = returns(0.08, 0.25, 60 * DAY, seed=3)
    prior = Prior(drift=0.0, vol=0.1, drift_years=0.01, vol_years=0.01)
    b = bayes_gbm(r, prior, 1.0, QS)
    g = gbm(r.mean() * DAY, r.std() * math.sqrt(DAY), 1.0, QS)
    for q in QS:
        assert b[q] == pytest.approx(g[q], rel=0.01)


def test_short_history_gives_wider_band_than_long_history():
    prior = Prior(drift=0.06, vol=0.25, drift_years=5, vol_years=1)
    short = bayes_gbm(returns(0.06, 0.25, 126, seed=4), prior, 1.0, QS)
    long = bayes_gbm(returns(0.06, 0.25, 10 * DAY, seed=4), prior, 1.0, QS)
    width = lambda f: math.log(f[0.9]) - math.log(f[0.1])
    assert width(short) > width(long)


def test_parameter_uncertainty_widens_band_beyond_plain_gbm():
    r = returns(0.06, 0.2, 2 * DAY, seed=5)
    prior = Prior(drift=r.mean() * DAY, vol=r.std() * math.sqrt(DAY), drift_years=0.5, vol_years=0.5)
    b = bayes_gbm(r, prior, 5.0, QS)
    g = gbm(r.mean() * DAY, r.std() * math.sqrt(DAY), 5.0, QS)
    assert b[0.9] / b[0.5] > g[0.9] / g[0.5]


def test_quantiles_ordered_and_positive():
    f = bayes_gbm(returns(-0.2, 0.6, 300, seed=6), Prior(0.05, 0.3, 5, 1), 3.0, (0.05, 0.25, 0.5, 0.75, 0.95))
    vals = list(f.values())
    assert all(v > 0 for v in vals) and vals == sorted(vals)


def test_bad_inputs_rejected():
    with pytest.raises(ValueError):
        gbm(0.05, -0.1, 1.0, QS)
    with pytest.raises(ValueError):
        bayes_gbm(np.array([0.01, np.nan]), Prior(0.05, 0.2, 5, 1), 1.0, QS)
