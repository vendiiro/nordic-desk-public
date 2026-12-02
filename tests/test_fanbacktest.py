import math

import numpy as np
import pandas as pd
import pytest

from nordic_desk import fanbacktest as bt
from nordic_desk.fanmodels import Prior

PRIOR = Prior(drift=0.065, vol=0.25, drift_years=5, vol_years=1)


def series(n=2000, mu=0.08, vol=0.25, seed=1, start="2015-01-02"):
    r = np.random.default_rng(seed).normal(mu / 252, vol / math.sqrt(252), n)
    return pd.Series(100 * np.exp(np.cumsum(r)), index=pd.bdate_range(start, periods=n))


def test_origins_use_only_the_past_and_every_row_has_a_realised_outcome():
    s = series(1500)
    rows = bt.backtest(s, PRIOR)
    assert rows and all(r["origin"] < r["end"] for r in rows)
    for r in rows:
        i = s.index.get_loc(pd.Timestamp(r["origin"]))
        assert r["realised"] == pytest.approx(s.iloc[i + bt.HORIZON] / s.iloc[i])
        assert r["end"] == s.index[i + bt.HORIZON].strftime("%Y-%m-%d")


def test_changing_the_future_never_changes_an_earlier_forecast():
    s = series(1500, seed=2)
    a = bt.backtest(s, PRIOR)
    s2 = s.copy()
    s2.iloc[-300:] *= 3.0
    b = bt.backtest(s2, PRIOR)
    cut = s.index[-300 - bt.HORIZON].strftime("%Y-%m-%d")
    early_a, early_b = [r for r in a if r["origin"] < cut], [r for r in b if r["origin"] < cut]
    assert early_a and [r["bayes"] for r in early_a] == [r["bayes"] for r in early_b]


def test_too_short_a_series_gives_no_rows():
    assert bt.backtest(series(300), PRIOR) == []


def test_summary_counts_coverage_and_tails():
    rows = [{"bayes": {"0.1": 0.9, "0.5": 1.0, "0.9": 1.2}, "plain": {"0.1": 0.9, "0.5": 1.0, "0.9": 1.2}, "realised": x}
            for x in (0.8, 1.0, 1.1, 1.3)]
    s = bt.summary(rows, "bayes")
    assert s["n"] == 4 and s["coverage"] == 0.5 and s["below"] == 0.25 and s["above"] == 0.25


def test_pinball_is_zero_for_a_perfect_forecast_and_grows_with_error():
    good = [{"bayes": {"0.1": 1.1, "0.5": 1.1, "0.9": 1.1}, "realised": 1.1}] * 3
    bad = [{"bayes": {"0.1": 1.1, "0.5": 1.1, "0.9": 1.1}, "realised": 1.6}] * 3
    assert bt.summary(good, "bayes")["pinball"] == pytest.approx(0.0, abs=1e-12)
    assert bt.summary(bad, "bayes")["pinball"] > 0.05


def test_calibrated_data_gives_roughly_80_percent_coverage_for_the_bayes_fan():
    rows = []
    for seed in range(12):
        rows += bt.backtest(series(2600, mu=0.07, vol=0.25, seed=seed), PRIOR)
    s = bt.summary(rows, "bayes")
    assert s["n"] > 500 and 0.72 < s["coverage"] < 0.92


def test_run_pools_tickers_and_skips_short_ones(tmp_path):
    from nordic_desk import prices
    for t, n in (("AAA", 2000), ("BBB", 2100), ("SHORT", 200)):
        s = series(n, seed=len(t) + n)
        (tmp_path).mkdir(exist_ok=True)
        s.rename(t).to_frame().to_csv(prices._file(t, tmp_path))
    out = bt.run(["AAA", "BBB", "SHORT", "MISSING"], root=tmp_path, prior=PRIOR)
    assert set(out["per_ticker"]) == {"AAA", "BBB"} and out["pooled"]["bayes"]["n"] == sum(v["bayes"]["n"] for v in out["per_ticker"].values())
    assert set(out["pooled"]) == {"bayes", "plain"} and "note" in out
