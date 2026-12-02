"""Design round 6: a Guide panel on every page, from one glossary, with typeset formulas."""
import re
import xml.etree.ElementTree as ET

import pytest

from nordic_desk import glossary
from nordic_desk.views.core import masthead

PAGES = ["Today", "Desk", "Impact", "Ideas", "Analysis", "Forecasts", "Goal", "Allocation", "Import"]
PROMISE = re.compile(r"will (return|earn|grow|reach)|guarantee", re.I)


def test_every_page_has_a_guide():
    assert set(glossary.PAGES) == set(PAGES)
    for p in PAGES:
        g = glossary.PAGES[p]
        assert g.intro and len(g.terms) >= 3, p


@pytest.mark.parametrize("page", PAGES)
def test_terms_are_plain_and_formulas_are_valid_mathml(page):
    for t in glossary.PAGES[page].terms + glossary.PAGES[page].methods:
        assert t.name and t.plain and t.read, (page, t.name)
        assert not PROMISE.search(t.plain + t.read), (page, t.name)
        if t.formula:
            ET.fromstring(f"<math>{t.formula}</math>")  # well-formed


def test_names_are_unique_per_page():
    for p, g in glossary.PAGES.items():
        names = [t.name for t in g.terms]
        assert len(names) == len(set(names)), p


def test_masthead_carries_the_guide_button_and_panel():
    h = masthead("Impact")
    assert 'class="guide-btn"' in h and 'aria-controls="guide"' in h and 'aria-expanded="false"' in h
    assert '<aside id="guide"' in h and "hidden" in h.split('<aside id="guide"')[1][:80]
    assert "Volatility" in h and "<math" in h and "Beta" in h


def test_masthead_guide_follows_the_page_and_the_override():
    assert "Effective holdings" in masthead("Impact")
    assert "Effective holdings" not in masthead("Goal")
    t = masthead("", {"close": "2026-01-14"}, guide="Today")
    assert 'id="guide"' in t and "Verdict" in t
    assert 'id="guide"' not in masthead("")  # no page, no guide


def test_guide_is_closed_by_default_and_closable_with_keyboard():
    h = masthead("Goal")
    assert "Escape" in h and "aria-expanded" in h and 'aria-label="Close guide"' in h


def test_open_guide_makes_room_instead_of_covering_the_page():
    h = masthead("Impact")
    assert "html.guide-open body" in h and "padding-inline-end" in h      # the page narrows beside the panel
    assert "classList.toggle('guide-open'" in h                           # the script sets it
    assert "overflow-y: auto" in h and "height: 100" in h                 # the panel scrolls on its own


def test_button_hides_while_the_panel_is_open():
    assert "html.guide-open .guide-btn { display: none; }" in masthead("Impact")


def test_panel_header_stays_while_the_terms_scroll():
    assert "position: sticky" in masthead("Goal")


@pytest.mark.parametrize("page", PAGES)
def test_formula_text_sits_in_token_elements(page):
    """MathML drops character data placed directly in a layout element, so a formula would lose words silently."""
    for t in glossary.PAGES[page].terms + glossary.PAGES[page].methods:
        if not t.formula:
            continue
        for el in ET.fromstring(f"<math>{t.formula}</math>").iter():
            if el.tag not in ("mi", "mn", "mo", "mtext"):
                assert not (el.text or "").strip(), (page, t.name, el.tag, el.text)
            assert not (el.tail or "").strip(), (page, t.name, el.tag, el.tail)


def test_models_are_explained_where_they_are_used():
    """The Impact page names GARCH-t, Markov regimes and the best-calibrated model; Allocation names Black-Litterman."""
    imp = masthead("Impact")
    for w in ("How it is calculated", "GARCH-t", "Markov regimes", "Block bootstrap", "Best-calibrated model", "Kupiec", "EWMA"):
        assert w in imp, w
    alloc = masthead("Allocation")
    assert "Black–Litterman" in alloc and "Ledoit–Wolf" in alloc
    assert "How it is calculated" not in masthead("Desk")
