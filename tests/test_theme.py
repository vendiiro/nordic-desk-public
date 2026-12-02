"""Nordic Desk is one product name; Aamu and Huurre are two themes of the whole site, picked in the header."""
import copy
import json

from nordic_desk.views.core import nav, page
from nordic_desk.views.today import today_page
from nordic_desk.views import appfiles

TODAY_V = {"MSFT": {"verdict": "Good entry", "cls": "good", "line": "Steady uptrend", "expected": 0.1,
                    "name": "Microsoft", "group": "held", "changed": False}}


def test_page_carries_both_themes_and_remembers_the_choice():
    html = page("T", "d", "huurre", "c", "", "<p>x</p>")
    assert ':root[data-theme="aamu"]' in html and ':root[data-theme="huurre"]' in html
    assert "Barlow+Condensed" in html and "Host+Grotesk" in html
    assert "localStorage" in html and "desk-theme" in html
    assert 'rel="manifest" href="/manifest.webmanifest"' in html and "serviceWorker" in html


def test_theme_is_set_before_first_paint():
    head = page("T", "d", "huurre", "c", "", "<p>x</p>").split("</head>")[0]
    assert "dataset.theme" in head  # no flash of the wrong theme


def test_nav_has_theme_switch_and_no_aamu_page():
    html = nav("Desk")
    assert 'href="aamu.html"' not in html and ">Aamu</a>" not in html
    assert 'data-theme-set="aamu"' in html and 'data-theme-set="huurre"' in html
    assert 'role="group" aria-label="Theme"' in html


def test_home_page_shows_value_and_key_numbers_first(built):
    desk, aamu, _ = built
    html = today_page(desk, aamu, [], TODAY_V)
    assert "<title>Nordic Desk</title>" in html and "AAMU" not in html
    body = html.split('class="sky"')[1]
    for label in ("Overnight", "On cost", "Currency, overnight", "SPY overnight"):
        assert label in body
    assert body.index("hero") < body.index("Your holdings")


def test_app_files():
    m = json.loads(appfiles.manifest())
    assert m["name"] == "Nordic Desk" and m["display"] == "standalone" and m["start_url"] == "/index.html"
    assert {i["sizes"] for i in m["icons"]} == {"192x192", "512x512"}
    png = appfiles.icon(192)
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) > 100
    assert "fetch" in appfiles.service_worker()


def test_site_writes_app_files_and_aamu_redirects_home(built):
    from test_views import site
    _, _, out = built
    site(out)
    s = out / "site"
    for f in ("manifest.webmanifest", "sw.js", "icon-192.png", "icon-512.png"):
        assert (s / f).exists()
    old = (s / "aamu.html").read_text(encoding="utf-8")
    assert "index.html" in old and "desk-theme" in old and "aamu" in old
