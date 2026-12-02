"""A second price source, to check Yahoo's latest close against.

Alpha Vantage GLOBAL_QUOTE, US tickers only, read with the owner's own key from ALPHAVANTAGE_API_KEY. Only the ticker and
the key go out. The free key allows 25 requests a day, so an answer is cached for the day and any failure (no key, rate
limit, network, odd reply) returns None: the page then says the price was not cross-checked, it never fails.
Cached in data/crosscheck/ (git-ignored).
"""
from __future__ import annotations

import json
import os
import time
from datetime import date
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path("data/crosscheck")
LIMIT = 24  # tickers asked per site build (cached answers count too); the free key allows 25 requests a day
URL = "https://www.alphavantage.co/query"
SOURCE = "Alpha Vantage GLOBAL_QUOTE"


GAP = 1.1       # seconds between live calls: the free key allows one request per second
_last = [0.0]


def _http_get(url: str, timeout: int = 10) -> str:
    wait = _last[0] + GAP - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.monotonic()
    with urlopen(Request(url, headers={"User-Agent": "nordic-desk"}), timeout=timeout) as r:  # noqa: S310 (fixed https host)
        return r.read().decode("utf-8")


def quote(ticker: str, key: str | None = None, get=_http_get, root: Path = ROOT, today: str | None = None) -> dict | None:
    """{price, date, source} for a US ticker, or None when there is nothing trustworthy to compare with."""
    key = key if key is not None else os.environ.get("ALPHAVANTAGE_API_KEY")
    if not key or "." in ticker or not ticker.replace("-", "").isalnum():
        return None
    today = today or date.today().isoformat()
    cache = Path(root) / f"{ticker}.json"
    try:
        if cache.exists():
            c = json.loads(cache.read_text(encoding="utf-8"))
            if c.get("fetched") == today:
                return c["quote"]
        body = json.loads(get(f"{URL}?{urlencode({'function': 'GLOBAL_QUOTE', 'symbol': ticker, 'apikey': key})}"))
        q = body.get("Global Quote") or {}
        price = float(q["05. price"])
        out = {"price": price, "date": q["07. latest trading day"], "source": SOURCE}
        if not price > 0:
            return None
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"fetched": today, "quote": out}), encoding="utf-8")
        return out
    except (OSError, ValueError, KeyError, TypeError):
        return None
