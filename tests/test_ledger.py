import json

import numpy as np
import pandas as pd
import pytest

from nordic_desk import ledger


def _row(made="2026-01-05", kind="goal_1y", days=3, q=None, w=None):
    return ledger.make_row(made, kind, days, q or {"0.05": -0.1, "0.5": 0.0, "0.95": 0.1}, drift=0.07, weights=w or {"A": 0.5})


def test_make_row_keys_by_kind_and_week():
    r = _row()
    assert r["week"] == "2026-W02" and r["kind"] == "goal_1y" and r["scored"] is None and len(r["hash"]) == 12


def test_record_keeps_one_row_per_kind_per_week(tmp_path):
    p = tmp_path / "ledger" / "forecasts.jsonl"
    assert ledger.record(p, [_row("2026-01-05"), _row("2026-01-05", "risk_21d")]) == 2
    assert ledger.record(p, [_row("2026-01-07"), _row("2026-01-12")]) == 1  # same week, then a new week
    rows = ledger.read(p)
    assert [(r["kind"], r["made"]) for r in rows] == [("goal_1y", "2026-01-05"), ("risk_21d", "2026-01-05"), ("goal_1y", "2026-01-12")]


def _panel():
    idx = pd.bdate_range("2026-01-05", periods=6)
    return pd.DataFrame({"A": [100.0, 101, 102, 110, 111, 112], "B": [50.0, 50, 50, 25, 25, 25]}, index=idx)


def test_score_waits_for_maturity_then_scores_with_its_own_weights(tmp_path):
    p = tmp_path / "f.jsonl"
    ledger.record(p, [_row("2026-01-05", days=3, w={"A": 0.5, "B": 0.25}), _row("2026-01-08", "risk_21d", days=10)])
    assert ledger.score(p, _panel()) == 1
    a, b = ledger.read(p)
    # three trading days after 5 Jan is 8 Jan: A +10%, B -50%
    assert a["scored"]["end"] == "2026-01-08"
    assert a["scored"]["realised"] == pytest.approx(0.5 * 0.10 + 0.25 * -0.5)
    assert a["scored"]["inside"] is True  # -7.5% falls inside the -10%..+10% band
    assert a["scored"]["pinball"] == pytest.approx(ledger.pinball(a["q"], -0.075))
    assert b["scored"] is None
    assert ledger.score(p, _panel()) == 0  # scored rows are not scored again


def test_pinball_loss():
    q = {"0.05": -0.1, "0.5": 0.0, "0.95": 0.1}
    # y = 0.2: 0.05*0.3 + 0.5*0.2 + 0.95*0.1
    assert ledger.pinball(q, 0.2) == pytest.approx((0.015 + 0.1 + 0.095) / 3)


def test_summary_shows_a_record_only_from_five_matured_rows():
    rows = [dict(_row(), scored={"inside": i != 0, "pinball": 0.01, "end": "x", "realised": 0.0}) for i in range(4)]
    s = ledger.summary(rows + [_row()])
    assert s["matured"] == 4 and s["held"] == 3 and s["show"] is False and s["pending"] == 1
    s = ledger.summary(rows + [dict(rows[0])])
    assert s["matured"] == 5 and s["show"] is True and s["by_kind"]["goal_1y"] == {"matured": 5, "held": 3}


# ---- per-stock 12-month calls (spec 2026-11-25-stock-ledger-design) ----

EXP = {"anchor": 0.08, "analyst": 0.15, "signal": 0.02, "combined": 0.125, "pieces": 2}
TGT = {"target_mean": 130.0, "price": 100.0, "upside": 0.3, "realistic": 0.15}


def _stock(made="2026-01-05", t="AAA", exp=None, tgt=TGT, days=3):
    return ledger.make_stock_row(made, t, exp or EXP, "pullback", tgt, "USD", days=days)


def test_stock_row_fields_and_no_amounts():
    r = _stock()
    assert r["kind"] == "stock12m" and r["ticker"] == "AAA" and r["week"] == "2026-W02" and r["scored"] is None
    assert r["expected"]["combined"] == 0.125 and r["group"] == "pullback" and r["target"]["realistic"] == 0.15
    assert r["currency"] == "USD"
    assert not {"weights", "q", "hash", "amount", "value"} & set(r)
    assert ledger.make_stock_row("2026-01-05", "AAA", EXP, "pullback", None, "EUR")["days"] == 252


def test_record_keeps_one_row_per_ticker_per_week_beside_goal_rows(tmp_path):
    p = tmp_path / "f.jsonl"
    assert ledger.record(p, [_row("2026-01-05"), _stock("2026-01-05", "AAA"), _stock("2026-01-05", "BBB")]) == 3
    assert ledger.record(p, [_stock("2026-01-07", "AAA"), _row("2026-01-07"), _stock("2026-01-12", "AAA")]) == 1
    assert [(r["kind"], r.get("ticker"), r["made"]) for r in ledger.read(p)][-1] == ("stock12m", "AAA", "2026-01-12")


def _closes():
    idx = pd.bdate_range("2026-01-05", periods=7)
    eur = {"AAA": pd.Series([100.0, 101, 102, 120, 125, 130, 400], index=idx),  # 400 lands after the check date
           "BBB": pd.Series([50.0, 50, 50, 45, 45, 45, 45], index=idx)}
    spy = pd.Series([200.0, 201, 202, 210, 211, 212, 500], index=idx)
    split = {"AAA": pd.Series([100.0, 101, 102, 131, 135, 140, 400], index=idx), "BBB": pd.Series([50.0] * 7, index=idx)}
    return eur, spy, split


def test_score_stock_waits_then_scores_without_look_ahead(tmp_path):
    p = tmp_path / "f.jsonl"
    low = {**EXP, "combined": 0.05}  # expected to trail the 8% anchor
    ledger.record(p, [_stock("2026-01-05", "AAA"), _stock("2026-01-05", "BBB", exp=low, tgt=None), _stock("2026-01-12", "AAA", days=3)])
    eur, spy, split = _closes()
    assert ledger.score_stock(p, eur.get, spy, split.get) == 2
    a, b, late = ledger.read(p)
    # made 5 Jan, three trading days later is 8 Jan: AAA +20%, SPY +5%
    assert a["scored"]["end"] == "2026-01-08"
    assert a["scored"]["realised"] == pytest.approx(0.20) and a["scored"]["spy"] == pytest.approx(0.05)
    assert a["scored"]["error"] == pytest.approx(0.20 - 0.125)
    assert a["scored"]["call_right"] is True  # expected above the anchor and beat SPY
    assert a["scored"]["target_reached"] is True  # split-only close 131 >= 130
    assert a["scored"]["realistic_error"] == pytest.approx(0.31 - 0.15)
    assert b["scored"]["realised"] == pytest.approx(-0.10) and b["scored"]["call_right"] is True  # expected to trail, did trail
    assert b["scored"]["target_reached"] is None and b["scored"]["realistic_error"] is None
    assert late["scored"] is None  # 12 Jan + 3 days is past the data
    assert ledger.score_stock(p, eur.get, spy, split.get) == 0


def test_score_stock_skips_tickers_without_prices(tmp_path):
    p = tmp_path / "f.jsonl"
    ledger.record(p, [_stock("2026-01-05", "GONE")])
    eur, spy, split = _closes()
    assert ledger.score_stock(p, eur.get, spy, split.get) == 0 and ledger.read(p)[0]["scored"] is None


def test_goal_score_and_summary_ignore_stock_rows(tmp_path):
    p = tmp_path / "f.jsonl"
    ledger.record(p, [_row("2026-01-05", days=3, w={"A": 1.0}), _stock("2026-01-05", "AAA")])
    assert ledger.score(p, _panel()) == 1
    s = ledger.summary(ledger.read(p))
    assert s["matured"] == 1 and s["pending"] == 0 and set(s["by_kind"]) == {"goal_1y"}


def _scored(t, made, err, right, reached, end="2027-01-05"):
    r = _stock(made, t)
    r["scored"] = {"end": end, "realised": 0.125 + err, "spy": 0.08, "error": err, "call_right": right,
                   "target_reached": reached, "realistic_error": None}
    return r


def test_stock_summary_counts_only_non_overlapping_calls_and_shows_from_five():
    rows = [_scored("AAA", "2026-01-05", 0.10, True, True), _scored("AAA", "2026-01-12", -0.02, False, False, "2027-01-12"),
            _scored("BBB", "2026-01-05", -0.04, True, None), _scored("CCC", "2026-01-05", 0.0, None, False), _stock("2026-03-02", "DDD")]
    s = ledger.stock_summary(rows + [_row()])
    # AAA's second call overlaps its first (made before the first one's check date), so it is left out of the headline
    assert s["checked"] == 3 and s["checked_all"] == 4 and s["show"] is False and s["saved"] == 5 and s["pending"] == 1
    assert s["first"] == "2026-01-05" and s["first_due"] == "2027-03-02"
    rows += [_scored("EEE", "2026-01-05", 0.06, False, True), _scored("FFF", "2026-01-05", 0.02, True, None),
             _scored("AAA", "2027-01-05", 0.0, True, None, "2028-01-04")]  # made on the first call's check date: independent
    s = ledger.stock_summary(rows)
    assert s["checked"] == 6 and s["show"] is True
    assert s["calls"] == 5 and s["right"] == 4  # CCC had no direction (expected equal to the anchor)
    assert s["mean_error"] == pytest.approx((0.10 - 0.04 + 0.0 + 0.06 + 0.02 + 0.0) / 6)
    assert s["mae"] == pytest.approx((0.10 + 0.04 + 0.0 + 0.06 + 0.02 + 0.0) / 6)
    assert s["targets"] == {"checked": 3, "reached": 2}
    assert [(x["ticker"], x["made"]) for x in s["rows"]] == [("AAA", "2027-01-05"), ("BBB", "2026-01-05"), ("CCC", "2026-01-05"),
                                                            ("EEE", "2026-01-05"), ("FFF", "2026-01-05")]


def test_target_check_survives_a_split(tmp_path):
    p = tmp_path / "f.jsonl"
    ledger.record(p, [_stock("2026-01-05", "AAA")])  # target 130 at price 100: upside 30%
    eur, spy, _ = _closes()
    idx = eur["AAA"].index
    split = {"AAA": pd.Series([50.0, 50.5, 51, 65.5, 67.5, 70, 200], index=idx)}  # history refetched after a 2:1 split
    ledger.score_stock(p, eur.get, spy, split.get)
    sc = ledger.read(p)[0]["scored"]
    assert sc["target_reached"] is True and sc["realistic_error"] == pytest.approx(0.31 - 0.15)


def test_no_direction_when_expected_equals_anchor_and_nan_split_close(tmp_path):
    p = tmp_path / "f.jsonl"
    flat = {**EXP, "combined": 0.08, "pieces": 0}
    ledger.record(p, [_stock("2026-01-05", "AAA", exp=flat)])
    eur, spy, _ = _closes()
    late = {"AAA": pd.Series([130.0], index=[pd.Timestamp("2026-01-13")])}  # split-only history starts after the check date
    assert ledger.score_stock(p, eur.get, spy, late.get) == 1
    sc = ledger.read(p)[0]["scored"]
    assert sc["call_right"] is None and sc["target_reached"] is None and sc["realistic_error"] is None


def test_stock_summary_when_nothing_saved():
    s = ledger.stock_summary([_row()])
    assert s["saved"] == 0 and s["show"] is False and s["first"] is None and s["first_due"] is None and s["rows"] == []


# ---- weekly watchlist picks ----

def _watch(made="2026-01-05", t="AAA", key="growth", days=3):
    return ledger.make_watch_row(made, t, key, 0.1, days=days)


def test_watch_row_has_no_amounts_and_is_kept_per_list():
    r = _watch()
    assert r["kind"] == "watch" and r["list"] == "growth" and r["week"] == "2026-W02" and not {"weights", "q", "amount", "value"} & set(r)


def test_record_keeps_a_pick_once_per_week_per_list(tmp_path):
    p = tmp_path / "f.jsonl"
    assert ledger.record(p, [_watch(), _watch(key="quiet"), _watch(t="BBB")]) == 3
    assert ledger.record(p, [_watch(made="2026-01-07"), _watch(made="2026-01-12")]) == 1


def test_score_watch_beats_spy_without_look_ahead_and_other_scorers_ignore_it(tmp_path):
    p = tmp_path / "f.jsonl"
    ledger.record(p, [_watch(), _watch("2026-01-12", days=3), _row("2026-01-05", days=3, w={"A": 1.0})])
    eur, spy, _ = _closes()
    assert ledger.score_watch(p, eur.get, spy) == 1
    a, late, goal = ledger.read(p)
    assert a["scored"]["realised"] == pytest.approx(0.20) and a["scored"]["spy"] == pytest.approx(0.05) and a["scored"]["excess"] == pytest.approx(0.15)
    assert late["scored"] is None and goal["scored"] is None
    assert ledger.summary(ledger.read(p))["pending"] == 1 and ledger.score(p, _panel()) == 1  # the goal row only


def test_watch_summary_shows_a_record_only_from_five_matured():
    rows = [dict(_watch(t=f"T{i}"), scored={"end": "x", "realised": 0.1, "spy": 0.05 if i % 2 else 0.2, "excess": 0.05 if i % 2 else -0.1}) for i in range(5)]
    s = ledger.watch_summary(rows + [_watch(key="quiet")])
    g = s["by_list"]["growth"]
    assert g["matured"] == 5 and g["beat"] == 2 and g["show"] and g["mean_excess"] == pytest.approx((2 * 0.05 - 3 * 0.1) / 5)
    assert s["by_list"]["quiet"]["show"] is False and s["by_list"]["quiet"]["pending"] == 1 and s["picks"] == 6
