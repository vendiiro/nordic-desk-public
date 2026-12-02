import json
import re

from nordic_desk.views.allocation import allocation_page
from nordic_desk.views.core import eur


def ROW(t, g, now, after, buy, model, sector, state=""):
    return {"ticker": t, "group": g, "now": now, "after": {"1500": after}, "buy": {"2000": 0, "1500": buy},
            "model_buy": {"2000": model, "1500": 0}, "sector": sector, "state": state, "target": 0.3}


D = {"available": True, "close": "2026-11-24", "holdings_as_of": "2026-11-20", "refreshed": "2026-11-23",
     "rows": [ROW("AAA", "held", 0.6, 0.52, 0, 0, "Technology"), ROW("BBB", "held", 0.4, 0.4, 700, 1200, "Health"),
              ROW("CCC", "idea", 0.0, 0.08, 800, 800, "Industrials"), ROW("DDD", "idea", 0.0, 0.0, 0, 0, "Energy")],
     "left_out": [{"ticker": "EEE", "why": "under a year of prices"}], "notes": [],
     "facts": {"has_holdings": True, "vol_now": 0.178, "vol_after": {"1500": 0.17}, "ret_now": 0.086, "ret_after": {"1500": 0.089},
               "tech_now": 0.56, "tech_after": {"1500": 0.5}, "top_now": {"ticker": "AAA", "w": 0.6}, "top_after": {"1500": {"ticker": "AAA", "w": 0.52}}},
     "amounts": [2000, 1500], "basket": {"CCC": 800, "BBB": 700}, "total": 1500, "edit_notes": {"1500": []},
     "settings": {"tech_max": 0.5}}


def visible(html):
    return re.sub(r"<script.*?</script>", "", html, flags=re.S)


def copy():
    return json.loads(json.dumps(D))


def test_page_basics():
    html = allocation_page(D, 2000, today="2026-11-25")
    v = visible(html)
    for s in ('href="allocation.html" aria-current="page"', "<h1>Allocation</h1>", "Not investment advice", "Prices to 2026-11-24",
              "holdings as of 2026-11-20", "refreshed 2026-11-23", "Yahoo Finance"):
        assert s in html, s
    assert "will return" not in v.lower() and "guarantee" not in v.lower()
    assert json.loads(re.search(r'id="al-data">(.*?)</script>', html, re.S).group(1))["basket"] == {"CCC": 800, "BBB": 700}


def test_layout_b_basket_left_effect_right():
    v = visible(allocation_page(D, 2000))
    assert '<div class="two">' in v and v.index('id="al-pick"') < v.index('id="al-basket"') < v.index('id="al-facts"') < v.index('id="al-weights"')
    for gone in ("al-map", "al-hist", "al-sens", "al-risk", "al-table", "Lock"):
        assert gone not in v, gone


def test_chips_for_yours_and_ideas_pressed_when_in_the_basket():
    v = visible(allocation_page(D, 2000))
    assert re.search(r'Yours.*data-t="AAA" aria-pressed="false".*data-t="BBB" aria-pressed="true"', v, re.S)
    assert re.search(r'Ideas.*data-t="CCC" aria-pressed="true".*data-t="DDD" aria-pressed="false"', v, re.S)
    assert 'id="al-add"' in v


def test_basket_rows_in_order_with_amounts_and_total():
    v = visible(allocation_page(D, 2000))
    bk = v[v.index('id="al-basket"'):v.index('class="side"')]
    assert bk.index('data-t="CCC"') < bk.index('data-t="BBB"') and 'value="800"' in bk and 'value="700"' in bk
    assert eur(1500) in bk and "Industrials · idea" in bk and "Health · yours" in bk and 'data-act="clear"' in bk


def test_four_numbers_now_to_after():
    v = visible(allocation_page(D, 2000))
    k = re.search(r'id="al-facts".*?</div></div>', v, re.S).group(0)
    for s in ("17.8% → 17.0%", "+8.6% → +8.9%", "56% → 50%", "60% → 52%", "AAA", "cap 50%", "not a promise"):
        assert s in k, s


def test_weights_now_and_after_sorted_with_basket_adds():
    v = visible(allocation_page(D, 2000))
    w = v[v.index('id="al-weights"'):]
    assert w.index('data-t="AAA"') < w.index('data-t="BBB"') < w.index('data-t="CCC"') and 'data-t="DDD"' not in w
    assert f"+{eur(800)}" in w and "0% → 8%" in w and "After the basket" in w


def test_empty_basket_shows_today_and_the_fill_button():
    d = copy()
    d["basket"], d["total"] = {}, 0
    v = visible(allocation_page(d, 2000))
    assert "Empty." in v and 'data-act="clear"' not in v and "→" not in re.search(r'id="al-facts".*?</div></div>', v, re.S).group(0)
    assert 'data-fill="BBB:1200,CCC:800"' in v and f"model’s split of {eur(2000)}" in v


def test_fill_uses_the_first_amount_when_the_default_is_missing():
    # 777 is not one of the amounts: the first, 2000, is used (model split BBB 1200 + CCC 800)
    assert 'data-fill="BBB:1200,CCC:800"' in visible(allocation_page(D, 777))
    assert f"model’s split of {eur(2000)}" in visible(allocation_page(D, 777))


def test_searched_stock_left_out_says_why():
    d = copy()
    d["basket"]["EEE"] = 300
    v = visible(allocation_page(d, 2000))
    row = re.search(r'<div class="bk" data-t="EEE".*?</div>\s*<span', v, re.S).group(0)
    assert "searched" in row and "under a year of prices" in row


def test_unavailable_page():
    v = visible(allocation_page({"available": False, "why": "No holdings or ideas with euro prices."}, 2000))
    assert "No holdings or ideas with euro prices." in v and 'id="al-basket"' not in v


def test_ideas_only_shows_after_without_a_fake_now():
    d = copy()
    d["facts"]["has_holdings"] = False
    k = re.search(r'id="al-facts".*?</div></div>', visible(allocation_page(d, 2000)), re.S).group(0)
    assert "17.0%" in k and "17.8%" not in k


def test_stale_refresh_warns_and_static_note():
    v = visible(allocation_page(D, 2000, today="2026-12-05"))
    assert "over a week ago" in v and "nordic-desk serve" in v


def test_largest_weight_names_both_when_it_changes():
    d = copy()
    d["facts"]["top_after"]["1500"] = {"ticker": "CCC", "w": 0.4}
    k = re.search(r'id="al-facts".*?</div></div>', visible(allocation_page(d, 2000)), re.S).group(0)
    assert "AAA → CCC" in k


def test_left_out_basket_stock_says_its_euros_count_as_cash_and_no_edit_notes():
    d = copy()
    d["basket"]["EEE"] = 300
    d["edit_notes"]["1500"] = ["Your edits leave room for only €1200; the rest stays as cash."]
    v = visible(allocation_page(d, 2000))
    assert "counted as cash" in v and "Your edits" not in v


def test_searched_stock_is_not_an_ideas_chip():
    d = copy()
    d["rows"][2]["searched"] = True
    v = visible(allocation_page(d, 2000))
    assert 'class="chip" data-t="CCC"' not in v and "Industrials · searched" in v
