"""Design round 5: one masthead on every page, the Analysis list on the phone, Ideas rows in the screener language."""
import re

from nordic_desk.views.core import masthead

META = {"close": "2026-01-14", "eurusd": 1.1, "built": "2026-01-15T07:00Z", "holdings_as_of": "2026-01-10", "skipped": []}


def _mark(html: str) -> str:
    return re.search(r'<a class="mark"[^>]*>([^<]*)</a>', html).group(1)


def test_masthead_names_the_product_and_marks_the_tab():
    h = masthead("Ideas")
    assert _mark(h) == "Nordic Desk" and 'aria-label="Nordic Desk, home"' in h
    assert 'href="cards.html" aria-current="page">Ideas<' in h
    assert 'class="clock"' not in h


def test_masthead_clock_only_with_meta_and_tolerates_missing_eurusd():
    assert 'class="clock"' in masthead("Goal", META) and "EUR/USD" in masthead("Goal", META)
    h = masthead("Forecasts", {"close": "2026-01-14"})
    assert 'class="clock"' in h and "EUR/USD" not in h


def test_masthead_prefixes_paths_one_folder_down():
    h = masthead("Analysis", root="../")
    assert 'href="../index.html"' in h and 'href="../desk.html"' in h and 'href="../analysis/index.html" aria-current="page"' in h
    assert 'href="desk.html"' not in h


def test_phone_nav_stays_on_one_scrolling_row():
    from nordic_desk.views.core import BASE
    assert re.search(r"@media \(max-width: 60rem\) \{ \.bar nav \{[^}]*flex-wrap: nowrap;[^}]*overflow-x: auto", BASE)


ROWS = [{"ticker": "AAPL", "name": "AAPL", "group": "watch", "cls": "wait", "verdict": "Wait", "line": "Down trend", "price": 170.0,
         "d1": -0.003, "expected": 0.081, "upside": None, "pos52": 0.3, "changed": False, "spark": [1, 2, 3, 2, 3],
         "signals": None},
        {"ticker": "MSFT", "name": "Microsoft", "group": "held", "cls": "good", "verdict": "Good entry", "line": "Steady uptrend",
         "price": 250.0, "d1": 0.007, "expected": None, "upside": 0.2, "pos52": 0.8, "changed": True, "spark": [1, 2, 3, 4, 5],
         "signals": None}]


class _Sub:
    def __init__(self, t, n, g):
        self.ticker, self.name, self.groups = t, n, (g,)


def _phone(html: str) -> str:
    return html[html.index('class="container an-index phone-list"'):html.index("</main>", html.index("phone-list"))]


def test_analysis_phone_list_shows_verdict_move_and_expected(monkeypatch):
    from nordic_desk.views import analysis as av
    monkeypatch.setattr(av, "_screener", lambda rows: "")
    html = av.analysis_index([_Sub("MSFT", "Microsoft", "held"), _Sub("AAPL", "AAPL", "watch")], ROWS)
    ph = _phone(html)
    assert ph.count('class="tag good"') == 1 and ph.count('class="tag wait"') == 1
    assert "+0.7%" in ph and "+8.1%" in ph and "Holdings" in ph and "Watchlist" in ph
    assert ph.index("Holdings") < ph.index("Watchlist")
    aapl = ph[ph.index('href="AAPL.html"'):]
    aapl = aapl[:aapl.index("</a>")]
    assert aapl.count("AAPL") == 2  # the href and one visible ticker, not "AAPL AAPL"
    assert _mark(html) == "Nordic Desk"


def test_analysis_phone_list_without_rows_still_links_every_stock():
    from nordic_desk.views.analysis import analysis_index
    html = analysis_index([_Sub("MSFT", "Microsoft", "held")], None)
    assert 'href="MSFT.html"' in html and "Microsoft" in html


def _card(t="AVGO", name="Broadcom"):
    return {"ticker": t, "name": name, "currency": "USD", "type": "EQUITY", "results": [], "impact": None, "impact_note": "n/a",
            "price": {"dates": ["2026-01-13", "2026-01-14"], "close": [1, 2], "spy_scaled": [1, 1], "ret": 1.0, "worst_fall": -0.1},
            "analysts": {"count": 3, "rating_share": 0.5, "target_mean": 5.0, "target_low": 4.0, "target_high": 6.0, "upside": 0.25,
                         "buy_below": 4.35, "sell_above": 5.0, "status": "thin coverage"}}


DOC = {"meta": {"close": "2026-01-14", "built": "x"}, "groups": {"growth": ["AVGO", "MSFT"]},
       "cards": {"AVGO": _card(), "MSFT": _card("MSFT", "Microsoft")}, "errors": {}}


def _summary(html: str, t: str) -> str:
    s =re.findall(r"<summary>(.*?)</summary>", html, re.S)
    return next(x for x in s if f">{t}<" in x)


def test_idea_rows_carry_verdict_and_held_tags():
    from nordic_desk.views.cards import cards_page
    v = {"MSFT": {"verdict": "Good entry", "cls": "good", "line": "Steady uptrend", "group": "held"},
         "AVGO": {"verdict": "Wait", "cls": "wait", "line": "Down trend", "group": "idea"}}
    html = cards_page(DOC, verdicts=v)
    ms, av = _summary(html, "MSFT"), _summary(html, "AVGO")
    assert 'class="tag good"' in ms and "Good entry" in ms and 'class="grp">held<' in ms
    assert 'class="tag wait"' in av and 'class="grp">held<' not in av
    assert 'class="tag neu"' in av and "Thin coverage" in av  # coverage status as a neutral tag
    assert _mark(html) == "Nordic Desk" and 'class="clock"' in html


def test_idea_rows_render_without_verdicts():
    from nordic_desk.views.cards import cards_page
    html = cards_page(DOC)
    assert "Thin coverage" in _summary(html, "AVGO") and 'class="tag good"' not in html


def test_group_tabs_scroll_with_a_fade_on_the_phone():
    from nordic_desk.views.cards import CSS
    assert re.search(r"\.tabs \{[^}]*mask-image", CSS)


def test_allocation_empty_basket_is_one_paragraph_not_a_grid():
    from nordic_desk.views.allocation import CSS
    assert re.search(r"\.card2 \.empty \{[^}]*display: block", CSS)


def test_forecasts_header_shows_the_close_not_only_the_build_day():
    from test_forecasts_view import D
    from nordic_desk.views.forecasts import forecasts_page
    assert 'class="clock"' not in forecasts_page(D, 2000)  # no prices, no clock
    html = forecasts_page({**D, "today": {"SPY": {"date": "2026-01-14"}}}, 2000)
    assert _mark(html) == "Nordic Desk" and 'class="clock"' in html and "14 Jan" in html


def test_no_masthead_says_huurre(built):
    from test_views import site
    _, _, out = built
    site(out)
    for f in (out / "site").rglob("*.html"):
        html = f.read_text(encoding="utf-8")
        m = re.search(r'<a class="mark"[^>]*>([^<]*)</a>', html)
        if m:
            assert m.group(1) != "Huurre", f.name


def test_today_and_import_pages_share_the_masthead(built):
    from nordic_desk.views.importpage import import_page
    from nordic_desk.views.today import today_page
    desk, aamu, _ = built
    for html in (import_page(), today_page(desk, aamu, [], {})):
        assert 'aria-label="Nordic Desk, home"' in html and 'data-theme-set="aamu"' in html
    assert "bar nav [aria-current]" in import_page()  # built by masthead(), with its scroll-into-view script
