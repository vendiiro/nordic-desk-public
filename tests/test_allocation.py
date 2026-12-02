import numpy as np
import pandas as pd
import pytest

from nordic_desk import allocation as al


def _returns(n=600, k=4, seed=3):
    rng = np.random.default_rng(seed)
    common = rng.normal(0, 0.01, n)
    X = np.column_stack([0.6 * common + rng.normal(0, 0.012 + 0.002 * i, n) for i in range(k)])
    return X


def test_ledoit_wolf_is_a_valid_shrunk_covariance():
    X = _returns()
    cov, d = al.ledoit_wolf(X)
    assert 0 <= d <= 1
    assert np.allclose(cov, cov.T) and np.linalg.eigvalsh(cov).min() > 0
    S = np.cov(X.T, bias=True)
    assert np.allclose(np.diag(cov), np.diag(S))  # the target keeps each variance
    # few days, many stocks: shrink harder than with a long history
    _, d_short = al.ledoit_wolf(_returns(n=40, k=8))
    _, d_long = al.ledoit_wolf(_returns(n=4000, k=8))
    assert d_short > d_long


def test_implied_returns_and_no_views_give_the_prior():
    cov = np.array([[0.04, 0.01], [0.01, 0.09]])
    w = np.array([0.6, 0.4])
    pi = al.implied_returns(cov, w, 2.5)
    assert pi == pytest.approx(2.5 * cov @ w)
    assert al.posterior(pi, cov, {}, 0.5) == pytest.approx(pi)


def test_a_view_moves_its_stock_by_the_view_weight():
    cov = np.array([[0.04, 0.01, 0.0], [0.01, 0.09, 0.02], [0.0, 0.02, 0.06]])
    pi = al.implied_returns(cov, np.array([0.4, 0.3, 0.3]), 2.5)
    half = al.posterior(pi, cov, {1: pi[1] + 0.05}, 0.5)
    assert half[1] == pytest.approx(pi[1] + 0.025)  # a single view moves its stock the view weight of the way
    more = al.posterior(pi, cov, {1: pi[1] + 0.05}, 0.8)
    assert more[1] == pytest.approx(pi[1] + 0.04)
    assert al.posterior(pi, cov, {1: pi[1] + 0.05}, 1.0)[1] == pytest.approx(pi[1] + 0.05)
    two = al.posterior(pi, cov, {0: pi[0] - 0.02, 1: pi[1] + 0.05}, 0.5)
    assert two[0] < pi[0] and two[1] > pi[1]


def test_targets_with_no_views_are_the_market_weights():
    cov = np.array([[0.04, 0.01, 0.0], [0.01, 0.09, 0.02], [0.0, 0.02, 0.06]])
    w = np.array([0.5, 0.2, 0.3])
    t = al.target_weights(al.implied_returns(cov, w, 2.5), cov, 2.5, np.array([False, False, False]), 0.5)
    assert t == pytest.approx(w, abs=1e-4)


def test_targets_long_only_sum_one_and_tech_cap_binds():
    cov = np.diag([0.04, 0.04, 0.04])
    mu = np.array([0.20, 0.15, 0.02])
    tech = np.array([True, True, False])
    t = al.target_weights(mu, cov, 2.5, tech, 0.5)
    assert t.min() >= -1e-9 and t.sum() == pytest.approx(1)
    assert t[tech].sum() == pytest.approx(0.5, abs=1e-4)
    free = al.target_weights(mu, cov, 2.5, tech, 1.0)
    assert free[tech].sum() > 0.5


def test_buy_only_moves_towards_targets_and_adds_up():
    v = np.array([600.0, 300.0, 100.0])
    tgt = np.array([0.4, 0.3, 0.3])
    x = al.buy_only(v, tgt, 500, np.array([False, False, False]), 0.5, other=0.0)
    assert x.min() >= -1e-6 and x.sum() == pytest.approx(500)
    before = np.abs(v / v.sum() - tgt).sum()
    after = np.abs((v + x) / (v.sum() + 500) - tgt).sum()
    assert after < before
    assert x[0] == pytest.approx(0, abs=1)  # already overweight: nothing to buy


def test_buy_only_keeps_tech_under_the_cap_when_it_can():
    v = np.array([500.0, 500.0])
    tech = np.array([True, False])
    x = al.buy_only(v, np.array([0.9, 0.1]), 1000, tech, 0.5, other=0.0)
    assert (v[0] + x[0]) / 2000 <= 0.5 + 1e-6


def _panel(n=900, seed=5):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2023-01-02", periods=n)
    cols = {}
    for i, t in enumerate(["AAA", "BBB", "CCC", "SPY"]):
        cols[t] = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01 + 0.002 * i, n)))
    return pd.DataFrame(cols, index=idx)


def test_build_allocation_shape_and_rules():
    panel = _panel()
    d = al.build_allocation(panel, values={"AAA": 6000.0, "BBB": 4000.0}, cash=500.0, other=300.0, ideas=["CCC"],
                            tech={"AAA"}, expected={"AAA": 0.12, "BBB": 0.05, "CCC": 0.10},
                            mcap={"AAA": 2e11, "BBB": 1e11, "CCC": None}, amounts=[1000, 2000], tech_max=0.5,
                            delta=2.5, weight=0.5, cash_rate=0.02, years=3, close="2026-06-30")
    rows = {r["ticker"]: r for r in d["rows"]}
    assert set(rows) == {"AAA", "BBB", "CCC"} and rows["CCC"]["group"] == "idea" and rows["AAA"]["group"] == "held"
    assert sum(r["target"] for r in rows.values()) == pytest.approx(1)
    assert rows["CCC"]["now"] == 0 and rows["AAA"]["now"] == pytest.approx(0.6)
    for a in ("1000", "2000"):
        assert sum(r["buy"][a] for r in rows.values()) == pytest.approx(int(a), abs=1)
        assert min(r["buy"][a] for r in rows.values()) >= 0
    assert all(r["would_sell"] >= 0 for r in rows.values())
    assert d["prior_from"]["CCC"] == "median"  # no market cap: the median of the rest
    f = d["facts"]
    assert set(f) >= {"vol_now", "vol_targets", "ret_now", "ret_targets", "tech_after", "cash_share"}
    assert set(f["vol_after"]) == {"1000", "2000"}
    assert d["settings"] == {"delta": 2.5, "weight": 0.5, "cash_rate": 0.02, "years": 3, "tech_max": 0.5, "lock_min": 0.1}
    assert d["close"] == "2026-06-30" and d["window"]["days"] <= 3 * 252


def test_build_allocation_leaves_out_short_histories_and_names_them():
    panel = _panel()
    panel.loc[panel.index[:-100], "CCC"] = np.nan  # only 100 days
    d = al.build_allocation(panel, values={"AAA": 6000.0, "BBB": 4000.0}, cash=0.0, other=0.0, ideas=["CCC"], tech=set(),
                            expected={"AAA": 0.1}, mcap={}, amounts=[1000], tech_max=0.5, delta=2.5, weight=0.5, cash_rate=0.02, years=3, close=panel.index[-1].strftime("%Y-%m-%d"))
    assert {r["ticker"] for r in d["rows"]} == {"AAA", "BBB"}
    assert d["left_out"] == [{"ticker": "CCC", "why": "under a year of prices"}]


def test_build_allocation_uses_no_prices_after_the_close():
    panel = _panel()
    a = al.build_allocation(panel, values={"AAA": 1.0, "BBB": 1.0}, cash=0.0, other=0.0, ideas=[], tech=set(), expected={},
                            mcap={}, amounts=[1000], tech_max=0.5, delta=2.5, weight=0.5, cash_rate=0.02, years=3, close=panel.index[-50].strftime("%Y-%m-%d"))
    spiked = panel.copy()
    spiked.iloc[-49:] *= 3
    b = al.build_allocation(spiked, values={"AAA": 1.0, "BBB": 1.0}, cash=0.0, other=0.0, ideas=[], tech=set(), expected={},
                            mcap={}, amounts=[1000], tech_max=0.5, delta=2.5, weight=0.5, cash_rate=0.02, years=3, close=panel.index[-50].strftime("%Y-%m-%d"))
    assert [r["target"] for r in a["rows"]] == pytest.approx([r["target"] for r in b["rows"]])


def test_ledoit_wolf_matches_the_reference_code_on_a_fixed_case():
    # port of Ledoit & Wolf's covCor.m, written out here as the hand check
    X = np.random.default_rng(1).normal(size=(60, 5)) @ np.random.default_rng(2).normal(size=(5, 5)) * 0.01
    t, n = X.shape
    x = X - X.mean(0)
    S = x.T @ x / t
    var = np.diag(S)[:, None]
    sv = np.sqrt(var)
    rbar = ((S / (sv @ sv.T)).sum() - n) / (n * (n - 1))
    F = rbar * (sv @ sv.T)
    np.fill_diagonal(F, var[:, 0])
    phi_m = (x ** 2).T @ (x ** 2) / t - S ** 2
    th = (x ** 3).T @ x / t - var * S
    np.fill_diagonal(th, 0)
    rho = np.diag(phi_m).sum() + rbar * ((1 / sv) @ sv.T * th).sum()
    s = max(0.0, min(1.0, (phi_m.sum() - rho) / np.linalg.norm(S - F, "fro") ** 2 / t))
    cov, d = al.ledoit_wolf(X)
    assert d == pytest.approx(s) and cov == pytest.approx(s * F + (1 - s) * S)



def _call(panel, values, ideas=(), expected=None, **kw):
    args = dict(cash=0.0, other=0.0, ideas=list(ideas), tech=set(), expected=expected or {}, mcap={}, amounts=[1000], tech_max=0.5,
                delta=2.5, weight=0.5, cash_rate=0.02, years=3, close=panel.index[-1].strftime("%Y-%m-%d"))
    return al.build_allocation(panel, values=values, **{**args, **kw})


def test_prior_is_on_the_total_return_level_of_the_views():
    panel = _panel()
    d = _call(panel, {"AAA": 1.0, "BBB": 1.0})
    assert all(r["prior"] > 0.02 for r in d["rows"])
    flat = _call(panel, {"AAA": 1.0, "BBB": 1.0}, cash_rate=0.0)
    assert [r["prior"] for r in d["rows"]] == pytest.approx([r["prior"] + 0.02 for r in flat["rows"]])
    assert [r["target"] for r in d["rows"]] == pytest.approx([r["target"] for r in flat["rows"]], abs=1e-4)


def test_nothing_modelled_is_unavailable_not_a_crash():
    panel = _panel()
    panel.loc[panel.index[:-100], ["AAA", "BBB"]] = np.nan
    d = _call(panel, {"AAA": 1.0, "BBB": 1.0})
    assert d["available"] is False and "year" in d["why"] and len(d["left_out"]) == 2


def test_histories_that_do_not_overlap_are_unavailable():
    panel = _panel()
    panel.loc[panel.index[450:], "AAA"] = np.nan
    panel.loc[panel.index[:450], "BBB"] = np.nan
    d = _call(panel, {"AAA": 1.0, "BBB": 1.0}, close=panel.index[-1].strftime("%Y-%m-%d"), years=4)
    assert d["available"] is False


def test_a_price_that_never_moves_is_left_out():
    panel = _panel()
    panel["CCC"] = 50.0
    d = _call(panel, {"AAA": 1.0, "BBB": 1.0}, ideas=["CCC"])
    assert d["available"] and {r["ticker"] for r in d["rows"]} == {"AAA", "BBB"}
    assert {"ticker": "CCC", "why": "price did not move"} in d["left_out"]
    import json
    json.dumps(d, allow_nan=False)


def test_tech_cap_that_cannot_hold_is_said():
    panel = _panel()
    d = _call(panel, {"AAA": 1.0, "BBB": 1.0}, tech={"AAA", "BBB"})
    assert any("technology" in n for n in d["notes"])


def test_zero_amount_is_skipped():
    d = _call(_panel(), {"AAA": 1.0, "BBB": 1.0}, amounts=[0, 1000])
    assert d["amounts"] == [1000]


# ---- redesign: four charts (risk shares, view sensitivity, return–risk map, history) ----

def _full():
    return _call(_panel(), {"AAA": 6000.0, "BBB": 4000.0}, ideas=["CCC"], expected={"AAA": 0.15, "BBB": 0.03, "CCC": 0.10},
                 mcap={"AAA": 2e11, "BBB": 1e11, "CCC": 1e11}, amounts=[1000, 2000])


def test_risk_shares_add_up_and_follow_the_weights():
    d = _full()
    for k in ("risk_now", "risk_target"):
        assert sum(r[k] for r in d["rows"]) == pytest.approx(1)
    c = next(r for r in d["rows"] if r["ticker"] == "CCC")
    assert c["risk_now"] == 0 and c["risk_target"] > 0
    assert d["facts"]["top_risk_now"] == pytest.approx(max(r["risk_now"] for r in d["rows"]))


def test_view_sensitivity_runs_from_no_views_to_full_trust():
    d = _full()
    s = d["sensitivity"]
    assert s["weights"] == [0.0, 0.5, 1.0]
    rows = {r["ticker"]: r for r in d["rows"]}
    for t, r in rows.items():
        assert r["sens"][1] == pytest.approx(r["target"], abs=1e-6)  # the middle one is the one used
    # with no views the targets are the market weights
    assert rows["AAA"]["sens"][0] == pytest.approx(0.5, abs=1e-3) and rows["CCC"]["sens"][0] == pytest.approx(0.25, abs=1e-3)
    assert rows["AAA"]["sens"][2] >= rows["AAA"]["sens"][1] >= rows["AAA"]["sens"][0] - 1e-6  # the strong view pulls up


def test_return_risk_map_has_stocks_portfolios_and_a_frontier():
    d = _full()
    m = d["map"]
    assert {p["ticker"] for p in m["stocks"]} == {"AAA", "BBB", "CCC"}
    assert all(p["vol"] > 0 for p in m["stocks"])
    assert set(m["portfolios"]) == {"now", "targets"} and set(m["after"]) == {"1000", "2000"}
    f = m["frontier"]
    assert len(f) >= 5 and all(a["vol"] <= b["vol"] + 1e-9 for a, b in zip(f, f[1:]))
    t = m["portfolios"]["targets"]
    assert any(abs(p["vol"] - t["vol"]) < 0.02 and abs(p["ret"] - t["ret"]) < 0.01 for p in f)  # the targets sit on it


def test_history_compares_constant_mixes_over_the_window():
    d = _full()
    h = d["history"]
    assert len(h["dates"]) == len(h["now"]) == len(h["targets"]) and h["now"][0] == 1 and h["targets"][0] == 1
    assert len(h["dates"]) <= 3 * 53 + 2  # weekly points keep the page light
    assert -1 < h["worst_now"] <= 0 and -1 < h["worst_targets"] <= 0
    assert h["dates"][-1] == d["window"]["end"]


def test_takeaways_are_plain_sentences_from_the_numbers():
    d = _full()
    tk = d["takeaways"]
    assert set(tk) == {"risk", "views", "map", "history"}
    assert all(isinstance(v, str) and v.endswith(".") for v in tk.values())
    assert "will" not in " ".join(tk.values()).lower().split()


def test_failed_sensitivity_solve_is_null_not_a_crash(monkeypatch):
    real = al.target_weights
    calls = {"n": 0}

    def flaky(mu, cov, delta, tech, tech_max):
        calls["n"] += 1
        if calls["n"] == 2:  # the first one is the target itself; the next is the no-views solve
            raise ValueError("did not settle")
        return real(mu, cov, delta, tech, tech_max)

    monkeypatch.setattr(al, "target_weights", flaky)
    d = _full()
    assert all(r["sens"][0] is None for r in d["rows"]) and isinstance(d["takeaways"]["views"], str)


def test_history_starts_on_the_close_before_the_first_return_and_has_unique_dates():
    p = _panel()
    d = _call(p, {"AAA": 6000.0, "BBB": 4000.0}, ideas=["CCC"])
    h = d["history"]
    assert len(set(h["dates"])) == len(h["dates"])
    assert h["dates"][0] < d["window"]["start"] and h["dates"][0] in {x.strftime("%Y-%m-%d") for x in p.index}


def test_history_drawdown_series_keep_the_daily_trough():
    h = _full()["history"]
    assert len(h["dd_now"]) == len(h["dates"]) == len(h["dd_targets"])
    assert min(h["dd_now"]) == pytest.approx(h["worst_now"]) and min(h["dd_targets"]) == pytest.approx(h["worst_targets"])
    assert h["dd_now"][0] == 0 and all(x <= 0 for x in h["dd_now"])


def test_ideas_only_has_no_portfolio_to_compare():
    d = _call(_panel(), {}, ideas=["AAA", "BBB", "CCC"], expected={"AAA": 0.1})
    assert d["facts"]["has_holdings"] is False
    tk = d["takeaways"]
    assert "today’s weights" not in tk["history"] and "today" not in tk["risk"].lower()
    assert "cut" not in tk["map"] and "add" not in tk["map"].split()[:4]


def test_no_views_says_so():
    d = _call(_panel(), {"AAA": 6000.0, "BBB": 4000.0}, ideas=["CCC"])
    assert d["takeaways"]["views"].startswith("No 12-month views yet")


def test_one_stock_risk_sentence_reads_right():
    d = _call(_panel(), {"AAA": 6000.0, "BBB": 4000.0}, ideas=["CCC"], expected={"AAA": 0.1})
    tk = al.takeaways([{**d["rows"][0], "risk_now": 1.0}, *[{**r, "risk_now": 0.0} for r in d["rows"][1:]]], d["facts"], d["history"])
    assert " carries 100%" in tk["risk"]


# --- round 3: the owner steers the candidates -------------------------------------------------------------------

def _edited(edits, sectors=None, amounts=(2000,), **kw):
    return _call(_panel(), {"AAA": 6000.0, "BBB": 4000.0}, ideas=["CCC"], expected={"AAA": 0.15, "BBB": 0.03, "CCC": 0.10},
                 mcap={"AAA": 2e11, "BBB": 1e11, "CCC": 1e11}, amounts=list(amounts), edits=edits,
                 sectors=sectors or {"AAA": "Technology", "BBB": "Health", "CCC": "Industrials"}, **kw)


def _rows(d):
    return {r["ticker"]: r for r in d["rows"]}


def test_buy_only_honours_lower_and_upper_bounds():
    v, tgt = np.array([600.0, 400.0, 0.0]), np.array([0.3, 0.4, 0.3])
    x = al.buy_only(v, tgt, 1000.0, np.zeros(3, bool), 0.5, 0.0, lo=np.array([0.0, 300.0, 0.0]), hi=np.array([0.0, 1000.0, 1000.0]))
    assert x[0] == pytest.approx(0, abs=1e-6) and x[1] >= 300 - 1e-6 and x.sum() == pytest.approx(1000)


def test_no_edits_keeps_the_model_split():
    d = _edited(None)
    for r in d["rows"]:
        assert r["buy"]["2000"] == r["model_buy"]["2000"] and r["state"] == ""


def test_removed_stock_gets_nothing_and_is_marked():
    base = _rows(_edited(None))
    top = max(base, key=lambda t: base[t]["buy"]["2000"])
    r = _rows(_edited({"drop": [top]}))
    assert r[top]["buy"]["2000"] == 0 and r[top]["state"] == "removed" and r[top]["model_buy"]["2000"] > 0
    assert sum(x["buy"]["2000"] for x in r.values()) == 2000


def test_locked_stock_gets_at_least_the_minimum_share():
    base = _rows(_edited(None))
    low = min(base, key=lambda t: base[t]["buy"]["2000"])
    r = _rows(_edited({"lock": [low]}))
    assert r[low]["buy"]["2000"] >= 0.1 * 2000 and r[low]["state"] == "locked"


def test_fixed_amount_is_kept_and_the_rest_is_split():
    r = _rows(_edited({"fixed": {"BBB": 700}}))
    assert r["BBB"]["buy"]["2000"] == 700 and r["BBB"]["state"] == "fixed"
    assert sum(x["buy"]["2000"] for x in r.values()) == 2000


def test_fixed_amounts_above_the_amount_are_scaled_and_said():
    d = _edited({"fixed": {"AAA": 1500, "BBB": 1500}})
    r = _rows(d)
    assert r["AAA"]["buy"]["2000"] + r["BBB"]["buy"]["2000"] == 2000
    assert any("more than the amount" in n for n in d["edit_notes"]["2000"])


def test_sector_filter_limits_buys_but_not_locks():
    r = _rows(_edited({"sectors": ["Health"], "lock": ["CCC"]}))
    assert r["AAA"]["buy"]["2000"] == 0 and r["CCC"]["buy"]["2000"] >= 200
    assert r["BBB"]["buy"]["2000"] + r["CCC"]["buy"]["2000"] == 2000


def test_rows_carry_sector_and_a_reason():
    r = _rows(_edited(None))
    assert r["AAA"]["sector"] == "Technology"
    assert "view +15%" in r["AAA"]["reason"].lower() and "vs its target" in r["AAA"]["reason"]
    assert any(w in r["AAA"]["reason"] for w in ("lowers risk", "adds risk", "neutral for risk"))
    assert "no view" in r["CCC"]["reason"] or "view +10%" in r["CCC"]["reason"].lower()


def test_edit_note_compares_your_split_with_the_model():
    d = _edited({"fixed": {"BBB": 1500}})
    assert d["facts"]["model_vol_after"]["2000"] != d["facts"]["vol_after"]["2000"]
    assert any("model’s own split" in n for n in d["edit_notes"]["2000"])
    assert _edited(None)["edit_notes"]["2000"] == []
    assert set(d["map"]["model_after"]) == {"2000"}


def test_added_stock_is_a_candidate_marked_added():
    d = _call(_panel(), {"AAA": 6000.0, "BBB": 4000.0}, ideas=["CCC"], expected={}, amounts=[2000], edits={"add": ["CCC"]}, sectors={})
    r = _rows(d)
    assert r["CCC"]["state"] == "added" and r["CCC"]["group"] == "idea" and r["CCC"]["sector"] == "Other"


def test_edits_file_round_trip_and_reset(tmp_path):
    p = tmp_path / "allocation.local.toml"
    assert al.load_edits(p) == al.NO_EDITS
    e = {"drop": ["AAA"], "lock": ["BBB"], "fixed": {"CCC": 500}, "sectors": ["Health", "Consumer Defensive"], "add": ["XLV"]}
    al.save_edits(e, p)
    assert al.load_edits(p) == e
    al.save_edits(al.NO_EDITS, p)
    assert al.load_edits(p) == al.NO_EDITS


def test_parse_edits_validates_tickers_and_amounts():
    e = al.parse_edits({"drop": ["aaa,BBB"], "lock": [""], "fixed": ["CCC:500,DDD:-3,EEE:x"], "sectors": ["Health"], "add": ["XLV"]})
    assert e == {"drop": ["AAA", "BBB"], "lock": [], "fixed": {"CCC": 500}, "sectors": ["Health"], "add": ["XLV"]}
    with pytest.raises(ValueError):
        al.parse_edits({"add": ["<script>"]})


def _store(tmp_path):
    from nordic_desk import fundamentals, prices
    p = _panel()
    root, fund = tmp_path / "prices", tmp_path / "fund"
    for t in ["AAA", "BBB", "CCC", "SPY"]:
        prices.update([t], root=root, fetch=lambda tk, start, s=p[t]: s)
    prices.update(["EURUSD=X"], root=root, fetch=lambda tk, start: pd.Series(1.1, index=p.index))
    secs = {"AAA": "Technology", "BBB": "Health", "CCC": "Industrials", "SPY": None}
    fundamentals.update_fundamentals(list(secs), root=fund, fetch=lambda t: {"currency": "EUR", "sector": secs[t], "quote_type": "EQUITY"})
    return root, fund


def test_write_allocation_applies_saved_edits_and_fetches_added_stocks(tmp_path):
    root, fund = _store(tmp_path)
    epath = tmp_path / "allocation.local.toml"
    al.save_edits({**al.NO_EDITS, "drop": ["BBB"], "add": ["CCC"]}, epath)
    desk = {"impact": {"holdings": [{"ticker": "AAA", "value": 6000.0, "value_now": 6000.0, "tech": True},
                                    {"ticker": "BBB", "value": 4000.0, "value_now": 4000.0}]}, "portfolio": {"cash": 0.0}, "meta": {}}
    fc = {"subjects": [], "expected": {"AAA": {"combined": 0.1}}}
    asked = []
    d = al.write_allocation(tmp_path, desk, fc, None, root, fund, instruments_path=tmp_path / "none.toml", target_path=tmp_path / "none.toml",
                            edits_path=epath, edits=al.load_edits(epath), fetch_added=lambda t: asked.append(t) or {"fc": {"expected": {"combined": 0.12}}})
    r = _rows(d)
    assert asked == ["CCC"] and r["CCC"]["state"] == "added" and r["CCC"]["view"] == 0.12
    assert r["BBB"]["state"] == "removed" and all(b == 0 for b in r["BBB"]["buy"].values())
    assert r["AAA"]["sector"] == "Technology" and "Health" in d["sectors"]
    assert (tmp_path / "allocation.json").exists()
    again = al.write_allocation(tmp_path, desk, fc, None, root, fund, instruments_path=tmp_path / "none.toml",  # the weekly site run
                                target_path=tmp_path / "none.toml", edits_path=epath, edits=al.load_edits(epath))
    assert _rows(again)["CCC"]["view"] == 0.12  # the added stock's view is kept from the last fetch


def test_write_allocation_extra_amount_is_computed(tmp_path):
    root, fund = _store(tmp_path)
    desk = {"impact": {"holdings": [{"ticker": "AAA", "value": 6000.0}, {"ticker": "BBB", "value": 4000.0}]}, "portfolio": {"cash": 0.0}, "meta": {}}
    d = al.write_allocation(tmp_path, desk, {"subjects": [], "expected": {}}, None, root, fund, instruments_path=tmp_path / "n.toml",
                            target_path=tmp_path / "n.toml", edits_path=tmp_path / "e.toml", amount=1234)
    assert "1234" in d["rows"][0]["buy"] and d["amount"] == 1234


def test_rows_carry_the_weight_after_your_split():
    r = _rows(_edited({"fixed": {"CCC": 2000}}))
    assert sum(x["after"]["2000"] for x in r.values()) == pytest.approx(1)
    assert r["CCC"]["after"]["2000"] == pytest.approx(2000 / 12000)


def test_rounding_never_gives_an_unbought_stock_a_buy():
    from nordic_desk.allocation import _whole_euros
    keep = np.array([False, False, True, True, True])
    r = _whole_euros(np.array([0.0, 0.0, 1000 / 3, 1000 / 3, 1000 / 3]), 1000, keep)
    assert r[:2] == [0.0, 0.0] and sum(r) == 1000
    r = _whole_euros(np.array([0.0] + [1000 / 6] * 6), 1000, np.array([False] + [True] * 6))
    assert r[0] == 0.0 and min(r) >= 0 and sum(r) == 1000


def test_fixed_amount_above_the_total_is_capped_and_said():
    d = _edited({"fixed": {"BBB": 5000}})
    assert _rows(d)["BBB"]["buy"]["2000"] == 2000
    assert any("BBB" in n and "capped" in n for n in d["edit_notes"]["2000"])


def test_cash_left_over_counts_as_cash_in_the_after_figures():
    d = _edited({"fixed": {"BBB": 500}, "sectors": ["Health"]})  # only BBB may be bought: €1 500 stays as cash
    f, rows = d["facts"], _rows(d)
    w = np.array([rows[t]["after"]["2000"] for t in ("AAA", "BBB", "CCC")])
    assert abs(w.sum() - (10000 + 500) / 12000) < 1e-6
    assert any("rest stays as cash" in n for n in d["edit_notes"]["2000"])
    assert f["ret_after"]["2000"] > 0


def test_parse_edits_rejects_unicode_digits():
    from nordic_desk.allocation import parse_edits
    assert parse_edits({"fixed": ["AAA:²"]})["fixed"] == {}


# Round 4: a basket of fixed amounts and nothing else
def test_only_buys_the_basket():
    d = _edited({"fixed": {"CCC": 800, "BBB": 700}, "only": True}, amounts=(2000,))
    r = _rows(d)
    assert r["CCC"]["buy"]["2000"] == 800 and r["BBB"]["buy"]["2000"] == 700 and r["AAA"]["buy"]["2000"] == 0
    assert r["AAA"]["model_buy"]["2000"] + r["BBB"]["model_buy"]["2000"] + r["CCC"]["model_buy"]["2000"] == 2000  # the model split untouched


def test_largest_weight_now_and_after():
    d = _edited({"fixed": {"CCC": 9000}, "only": True}, amounts=(9000,))
    f = d["facts"]
    assert f["top_now"]["ticker"] == "AAA" and abs(f["top_now"]["w"] - 0.6) < 1e-9
    assert f["top_after"]["9000"]["ticker"] == "CCC" and abs(f["top_after"]["9000"]["w"] - 9000 / 19000) < 1e-6


def test_basket_file_round_trip_and_parse(tmp_path):
    p = tmp_path / "allocation.local.toml"
    assert al.load_basket(p) == {}
    al.save_basket({"CCC": 800, "BRK-B": 700}, p)
    assert al.load_basket(p) == {"CCC": 800, "BRK-B": 700}
    al.save_basket({}, p)
    assert al.load_basket(p) == {}
    assert al.parse_basket({"basket": ["ccc:800, bbb:700"]}) == {"CCC": 800, "BBB": 700}
    assert al.parse_basket({}) == {}
    for bad in ("<x>:5", "CCC:0", "CCC:-5", "CCC:1000001", "CCC:²", "CCC"):
        with pytest.raises(ValueError):
            al.parse_basket({"basket": [bad]})


def test_write_allocation_with_a_basket(tmp_path):
    root, fund = _store(tmp_path)
    epath = tmp_path / "allocation.local.toml"
    al.save_basket({"BBB": 600, "CCC": 400}, epath)
    desk = {"impact": {"holdings": [{"ticker": "AAA", "value": 6000.0, "value_now": 6000.0, "tech": True},
                                    {"ticker": "BBB", "value": 4000.0, "value_now": 4000.0}]}, "portfolio": {"cash": 0.0}, "meta": {}}
    asked = []
    d = al.write_allocation(tmp_path, desk, {"subjects": [], "expected": {}}, None, root, fund, instruments_path=tmp_path / "none.toml",
                            target_path=tmp_path / "none.toml", edits_path=epath,
                            fetch_added=lambda t: asked.append(t) or {"fc": {"expected": {"combined": 0.1}}})
    r = _rows(d)
    assert d["basket"] == {"BBB": 600, "CCC": 400} and d["total"] == 1000
    assert r["BBB"]["buy"]["1000"] == 600 and r["CCC"]["buy"]["1000"] == 400 and r["AAA"]["buy"]["1000"] == 0
    assert asked == ["CCC"]  # only the stock that is neither held nor an idea is fetched
    assert "2500" in r["AAA"]["model_buy"]  # the fill button uses the Ideas card amounts


def test_searched_basket_stock_is_marked_searched(tmp_path):
    root, fund = _store(tmp_path)
    desk = {"impact": {"holdings": [{"ticker": "AAA", "value": 6000.0, "value_now": 6000.0, "tech": True},
                                    {"ticker": "BBB", "value": 4000.0, "value_now": 4000.0}]}, "portfolio": {"cash": 0.0}, "meta": {}}
    d = al.write_allocation(tmp_path, desk, {"subjects": [], "expected": {}}, None, root, fund, instruments_path=tmp_path / "none.toml",
                            target_path=tmp_path / "none.toml", edits_path=tmp_path / "x.toml", basket={"CCC": 400, "BBB": 100})
    r = _rows(d)
    assert r["CCC"]["searched"] is True and r["BBB"]["searched"] is False


def test_load_basket_skips_bad_entries(tmp_path):
    p = tmp_path / "allocation.local.toml"
    p.write_text('[basket]\n"ccc" = 500\n"BAD<" = 5\n"DDD" = "x"\n"EEE" = 0\n"FFF" = 2.5\n"GGG" = 300\n', encoding="utf-8")
    assert al.load_basket(p) == {"CCC": 500, "GGG": 300}


def test_parse_basket_caps_items_and_total():
    with pytest.raises(ValueError):
        al.parse_basket({"basket": [",".join(f"T{i}:10" for i in range(al.MAX_ITEMS + 1))]})
    with pytest.raises(ValueError):
        al.parse_basket({"basket": ["AAA:600000,BBB:600000"]})
