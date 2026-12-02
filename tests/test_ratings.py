import pandas as pd
import pytest

from nordic_desk import ratings
from nordic_desk.history import FIELDS


def act(date, firm, target, grade="Buy"):
    return {"date": date, "firm": firm, "to": grade, "from": "", "action": "main", "pt_action": "Raises",
            "target": target, "prior": None}


@pytest.mark.parametrize("grade, side", [("Buy", "bull"), ("Strong Buy", "bull"), ("Outperform", "bull"),
                                         ("Overweight", "bull"), ("Positive", "bull"), ("Hold", "neutral"),
                                         ("Equal-Weight", "neutral"), ("Sector Perform", "neutral"), ("Neutral", "neutral"),
                                         ("Underperform", "bear"), ("Sell", "bear"), ("Underweight", "bear"), ("Odd", None)])
def test_grade_sides(grade, side):
    assert ratings.side(grade) == side


def test_split_adjustment_divides_older_targets():
    acts = [act("2024-01-10", "A", 1000.0), act("2024-07-10", "A", 120.0)]
    out = ratings.adjust_splits(acts, [{"date": "2024-06-10", "ratio": 10.0}])
    assert [a["target"] for a in out] == [100.0, 120.0]
    assert acts[0]["target"] == 1000.0  # input left alone


def test_consensus_uses_latest_target_per_firm_point_in_time():
    acts = [act("2025-01-05", "A", 100.0), act("2025-03-01", "A", 120.0), act("2025-02-01", "B", 90.0, "Hold"),
            act("2025-02-15", "C", 80.0, "Sell"), act("2025-06-01", "D", 500.0), act("2023-01-01", "E", 1.0)]
    c = ratings.consensus_at(acts, "2025-04-01")
    assert c["n"] == 3 and c["mean"] == pytest.approx((120 + 90 + 80) / 3) and c["median"] == 90.0
    assert (c["bull"], c["neutral"], c["bear"]) == (1, 1, 1)


def test_consensus_skips_actions_without_target():
    acts = [act("2025-01-05", "A", 100.0), act("2025-02-05", "A", None)]
    c = ratings.consensus_at(acts, "2025-03-01")
    assert c["n"] == 1 and c["mean"] == 100.0


def close_series(start="2024-01-01", days=500, level=50.0):
    idx = pd.bdate_range(start, periods=days)
    return pd.Series(level, index=idx)


def test_backfill_rows_monthly_with_enough_firms():
    acts = [act("2023-12-01", f, t) for f, t in (("A", 60.0), ("B", 66.0), ("C", 63.0))]
    rows = ratings.backfill_rows("XYZ", acts, close_series())
    assert rows and set(rows[0]) == set(FIELDS)
    assert rows[0]["date"] == "2024-01-01" and rows[0]["price"] == 50.0 and rows[0]["target_mean"] == pytest.approx(63.0)
    assert rows[0]["n_analysts"] == 3 and rows[0]["status"] == "rebuilt"
    months = [r["date"][:7] for r in rows]
    assert len(months) == len(set(months))
    assert all(r["date"] <= "2024-12-02" for r in rows)  # the targets go stale after 365 days


def test_backfill_needs_three_firms():
    acts = [act("2023-12-01", "A", 60.0), act("2023-12-02", "B", 61.0)]
    assert ratings.backfill_rows("XYZ", acts, close_series()) == []


def test_store_round_trip_and_update_tolerates_failures(tmp_path):
    def fetch(t):
        if t == "BAD":
            raise RuntimeError("boom")
        if t == "EMPTY":
            return [], []
        return [act("2025-01-05", "A", 100.0)], [{"date": "2020-01-01", "ratio": 4.0}]
    status = ratings.update(["OK", "EMPTY", "BAD"], root=tmp_path, fetch=fetch)
    assert status["OK"] == "ok" and status["EMPTY"] == "none" and status["BAD"].startswith("error")
    acts, splits = ratings.load("OK", root=tmp_path)
    assert acts[0]["target"] == 100.0 and splits[0]["ratio"] == 4.0
    assert ratings.load("MISSING", root=tmp_path) == ([], [])


def test_rebuilt_rows_only_before_first_own_snapshot():
    own = [{"date": "2026-11-17", "ticker": "XYZ"}, {"date": "2026-11-20", "ticker": "ABC"}]
    rebuilt = [{"date": "2026-10-01", "ticker": "XYZ"}, {"date": "2026-12-01", "ticker": "XYZ"},
               {"date": "2026-12-01", "ticker": "NEW"}]
    out = ratings.merge_rebuilt(own, rebuilt)
    assert {(r["date"], r["ticker"]) for r in out} == {("2026-11-17", "XYZ"), ("2026-11-20", "ABC"),
                                                       ("2026-10-01", "XYZ"), ("2026-12-01", "NEW")}


def test_rebuilt_rows_read_store_and_ohlc(tmp_path):
    from nordic_desk import ohlc
    from nordic_desk.forecasts import rebuilt_rows
    root, oroot = tmp_path / "ratings", tmp_path / "ohlc"
    ratings.update(["XYZ"], root=root, fetch=lambda t: ([act("2023-12-01", f, 60.0) for f in "ABC"], []))
    idx = pd.bdate_range("2024-01-01", periods=60)
    oroot.mkdir()
    pd.DataFrame({c: 50.0 for c in ohlc.COLS}, index=idx).to_csv(ohlc._file("XYZ", oroot))
    rows = rebuilt_rows(root, oroot)
    assert [r["date"][:7] for r in rows] == ["2024-01", "2024-02", "2024-03"] and rows[0]["status"] == "rebuilt"


def test_target_source_names_rebuilt_and_own():
    from nordic_desk.targets import rates
    checked = [{"implied": 0.1, "actual": 0.0, "met_12m": False, "met_any": True, "rebuilt": i < 25} for i in range(31)]
    assert rates(checked, None)["source"] == "rebuilt from Yahoo rating history (25) + own record (6)"


def test_panel_consensus_recent_actions_and_trend():
    acts = [act("2025-03-01", "A", 100.0), act("2025-10-01", "A", 120.0),
            {**act("2025-11-01", "B", 90.0, "Hold"), "pt_action": "Lowers", "prior": 110.0},
            {**act("2025-11-10", "C", 80.0, "Sell"), "action": "down", "pt_action": "Lowers", "prior": 95.0},
            {**act("2025-11-12", "D", None, "Buy"), "action": "up", "pt_action": ""},
            act("2024-01-01", "E", 500.0)]
    p = ratings.panel(acts, price=100.0, today="2025-11-20")
    assert p["n"] == 3 and p["median"] == 90.0 and (p["bull"], p["neutral"], p["bear"]) == (2, 1, 1)
    assert p["low"] == 80.0 and p["high"] == 120.0 and p["upside_median"] == pytest.approx(-0.10)
    assert [r["firm"] for r in p["recent"]] == ["D", "C", "B", "A", "A"]
    b = p["recent"][2]
    assert b["target"] == 90.0 and b["prior"] == 110.0 and b["upside"] == pytest.approx(-0.10) and b["side"] == "neutral"
    assert p["trend"] == {"raises": 1, "cuts": 2, "upgrades": 1, "downgrades": 1, "days": 90}


def test_panel_empty_without_actions():
    assert ratings.panel([], price=10.0, today="2025-11-20") is None


def test_panel_for_reads_store_and_uses_latest_close(tmp_path):
    ratings.update(["XYZ"], root=tmp_path, fetch=lambda t: ([act("2024-03-01", f, 60.0) for f in "ABC"], []))
    p = ratings.panel_for("XYZ", close_series("2024-01-01", 80, 50.0), root=tmp_path)
    assert p["median"] == 60.0 and p["price"] == 50.0 and p["upside_median"] == pytest.approx(0.2)
    assert ratings.panel_for("NONE", close_series(), root=tmp_path) is None


def _px(days=900, level=50.0, drift=0.0):
    idx = pd.bdate_range("2024-01-01", periods=days)
    return pd.Series([level * (1 + drift) ** i for i in range(days)], index=idx)


def test_consensus_history_marks_met_and_not_met_twelve_months_later():
    acts = [act("2023-12-01", f, 55.0) for f in "ABC"]
    flat = ratings.consensus_history(acts, _px())
    first = flat[0]
    assert first["date"] == "2024-01-01" and first["mean"] == 55.0 and first["n"] == 3 and first["met12"] is False
    rising = ratings.consensus_history(acts, _px(drift=0.001))
    assert rising[0]["met12"] is True  # 50 * 1.001**260 is about 65, above 55


def test_consensus_history_leaves_months_without_a_full_year_undecided_and_uses_only_the_past():
    acts = [act("2024-12-01", f, 55.0) for f in "ABC"] + [act("2026-01-05", "D", 500.0)]
    rows = ratings.consensus_history(acts, _px(days=700))
    assert rows and rows[-1]["met12"] is None and all(r["mean"] < 100 for r in rows)


def test_consensus_for_reads_store_and_returns_weekly_price_and_rows(tmp_path):
    ratings.update(["XYZ"], root=tmp_path, fetch=lambda t: ([act("2023-12-01", f, 55.0) for f in "ABC"], []))
    c = ratings.consensus_for("XYZ", _px(), root=tmp_path)
    assert c["rows"] and c["price"]["d"] and len(c["price"]["d"]) == len(c["price"]["v"]) and len(c["price"]["d"]) < 200
    assert ratings.consensus_for("NONE", _px(), root=tmp_path) is None
    assert ratings.consensus_for("XYZ", _px(days=20), root=tmp_path) is None


def test_consensus_for_drops_months_before_the_charted_prices(tmp_path):
    ratings.update(["XYZ"], root=tmp_path, fetch=lambda t: ([act("2025-10-01", f, 55.0) for f in "ABC"], []))
    full = ratings.consensus_for("XYZ", _px(), root=tmp_path)
    c = ratings.consensus_for("XYZ", _px(), root=tmp_path, weeks=40)
    assert len(c["rows"]) < len(full["rows"]) and min(r["date"] for r in c["rows"]) >= c["price"]["d"][0]
