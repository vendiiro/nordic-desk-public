import numpy as np
import pandas as pd

from nordic_desk import prices
from nordic_desk.comparepick import extend_compare
from nordic_desk.views.huurre import compare_block


def _add_prices(out, ticker, drift=0.0005):
    idx = pd.bdate_range("2024-06-03", "2026-01-14")
    v = 50 * np.cumprod(1 + np.random.default_rng(5).normal(drift, 0.01, len(idx)))
    prices.update([ticker], root=out.parent / "prices", fetch=lambda tk, start: pd.Series(v, index=idx))


WL = {"lists": {"div": {"label": "Diversifiers", "tickers": ["ZZZ", "AAPL"]}, "g": {"label": "Growth with room", "tickers": ["ZZZ"]}}}


def test_extra_tickers_are_held_stocks_and_weekly_picks(built):
    desk, _, out = built
    _add_prices(out, "ZZZ")
    extend_compare(desk, WL, out.parent / "prices", "config/instruments.toml")
    c = desk["compare"]
    assert "ZZZ" in c["series"] and len(c["series"]["ZZZ"]) == len(c["dates"])
    assert c["tags"]["ZZZ"] == ["div", "g"]  # a pick on two lists is one chip
    assert c["lists"]["div"] == {"label": "Diversifiers", "tickers": ["ZZZ"]} and c["lists"]["g"]["tickers"] == ["ZZZ"]
    assert "AAPL" not in c["tags"]  # already on the desk watchlist
    assert c["tags"].get("^OMXH25") == ["held"] or "^OMXH25" not in c["series"]
    assert abs(c["series"]["ZZZ"][0] - 100) < 1e-9
    assert set(c["stats"]["ZZZ"]) >= {"m1", "m3", "ytd", "y1", "vol", "mdd", "beta"}


def test_pick_without_prices_is_left_out(built):
    desk, _, out = built
    extend_compare(desk, {"lists": {"x": {"label": "X", "tickers": ["NOPE"]}}}, out.parent / "prices", "config/instruments.toml")
    assert "NOPE" not in desk["compare"]["series"]


def test_no_watchlists_leaves_compare_as_it_was(built):
    desk, _, out = built
    before = list(desk["compare"]["series"])
    extend_compare(desk, None, out.parent / "prices", "config/instruments.toml")
    assert list(desk["compare"]["series"])[:len(before)] == before


def test_chips_are_grouped_and_every_stock_has_a_row(built):
    desk, _, out = built
    _add_prices(out, "ZZZ")
    extend_compare(desk, WL, out.parent / "prices", "config/instruments.toml")
    html = compare_block(desk)
    assert 'value="ZZZ"' in html and html.count('value="ZZZ"') == 1
    assert 'data-row="ZZZ"' in html
    assert 'data-wl="div g"' in html and "This week: Diversifiers" in html  # shown for the first list, hidden for the others
    assert '"g":"Growth with room"' in html.replace("&quot;", '"')
    assert 'class="own">held</span>' in html


def test_site_adds_weekly_picks_to_the_compare_chips(built):
    import json

    from test_views import site
    desk, _, out = built
    _add_prices(out, "ZZZ")
    (out / "watchlists.json").write_text(json.dumps({"week": "2026-W03", "date": "2026-01-14", "close": "2026-01-14", "dropped": [], "interests": {},
                                                     "lists": {"div": {"label": "Diversifiers", "cadence": "weekly", "built": "2026-01-14", "tickers": ["ZZZ"], "rows": []}}}), encoding="utf-8")
    site(out)
    html = (out / "site" / "desk.html").read_text(encoding="utf-8")
    assert 'value="ZZZ"' in html and "This week: Diversifiers" in html and 'data-geom="' in html


def test_correlations_of_daily_returns():
    from nordic_desk.comparepick import correlations
    base = [100 * (1 + 0.01 * ((i * 7) % 5 - 2)) for i in range(40)]
    up = [v * 2 for v in base]  # same daily returns
    inv = [10000 / v for v in base]  # opposite log returns
    flat = [100.0] * 40
    c = correlations({"A": up, "B": inv, "F": flat}, base)
    assert abs(c["A"]["SPY"] - 1) < 1e-9 and abs(c["B"]["SPY"] + 1) < 1e-9
    assert c["A"]["B"] == c["B"]["A"] and abs(c["A"]["A"] - 1) < 1e-9
    assert c["F"]["SPY"] is None and c["SPY"]["F"] is None


def test_compare_shows_correlations_for_the_chosen_stocks(built):
    desk, _, _ = built
    html = compare_block(desk)
    assert 'id="cmp-corr"' in html and "How they move together" in html and "data-corr=" in html


def test_open_list_starts_selected_beside_your_own_stocks(built):
    desk, _, out = built
    _add_prices(out, "ZZZ")
    extend_compare(desk, WL, out.parent / "prices", "config/instruments.toml")
    html = compare_block(desk)
    assert 'value="ZZZ" checked' in html and html.count(" checked>") <= 6
