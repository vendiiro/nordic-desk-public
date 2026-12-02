"""Short display names: Yahoo's long names without legal forms and fund-share noise, so they fit a table cell.

The full name stays where there is room (a stock's own page, the hover title). Own short names go in
config/names.toml under [names], e.g. `TSM = "TSMC"`; they win over the rules.
"""
from __future__ import annotations

import re
import tomllib
from functools import lru_cache
from pathlib import Path

PATH = Path("config/names.toml")

_LEGAL = re.compile(
    r"(,?\s+(Inc\.?|Incorporated|Corporation|Corp\.?|Company|Co\.|Limited|Ltd\.?|plc|PLC|Oyj|Abp|AB \(publ\)|AB|ASA|"
    r"A/S|N\.V\.|S\.A\.|SE|AG|Holdings?))+$")
_FUND = re.compile(r"\bUCITS\b|\bETF\b|\bFund\b")
_FUND_NOISE = [
    (re.compile(r"\s+Sector(?=\s+UCITS)"), ""),
    (re.compile(r"\s*\((Acc|Dist|Inc)\)"), ""),
    (re.compile(r"\s+(UCITS\s+ETF|ETF|Fund)\b"), ""),
    (re.compile(r"\s+(USD|EUR|GBP|CHF|SEK|NOK|DKK)\b"), ""),
    (re.compile(r"\s+(Acc|Dist|1C|II|III)\b"), ""),
    (re.compile(r"\bInformation Technology\b"), "IT"),
    (re.compile(r"\bEmerging Markets\b"), "EM"),
]


@lru_cache(maxsize=1)
def overrides() -> dict[str, str]:
    try:
        with open(PATH, "rb") as f:
            return {str(k): str(v) for k, v in tomllib.load(f).get("names", {}).items()}
    except FileNotFoundError:
        return {}


def short_name(name: str | None, ticker: str | None = None) -> str | None:
    """A shorter name for tables and cards; never empty when the name was not."""
    if ticker and ticker in overrides():
        return overrides()[ticker]
    if not name:
        return name
    n = name.strip()
    if _FUND.search(n):
        for rx, to in _FUND_NOISE:
            n = rx.sub(to, n)
    else:
        n = re.sub(r"^The\s+", "", n)
        n = _LEGAL.sub("", n)
    n = re.sub(r"\s+", " ", n).strip(" ,")
    return n or name
