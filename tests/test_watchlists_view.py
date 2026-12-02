from nordic_desk.views import watchlists as V

ROW = {"ticker": "NVDA", "theme": "ai-chips", "expected": 0.14, "expected_src": "forecast", "added_vol": 0.004, "corr": 0.62, "score": 2.0,
       "reasons": ["theme: ai-chips (weight 3)", "expected 12 m +14%"], "dropped": None}
DOC = {"week": "2026-W48", "date": "2026-11-29", "close": "2026-11-26", "dropped": [{"ticker": "AMD", "why": "correlation 0.91 over your 0.90 limit"}],
       "lists": {"growth": {"label": "Growth with room", "cadence": "weekly", "tickers": ["NVDA"], "rows": [ROW]},
                 "quiet": {"label": "Quiet quality", "cadence": "monthly", "tickers": [], "rows": []}}}


def test_empty_when_no_watchlists():
    assert V.desk_block(None) == "" and V.ideas_block({"lists": {}}) == ""


def test_desk_table_has_chips_rows_sources_and_the_not_advice_line():
    h = V.desk_block(DOC)
    assert "Growth with room" in h and "Quiet quality" in h and "NVDA" in h and "+0.4 pp" in h and "0.62" in h
    assert "Week 48" in h and "AMD (correlation 0.91" in h and "not investment advice" in h
    assert h.count("hidden") == 1 and "Nothing fits your limits" in h  # second pane starts hidden and says why it is empty


def test_ideas_cards_show_fit_reasons_and_source():
    h = V.ideas_block(DOC)
    assert 'class="wl-card"' in h and "Fit score" in h and "theme: ai-chips" in h and "Forecasts page" in h and "width:100%" in h


def test_pages_embed_the_block():
    import json
    from pathlib import Path
    from nordic_desk.views.cards import cards_page
    doc = {"meta": {"close": "2026-01-14", "built": "x"}, "groups": {}, "cards": {}, "errors": {}}
    assert "Weekly watchlists" in cards_page(doc, watchlists=DOC) and "Weekly watchlists" not in cards_page(doc)


def test_desk_page_embeds_the_block(built):
    from nordic_desk.views.huurre import desk_page
    desk = built[0]
    assert "Weekly watchlists" in desk_page(desk, {}, DOC) and "Weekly watchlists" not in desk_page(desk, {})


def test_record_line_waits_for_five_then_shows_the_result():
    none = {**DOC, "record": {"picks": 4, "first": "2026-11-26", "days": 63, "by_list": {"growth": {"show": False, "matured": 0}}}}
    assert "4 picks written down since 2026-11-26" in V.desk_block(none) and "Nothing to show until five" in V.ideas_block(none)
    some = {**DOC, "record": {"picks": 9, "first": "2026-11-26", "days": 63, "by_list": {"growth": {"show": True, "matured": 6, "beat": 4, "mean_excess": 0.021}}}}
    h = V.desk_block(some)
    assert "Growth with room: 4 of 6 beat SPY" in h and "+2.1%" in h and "not a promise" in h
    assert "Record" not in V.desk_block(DOC) and "Our record" not in V.desk_block(DOC)


def test_over_cap_list_says_it_is_for_comparison():
    row = dict(ROW, ticker="AVGO", over_cap=True)
    doc = {**DOC, "interests": {"risk": {"tech_max": 0.5}},
           "lists": {"tech": {"label": "Tech, over your cap", "cadence": "weekly", "over_cap": True, "tickers": ["AVGO"], "rows": [row]}}}
    for h in (V.desk_block(doc), V.ideas_block(doc)):
        assert "over cap" in h and "not as new money" in h and "50%" in h
    assert "not as new money" not in V.desk_block(DOC)


def test_script_is_wrapped_so_the_page_does_not_print_it():
    s = V.SCRIPT.strip()
    assert s.startswith("<script>") and s.endswith("</script>")  # appended after another script block, bare JS shows as page text
