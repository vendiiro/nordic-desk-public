"""Local server for the site: static pages from out/site plus a small JSON/HTML API for search.

Bound to 127.0.0.1 only: the pages hold real holdings and must not be reachable from the network.
Routes: /api/search?q=, /api/discover?list=, /api/card?t= (builds the card, stores it in out/cards.json,
re-renders cards.html and returns the card's HTML).
"""
from __future__ import annotations

import base64
import hmac
import json
import re
import secrets
import socket
import threading
from http.cookies import SimpleCookie
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import universe as universe_mod
from .candidates import ALLOWED_EXCHANGES, ALLOWED_TYPES, search, yf_search
from .importapi import MAX_BYTES, ImportService, UploadError

HOST, PORT = "127.0.0.1", 8765
DISCOVER = {
    "undervalued_large_caps": "Undervalued large companies",
    "undervalued_growth_stocks": "Undervalued growth stocks",
    "growth_technology_stocks": "Growth technology stocks",
    "portfolio_anchors": "Portfolio anchors",
    "top_etfs_us": "Top US ETFs",
    "technology_etfs": "Technology ETFs",
    "most_actives": "Most traded today",
}
POST_LIMIT = 4 * MAX_BYTES  # base64 of a few files at the per-file limit
TICKER = re.compile(r"^[A-Z0-9.^=-]{1,15}$")
_CARD_LOCK = threading.Lock()  # write_cards reads, changes and writes cards.json
_ALLOC_LOCK = threading.Lock()  # one allocation rebuild at a time: it writes the edits file and the page
_STOCK_LOCK = threading.Lock()  # one searched stock at a time; its own lock so slow Yahoo calls never block card building


def allowed(host: str, path: str, headers, port: int, lan: dict | None = None, query_key: str | None = None) -> bool:
    """Only this machine's own address (blocks DNS rebinding); API calls only from our own page script.
    In LAN mode the machine's LAN address is allowed too, but every request must carry the key (link or cookie)."""
    local = host in (f"127.0.0.1:{port}", f"localhost:{port}")
    if lan:
        cookie = SimpleCookie(headers.get("Cookie", "")).get("desk_key")
        given = query_key or (cookie.value if cookie else "")
        if host not in (f"127.0.0.1:{port}", f"localhost:{port}", f"{lan['host']}:{port}"):
            return False
        if not hmac.compare_digest(given.encode(), lan["key"].encode()):
            return False
    elif not local:
        return False
    return not path.startswith("/api/") or headers.get("X-Desk") == "1"


def lan_ip() -> str:
    """This machine's address on the local network (no packet is sent)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def yf_screen(name: str) -> dict:
    import yfinance as yf

    return yf.screen(name, count=25)


def build_card_html(ticker: str, out_dir: Path = Path("out")) -> str:
    from .cards import write_cards
    from .views.cards import card_html, cards_page

    doc = write_cards([ticker], "searched", out_dir=out_dir)
    site = out_dir / "site"
    site.mkdir(parents=True, exist_ok=True)
    fc_file = out_dir / "forecasts.json"
    fc = json.loads(fc_file.read_text(encoding="utf-8")) if fc_file.exists() else None  # keep realistic and expected columns
    plan_file = out_dir / "plan.json"
    plan = json.loads(plan_file.read_text(encoding="utf-8")) if plan_file.exists() else None
    idx = out_dir / "analysis_index.json"  # keep the verdict and held tags that site put on the rows
    verdicts = json.loads(idx.read_text(encoding="utf-8")).get("rows") if idx.exists() else None
    (site / "cards.html").write_text(cards_page(doc, plan, fc, verdicts=verdicts), encoding="utf-8")
    if ticker not in doc["cards"]:
        raise ValueError(doc["errors"].get(ticker, "no data"))
    return card_html(doc["cards"][ticker], doc["meta"].get("default_amount"), fc)


def _base(out_dir: Path = Path("out")) -> dict | None:
    f = out_dir / "forecasts.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def build_stock(ticker: str) -> dict:
    from . import fundamentals, ohlc, prices
    from .forecasts import stock_payload

    return stock_payload(ticker, prices.ROOT, ohlc.ROOT, fundamentals.ROOT, base=_base())


def build_analysis(ticker: str, out_dir: Path = Path("out")) -> str:
    """Fetch one stock (same caches as /api/stock) and write its analysis page; the desk's own pages are listed in its picker."""
    from .analysis import subjects, write_one
    from .config import load_watchlist

    data = build_stock(ticker)
    cards = out_dir / "cards.json"
    picker = subjects("config/holdings.local.toml", "config/instruments.toml", load_watchlist(),
                      json.loads(cards.read_text(encoding="utf-8")) if cards.exists() else None)
    return write_one(ticker, out_dir, picker, forecasts={"expected": {ticker: data["fc"]["expected"]}}, name=data["name"])


def build_allocation_page(basket: dict, out_dir: Path = Path("out")) -> dict:
    """The Allocation page's basket: save it, recompute from the desk's own outputs and rewrite the page."""
    from .allocation import EDITS_PATH, save_basket, write_allocation
    from .cards import load_card_amounts
    from .views.allocation import allocation_page

    read = lambda n: json.loads((out_dir / n).read_text(encoding="utf-8")) if (out_dir / n).exists() else None  # noqa: E731
    desk, fc = read("desk.json"), read("forecasts.json")
    if desk is None or fc is None:
        raise RuntimeError("no desk.json or forecasts.json yet: run nordic-desk build and site first")
    d = write_allocation(out_dir, desk, fc, read("cards.json"), basket=basket, fetch_added=build_stock)
    save_basket(basket, EDITS_PATH)  # only once it recomputed, so a failed change is not kept
    default = load_card_amounts()[1] if Path("config/target.toml").exists() else 2000
    site = out_dir / "site"
    if site.exists():
        (site / "allocation.html").write_text(allocation_page(d, default), encoding="utf-8")
    return d


class Api:
    def __init__(self, search_fetch=yf_search, screen_fetch=yf_screen, card_builder=build_card_html, universe=None, stock_builder=None,
                 analysis_builder=None, allocation_builder=None, import_service=None):
        self.search_fetch, self.screen_fetch, self.card_builder = search_fetch, screen_fetch, card_builder
        self.universe, self.stock_builder = universe or universe_mod.load, stock_builder or build_stock
        self.analysis_builder = analysis_builder or build_analysis
        self.allocation_builder = allocation_builder or build_allocation_page
        self.import_service = import_service or ImportService()

    def handle_post(self, route: str, body: dict) -> tuple[int, str, str]:
        js = lambda obj, code=200: (code, "application/json; charset=utf-8", json.dumps(obj, ensure_ascii=False))
        try:
            if route == "/api/import":
                files = [(str(f["name"]), base64.b64decode(f["data"], validate=True)) for f in body["files"]]
                if not files:
                    raise UploadError("Add at least one file.")
                return js(self.import_service.preview(str(body.get("profile", "")), files))
            if route == "/api/import/confirm":
                self.import_service.confirm(str(body.get("profile", "")), dict(body.get("choices") or {}))
                return js({"ok": True})
        except (UploadError, ValueError, KeyError, TypeError) as e:
            return js({"error": str(e) or "bad request"}, 400)
        return js({"error": "not found"}, 404)

    def handle(self, route: str, query: dict) -> tuple[int, str, str]:
        arg = lambda k: (query.get(k) or [""])[0].strip()
        js = lambda obj, code=200: (code, "application/json; charset=utf-8", json.dumps(obj, ensure_ascii=False))
        if route == "/api/search":
            if not arg("q"):
                return js({"error": "type a name or a ticker"}, 400)
            return js(search(arg("q"), fetch=self.search_fetch))
        if route == "/api/universe":
            kind = arg("kind") or "all"
            if not arg("q") or kind not in ("all", "stock", "etf"):
                return js({"error": "type a name or a ticker"}, 400)
            items = self.universe()
            if not items:
                return js({"error": "no US symbol list yet: run `nordic-desk universe` once"}, 503)
            return js(universe_mod.search(items, arg("q"), kind))
        if route == "/api/stock":
            t = arg("t").upper()
            if not TICKER.match(t):
                return js({"error": "not a ticker"}, 400)
            try:
                with _STOCK_LOCK:
                    return js(self.stock_builder(t))
            except Exception as e:
                return js({"error": f"{t}: {e}"}, 502)
        if route == "/api/analysis":
            t = arg("t").upper()
            if not TICKER.match(t):
                return js({"error": "not a ticker"}, 400)
            try:
                with _STOCK_LOCK:
                    return js({"href": self.analysis_builder(t)})
            except Exception as e:
                return js({"error": f"{t}: {e}"}, 502)
        if route == "/api/allocation":
            from .allocation import parse_basket
            try:
                basket = parse_basket(query)
            except ValueError as e:
                return js({"error": str(e)}, 400)
            try:
                with _ALLOC_LOCK:
                    return js(self.allocation_builder(basket))
            except Exception as e:
                return js({"error": str(e)}, 502)
        if route == "/api/discover":
            name = arg("list")
            if name not in DISCOVER:
                return js({"error": "unknown list"}, 400)
            rows = [{"symbol": q["symbol"], "name": q.get("shortName") or q.get("longName") or q["symbol"],
                     "exchange": q.get("exchange"), "type": q.get("quoteType"), "rating": q.get("averageAnalystRating"),
                     "change": q.get("regularMarketChangePercent")}
                    for q in self.screen_fetch(name).get("quotes", [])
                    if q.get("exchange") in ALLOWED_EXCHANGES and q.get("quoteType") in ALLOWED_TYPES]
            return js(rows)
        if route == "/api/card":
            t = arg("t").upper()
            if not TICKER.match(t):
                return js({"error": "not a ticker"}, 400)
            try:
                with _CARD_LOCK:
                    html = self.card_builder(t)
                return 200, "text/html; charset=utf-8", html
            except Exception as e:
                return js({"error": f"{t}: {e}"}, 502)
        return js({"error": "not found"}, 404)


class Handler(SimpleHTTPRequestHandler):
    api = Api()
    lan: dict | None = None
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".webmanifest": "application/manifest+json"}

    def end_headers(self):
        if getattr(self, "_set_key", False):
            self.send_header("Set-Cookie", f"desk_key={self.lan['key']}; HttpOnly; SameSite=Strict; Path=/")
        super().end_headers()

    def list_directory(self, path):
        self.send_error(404, "Not found")
        return None

    def do_POST(self):
        u = urlparse(self.path)
        if not allowed(self.headers.get("Host", ""), u.path, self.headers, self.server.server_address[1], self.lan, None):
            self.send_error(403, "Forbidden")
            return
        size = int(self.headers.get("Content-Length") or 0)
        if not u.path.startswith("/api/import") or size > POST_LIMIT:
            self.send_error(413 if size > POST_LIMIT else 404)
            return
        try:
            body = json.loads(self.rfile.read(size) or b"{}")
        except ValueError:
            body = {}
        code, ctype, out = self.api.handle_post(u.path, body if isinstance(body, dict) else {})
        data = out.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urlparse(self.path)
        qk = (parse_qs(u.query).get("k") or [None])[0]
        if not allowed(self.headers.get("Host", ""), u.path, self.headers, self.server.server_address[1], self.lan, qk):
            self.send_error(403, "Forbidden")
            return
        self._set_key = bool(self.lan and qk)  # the key from the link becomes a cookie for the other pages
        if not u.path.startswith("/api/"):
            return super().do_GET()
        code, ctype, body = self.api.handle(u.path, parse_qs(u.query))
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class ExclusiveServer(ThreadingHTTPServer):
    allow_reuse_address = False  # on Windows reuse lets two servers share a port and steal requests


def make_server(site_dir: Path, port: int = PORT, tries: int = 10, lan: dict | None = None) -> ThreadingHTTPServer:
    """Bind to the first free port from `port` on, never sharing a port with another program."""
    handler = type("LanHandler", (Handler,), {"lan": lan}) if lan else Handler
    for p in range(port, port + tries):
        try:
            return ExclusiveServer(("0.0.0.0" if lan else HOST, p), partial(handler, directory=str(site_dir)))
        except OSError:
            continue
    raise OSError(f"no free port between {port} and {port + tries - 1}")


def serve(site_dir: Path = Path("out/site"), port: int = PORT, lan: bool = False) -> None:
    cfg = {"host": lan_ip(), "key": secrets.token_urlsafe(16)} if lan else None
    httpd = make_server(site_dir, port, lan=cfg)
    p = httpd.server_address[1]
    print(f"Serving http://{HOST}:{p}/index.html  (Ctrl+C to stop)", flush=True)
    if cfg:
        print(f"Phone on the same Wi-Fi: http://{cfg['host']}:{p}/index.html?k={cfg['key']}", flush=True)
        print("The key changes on every start. Anyone with the link on your network can see the pages.", flush=True)
    httpd.serve_forever()
