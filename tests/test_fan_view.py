import json

import numpy as np
import pytest

from nordic_desk.analysis import fan_payload, last_pe
from nordic_desk.views import fan
from nordic_desk.views.analysis import analysis_page

from test_analysis import STOCK, make, ohlc


def page(panel=None):
    df = ohlc()
    pl = make(df)
    px = float(df.close.iloc[-1])
    pl["analysts"] = panel(px) if panel else None
    pl.update(fan_payload("EXMPL", df.close, df.close, pl["analysts"], STOCK, last_pe(pl), "2026-11-20") or {"fan": None})
    return pl, analysis_page(pl, [], None)


def good(px):
    return {"n": 14, "low": px * 0.85, "median": px * 1.18, "mean": px * 1.2, "high": px * 1.5, "price": px, "bull": 9, "neutral": 4, "bear": 1,
            "upside_median": 0.18, "upside_mean": 0.2, "trend": {"raises": 2, "cuts": 1, "upgrades": 1, "downgrades": 0, "days": 90},
            "recent": [{"date": "2026-11-10", "firm": "A", "grade": "Buy", "side": "bull", "target": px * 1.2, "prior": None, "upside": 0.2}]}


def test_section_has_tabs_stats_probabilities_range_table_and_the_target():
    pl, html = page(good)
    assert 'id="fan"' in html and 'role="tablist"' in html
    for text in ("Where the price could go", "Above analysts’ median", "Reaches the analysts’ median target", "Low (10 %)", "1 year", "3 years", "5 years"):
        assert text in html
    s = pl["fan"]["horizons"]["1"]["stats"]
    assert f'{round(s["above_target"] * 100)} %' in html and f'{round(s["above_now"] * 100)} %' in html


def test_no_analyst_data_says_so_and_shows_no_target_numbers():
    pl, html = page(None)
    html = fan.fan_section(pl)
    assert "No analyst target is shown: no analyst data" in html
    assert "Reaches the analysts’ median target" not in html and "Above analysts’ median" not in html


def test_failing_check_hides_the_target_and_the_sources_tab_says_why():
    pl, html = page(lambda px: {**good(px), "median": px * 40, "low": px * 30, "high": px * 50, "mean": px * 40})
    html = fan.fan_section(pl)
    assert "Reaches the analysts’ median target" not in html
    assert 'class="st hidden">Hidden' in html and "outside" in html


def test_sources_tab_lists_every_check_and_the_source():
    pl, html = page(good)
    for name in ("Target near price", "Same currency", "Enough firms", "P/E positive", "Yahoo Finance rating actions"):
        assert name in html


def test_without_fan_there_is_no_section_and_page_still_has_its_data():
    from nordic_desk.analysis import fan_payload as fp
    df = ohlc(n=30)
    pl = make(ohlc())
    pl.update(fp("X", df.close, df.close, None, STOCK, None, "2026-11-20") or {"fan": None})
    html = analysis_page(pl, [], None)
    assert 'id="fan"' not in html and json.loads(html.split('id="analysis-data">')[1].split("</script>")[0])["fan"] is None


def test_the_script_only_reads_the_payload():
    js = fan.SCRIPT.read_text(encoding="utf-8")
    assert "Math.random" not in js and "D.fan" in js


def test_sources_tab_names_the_second_price_source_when_there_is_one():
    pl, _ = page(good)
    pl["source"]["second_price"] = "Alpha Vantage GLOBAL_QUOTE"
    assert "Second price source" in fan.fan_section(pl) and "Alpha Vantage GLOBAL_QUOTE" in fan.fan_section(pl)
    pl["source"]["second_price"] = None
    assert "Second price source" not in fan.fan_section(pl)


def _cons(met=(True, False, None)):
    dates = [f"2024-{m:02d}-01" for m in (1, 2, 3)]
    rows = [{"date": d, "mean": 60.0 + i, "low": 50.0, "high": 75.0, "n": 5, "price": 55.0, "met12": m} for i, (d, m) in enumerate(zip(dates, met))]
    px = {"d": [f"2024-{m:02d}-{d:02d}" for m in (1, 2, 3) for d in (5, 12, 19, 26)], "v": [55.0 + i * 0.5 for i in range(12)]}
    return {"rows": rows, "price": px}


def test_consensus_section_counts_met_months_and_draws_dots():
    pl, _ = page(good)
    pl["consensus"] = _cons()
    html = fan.consensus_section(pl)
    assert "What analysts expected, and what happened" in html and 'class="met"' in html and 'class="miss"' in html and 'class="open"' in html
    assert "Of 2 months with a full year behind them" in html and "1 (50 %)" in html


def test_consensus_section_absent_without_history_and_says_so_when_too_recent():
    pl, _ = page(good)
    pl["consensus"] = None
    assert fan.consensus_section(pl) == ""
    pl["consensus"] = _cons((None, None, None))
    assert "Not enough time has passed" in fan.consensus_section(pl)


def test_methods_tab_quotes_the_backtest_or_says_it_has_not_been_run():
    pl, _ = page(good)
    assert "Not measured yet" in fan.fan_section(pl)
    pl["fan_check"] = {"n": 3680, "stocks": 32, "coverage": 0.84, "below": 0.05, "above": 0.11, "plain_coverage": 0.81}
    html = fan.fan_section(pl)
    assert "3,680 past forecasts from 32 stocks" in html and "held 84 %" in html and "plain GBM: 81 %" in html


def test_fan_check_summary_reads_the_file(tmp_path):
    from nordic_desk.analysis import fan_check_summary
    assert fan_check_summary(tmp_path) is None
    res = {"pooled": {"bayes": {"n": 10, "coverage": 0.8, "below": 0.1, "above": 0.1, "pinball": 0.07}, "plain": {"n": 10, "coverage": 0.7, "below": 0.1, "above": 0.2, "pinball": 0.08}}, "tickers": ["A"]}
    (tmp_path / "fan_check.json").write_text(json.dumps(res))
    s = fan_check_summary(tmp_path)
    assert s["n"] == 10 and s["stocks"] == 1 and s["plain_coverage"] == 0.7
    (tmp_path / "fan_check.json").write_text("not json")
    assert fan_check_summary(tmp_path) is None


def test_the_chart_uses_a_log_scale_and_says_how_many_paths_fall_outside():
    js = fan.SCRIPT.read_text(encoding="utf-8")
    assert "Math.log(" in js and '"log scale"' in js and "not shown" in js
