import numpy as np
import pandas as pd
import pytest

from nordic_desk.diversifier import rank_diversifiers


def panel(n=300, seed=3):
    rng = np.random.default_rng(seed)
    f = rng.normal(0, 0.012, n)  # one common factor
    cols = {"A": f + rng.normal(0, 0.004, n), "B": f + rng.normal(0, 0.006, n),
            "C": rng.normal(0.0002, 0.010, n),                  # unrelated to the held pair
            "D": f + rng.normal(0, 0.003, n),                   # a near copy of the held pair
            "SPY": 0.8 * f + rng.normal(0, 0.004, n)}
    df = pd.DataFrame({k: 100 * np.cumprod(1 + v) for k, v in cols.items()},
                      index=pd.bdate_range("2025-01-01", periods=n))
    df["E"] = df["C"].where(np.arange(n) >= n - 40)             # only 40 days of history
    return df


VALUES = {"A": 3000.0, "B": 2000.0}


def run(**kw):
    return rank_diversifiers(panel(), VALUES, 500.0, {"A", "B"}, ["C", "D", "E"], 500.0, **kw)


def test_unrelated_candidate_beats_near_copy():
    out = run()
    by = {r["ticker"]: r for r in out["ranked"]}
    assert out["ranked"][0]["ticker"] == "C"
    assert by["C"]["d_vol"] < 0  # an unrelated stock lowers the portfolio volatility
    assert by["C"]["d_vol"] < by["D"]["d_vol"]
    assert by["C"]["corr"] < by["D"]["corr"]


def test_too_short_history_is_skipped_with_a_reason():
    out = run()
    assert [s["ticker"] for s in out["skipped"]] == ["E"]
    assert "history" in out["skipped"][0]["reason"]


def test_changes_are_after_minus_before():
    out = run()
    r = out["ranked"][0]
    assert r["vol_after"] - out["base"]["vol"] == pytest.approx(r["d_vol"])
    assert r["enb_after"] - out["base"]["enb"] == pytest.approx(r["d_enb"])
    assert r["worst_after"] - out["base"]["worst"] == pytest.approx(r["d_worst"])


def test_held_stock_is_not_a_diversifier_candidate():
    out = rank_diversifiers(panel(), VALUES, 500.0, {"A", "B"}, ["A", "C"], 500.0)
    assert [r["ticker"] for r in out["ranked"]] == ["C"]
    assert out["skipped"][0]["ticker"] == "A" and "held" in out["skipped"][0]["reason"]


def test_cap_breakers_sort_after_others():
    # C counts as technology here, so a large addition of it ends above the 50% cap that D (not technology) respects
    out = rank_diversifiers(panel(), VALUES, 500.0, {"A", "B", "C"}, ["C", "D"], 5000.0, tech_max=0.5)
    by = {r["ticker"]: r for r in out["ranked"]}
    assert by["C"]["over_cap"] and not by["D"]["over_cap"]
    assert [r["ticker"] for r in out["ranked"]] == ["D", "C"]  # within the cap first, then by volatility
    out2 = rank_diversifiers(panel(), VALUES, 500.0, {"A", "B", "D"}, ["C", "D"], 500.0, tech_max=0.95)
    assert not any(r["over_cap"] for r in out2["ranked"])


def test_expected_return_is_not_mixed_into_the_rank():
    out = run()
    assert all("score" not in r for r in out["ranked"])
