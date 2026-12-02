"""Match holdings names to tickers: suggestions from the symbol lists, choices saved per profile.

Only names and tickers are used here; amounts never reach this module's lookups.
"""
from __future__ import annotations

import re
import tomllib
from dataclasses import replace
from pathlib import Path

from .config import Holdings
from .universe import search

SAFE_TICKER = re.compile(r"^[A-Za-z0-9^][A-Za-z0-9.=^-]{0,19}$")
NOISE = re.compile(r"\b(ucits|etf|acc|dist|eur|usd|class|series|a|b|c)\b", re.I)


def suggest(name: str, universe: list[dict], limit: int = 5) -> list[dict]:
    q = " ".join(NOISE.sub(" ", name).split())
    return search(universe, q, limit=limit) if q else []


def _quote(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def save_choice(path: str | Path, name: str, ticker: str, currency: str | None = None, tech: bool = False) -> None:
    if not SAFE_TICKER.match(ticker):
        raise ValueError(f"unsafe ticker: {ticker!r}")
    path = Path(path)
    data = tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    cur = currency or ("EUR" if ticker.upper().endswith((".DE", ".HE", ".PA", ".AS", "-EUR")) else "USD")
    data[name] = {"ticker": ticker, "currency": cur, "tech": tech, "note": ""}
    lines = ["# Written by the import page. Private: git-ignored, never commit.", ""]
    for n, v in data.items():
        lines += [f"[{_quote(n)}]", f"ticker = {_quote(v['ticker'])}", f"currency = {_quote(v['currency'])}",
                  f"tech = {'true' if v.get('tech') else 'false'}", f"note = {_quote(v.get('note', ''))}", ""]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def apply_choices(h: Holdings, choices: dict[str, str]) -> Holdings:
    return replace(h, positions=[replace(p, ticker=choices.get(p.name, p.ticker)) for p in h.positions])
