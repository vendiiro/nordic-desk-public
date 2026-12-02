import pandas as pd
import pytest

from nordic_desk import candidates, demofeed, fundamentals, ohlc, prices


def test_series_are_deterministic_and_sane():
    a, b = demofeed.ohlc("ROUTA"), demofeed.ohlc("ROUTA")
    pd.testing.assert_frame_equal(a, b)
    assert len(a) > 2000 and (a[["Open", "High", "Low", "Close"]] > 0).all().all()
    assert (a["High"] >= a[["Open", "Close"]].max(axis=1) - 1e-9).all()
    assert (a["Low"] <= a[["Open", "Close"]].min(axis=1) + 1e-9).all()


def test_longer_run_only_adds_days_at_the_end():
    short = demofeed.ohlc("KASTE", end=pd.Timestamp("2020-06-30"))
    long = demofeed.ohlc("KASTE", end=pd.Timestamp("2021-06-30"))
    pd.testing.assert_frame_equal(short, long.loc[short.index])


def test_stocks_share_a_market_factor():
    r = pd.DataFrame({t: demofeed.ohlc(t)["Close"].pct_change() for t in ("ROUTA", "SELKA", "KASTE")}).dropna()
    assert r.corr().loc["ROUTA", "SELKA"] > 0.25


def test_every_yahoo_entry_point_works_through_the_stand_in(monkeypatch, tmp_path):
    monkeypatch.setitem(__import__("sys").modules, "yfinance", None)
    demofeed.install()
    st = prices.update(["ROUTA", "SPY", "EURUSD=X", "^OMXH25"], root=tmp_path / "p")
    assert set(st.values()) == {"ok"}
    assert set(ohlc.update_ohlc(["ROUTA"], root=tmp_path / "o").values()) == {"ok"}
    f = fundamentals.fetch_fundamentals("ROUTA")
    assert f["quote_type"] == "EQUITY" and f["eps"] and f["sector"] == "Technology"
    c = candidates.fetch_candidate("ROUTA")
    assert c["rating_counts"] and len(c["results"]) == 4 and c["target_mean"] > 0
    assert candidates.search("anything") == []
    assert prices.update(["REALCO"], root=tmp_path / "p2")["REALCO"] == "empty"


def test_etf_and_index_have_no_company_data():
    assert demofeed.info("GLOBX")["quoteType"] == "ETF" and "trailingPE" not in demofeed.info("GLOBX")
    assert demofeed.info("^OMXH25")["currency"] == "EUR"


@pytest.mark.parametrize("t", list(demofeed.UNIVERSE))
def test_no_real_company_names(t):
    real = {"MSFT", "AAPL", "GOOGL", "NVDA", "JPM", "XOM", "COST", "LLY", "SAMPO.HE", "NOKIA.HE"}
    assert t not in real
