"""Weekly watchlists: candidates scored for expected return per unit of portfolio risk, inside the owner's limits.

Fixed rules, point in time (nothing after `end` is used). Research aid, not investment advice.
Design: docs/superpowers/specs/2026-11-27-weekly-watchlists-design.md.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pandas as pd

from . import risk

CORR_PENALTY = 0.5  # a stock fully correlated with the rest of the portfolio keeps half its score
NEUTRAL_WEIGHT = 1


def score_candidates(panel: pd.DataFrame, values: dict[str, float], cash: float, tech: set[str], cands: dict[str, dict],
                     interests: dict, step: float = 500, end: str | None = None, market: str = "SPY") -> list[dict]:
    """One row per candidate: own volatility, correlation to the portfolio, change in portfolio volatility from adding `step`,
    score and plain reasons, or `dropped` with the reason it breaks a limit. Candidate columns must be in `panel` (euro closes)."""
    if end is not None:
        panel = panel.loc[:pd.Timestamp(end)]
    lim = interests["risk"]
    base = risk.portfolio_stats(panel, values, cash, tech, market)
    rows = []
    for t, c in cands.items():
        row = {"ticker": t, "theme": c.get("theme"), "region": c.get("region"), "expected": c.get("expected"), "score": None, "dropped": None,
               "vol": None, "corr": None, "down": None, "added_vol": None, "over_cap": False, "reasons": []}
        rows.append(row)
        if t in interests["exclude"]:
            row["dropped"] = "on your exclude list"
            continue
        if interests["regions"] and c.get("region") not in interests["regions"]:
            row["dropped"] = f"region {c.get('region')} not in your interests"
            continue
        av = risk.asset_view(panel, t, base)
        row.update(vol=av["vol"], corr=av["corr"], down=av["down"])
        sc = risk.add_scenario(panel, values, cash, tech | ({t} if c.get("tech") else set()), t, step)
        row["added_vol"] = sc["vol"] - base.vol
        if av["vol"] > lim["max_vol"]:
            row["dropped"] = f"volatility {av['vol']:.1%} over your {lim['max_vol']:.0%} limit"
        elif av["corr"] is not None and av["corr"] > lim["max_corr"]:
            row["dropped"] = f"correlation {av['corr']:.2f} over your {lim['max_corr']:.2f} limit"
        elif c.get("tech") and sc["tech"] > lim["tech_max"]:
            row["dropped"] = f"technology share {sc['tech']:.0%} over your cap {lim['tech_max']:.0%}"
            row["over_cap"] = True  # still scored: the "over your cap" list shows these for comparison, never as new money
        if (row["dropped"] and not row["over_cap"]) or c.get("expected") is None or av["vol"] <= 0:
            continue
        w = interests["themes"].get(c.get("theme"), NEUTRAL_WEIGHT)
        corr = max(av["corr"] or 0.0, 0.0)
        row["score"] = w * (c["expected"] / av["vol"]) * (1 - CORR_PENALTY * corr)
        row["reasons"] = [f"theme: {c.get('theme')} (weight {w})", f"expected 12 m {c['expected']:+.0%}",
                          f"portfolio volatility {row['added_vol'] * 100:+.1f} pp if you add {step:.0f} EUR",
                          f"correlation to your portfolio {av['corr']:.2f}" if av["corr"] is not None else "no portfolio to correlate with"]
        if row["over_cap"]:
            row["reasons"].append(f"would take it to {row['dropped']}")
    return rows


def apply_recipe(rows: list[dict], recipe: dict) -> list[dict]:
    """Filter and sort scored rows by a recipe {sort, order, max_corr, n, over_cap}. Dropped rows never appear, except that the
    over_cap recipe shows exactly the stocks dropped for breaking the technology cap (for comparison, not as new money)."""
    key = recipe.get("sort", "score")
    if recipe.get("over_cap"):
        out = [r for r in rows if r.get("over_cap") and r.get("score") is not None]
    else:
        out = [r for r in rows if not r.get("dropped") and r.get("score") is not None]
    for f in ("region", "theme"):
        if recipe.get(f) is not None:
            out = [r for r in out if r.get(f) == recipe[f]]
    if recipe.get("max_corr") is not None:
        out = [r for r in out if r.get("corr") is None or r["corr"] <= recipe["max_corr"]]
    have = [r for r in out if r.get(key) is not None]
    have.sort(key=lambda r: r[key], reverse=recipe.get("order", "desc") == "desc")
    return have[:recipe.get("n", 5)]


def stable_pick(prev: list[str], ranked: list[str], n: int, slack: int = 5) -> list[str]:
    """Keep last week's names while they are still within the top n+slack, refill from the top; ordered by rank."""
    kept = [t for t in ranked[:n + slack] if t in prev][:n]
    for t in ranked:
        if len(kept) >= n:
            break
        if t not in kept:
            kept.append(t)
    return sorted(kept, key=ranked.index)


def week_key(day: str) -> str:
    y, w, _ = dt.date.fromisoformat(day).isocalendar()
    return f"{y}-W{w:02d}"


def write_snapshot(root, key: str, doc: dict) -> Path:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    p = root / f"{key}.json"
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    return p


def load_latest(root) -> dict | None:
    files = sorted(Path(root).glob("*.json")) if Path(root).is_dir() else []
    return json.loads(files[-1].read_text(encoding="utf-8")) if files else None


def theme_tickers(path="config/themes.toml") -> list[str]:
    """Every ticker in the theme pools, for `nordic-desk update`. Empty when the file is missing."""
    import tomllib
    p = Path(path)
    if not p.exists():
        return []
    return [t for spec in tomllib.loads(p.read_text(encoding="utf-8")).values() for t in spec["tickers"]]


def rotate_theme(themes: dict[str, int], month: str) -> str | None:
    """The theme of the month: the owner's themes, most wanted first, one per calendar month in turn."""
    names = sorted(themes, key=lambda n: (-themes[n], n))
    if not names:
        return None
    y, m = int(month[:4]), int(month[5:7])
    return names[(y * 12 + m - 1) % len(names)]


def due(cadence: str, built: str | None, today: str) -> bool:
    """Weekly lists are rebuilt every run; a monthly list once per calendar month."""
    return cadence != "monthly" or built is None or built[:7] != today[:7]


EUR_SUFFIX = (".HE", ".DE", ".PA", ".AS", ".MI", ".MC", ".BR", ".LS", ".VI", ".IR")
NORDIC_SUFFIX = (".HE", ".ST", ".CO", ".OL")


def region_of(ticker: str) -> str:
    if "." not in ticker:
        return "US"
    return "Nordic" if ticker.endswith(NORDIC_SUFFIX) else "Europe"


def currency_of(ticker: str) -> str | None:
    """USD for plain US tickers, EUR for euro-area suffixes; anything else is not compared (as on the Forecasts page)."""
    if "." not in ticker:
        return "USD"
    return "EUR" if ticker.endswith(EUR_SUFFIX) else None


DEFAULT_EXPECTED = 0.07  # the Goal page's stated drift, used only when no forecast or anchor exists
MIN_DAYS = 254


def _expected(t: str, fc: dict) -> tuple[float | None, str]:
    e = (fc.get("expected") or {}).get(t)
    if e and e.get("combined") is not None:
        return e["combined"], "forecast"
    rate = (fc.get("anchor") or {}).get("rate")
    return (rate, "anchor") if rate is not None else (DEFAULT_EXPECTED, "default")


def run_watchlists(out_dir="out", data_dir="data", price_root=None, holdings_path: str = "config/holdings.local.toml",
                   interests_path=None, themes_path="config/themes.toml", recipes_path="config/watchlists.toml",
                   target_path: str = "config/target.toml", today: str | None = None, end: str | None = None) -> dict:
    """Score the theme pools against the portfolio, build each watchlist type and save the dated snapshot.
    Writes out/watchlists.json and data/watchlists/<ISO week>.json. Only tickers leave the machine; this step reads local files only."""
    import tomllib

    from . import prices
    from .build import market_close
    from .config import load_holdings, load_instruments, load_tech
    from .interests import PATH as INTERESTS
    from .interests import load_interests
    from .panel import eur_panel

    out_dir, data_dir = Path(out_dir), Path(data_dir)
    price_root = Path(price_root or prices.ROOT)
    today = today or dt.date.today().isoformat()
    ints = load_interests(interests_path or INTERESTS)
    themes = tomllib.loads(Path(themes_path).read_text(encoding="utf-8"))
    recipes = tomllib.loads(Path(recipes_path).read_text(encoding="utf-8"))
    with open(target_path, "rb") as f:
        step = float(tomllib.load(f)["step"])
    end = end or market_close(price_root)
    load = lambda t: prices.load(t, root=price_root)
    cut = lambda s: s[s.index <= pd.Timestamp(end)]

    h = load_holdings(holdings_path)
    inst = load_instruments()
    cur = {i.ticker: i.currency for i in inst.values()}
    tech = {i.ticker for i in inst.values() if i.tech} | set(load_tech())
    values: dict[str, float] = {}
    for p in h.positions:
        if p.ticker:
            values[p.ticker] = values.get(p.ticker, 0.0) + p.value_eur
    cash = h.cash_eur + sum(p.value_eur for p in h.positions if not p.ticker)

    fc_path = out_dir / "forecasts.json"
    fc = json.loads(fc_path.read_text(encoding="utf-8")) if fc_path.exists() else {}
    cands, dropped = {}, []
    start = cut(load("SPY")).index[-(MIN_DAYS - 1)]  # the risk window opens here; a stock must have a price by then
    for theme, spec in themes.items():
        for t in spec["tickers"]:
            if t in values:
                continue  # already held: the pools are for new names
            if t in cands and ints["themes"].get(cands[t]["theme"], 1) >= ints["themes"].get(theme, 1):
                continue
            ccy = currency_of(t)
            if ccy is None:
                dropped.append({"ticker": t, "why": "currency not compared (only USD and EUR)"})
            elif len(cut(load(t))) < MIN_DAYS:
                dropped.append({"ticker": t, "why": "no price history yet (run `nordic-desk update`)"})
            elif cut(load(t)).index[0] > start:
                dropped.append({"ticker": t, "why": "less than a year of prices"})
            else:
                exp, src = _expected(t, fc)
                cands[t] = {"theme": theme, "tech": bool(spec.get("tech")), "region": region_of(t), "expected": exp, "expected_src": src, "ccy": ccy}
    tickers = list(dict.fromkeys(list(values) + list(cands) + ["SPY"]))
    ccy = {t: cur.get(t) or cands.get(t, {}).get("ccy") or "USD" for t in tickers} | {"SPY": "USD"}
    panel = eur_panel({t: cut(load(t)) for t in tickers}, ccy, cut(load("EURUSD=X")), end)
    tech |= {t for t, c in cands.items() if c["tech"]}
    rows = score_candidates(panel, values, cash, tech, cands, ints, step=step)
    for r in rows:
        r["expected_src"] = cands[r["ticker"]]["expected_src"]
        if r["dropped"]:
            dropped.append({"ticker": r["ticker"], "why": r["dropped"]})
    by = {r["ticker"]: r for r in rows}
    ranked_rows = [r for r in rows if r["score"] is not None]  # recipes decide whether over-cap rows count

    prev = load_latest(data_dir / "watchlists") or {}
    month = today[:7]
    lists = {}
    for key, rec in recipes.items():
        rec = dict(rec)
        old = (prev.get("lists") or {}).get(key)
        if old and not due(rec.get("cadence", "weekly"), old.get("built"), today):
            tick = [t for t in old["tickers"] if t in by and (not by[t]["dropped"] or (old.get("over_cap") and by[t]["over_cap"]))]
            lists[key] = {**old, "tickers": tick, "rows": [by[t] for t in tick]}
            continue
        if rec.get("rotate_theme"):
            rec["theme"] = rotate_theme(ints["themes"], month)
        n = rec.get("n", 5)
        ranked = [r["ticker"] for r in apply_recipe(ranked_rows, {**rec, "n": len(ranked_rows)})]
        pick = stable_pick((old or {}).get("tickers", []), ranked, n, rec.get("stay", 5))
        lists[key] = {"label": rec.get("label", key), "cadence": rec.get("cadence", "weekly"), "built": today, "theme": rec.get("theme"),
                      "over_cap": bool(rec.get("over_cap")), "tickers": pick, "rows": [by[t] for t in pick]}
    doc = {"week": week_key(today), "date": today, "close": end, "lists": lists, "dropped": dropped,
           "interests": {"themes": ints["themes"], "regions": ints["regions"], "risk": ints["risk"]},
           "note": "Research aid, not investment advice. Expected return: Forecasts page maths where the stock is on the desk, else the market anchor."}
    try:
        doc["record"] = _record(lists, today, end, panel, price_root, data_dir / "ledger" / "forecasts.jsonl", ccy)
    except Exception as e:  # noqa: BLE001  the lists matter more than their record
        doc["record"] = None
        print(f"watchlist record skipped: {e}")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "watchlists.json").write_text(json.dumps(doc, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    write_snapshot(data_dir / "watchlists", doc["week"], doc)
    return doc


def _record(lists: dict, today: str, end: str, panel: pd.DataFrame, price_root: Path, path: Path, ccy: dict) -> dict:
    """Write down this period's new picks, score the ones that have matured against SPY, and summarise the own record.
    Lists carried over from last period are not written again (the same pick would count twice)."""
    from . import ledger, prices
    from .eur import eur_closes

    new = [ledger.make_watch_row(end, r["ticker"], key, r.get("expected")) for key, v in lists.items() if v.get("built") == today for r in v["rows"]]
    ledger.record(path, new)
    eurusd = prices.load("EURUSD=X", root=price_root)
    spy_eur = eur_closes(prices.load("SPY", root=price_root), "USD", eurusd)

    def eur_close(t):
        return eur_closes(prices.load(t, root=price_root), ccy.get(t) or currency_of(t), eurusd)
    ledger.score_watch(path, eur_close, spy_eur)
    return ledger.watch_summary(ledger.read(path))
