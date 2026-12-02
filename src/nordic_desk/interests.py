"""The owner's watchlist interests from config/interests.local.toml (git-ignored): themes with a weight, regions, exclusions, risk limits.

Preferences only; no holdings values. A missing file gives the defaults, so the weekly run never stops on it.
"""
from __future__ import annotations

import tomllib
from pathlib import Path

PATH = Path("config/interests.local.toml")
RISK = {"max_vol": 0.6, "tech_max": 0.5, "max_corr": 0.9}


def load_interests(path=PATH) -> dict:
    p = Path(path)
    raw = tomllib.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    themes = {}
    for name, w in (raw.get("themes") or {}).items():
        if isinstance(w, bool) or not isinstance(w, int) or not 1 <= w <= 3:
            raise ValueError(f"theme {name}: weight must be 1, 2 or 3")
        themes[name] = w
    return {"themes": themes, "regions": list(raw.get("regions") or []),
            "exclude": [str(t).upper() for t in raw.get("exclude") or []], "risk": {**RISK, **(raw.get("risk") or {})}}
