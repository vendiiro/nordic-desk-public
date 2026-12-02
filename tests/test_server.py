import json

from nordic_desk import server

HITS = [{"symbol": "NOK", "shortname": "Nokia", "exchange": "NYQ", "quoteType": "EQUITY"},
        {"symbol": "X.HA", "shortname": "x", "exchange": "HAN", "quoteType": "EQUITY"}]
SCREEN = {"quotes": [{"symbol": "NU", "exchange": "NYQ", "quoteType": "EQUITY", "shortName": "Nu Holdings", "averageAnalystRating": "1.6 - Buy",
                      "regularMarketChangePercent": 1.5},
                     {"symbol": "ZZ.L", "exchange": "LSE", "quoteType": "EQUITY", "shortName": "Elsewhere"}]}


def app():
    return server.Api(search_fetch=lambda q: HITS, screen_fetch=lambda name: SCREEN,
                      card_builder=lambda t: f'<article class="card" id="{t}">card {t}</article>')


def test_search_returns_allowed_hits():
    status, ctype, body = app().handle("/api/search", {"q": ["nokia"]})
    assert status == 200 and ctype.startswith("application/json")
    assert [h["symbol"] for h in json.loads(body)] == ["NOK"]


def test_empty_query_is_bad_request():
    assert app().handle("/api/search", {"q": [" "]})[0] == 400


def test_discover_lists_and_filters():
    status, _, body = app().handle("/api/discover", {"list": ["undervalued_large_caps"]})
    rows = json.loads(body)
    assert status == 200 and [r["symbol"] for r in rows] == ["NU"] and rows[0]["rating"] == "1.6 - Buy"


def test_discover_unknown_list_rejected():
    assert app().handle("/api/discover", {"list": ["../etc"]})[0] == 400


def test_card_returns_html():
    status, ctype, body = app().handle("/api/card", {"t": ["nok"]})
    assert status == 200 and ctype.startswith("text/html") and 'id="NOK"' in body


def test_bad_ticker_rejected():
    assert app().handle("/api/card", {"t": ["<script>"]})[0] == 400


def test_unknown_route():
    assert app().handle("/api/nope", {})[0] == 404


def test_binds_to_localhost_only():
    assert server.HOST == "127.0.0.1"


def test_busy_port_moves_to_next(tmp_path):
    import socket
    blocker = socket.socket()
    blocker.bind((server.HOST, 0))
    blocker.listen()
    busy = blocker.getsockname()[1]
    try:
        httpd = server.make_server(tmp_path, busy)
        try:
            assert httpd.server_address[1] != busy
        finally:
            httpd.server_close()
    finally:
        blocker.close()


def test_request_guard():
    ok = {"Host": "127.0.0.1:8766", "X-Desk": "1"}
    assert server.allowed("127.0.0.1:8766", "/api/card", ok, 8766)
    assert server.allowed("localhost:8766", "/cards.html", {}, 8766)
    assert not server.allowed("evil.example:8766", "/holdings.html", {}, 8766)       # DNS rebinding
    assert not server.allowed("127.0.0.1:8766", "/api/card", {}, 8766)               # cross-site GET without header


def test_card_builds_do_not_overlap():
    import threading
    import time
    state = {"now": 0, "max": 0}

    def slow(t):
        state["now"] += 1
        state["max"] = max(state["max"], state["now"])
        time.sleep(0.05)
        state["now"] -= 1
        return f'<article class="card" id="{t}"></article>'
    api = server.Api(card_builder=slow)
    ts = [threading.Thread(target=api.handle, args=("/api/card", {"t": [t]})) for t in ("AA", "BB", "CC")]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert state["max"] == 1


def test_no_directory_listing():
    from http.server import SimpleHTTPRequestHandler
    assert server.Handler.list_directory is not SimpleHTTPRequestHandler.list_directory


def test_lan_mode_needs_the_key():
    lan = {"host": "192.168.1.20", "key": "secret123"}
    h = "192.168.1.20:8766"
    assert not server.allowed(h, "/aamu.html", {}, 8766)                                  # LAN host refused without LAN mode
    assert not server.allowed(h, "/aamu.html", {}, 8766, lan=lan)                         # no key
    assert server.allowed(h, "/aamu.html", {}, 8766, lan=lan, query_key="secret123")      # key in the link
    assert server.allowed(h, "/desk.html", {"Cookie": "desk_key=secret123"}, 8766, lan=lan)
    assert not server.allowed(h, "/desk.html", {"Cookie": "desk_key=wrong"}, 8766, lan=lan)
    assert not server.allowed("evil.example:8766", "/aamu.html", {}, 8766, lan=lan, query_key="secret123")
    assert not server.allowed(h, "/api/card", {"Cookie": "desk_key=secret123"}, 8766, lan=lan)   # API still needs X-Desk


def test_lan_ip_is_an_address():
    ip = server.lan_ip()
    assert ip.count(".") == 3


def test_card_search_keeps_the_plan(tmp_path, monkeypatch):
    import json
    import nordic_desk.cards as C
    import nordic_desk.views.cards as V
    from nordic_desk.server import build_card_html
    (tmp_path / "plan.json").write_text(json.dumps({"amount": 2000}), encoding="utf-8")
    seen = {}
    monkeypatch.setattr(C, "write_cards", lambda t, g, out_dir: {"cards": {"X": {}}, "errors": {}, "meta": {}})
    monkeypatch.setattr(V, "cards_page", lambda doc, plan, fc, verdicts=None: seen.setdefault("plan", plan) and "page")
    monkeypatch.setattr(V, "card_html", lambda *a: "card")
    assert build_card_html("X", tmp_path) == "card"
    assert seen["plan"] == {"amount": 2000}


def test_card_search_keeps_the_verdict_tags(tmp_path, monkeypatch):
    import json
    import nordic_desk.cards as C
    import nordic_desk.views.cards as V
    from nordic_desk.server import build_card_html
    rows = {"MSFT": {"verdict": "Wait", "cls": "wait", "line": "x", "group": "held"}}
    (tmp_path / "analysis_index.json").write_text(json.dumps({"rows": rows}), encoding="utf-8")
    seen = {}
    monkeypatch.setattr(C, "write_cards", lambda t, g, out_dir: {"cards": {"X": {}}, "errors": {}, "meta": {}})
    monkeypatch.setattr(V, "cards_page", lambda doc, plan, fc, verdicts=None: seen.setdefault("v", verdicts) and "page")
    monkeypatch.setattr(V, "card_html", lambda *a: "card")
    build_card_html("X", tmp_path)
    assert seen["v"] == rows


UNI = [{"symbol": "XLP", "name": "Consumer Staples Select Sector SPDR Fund", "etf": True, "exchange": "NYSE Arca"},
       {"symbol": "AAPL", "name": "Apple Inc.", "etf": False, "exchange": "Nasdaq"}]


def app2(**kw):
    return server.Api(universe=lambda: UNI, stock_builder=lambda t: {"ticker": t, "name": "N", "hist": {"d": [], "v": [], "spy": []}}, **kw)


def test_universe_search_kinds_and_empty():
    status, ctype, body = app2().handle("/api/universe", {"q": ["staples"], "kind": ["etf"]})
    assert status == 200 and [r["symbol"] for r in json.loads(body)] == ["XLP"]
    assert json.loads(app2().handle("/api/universe", {"q": ["apple"], "kind": ["etf"]})[2]) == []
    assert app2().handle("/api/universe", {"q": [" "]})[0] == 400
    assert app2().handle("/api/universe", {"q": ["a"], "kind": ["../x"]})[0] == 400


def test_universe_missing_list_says_how_to_make_it():
    status, _, body = server.Api(universe=lambda: []).handle("/api/universe", {"q": ["apple"]})
    assert status == 503 and "nordic-desk universe" in json.loads(body)["error"]


def test_stock_json_and_errors():
    status, ctype, body = app2().handle("/api/stock", {"t": ["xlp"]})
    assert status == 200 and json.loads(body)["ticker"] == "XLP"
    assert app2().handle("/api/stock", {"t": ["../etc"]})[0] == 400

    def boom(t):
        raise ValueError("no data")
    st, _, b = server.Api(stock_builder=boom).handle("/api/stock", {"t": ["nok"]})
    assert st == 502 and "NOK" in json.loads(b)["error"]


def test_analysis_route_builds_a_page():
    api = server.Api(analysis_builder=lambda t: f"{t}.html")
    status, _, body = api.handle("/api/analysis", {"t": ["cost"]})
    assert status == 200 and json.loads(body) == {"href": "COST.html"}
    assert api.handle("/api/analysis", {"t": ["a/b"]})[0] == 400


def test_allocation_route_parses_the_basket():
    seen = []
    api = server.Api(allocation_builder=lambda basket: seen.append(basket) or {"available": True, "basket": basket})
    status, _, body = api.handle("/api/allocation", {"basket": ["ccc:500,bbb:700"]})
    assert status == 200 and json.loads(body)["basket"] == {"CCC": 500, "BBB": 700}
    api.handle("/api/allocation", {})
    assert seen[-1] == {}  # an empty basket clears it


def test_allocation_route_rejects_bad_input():
    api = server.Api(allocation_builder=lambda b: {"available": True})
    assert api.handle("/api/allocation", {"basket": ["<x>:5"]})[0] == 400
    assert api.handle("/api/allocation", {"basket": ["AAA:-5"]})[0] == 400
    assert api.handle("/api/allocation", {"basket": ["AAA:99999999"]})[0] == 400

    def boom(b):
        raise RuntimeError("no desk.json")
    st, _, b = server.Api(allocation_builder=boom).handle("/api/allocation", {})
    assert st == 502 and "no desk.json" in json.loads(b)["error"]


def test_allocation_amount_with_unicode_digit_is_bad_request():
    api = server.Api(allocation_builder=lambda b: {"available": True})
    assert api.handle("/api/allocation", {"basket": ["AAA:²"]})[0] == 400


# --- import routes (POST) ---
import base64  # noqa: E402

from nordic_desk.importapi import ImportService  # noqa: E402

_HOLD = "Nimi;Määrä;Markkina-arvo (EUR)\nExample Corp A;12;3 400,50\n"


def post_app(tmp_path):
    return server.Api(import_service=ImportService(root=tmp_path, universe=lambda: []))


def _body(profile="demo", data=_HOLD.encode()):
    return {"profile": profile, "files": [{"name": "h.csv", "data": base64.b64encode(data).decode()}]}


def test_import_preview_over_post(tmp_path):
    status, _, body = post_app(tmp_path).handle_post("/api/import", _body())
    assert status == 200 and json.loads(body)["tiles"]["positions"] == 1


def test_import_bad_file_is_400_with_message(tmp_path):
    status, _, body = post_app(tmp_path).handle_post("/api/import", _body(data=b"foo;bar\n1;2\n"))
    assert status == 400 and "not recognised" in json.loads(body)["error"]


def test_import_unsafe_profile_is_400(tmp_path):
    assert post_app(tmp_path).handle_post("/api/import", _body(profile="../x"))[0] == 400


def test_import_confirm_roundtrip(tmp_path):
    a = post_app(tmp_path)
    a.handle_post("/api/import", _body())
    status, _, body = a.handle_post("/api/import/confirm", {"profile": "demo", "choices": {"Example Corp A": "EXA"}})
    assert status == 200 and (tmp_path / "profiles/demo/holdings.local.toml").exists()


def test_post_unknown_route_and_bad_json_shape(tmp_path):
    a = post_app(tmp_path)
    assert a.handle_post("/api/nope", {})[0] == 404
    assert a.handle_post("/api/import", {"files": "x"})[0] == 400
