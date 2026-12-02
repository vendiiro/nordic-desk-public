import numpy as np
import pandas as pd
import pytest

from nordic_desk import interests as I
from nordic_desk import watchlists as W

N = 252
A = np.tile([0.01, -0.01, 0.01, -0.01], N // 4)
B = np.tile([0.01, 0.01, -0.01, -0.01], N // 4)  # uncorrelated with A
LOW = A * 0.5


def panel(**rets):
    idx = pd.bdate_range("2025-01-01", periods=N + 1)
    return pd.DataFrame({k: 100 * np.concatenate([[1.0], np.cumprod(1 + np.asarray(v))]) for k, v in rets.items()}, index=idx)


def cand(theme="ai", exp=0.10, tech=False, region="US"):
    return {"theme": theme, "expected": exp, "tech": tech, "region": region}


INT = {"themes": {"ai": 3, "health": 1}, "regions": ["US"], "exclude": [], "risk": {"max_vol": 0.6, "tech_max": 0.5, "max_corr": 0.9}}


def score(cands, ints=INT, values=None, tech=frozenset()):
    pn = panel(HOLD=A, CLONE=A, DIV=B, SPY=A)
    return {r["ticker"]: r for r in W.score_candidates(pn, values or {"HOLD": 1000.0}, 0.0, set(tech), cands, ints, step=500)}


# --- interests ---
def test_interests_missing_file_gives_defaults(tmp_path):
    d = I.load_interests(tmp_path / "nope.toml")
    assert d["themes"] == {} and d["risk"]["tech_max"] == 0.5 and d["exclude"] == []


def test_interests_reads_file_and_rejects_bad_weight(tmp_path):
    p = tmp_path / "i.toml"
    p.write_text('exclude = ["tsla"]\nregions = ["US"]\n[themes]\nai = 3\n[risk]\nmax_vol = 0.4\n')
    d = I.load_interests(p)
    assert d["themes"] == {"ai": 3} and d["exclude"] == ["TSLA"] and d["risk"]["max_vol"] == 0.4 and d["risk"]["tech_max"] == 0.5
    p.write_text("[themes]\nai = 9\n")
    with pytest.raises(ValueError):
        I.load_interests(p)


# --- scoring ---
def test_uncorrelated_stock_outranks_clone_of_holding():
    r = score({"CLONE": cand(), "DIV": cand()}, {**INT, "risk": {**INT["risk"], "max_corr": 1.0}})
    assert r["DIV"]["corr"] == pytest.approx(0, abs=0.05) and r["CLONE"]["corr"] == pytest.approx(1, abs=0.01)
    assert r["DIV"]["score"] > r["CLONE"]["score"]
    assert r["DIV"]["added_vol"] < r["CLONE"]["added_vol"]


def test_over_limits_are_dropped_with_a_reason():
    ints = {**INT, "risk": {**INT["risk"], "max_corr": 0.5}}
    r = score({"CLONE": cand(), "DIV": cand()}, ints)
    assert r["CLONE"]["dropped"] == "correlation 1.00 over your 0.50 limit" and r["CLONE"]["score"] is None
    assert r["DIV"]["dropped"] is None


def test_excluded_and_other_region_dropped():
    ints = {**INT, "exclude": ["DIV"]}
    assert score({"DIV": cand()}, ints)["DIV"]["dropped"] == "on your exclude list"
    assert score({"DIV": cand(region="EU")})["DIV"]["dropped"] == "region EU not in your interests"


def test_tech_cap_drops_candidate_that_breaks_it():
    r = score({"DIV": cand(tech=True)}, tech={"HOLD"}, values={"HOLD": 1000.0})  # tech share already 100%
    assert r["DIV"]["dropped"].startswith("technology share")


def test_theme_weight_scales_score_and_reasons_are_plain():
    r = score({"DIV": cand("ai"), "CLONE": cand("health")})
    same = score({"DIV": cand("ai"), "CLONE": cand("ai")})
    assert r["DIV"]["score"] == pytest.approx(same["DIV"]["score"])
    assert r["DIV"]["score"] > 0 and "theme: ai" in r["DIV"]["reasons"][0]


def test_unknown_theme_gets_neutral_weight_and_no_future_data_used():
    pn = panel(HOLD=A, DIV=B, SPY=A)
    cut = pn.index[-60]
    a = W.score_candidates(pn, {"HOLD": 1000.0}, 0.0, set(), {"DIV": cand("zzz")}, INT, step=500, end=str(cut.date()))
    b = W.score_candidates(pn.loc[:cut], {"HOLD": 1000.0}, 0.0, set(), {"DIV": cand("zzz")}, INT, step=500)
    assert a[0]["score"] == pytest.approx(b[0]["score"]) and a[0]["added_vol"] == pytest.approx(b[0]["added_vol"])


# --- recipes, hysteresis ---
ROWS = [{"ticker": t, "score": s, "corr": c, "dropped": None, "expected": e} for t, s, c, e in
        [("A", 5, .9, .1), ("B", 4, .2, .08), ("C", 3, .1, .06), ("D", 2, .5, .05), ("E", 1, .4, .2)]]


def test_recipes_sort_and_filter():
    assert [r["ticker"] for r in W.apply_recipe(ROWS, {"sort": "score", "n": 3})] == ["A", "B", "C"]
    assert [r["ticker"] for r in W.apply_recipe(ROWS, {"sort": "corr", "order": "asc", "n": 2})] == ["C", "B"]
    assert [r["ticker"] for r in W.apply_recipe(ROWS, {"sort": "score", "max_corr": 0.5, "n": 9})] == ["B", "C", "D", "E"]
    assert W.apply_recipe(ROWS + [{"ticker": "X", "score": None, "dropped": "x"}], {"sort": "score", "n": 9})[-1]["ticker"] == "E"


def test_hysteresis_keeps_names_until_they_fall_far():
    ranked = ["B", "C", "D", "A", "E"]
    assert W.stable_pick(["A", "B", "C"], ranked, n=3, slack=2) == ["B", "C", "A"]  # A is rank 4: within n+slack, kept
    assert W.stable_pick(["E", "B", "C"], ranked, n=2, slack=1) == ["B", "C"]       # E fell out; list refilled from the top
    assert W.stable_pick([], ranked, n=2, slack=1) == ["B", "C"]


def test_week_key_and_snapshot_roundtrip(tmp_path):
    assert W.week_key("2026-11-27") == "2026-W48"
    W.write_snapshot(tmp_path, "2026-W48", {"lists": {"growth": ["A"]}})
    assert W.load_latest(tmp_path)["lists"]["growth"] == ["A"]
    assert W.load_latest(tmp_path / "none") is None


# --- recipes: region / theme filters, month rotation, due ---
def test_recipe_region_and_theme_filters():
    rows = [{"ticker": "A", "score": 2, "region": "US", "theme": "ai", "dropped": None},
            {"ticker": "B", "score": 1, "region": "Nordic", "theme": "nordic", "dropped": None}]
    assert [r["ticker"] for r in W.apply_recipe(rows, {"region": "Nordic"})] == ["B"]
    assert [r["ticker"] for r in W.apply_recipe(rows, {"theme": "ai"})] == ["A"]


def test_rotate_theme_by_month_and_due():
    themes = {"ai": 3, "health": 2, "def": 1}
    seq = [W.rotate_theme(themes, m) for m in ("2026-11", "2026-12", "2027-01", "2027-02")]
    assert set(seq[:3]) == set(themes) and seq[3] == seq[0]  # every theme in turn, then round again
    assert W.rotate_theme({}, "2026-11") is None
    assert W.due("weekly", "2026-11-23", "2026-11-30") and not W.due("monthly", "2026-11-02", "2026-11-30")
    assert W.due("monthly", "2026-11-30", "2026-12-01") and W.due("monthly", None, "2026-12-01")


def test_region_and_currency_from_ticker_suffix():
    assert W.region_of("NVDA") == "US" and W.region_of("SAMPO.HE") == "Nordic" and W.region_of("SAP.DE") == "Europe"
    assert W.currency_of("NVDA") == "USD" and W.currency_of("SAMPO.HE") == "EUR" and W.currency_of("VOLV-B.ST") is None


# --- the whole run ---
def _store(tmp_path, tickers):
    from nordic_desk import prices
    idx = pd.bdate_range("2024-06-03", "2026-01-14")
    rng = np.random.default_rng(5)
    root = tmp_path / "prices"
    for t in tickers:
        v = 100 * np.cumprod(1 + rng.normal(0.0003, 0.012, len(idx)))
        prices.update([t], root=root, fetch=lambda tk, s, v=v: pd.Series(v, index=idx))
    prices.update(["EURUSD=X"], root=root, fetch=lambda tk, s: pd.Series(np.full(len(idx), 1.1), index=idx))
    return root


def _run(tmp_path, today="2026-01-14", **kw):
    root = _store(tmp_path, ["MSFT", "^OMXH25", "SPY", "AAA", "BBB", "CCC", "XYZ.HE"])
    themes = tmp_path / "themes.toml"
    themes.write_text('[ai]\ntickers = ["AAA", "BBB", "NOPRICE"]\n[health]\ntickers = ["CCC", "XYZ.HE", "VOLV-B.ST"]\n')
    rec = tmp_path / "wl.toml"
    rec.write_text('[growth]\nlabel = "Growth"\ncadence = "weekly"\nn = 2\n[quiet]\nlabel = "Quiet"\ncadence = "monthly"\nsort = "vol"\norder = "asc"\nn = 2\n')
    ints = tmp_path / "i.toml"
    ints.write_text('exclude = ["CCC"]\n[themes]\nai = 3\nhealth = 1\n')
    return W.run_watchlists(out_dir=tmp_path / "out", data_dir=tmp_path / "data", price_root=root, holdings_path="config/holdings.example.toml",
                            interests_path=ints, themes_path=themes, recipes_path=rec, today=today, end="2026-01-14", **kw)


def test_run_writes_lists_and_snapshot_without_holdings_values(tmp_path):
    import json
    doc = _run(tmp_path)
    saved = json.loads((tmp_path / "out" / "watchlists.json").read_text(encoding="utf-8"))
    assert saved["week"] == "2026-W03" and saved == json.loads((tmp_path / "data" / "watchlists" / "2026-W03.json").read_text(encoding="utf-8"))
    g = doc["lists"]["growth"]
    assert len(g["tickers"]) == 2 and set(g["tickers"]) <= {"AAA", "BBB", "XYZ.HE"}
    why = {d["ticker"]: d["why"] for d in doc["dropped"]}
    assert why["CCC"] == "on your exclude list" and "no price history" in why["NOPRICE"] and "currency" in why["VOLV-B.ST"]
    assert doc["lists"]["quiet"]["label"] == "Quiet" and "holdings" not in json.dumps(doc).lower()
    assert all(r["expected_src"] in ("forecast", "anchor", "default") for r in g["rows"])
    assert doc["record"]["by_list"]["growth"]["pending"] == 2 and doc["record"]["by_list"]["quiet"]["pending"] == 2


def test_monthly_list_is_carried_within_the_month_and_rebuilt_in_the_next(tmp_path):
    first = _run(tmp_path, today="2026-01-14")
    carried = W.run_watchlists(out_dir=tmp_path / "out", data_dir=tmp_path / "data", price_root=tmp_path / "prices",
                               holdings_path="config/holdings.example.toml", interests_path=tmp_path / "i.toml", themes_path=tmp_path / "themes.toml",
                               recipes_path=tmp_path / "wl.toml", today="2026-01-21", end="2026-01-14")
    assert carried["lists"]["quiet"]["tickers"] == first["lists"]["quiet"]["tickers"] and carried["lists"]["quiet"]["built"] == "2026-01-14"
    assert carried["lists"]["growth"]["built"] == "2026-01-21"
    assert carried["record"]["by_list"]["quiet"]["pending"] == 2  # the carried monthly list is not written down again
    assert carried["record"]["by_list"]["growth"]["pending"] == 2  # a weekly pick of the same close and week is kept once


def test_theme_tickers_reads_every_pool(tmp_path):
    p = tmp_path / "t.toml"
    p.write_text('[a]\ntickers = ["X", "Y"]\n[b]\ntickers = ["Z"]\n')
    assert W.theme_tickers(p) == ["X", "Y", "Z"] and W.theme_tickers(tmp_path / "none.toml") == []


def test_stock_with_a_short_history_is_dropped_not_a_crash(tmp_path):
    from nordic_desk import prices
    root = _store(tmp_path, ["MSFT", "^OMXH25", "SPY", "AAA"])
    idx = pd.bdate_range("2025-03-03", "2026-01-14")  # about 220 days: too short for the one-year window
    prices.update(["NEW"], root=root, fetch=lambda tk, s: pd.Series(np.linspace(100, 120, len(idx)), index=idx))
    themes = tmp_path / "t.toml"
    themes.write_text('[ai]\ntickers = ["AAA", "NEW"]\n')
    rec = tmp_path / "r.toml"
    rec.write_text('[growth]\nlabel = "G"\n')
    doc = W.run_watchlists(out_dir=tmp_path / "out", data_dir=tmp_path / "data", price_root=root, holdings_path="config/holdings.example.toml",
                           interests_path=tmp_path / "none.toml", themes_path=themes, recipes_path=rec, today="2026-01-14", end="2026-01-14")
    assert {"ticker": "NEW", "why": "no price history yet (run `nordic-desk update`)"} in doc["dropped"] or any(d["ticker"] == "NEW" for d in doc["dropped"])
    assert "AAA" in doc["lists"]["growth"]["tickers"] and "NEW" not in doc["lists"]["growth"]["tickers"]


# --- over-cap list: tech stocks that break the cap are scored, shown only on their own list ---
def test_over_cap_rows_are_scored_but_dropped_from_normal_lists():
    r = score({"DIV": cand(tech=True)}, tech={"HOLD"}, values={"HOLD": 1000.0})["DIV"]
    assert r["over_cap"] and r["dropped"].startswith("technology share") and r["score"] is not None and "would take it to technology share" in r["reasons"][-1]
    assert W.apply_recipe([r], {"sort": "score"}) == []
    assert [x["ticker"] for x in W.apply_recipe([r], {"sort": "score", "over_cap": True})] == ["DIV"]
    plain = score({"DIV": cand()}, tech={"HOLD"}, values={"HOLD": 1000.0})["DIV"]
    assert not plain["over_cap"] and W.apply_recipe([plain], {"over_cap": True}) == []


def test_volatility_reason_shows_one_decimal():
    ints = {**INT, "risk": {**INT["risk"], "max_vol": 0.05}}
    why = score({"DIV": cand()}, ints)["DIV"]["dropped"]
    assert why.startswith("volatility ") and "." in why.split("%")[0]


def test_diversifiers_list_orders_by_change_in_portfolio_volatility():
    import tomllib
    recipe = tomllib.loads(open("config/watchlists.toml", encoding="utf-8").read())["diversifiers"]
    assert recipe["sort"] == "added_vol" and recipe["order"] == "asc"
    # B is least correlated with the portfolio, but C lowers its volatility most: the list follows the volatility change
    rows = [{"ticker": t, "score": 1.0, "corr": c, "added_vol": v, "dropped": None}
            for t, c, v in [("A", .9, .004), ("B", .1, -.001), ("C", .3, -.006), ("D", .5, .000)]]
    assert [r["ticker"] for r in W.apply_recipe(rows, recipe)][:3] == ["C", "B", "D"]
