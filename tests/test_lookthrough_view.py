from nordic_desk.views.huurre import lookthrough_block

LT = {"top": [{"key": "MSFT", "name": "Microsoft", "share": 0.31, "direct": 0.22, "via_funds": 0.09},
              {"key": "KO", "name": "Coca-Cola", "share": 0.07, "direct": 0.0, "via_funds": 0.07}],
      "not_broken_down": 0.08, "no_data": [], "source": "Yahoo Finance fund top holdings",
      "spread": {"effective_n": 6.14, "top3": 0.58, "tech": 0.71, "sector_known": 0.9}}


def desk(**kw):
    return {"lookthrough": {**LT, **kw}, "impact": {"tech_max": 0.5}}


def test_spread_table_and_bars():
    h = lookthrough_block(desk())
    assert "Effective number of positions" in h and "6.1" in h
    assert "Top three together" in h and "58%" in h
    assert 'class="bar-direct"' in h and 'class="bar-funds"' in h
    assert "Directly" in h and "Through funds" in h


def test_cap_note_only_when_above_cap():
    assert "above your 50% cap" in lookthrough_block(desk())
    assert "above your" not in lookthrough_block(desk(spread={**LT["spread"], "tech": 0.4}))


def test_no_spread_still_renders_table():
    d = desk()
    del d["lookthrough"]["spread"]
    h = lookthrough_block(d)
    assert "Microsoft" in h and "Effective number" not in h


def test_source_and_not_advice_stay():
    h = lookthrough_block(desk())
    assert "Yahoo Finance" in h and "not investment advice" in h.lower()
