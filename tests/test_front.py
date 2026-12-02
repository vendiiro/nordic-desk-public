"""Design round 6: the front page in the Aalto-wave look (owner's pick C): a sky-blue band with the answer and the portfolio, a wave, then the numbers."""
import copy

from nordic_desk.views.today import today_page

V = {"MSFT": {"verdict": "Good entry", "cls": "good", "line": "Steady uptrend", "expected": 0.1, "name": "Microsoft", "group": "held", "changed": False}}


def html(built):
    desk, aamu, _ = built
    return today_page(copy.deepcopy(desk), aamu, [], V)


def test_sky_band_holds_masthead_answer_and_portfolio_then_a_wave(built):
    h = html(built)
    i_sky, i_bar, i_h1, i_fig, i_wave, i_main, i_kpi = (h.index(x) for x in ('class="sky"', 'class="bar"', "<h1>", 'class="fig"', 'class="wave"', "<main", 'class="kpi"'))
    assert i_sky < i_bar < i_h1 < i_fig < i_wave < i_main < i_kpi


def test_wave_is_decorative_and_eyebrow_is_finnish(built):
    h = html(built)
    assert '<svg class="wave"' in h and 'aria-hidden="true"' in h.split('<svg class="wave"')[1][:200]
    assert "Tänään · Today" in h


def test_kpis_are_blue_topped_cards_and_aamu_keeps_its_own_look(built):
    h = html(built)
    assert "border-top: 3px solid var(--sky-ink)" in h
    assert ':root[data-theme="aamu"] .sky' in h and ':root[data-theme="aamu"] .wave { display: none; }' in h


def test_front_numbers_and_guide_survive(built):
    h = html(built)
    for label in ("Overnight", "On cost", "Currency, overnight", "SPY overnight", "Your holdings"):
        assert label in h
    assert 'id="guide"' in h and 'id="stale"' in h
