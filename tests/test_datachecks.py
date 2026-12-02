from datetime import date

import pytest

from nordic_desk import datachecks as dc


def names(res):
    return {c["name"]: c["status"] for c in res["checks"]}


def good(**kw):
    base = dict(price=100.0, price_ccy="USD", target={"low": 84.0, "median": 118.0, "mean": 120.0, "high": 150.0, "currency": "USD"},
                firms=14, last_action="2026-11-20", today=date(2026, 12, 1), other_price=100.2, own_mean=118.0)
    base.update(kw)
    return dc.analyst_checks(**base)


def test_clean_data_passes_everything_and_is_shown():
    r = good()
    assert r["show"] is True and set(names(r).values()) == {"ok"}


@pytest.mark.parametrize("target", [{"low": 5.0, "median": 6.0, "mean": 6.0, "high": 8.0}, {"low": 400.0, "median": 700.0, "mean": 700.0, "high": 900.0}])
def test_target_far_from_the_price_is_hidden(target):
    r = good(target={**target, "currency": "USD"})
    assert r["show"] is False and names(r)["Target near price"] == "hidden"


def test_order_must_be_low_to_high_with_median_between():
    r = good(target={"low": 150.0, "median": 118.0, "mean": 120.0, "high": 84.0, "currency": "USD"})
    assert r["show"] is False and names(r)["Target order"] == "hidden"


def test_currency_mismatch_hides_the_target():
    r = good(target={"low": 84.0, "median": 118.0, "mean": 120.0, "high": 150.0, "currency": "TWD"})
    assert r["show"] is False and names(r)["Same currency"] == "hidden"


def test_stale_actions_warn_but_still_show():
    r = good(last_action="2026-06-01")
    assert names(r)["Fresh"] == "warn" and r["show"] is True


def test_fewer_than_three_firms_hides_the_consensus():
    r = good(firms=2)
    assert names(r)["Enough firms"] == "hidden" and r["show"] is False


def test_second_price_source_off_by_more_than_half_a_percent_warns():
    assert names(good(other_price=101.0))["Price matches second source"] == "warn"
    assert names(good(other_price=None))["Price matches second source"] == "na"


def test_own_mean_far_from_yahoo_summary_warns():
    assert names(good(own_mean=90.0))["Own mean vs Yahoo"] == "warn"
    assert names(good(own_mean=None))["Own mean vs Yahoo"] == "na"


def test_no_analyst_data_is_not_an_error():
    r = dc.analyst_checks(price=10.0, price_ccy="EUR", target=None, firms=0, last_action=None, today=date(2026, 12, 1))
    assert r["show"] is False and r["reason"] == "no analyst data" and r["checks"] == []


def test_fundamentals_checks_flag_odd_values_without_guessing():
    ok = dc.fundamentals_checks({"marketCap": 1e9, "returnOnEquity": 0.2, "currency": "USD", "financial_currency": "USD"}, pe=25.0)
    assert {c["status"] for c in ok} == {"ok"}
    bad = {c["name"]: c["status"] for c in dc.fundamentals_checks(
        {"marketCap": 0, "returnOnEquity": 3.0, "currency": "USD", "financial_currency": "TWD"}, pe=-5.0)}
    assert bad == {"P/E positive": "hidden", "Market cap": "hidden", "ROE plausible": "hidden", "Financial currency": "hidden"}


def test_second_source_on_another_day_is_not_compared():
    r = good(other_price=105.0, price_date="2026-11-27", other_date="2026-11-30")
    c = {x["name"]: x for x in r["checks"]}["Price matches second source"]
    assert c["status"] == "na" and "2026-11-30" in c["reason"] and "2026-11-27" in c["reason"]
    assert names(good(other_price=100.2, price_date="2026-11-30", other_date="2026-11-30"))["Price matches second source"] == "ok"
