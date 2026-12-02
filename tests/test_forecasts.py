import json

import numpy as np
import pandas as pd
import pytest

from nordic_desk import ohlc, prices
from nordic_desk.analysis import Subject
from nordic_desk.forecasts import WARNING, build_forecasts

IDX = pd.bdate_range("2019-01-01", periods=1500)
FUND = {"AAA": ("EQUITY", "USD"), "BBB.DE": ("EQUITY", "EUR"), "CCC.ST": ("EQUITY", "SEK"), "^IDX": ("INDEX", "EUR")}


@pytest.fixture
def roots(tmp_path):
    rng = np.random.default_rng(7)
    pr, oh, fu = tmp_path / "prices", tmp_path / "ohlc", tmp_path / "fund"
    fu.mkdir()
    series = {t: pd.Series(100 * np.exp(np.cumsum(rng.normal(0.0004, 0.015, len(IDX)))), index=IDX) for t in [*FUND, "SPY"]}
    series["EURUSD=X"] = pd.Series(1.1, index=IDX)
    for t, s in series.items():
        prices.update([t], root=pr, fetch=lambda tk, st, s=s: s)
        if t in FUND:
            ohlc.update_ohlc([t], root=oh, fetch=lambda tk, st, s=s: pd.DataFrame({"open": s, "high": s * 1.01, "low": s * 0.99, "close": s}))
            qt, cur = FUND[t]
            (fu / f"{prices._file(t, fu).stem}.json").write_text(json.dumps({"quote_type": qt, "currency": cur}), encoding="utf-8")
    hist = tmp_path / "hist.csv"
    hist.write_text("date,ticker,price,target_mean\n2023-01-03,AAA,100,130\n2023-01-20,AAA,100,130\n", encoding="utf-8")
    return pr, oh, fu, hist, tmp_path


def make(roots, cards=None):
    pr, oh, fu, hist, tmp = roots
    subs = [Subject(t, t, ("watch",), "") for t in FUND]
    desk = {"forecast": {"backtest": {"n": 240, "hits": 13, "rate": 0.054, "expected": 0.05, "p_value": 0.6}}}
    cards = cards or {"cards": {"AAA": {"ticker": "AAA", "name": "Example A", "currency": "USD", "analysts": {"target_mean": 130.0, "upside": 0.3}}}}
    return build_forecasts(subs, desk, cards, pr, oh, fu, hist, tmp / "none.toml")


def test_excludes_other_currency_and_index(roots):
    d = make(roots)
    why = {e["ticker"]: e["why"] for e in d["excluded"]}
    assert set(why) == {"CCC.ST", "^IDX"} and "SEK" in why["CCC.ST"] and "index" in why["^IDX"]


def test_json_has_no_nan(roots):
    json.dumps(make(roots), allow_nan=False)


def test_horizons_present_and_per_stock_keys(roots):
    sc = make(roots)["scorecard"]
    assert set(sc) == {"63", "126", "252"}
    assert set(sc["126"]["per_stock"]) == {"AAA", "BBB.DE"}
    g = next(iter(sc["126"]["groups"].values()))
    assert {"n_months", "mean", "lo", "hi", "reading", "label"} <= set(g)


def test_lump_for_spy_and_stock(roots):
    lump = make(roots)["lump"]
    assert set(lump) == {"AAA", "BBB.DE", "SPY"} and lump["SPY"]["6"]["starts"] > 0 and set(lump["AAA"]) == {"3", "6", "12"}


def test_targets_rows_from_cards_and_study_rates(roots):
    t = make(roots)["targets"]
    row = t["rows"][0]
    assert row["ticker"] == "AAA" and row["realistic"] == pytest.approx(0.15) and row["price"] == pytest.approx(100.0)
    assert row["currency"] == "USD"
    assert t["rates"]["source"].startswith("Bradshaw") and t["rates"]["n_checked"] == 1  # two January rows count once


def test_warning_text_verbatim(roots):
    assert make(roots)["warning"] == WARNING == ("Stocks are the ones you hold or watch today; past winners are over-represented, "
                                                 "so these numbers flatter the signals.")


def test_today_verdict_per_stock(roots):
    today = make(roots)["today"]
    assert set(today) == {"AAA", "BBB.DE"}
    assert today["AAA"]["group"] in {"pullback", "steady", "stretched", "wait_down", "wait_mixed", None}
    assert today["AAA"]["date"] == "2024-10-01" or len(today["AAA"]["date"]) == 10


def test_expected_and_volsize_keys(roots):
    d = make(roots)
    json.dumps(d, allow_nan=False)
    assert d["anchor"]["rate"] is not None and set(d["expected"]) == {"AAA", "BBB.DE"}
    e = d["expected"]["AAA"]
    assert e["analyst"] == pytest.approx(0.15) and e["pieces"] >= 1
    assert set(d["volsize"]) == {"AAA", "BBB.DE", "SPY"} and set(d["volsize"]["AAA"]) == {"now", "3", "6", "12"}


def test_ledger_records_scores_and_summarises_stock_calls(roots):
    from nordic_desk import ledger
    pr, oh, fu, hist, tmp = roots
    p = tmp / "ledger" / "forecasts.jsonl"
    subs = [Subject(t, t, ("watch",), "") for t in FUND]
    desk = {"forecast": None}
    cards = {"cards": {"AAA": {"ticker": "AAA", "name": "Example A", "currency": "USD", "analysts": {"target_mean": 130.0, "upside": 0.3}}}}
    d = build_forecasts(subs, desk, cards, pr, oh, fu, hist, tmp / "none.toml", ledger_path=p)
    rows = ledger.read(p)
    assert {r["ticker"] for r in rows} == {"AAA", "BBB.DE"} and {r["made"] for r in rows} == {IDX[-1].strftime("%Y-%m-%d")}
    a = next(r for r in rows if r["ticker"] == "AAA")
    assert a["expected"] == pytest.approx(d["expected"]["AAA"]) and a["group"] == d["today"]["AAA"]["group"]
    assert a["target"]["target_mean"] == 130.0 and a["target"]["realistic"] == pytest.approx(0.15) and a["currency"] == "USD"
    assert d["ledger"]["saved"] == 2 and d["ledger"]["show"] is False
    json.dumps(d, allow_nan=False)


def test_ledger_not_recorded_when_last_bar_may_be_an_open_session(roots):
    pr, oh, fu, hist, tmp = roots
    p = tmp / "ledger" / "forecasts.jsonl"
    subs = [Subject(t, t, ("watch",), "") for t in FUND]
    d = build_forecasts(subs, {"forecast": None}, None, pr, oh, fu, hist, tmp / "none.toml", ledger_path=p, now=IDX[-1])
    assert not p.exists() and d["ledger"]["saved"] == 0 and d["ledger"]["note"] == "open session"


def test_no_ledger_path_writes_nothing(roots):
    d = make(roots)
    assert d["ledger"] is None


def test_ledger_skips_a_stock_with_a_bar_after_the_spy_close(roots):
    from nordic_desk import ledger
    pr, oh, fu, hist, tmp = roots
    s = prices.load("BBB.DE", pr)
    nxt = IDX[-1] + pd.offsets.BDay(1)
    longer = pd.concat([s, pd.Series([s.iloc[-1] * 1.05], index=[nxt])])  # a European bar dated after SPY's last close
    prices.update(["BBB.DE"], root=pr, fetch=lambda tk, st: longer)
    ohlc.update_ohlc(["BBB.DE"], root=oh, fetch=lambda tk, st: pd.DataFrame({"open": longer, "high": longer, "low": longer, "close": longer}))
    p = tmp / "ledger" / "forecasts.jsonl"
    subs = [Subject(t, t, ("watch",), "") for t in FUND]
    d = build_forecasts(subs, {"forecast": None}, None, pr, oh, fu, hist, tmp / "none.toml", ledger_path=p)
    assert {r["ticker"] for r in ledger.read(p)} == {"AAA"} and d["ledger"]["note"] is None


def test_subjects_carry_history_and_href(roots):
    d = make(roots)
    s = next(x for x in d["subjects"] if x["ticker"] == "AAA")
    assert s["href"] == "analysis/AAA.html"
    h = s["hist"]
    assert len(h["d"]) == len(h["v"]) <= 262 and h["d"] == sorted(h["d"])  # weekly, at most five years
    assert len(h["spy"]) == len(h["v"])  # SPY on the same weekly dates, both in euros
    assert all(v > 0 for v in h["v"])
    assert len(h["d"][0]) == 10  # ISO date


def test_history_is_euro_converted(roots):
    d = make(roots)
    pr, *_ = roots
    raw = prices.load("AAA", pr)
    eur = next(x for x in d["subjects"] if x["ticker"] == "BBB.DE")["hist"]["v"][-1]
    assert eur == pytest.approx(prices.load("BBB.DE", pr).iloc[-1], rel=0.02)  # EUR stock unchanged
    usd = next(x for x in d["subjects"] if x["ticker"] == "AAA")["hist"]["v"][-1]
    assert usd == pytest.approx(raw.iloc[-1] / 1.1, rel=0.02)  # USD stock divided by EURUSD


def test_history_facts_are_computed_in_python(roots):
    s = next(x for x in make(roots)["subjects"] if x["ticker"] == "AAA")
    f = s["facts"]
    assert set(f["ret"]) == {"52", "156", "261", "all"}
    h = s["hist"]
    assert f["ret"]["52"]["stock"] == pytest.approx(h["v"][-1] / h["v"][-53] - 1, abs=1e-3)
    assert f["ret"]["52"]["spy"] == pytest.approx(h["spy"][-1] / h["spy"][-53] - 1, abs=1e-3)
    assert -1 < f["from_high"] <= 0 and 0 < f["vol"] < 2


def test_stock_payload_fetches_on_demand(roots, tmp_path):
    from nordic_desk.forecasts import StockError, stock_payload
    pr, oh, fu, *_ = roots
    s = pd.Series(50 * np.exp(np.cumsum(np.random.default_rng(3).normal(0.0004, 0.01, len(IDX)))), index=IDX)
    ohlc_df = pd.DataFrame({"open": s, "high": s * 1.01, "low": s * 0.99, "close": s})
    p = stock_payload("XLP", pr, oh, fu, fetch_target=lambda t: (None, None), fetch_price=lambda t, st: s, fetch_ohlc=lambda t, st: ohlc_df,
                      fetch_info=lambda t: {"quote_type": "ETF", "ticker": t, "name": "Staples Fund", "currency": "USD"})
    assert p["ticker"] == "XLP" and p["name"] == "Staples Fund" and p["href"] is None
    assert p["hist"]["v"] and p["facts"]["ret"] and p["today"]["group"]
    assert (pr / "XLP.csv").exists()  # cached for the next time
    with pytest.raises(StockError):  # a currency the desk does not convert
        stock_payload("ZZZ.ST", pr, oh, fu, fetch_target=lambda t: (None, None), fetch_price=lambda t, st: s, fetch_ohlc=lambda t, st: ohlc_df,
                      fetch_info=lambda t: {"quote_type": "EQUITY", "ticker": t, "currency": "SEK"})
    with pytest.raises(StockError):  # nothing from Yahoo
        stock_payload("NOPE", pr, oh, fu, fetch_target=lambda t: (None, None), fetch_price=lambda t, st: pd.Series(dtype=float), fetch_ohlc=lambda t, st: ohlc_df.iloc[:0],
                      fetch_info=lambda t: {})


def test_history_dates_are_real_trading_days_and_short_history_has_no_range_figures():
    from nordic_desk.forecasts import history_facts, weekly_history
    idx = pd.bdate_range("2026-09-01", "2026-11-25")  # ends on a Wednesday
    c = pd.Series(np.linspace(100, 120, len(idx)), index=idx)
    spy = pd.Series(np.linspace(50, 55, len(idx)), index=idx)
    h = weekly_history(c, spy)
    assert h["d"][-1] == "2026-11-25"  # not the Friday that has not happened
    f = history_facts(c, h)
    assert set(f["ret"]) == {"all"} and f["ret"]["all"]["since"] == h["d"][0]
    assert weekly_history(c.iloc[:1], spy) is None


def test_history_skips_weeks_without_a_spy_value():
    from nordic_desk.forecasts import weekly_history
    idx = pd.bdate_range("2026-01-01", "2026-06-30")
    c = pd.Series(100.0, index=idx)
    spy = pd.Series(50.0, index=idx[30:])  # SPY starts later
    h = weekly_history(c, spy)
    assert len(h["d"]) == len(h["spy"]) and all(v == v for v in h["spy"]) and h["d"][0] >= "2026-02-01"


def test_stock_payload_without_a_verdict_and_plain_errors(roots):
    from nordic_desk.forecasts import StockError, stock_payload
    pr, oh, fu, *_ = roots
    idx = pd.bdate_range("2026-09-01", "2026-11-25")
    s = pd.Series(np.linspace(10, 12, len(idx)), index=idx)
    df = pd.DataFrame({"open": s, "high": s, "low": s, "close": s})
    p = stock_payload("NEWCO", pr, oh, fu, fetch_target=lambda t: (None, None), fetch_price=lambda t, st: s, fetch_ohlc=lambda t, st: df,
                      fetch_info=lambda t: {"quote_type": "EQUITY", "ticker": t, "currency": "EUR"})
    assert p["today"] is None or isinstance(p["today"]["group"], str)  # never a null group
    with pytest.raises(StockError) as e:
        stock_payload("NOPE", pr, oh, fu, fetch_target=lambda t: (None, None), fetch_price=lambda t, st: pd.Series(dtype=float), fetch_ohlc=lambda t, st: df.iloc[:0], fetch_info=lambda t: {})
    assert "NOPE" not in str(e.value)  # the server adds the ticker once


def test_stock_payload_carries_the_whole_forecast_for_the_page(roots):
    from nordic_desk.forecasts import stock_payload
    pr, oh, fu, *_ = roots
    s = pd.Series(50 * np.exp(np.cumsum(np.random.default_rng(9).normal(0.0004, 0.012, len(IDX)))), index=IDX)
    df = pd.DataFrame({"open": s, "high": s * 1.01, "low": s * 0.99, "close": s})
    base = make(roots)  # the page's own data: pooled groups and the target overshoot come from here
    p = stock_payload("COST", pr, oh, fu, base=base, fetch_price=lambda t, st: s, fetch_ohlc=lambda t, st: df,
                      fetch_info=lambda t: {"quote_type": "EQUITY", "ticker": t, "name": "Costco", "currency": "USD"},
                      fetch_target=lambda t: (100.0, 120.0))
    fc = p["fc"]
    assert set(fc["per_stock"]) == {"63", "126", "252"}
    assert set(fc["lump"]) == {"3", "6", "12"} and "now" in fc["volsize"]
    row = fc["target"]
    assert row["ticker"] == "COST" and row["upside"] == pytest.approx(0.2)
    assert row["realistic"] == pytest.approx(0.2 - base["targets"]["rates"]["overshoot"])
    e = fc["expected"]
    assert e["analyst"] == pytest.approx(row["realistic"]) and e["anchor"] == pytest.approx(base["anchor"]["rate"])
    json.dumps(p, allow_nan=False)  # no NaN reaches the page


def test_stock_payload_without_target_or_base(roots):
    from nordic_desk.forecasts import stock_payload
    pr, oh, fu, *_ = roots
    s = prices.load("AAA", pr)
    df = ohlc.load_ohlc("AAA", oh)
    p = stock_payload("AAA", pr, oh, fu, fetch_price=lambda t, st: s, fetch_ohlc=lambda t, st: df,
                      fetch_info=lambda t: {"quote_type": "EQUITY", "ticker": t, "currency": "USD"}, fetch_target=lambda t: (None, None))
    assert p["fc"]["target"] is None and p["fc"]["expected"]["analyst"] is None


def test_write_one_analysis_page(roots):
    from nordic_desk.analysis import write_one
    pr, oh, fu, _, tmp = roots
    href = write_one("AAA", tmp / "out", picker=[], price_root=pr, ohlc_root=oh, fund_root=fu)
    page = tmp / "out" / "site" / "analysis" / "AAA.html"
    assert href == "AAA.html" and page.exists() and "AAA" in page.read_text(encoding="utf-8")
