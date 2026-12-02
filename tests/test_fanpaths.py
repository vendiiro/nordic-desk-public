import math

import numpy as np
import pytest

from nordic_desk import fanpaths
from nordic_desk.fanmodels import Prior, bayes_gbm, posterior

DAY = 252
PRIOR = Prior(drift=0.065, vol=0.28, drift_years=5, vol_years=1)
QS = (0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95)


def returns(mu_year, vol_year, days, seed=1):
    return np.random.default_rng(seed).normal(mu_year / DAY, vol_year / math.sqrt(DAY), days)


def test_paths_start_at_one_and_have_requested_shape():
    p = fanpaths.simulate(returns(0.08, 0.25, 3 * DAY), PRIOR, 1.0, n=50, seed=3)
    assert p.shape[0] == 50 and np.all(p[:, 0] == 1.0) and np.all(p > 0)
    assert p.shape[1] == fanpaths.steps_for(1.0) + 1


def test_same_seed_same_paths_other_seed_other_paths():
    lr = returns(0.08, 0.25, DAY)
    a, b = fanpaths.simulate(lr, PRIOR, 1.0, n=20, seed=1), fanpaths.simulate(lr, PRIOR, 1.0, n=20, seed=1)
    c = fanpaths.simulate(lr, PRIOR, 1.0, n=20, seed=2)
    assert np.array_equal(a, b) and not np.array_equal(a, c)


@pytest.mark.parametrize("years", [1.0, 3.0])
def test_simulated_end_quantiles_match_the_exact_predictive(years):
    lr = returns(0.06, 0.25, 2 * DAY, seed=4)
    p = fanpaths.simulate(lr, PRIOR, years, n=40000, seed=7)
    exact = bayes_gbm(lr, PRIOR, years, QS)
    for q in QS:
        assert np.quantile(p[:, -1], q) == pytest.approx(exact[q], rel=0.03)


def test_short_history_widens_the_simulated_fan():
    wide = fanpaths.simulate(returns(0.06, 0.25, 126, seed=5), PRIOR, 1.0, n=4000, seed=1)[:, -1]
    narrow = fanpaths.simulate(returns(0.06, 0.25, 10 * DAY, seed=5), PRIOR, 1.0, n=4000, seed=1)[:, -1]
    spread = lambda x: np.log(np.quantile(x, 0.9)) - np.log(np.quantile(x, 0.1))
    assert spread(wide) > spread(narrow)


def test_summary_is_ordered_in_every_step():
    p = fanpaths.simulate(returns(0.06, 0.3, DAY), PRIOR, 1.0, n=500, seed=1)
    s = fanpaths.summary(p, QS)
    cols = np.array([s[q] for q in QS])
    assert cols.shape == (len(QS), p.shape[1]) and np.all(np.diff(cols, axis=0) >= 0) and np.all(cols[:, 0] == 1.0)


def test_end_histogram_counts_every_path_and_bins_are_regular():
    p = fanpaths.simulate(returns(0.06, 0.3, DAY), PRIOR, 1.0, n=500, seed=1)
    h = fanpaths.end_histogram(p, bins=20)
    assert sum(h["counts"]) == 500 and len(h["edges"]) == 21
    assert np.allclose(np.diff(h["edges"]), np.diff(h["edges"])[0])


def test_example_paths_are_the_10_50_90_percent_ends():
    p = fanpaths.simulate(returns(0.06, 0.3, DAY), PRIOR, 1.0, n=1000, seed=1)
    ex = fanpaths.example_paths(p)
    ends = p[:, -1]
    assert [e["q"] for e in ex] == [0.1, 0.5, 0.9]
    for e in ex:
        assert np.mean(ends <= e["path"][-1]) == pytest.approx(e["q"], abs=0.01)


def test_target_probability_matches_the_predictive_median_and_is_monotone():
    lr = returns(0.06, 0.25, 3 * DAY, seed=2)
    med = bayes_gbm(lr, PRIOR, 1.0, (0.5,))[0.5]
    assert fanpaths.prob_above(lr, PRIOR, 1.0, med) == pytest.approx(0.5, abs=1e-9)
    assert fanpaths.target_percentile(lr, PRIOR, 1.0, med) == pytest.approx(0.5, abs=1e-9)
    a, b = fanpaths.prob_above(lr, PRIOR, 1.0, 1.1), fanpaths.prob_above(lr, PRIOR, 1.0, 1.4)
    assert 0 < b < a < 1


def test_block_is_json_safe_and_holds_three_horizons_with_the_analyst_position():
    import json
    lr = returns(0.06, 0.25, 3 * DAY, seed=3)
    b = fanpaths.fan_block(lr, PRIOR, price=100.0, analyst={"low": 84.0, "median": 118.0, "high": 150.0}, seed=1)
    json.dumps(b)
    assert set(b["horizons"]) == {"1", "3", "5"}
    h = b["horizons"]["1"]
    assert {"q", "end", "examples", "hist", "stats"} <= set(h)
    s = h["stats"]
    assert s["p10"] < s["median"] < s["p90"] and 0 < s["above_now"] < 1 and 0 < s["above_target"] < 1
    assert s["target_percentile"] == pytest.approx(1 - s["above_target"], abs=1e-9)
    assert h["end"]["median"] == pytest.approx(100 * s["median"], rel=1e-9)


def test_block_without_analyst_has_no_target_numbers_and_flags_short_history():
    b = fanpaths.fan_block(returns(0.06, 0.25, 100), PRIOR, price=50.0, analyst=None, seed=1)
    s = b["horizons"]["1"]["stats"]
    assert s["above_target"] is None and s["target_percentile"] is None and b["short_history"] is True
    assert fanpaths.fan_block(returns(0.06, 0.25, 3 * DAY), PRIOR, 50.0, None, seed=1)["short_history"] is False


def test_bad_returns_rejected():
    with pytest.raises(ValueError):
        fanpaths.simulate(np.array([0.01, np.nan]), PRIOR, 1.0)
