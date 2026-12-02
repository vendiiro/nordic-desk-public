"""US stock and ETF symbol list from the Nasdaq Trader symbol directory, searched offline.

Two public text files (nasdaqlisted.txt, otherlisted.txt) list every US-listed symbol with its name and an ETF flag.
No key, nothing sent out. The list only says what exists: prices and facts for a picked symbol come from Yahoo on demand.
Stored in data/universe/us.json; `nordic-desk universe` refreshes it. A bad download never replaces the stored list.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.request
from pathlib import Path
from typing import Callable

URLS = ("https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt", "https://www.nasdaqtrader.com/dynamic/SymDir/otherlisted.txt")
PATH = Path("data/universe/us.json")
EXCHANGES = {"A": "NYSE American", "N": "NYSE", "P": "NYSE Arca", "Z": "Cboe BZX", "V": "IEX"}
OK_SYMBOL = re.compile(r"^[A-Z]{1,5}(-[A-Z])?$")  # plain tickers and share classes; preferreds, warrants, units and rights are spelled differently on Yahoo
MIN_ITEMS = 1000  # the real list has about 11 000; far fewer means the download is not what we expect


class UniverseError(RuntimeError):
    pass


def _rows(text: str):
    lines = [x for x in text.splitlines() if x.strip()]
    if not lines or "|" not in lines[0]:
        return []
    head = lines[0].split("|")
    return [dict(zip(head, x.split("|"))) for x in lines[1:] if not x.startswith("File Creation Time")]


def parse(nasdaq: str, other: str) -> list[dict]:
    out = []
    for r in _rows(nasdaq):
        if r.get("Test Issue") == "N" and r.get("Symbol"):
            out.append({"symbol": r["Symbol"], "name": r.get("Security Name", ""), "etf": r.get("ETF") == "Y", "exchange": "Nasdaq"})
    for r in _rows(other):
        if r.get("Test Issue") == "N" and r.get("ACT Symbol"):
            sym = (r.get("NASDAQ Symbol") or r["ACT Symbol"]).replace(".", "-")  # BRK.B is BRK-B on Yahoo
            out.append({"symbol": sym, "name": r.get("Security Name", ""), "etf": r.get("ETF") == "Y", "exchange": EXCHANGES.get(r.get("Exchange"), r.get("Exchange", ""))})
    return [i for i in out if OK_SYMBOL.match(i["symbol"])]


def _get(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "nordic-desk"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def update(path: Path = PATH, fetch: Callable[[str], str] = _get, min_items: int = MIN_ITEMS) -> int:
    items = parse(*[fetch(u) for u in URLS])
    if len(items) < min_items:
        raise UniverseError(f"the symbol files looked wrong ({len(items)} symbols); kept the stored list")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"fetched": time.strftime("%Y-%m-%d"), "items": items}, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)  # a crash or a reader mid-write never sees half a file
    return len(items)


def load(path: Path = PATH) -> list[dict]:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))["items"]
    except (OSError, ValueError, KeyError):
        return []


def search(items: list[dict], q: str, kind: str = "all", limit: int = 20) -> list[dict]:
    """Exact ticker first, then ticker prefix, then name words; kind is all, stock or etf."""
    q = q.strip().lower()
    if not q:
        return []
    scored = []
    for i in items:
        if kind == "etf" and not i["etf"] or kind == "stock" and i["etf"]:
            continue
        sym, name = i["symbol"].lower(), i["name"].lower()
        if sym == q:
            rank = 0
        elif sym.startswith(q):
            rank = 1
        elif name.startswith(q):
            rank = 2
        elif all(w in name for w in q.split()):
            rank = 3
        else:
            continue
        scored.append((rank, len(sym), sym, i))
    return [x[3] for x in sorted(scored, key=lambda x: x[:3])[:limit]]
