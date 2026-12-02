import pytest

from nordic_desk.exposure import concentration
from nordic_desk.lookthrough import look_through

FUND = {"ticker": "QQQ", "covered": 0.5, "holdings": [
    {"symbol": "MSFT", "name": "Microsoft", "weight": 0.30}, {"symbol": "NVDA", "name": "NVIDIA", "weight": 0.20}]}


def lt_example():
    # invented values: MSFT 1000 direct + 300 via fund, NVDA 200 via fund, KO 500 direct, 500 of the fund not broken down
    return look_through({"MSFT": 1000.0, "KO": 500.0, "QQQ": 1000.0}, 0.0, {"MSFT": None, "KO": None, "QQQ": FUND})


def test_effective_number_of_positions():
    c = concentration(lt_example(), {})
    shares = [1300 / 2500, 500 / 2500, 200 / 2500]
    assert c["effective_n"] == pytest.approx(1 / sum(s * s for s in shares))
    assert c["top1"]["key"] == "MSFT" and c["top1"]["share"] == pytest.approx(0.52)
    assert c["top3"] == pytest.approx(0.52 + 0.2 + 0.08)


def test_unknown_money_is_reported_not_spread():
    c = concentration(lt_example(), {})
    assert c["not_broken_down"] == pytest.approx(500 / 2500)  # excluded from effective_n, never guessed


def test_sector_shares_use_known_sectors_only():
    c = concentration(lt_example(), {"MSFT": "Technology", "NVDA": "Technology", "KO": "Consumer Defensive"})
    assert c["sectors"]["Technology"] == pytest.approx((1300 + 200) / 2500)
    assert c["sectors"]["Consumer Defensive"] == pytest.approx(0.2)
    assert "Unknown" not in c["sectors"]


def test_missing_sector_goes_to_unknown():
    c = concentration(lt_example(), {"MSFT": "Technology"})
    assert c["sectors"]["Unknown"] == pytest.approx(0.28)


def test_empty_portfolio():
    c = concentration(look_through({}, 0.0, {}), {})
    assert c["effective_n"] == 0.0 and c["top1"] is None and c["sectors"] == {}
