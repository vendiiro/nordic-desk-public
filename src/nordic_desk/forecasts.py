"""Forecasts data for the site: scorecard, lump vs spread and realistic targets, from local caches only."""
from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from . import fundamentals, history, ledger, ohlc, prices, ratings
from .analysis import analysis_href
from .analysis_config import load as load_cfg
from .config import load_instruments
from .eur import asof, currency_of, eur_closes, quote_ok
from .expected import anchor, combine, signal_piece
from .lumpspread import lump_vs_spread, volsized
from .volsize import suggestion
from .scorecard import GOOD, LABELS, group_stats, samples, stock_reading, verdict_series
from .targets import STUDY, check, monthly_snapshots, per_ticker, rates, realistic

HORIZONS = (63, 126, 252)
SPREADS = (3, 6, 12)
WARNING = ("Stocks are the ones you hold or watch today; past winners are over-represented, "
           "so these numbers flatter the signals.")


def clean(x):
    """JSON-safe copy: non-finite floats become None, numpy scalars become Python ones."""
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        return float(x) if math.isfinite(x) else None
    return x


def weekly_history(c_eur: pd.Series, spy_eur: pd.Series, weeks: int = 262) -> dict | None:
    """Weekly euro closes of a stock and SPY on the same dates, at most five years (262 points = 261 weekly steps): the drawer's chart.
    Each point carries the real last trading day of its week, never a Friday that has not happened yet."""
    c = c_eur.dropna()
    if c.empty:
        return None
    last_day = c.index.to_series().resample("W-FRI").last().dropna()
    w = pd.Series(c.reindex(pd.DatetimeIndex(last_day.values)).values, index=pd.DatetimeIndex(last_day.values))
    sp = asof(spy_eur, w.index)
    ok = w.notna() & sp.notna()
    w, sp = w[ok].iloc[-weeks:], sp[ok].iloc[-weeks:]
    if len(w) < 2:
        return None
    return {"d": [i.strftime("%Y-%m-%d") for i in w.index], "v": [round(float(x), 4) for x in w.values],
            "spy": [round(float(x), 4) for x in sp.values]}


def history_facts(c_eur: pd.Series, h: dict) -> dict:
    """Numbers shown next to the drawer chart: return per range (stock and SPY, euros), distance from the 52-week high, volatility."""
    v, spy = h["v"], h["spy"]
    ret = {}
    for n in (52, 156, 261):
        if len(v) > n:
            ret[str(n)] = {"stock": v[-1] / v[-1 - n] - 1, "spy": spy[-1] / spy[-1 - n] - 1}
    ret["all"] = {"stock": v[-1] / v[0] - 1, "spy": spy[-1] / spy[0] - 1, "since": h["d"][0]}  # the whole history, for stocks younger than the range
    c = c_eur.dropna().iloc[-252:]
    return {"ret": ret, "from_high": float(c.iloc[-1] / c.max() - 1),
            "vol": float(np.log(c).diff().std() * math.sqrt(252)) if len(c) > 20 else None}


def _subject(s, c_eur: pd.Series, spy_eur: pd.Series) -> dict:
    h = weekly_history(c_eur, spy_eur)
    return {"ticker": s.ticker, "name": s.name, "groups": list(s.groups), "href": analysis_href(s.ticker),
            "hist": h, "facts": history_facts(c_eur, h) if h else None}


class StockError(RuntimeError):
    pass


def yf_target(ticker: str) -> tuple[float | None, float | None]:
    """Price and analysts' mean target from Yahoo, both in the listing currency."""
    import yfinance as yf

    i = yf.Ticker(ticker).info or {}
    num = lambda v: float(v) if isinstance(v, (int, float)) and v == v and v > 0 else None  # noqa: E731
    return num(i.get("currentPrice") or i.get("regularMarketPrice")), num(i.get("targetMeanPrice"))


def stock_payload(ticker: str, price_root, ohlc_root, fund_root, base: dict | None = None, fetch_price=None, fetch_ohlc=None,
                  fetch_info=None, fetch_target=yf_target) -> dict:
    """One searched stock, fetched from Yahoo on demand and cached under data/ like any desk ticker, with everything the
    Forecasts page shows for it: its own signal record, lump vs spread, vol sizing, analyst target and expected return.
    Pooled verdict groups and the target overshoot come from the page's own build (`base`, out/forecasts.json).
    The ticker is the only thing sent out."""
    kw = lambda f: {"fetch": f} if f else {}  # noqa: E731
    fetch_info = fetch_info or fundamentals.fetch_fundamentals
    prices.update([ticker], root=price_root, **kw(fetch_price))
    ohlc.update_ohlc([ticker], root=ohlc_root, **kw(fetch_ohlc))
    fundamentals.update_fundamentals([ticker], root=fund_root, fetch=fetch_info)
    for t in ("SPY", "EURUSD=X"):  # the yardstick and the euro conversion, fetched once if the desk has not got them
        if prices.load(t, price_root).empty:
            prices.update([t], root=price_root, **kw(fetch_price))
    f = fundamentals.load_fundamentals(ticker, fund_root)
    if not quote_ok(f):
        raise StockError("no usable data from Yahoo (only stocks and funds can be shown)")
    close, o = prices.load(ticker, price_root), ohlc.load_ohlc(ticker, ohlc_root)
    c_eur = eur_closes(close, f.get("currency"), prices.load("EURUSD=X", price_root))
    if c_eur is None:
        raise StockError(f"quoted in {f.get('currency')}; only USD and EUR are compared")
    spy = prices.load("SPY", price_root)
    if close.empty or o.empty or spy.empty:
        raise StockError("no price history")
    spy_eur = spy / asof(prices.load("EURUSD=X", price_root), spy.index)
    h = weekly_history(c_eur, spy_eur)
    if not h:
        raise StockError("too little price history")
    g = verdict_series(o, load_cfg().entry)
    group = g.iloc[-1] if len(g) and isinstance(g.iloc[-1], str) else None
    return clean({"ticker": ticker, "name": f.get("name") or ticker, "groups": ["search"], "href": None, "hist": h,
                  "facts": history_facts(c_eur, h), "today": {"group": group, "date": g.index[-1].strftime("%Y-%m-%d")} if group else None,
                  "fc": _one_forecast(ticker, f.get("name") or ticker, f.get("currency"), g, group, c_eur, spy_eur, base or {}, fetch_target)})


def _one_forecast(ticker, name, currency, g, group, c_eur, spy_eur, base, fetch_target) -> dict:
    """The same per-stock sets build_forecasts makes, for one stock that is not on the desk."""
    pooled = {H: ((base.get("scorecard") or {}).get(str(H)) or {}).get("groups") or {} for H in HORIZONS}
    per_stock = {}
    for H in HORIZONS:
        rows = samples(g, c_eur, spy_eur, H)
        per = {}
        for grp in LABELS:
            sel = rows[rows.group == grp]
            st = group_stats(sel, H, grp in GOOD) if len(sel) else None
            if st:
                per[grp] = {**st, "reading": stock_reading(st, pooled[H].get(grp, {}).get("reading", ""), grp in GOOD),
                            "label": LABELS[grp], "since": str(sel.date.min().year)}
        per_stock[str(H)] = per
    overshoot = ((base.get("targets") or {}).get("rates") or {}).get("overshoot", STUDY["overshoot"])
    try:
        px, tm = fetch_target(ticker)
    except Exception:  # no target is a normal answer for funds; a failed call must not lose the rest
        px, tm = None, None
    target = None
    if px and tm:
        up = tm / px - 1
        target = {"ticker": ticker, "name": name, "currency": currency, "price": px, "target": tm, "upside": up,
                  "realistic": realistic(up, overshoot), "record": 0}
    anc = base.get("anchor") or anchor(spy_eur)
    expected = combine(anc["rate"], target["realistic"] if target else None, signal_piece(anc["rate"], group, pooled[252])) if anc else None
    return {"per_stock": per_stock, "lump": {str(k): lump_vs_spread(c_eur, k) for k in SPREADS},
            "volsize": {"now": suggestion(c_eur), **{str(k): volsized(c_eur, k) for k in SPREADS}}, "target": target, "expected": expected}


def rebuilt_rows(root: Path, ohlc_root) -> list[dict]:
    """Monthly target rows rebuilt from stored rating actions (ratings.py), on split-adjusted closes."""
    rows = []
    for p in sorted(Path(root).glob("*.json")) if Path(root).exists() else []:
        acts, splits = ratings.load(p.stem, root)
        close = ohlc.load_ohlc(p.stem, ohlc_root)
        if acts and not close.empty:
            rows += ratings.backfill_rows(p.stem, ratings.adjust_splits(acts, splits), close["close"])
    return rows


def build_forecasts(subs, desk: dict, cards_doc: dict | None, price_root, ohlc_root, fund_root, hist_path, instruments_path,
                    ledger_path=None, now=None) -> dict:
    cfg = load_cfg()
    inst = load_instruments(instruments_path) if Path(instruments_path).exists() else {}
    eurusd = prices.load("EURUSD=X", price_root)
    spy = prices.load("SPY", price_root)
    spy_eur = spy / asof(eurusd, spy.index)
    excluded, used, frames, today = [], {}, {H: [] for H in HORIZONS}, {}
    for s in subs:
        f = fundamentals.load_fundamentals(s.ticker, fund_root)
        if not quote_ok(f):
            qt = (f or {}).get("quote_type")
            excluded.append({"ticker": s.ticker, "why": "price index (no dividends, can't be bought)" if qt == "INDEX"
                             else "crypto" if qt == "CRYPTOCURRENCY" else "no company data yet"})
            continue
        cur = currency_of(s.ticker, fund_root, inst)
        c_eur = eur_closes(prices.load(s.ticker, price_root), cur, eurusd)
        o = ohlc.load_ohlc(s.ticker, ohlc_root)
        if c_eur is None or c_eur.dropna().empty or o.empty:
            excluded.append({"ticker": s.ticker, "why": f"quoted in {cur}, only USD and EUR are compared" if c_eur is None and cur
                             else "no price history"})
            continue
        used[s.ticker] = c_eur
        groups = verdict_series(o, cfg.entry)
        today[s.ticker] = {"group": groups.iloc[-1], "date": groups.index[-1].strftime("%Y-%m-%d")}
        for H in HORIZONS:
            frames[H].append(samples(groups, c_eur, spy_eur, H).assign(ticker=s.ticker))
    scorecard = {}
    for H in HORIZONS:
        df = pd.concat(frames[H]) if frames[H] else pd.DataFrame(columns=["date", "month", "group", "excess", "beat", "ticker"])
        pooled = {g: {**group_stats(df[df.group == g], H, g in GOOD), "label": LABELS[g]} for g in LABELS if (df.group == g).any()}
        per_stock = {}
        for t in used:
            rows = df[df.ticker == t]
            per_stock[t] = {}
            for g in LABELS:
                st = group_stats(rows[rows.group == g], H, g in GOOD) if (rows.group == g).any() else None
                if st:
                    per_stock[t][g] = {**st, "reading": stock_reading(st, pooled.get(g, {}).get("reading", ""), g in GOOD),
                                       "label": LABELS[g], "since": str(rows[rows.group == g].date.min().year)}
        scorecard[str(H)] = {"groups": pooled, "per_stock": per_stock}
    lump = {t: {str(k): lump_vs_spread(c, k) for k in SPREADS} for t, c in {**used, "SPY": spy_eur}.items()}
    own = monthly_snapshots(history._read(hist_path))
    snaps = ratings.merge_rebuilt(own, rebuilt_rows(Path(hist_path).parent / "ratings", ohlc_root))
    checked = check(snaps, lambda t: ohlc.load_ohlc(t, ohlc_root)["close"])
    r = rates(checked, own[0]["date"] if own else None)
    counts = per_ticker(checked)
    cards = (cards_doc or {}).get("cards") or {}
    trows = []
    for c in (cards.values() if isinstance(cards, dict) else cards):
        a = c.get("analysts") or {}
        tm, up = a.get("target_mean"), a.get("upside")
        if tm and up is not None:
            trows.append({"ticker": c["ticker"], "name": c.get("name") or c["ticker"], "currency": c.get("currency"), "price": tm / (1 + up), "target": tm,
                          "upside": up, "realistic": realistic(up, r["overshoot"]), "record": counts.get(c["ticker"], 0)})
    anc = anchor(spy_eur)
    upside = {x["ticker"]: x["realistic"] for x in trows}
    expected = ({t: combine(anc["rate"], upside.get(t), signal_piece(anc["rate"], today[t]["group"], scorecard["252"]["groups"]))
                 for t in used} if anc else {})
    vols = {t: {"now": suggestion(c), **{str(k): volsized(c, k) for k in SPREADS}} for t, c in {**used, "SPY": spy_eur}.items()}
    led = _ledger(ledger_path, now, spy, spy_eur, expected, today, trows, used, eurusd, price_root, ohlc_root, fund_root, inst) if ledger_path else None
    return clean({"built": date.today().isoformat(), "excluded": excluded, "warning": WARNING, "scorecard": scorecard, "today": today,
                  "anchor": anc, "expected": expected, "volsize": vols,
                  "risk": (desk.get("forecast") or {}).get("backtest"), "targets": {"rates": r, "rows": trows}, "lump": lump, "ledger": led,
                  "subjects": [_subject(s, used[s.ticker], spy_eur) for s in subs if s.ticker in used]})


def _ledger(path, now, spy, spy_eur, expected, today, trows, used, eurusd, price_root, ohlc_root, fund_root, inst) -> dict:
    """Save today's 12-month calls (only on a full close: a bar dated today may still be the open session),
    score the calls that have matured, and summarise the desk's own record (spec 2026-11-25-stock-ledger-design)."""
    from .build import last_full_close
    made = spy.index[-1].strftime("%Y-%m-%d")
    full = made == last_full_close(spy, now)
    if expected and full:
        tg = {x["ticker"]: x for x in trows}
        # a stock with a bar after SPY's close (a European session already under way) would carry today's move: not saved
        ok = {t: e for t, e in expected.items() if today[t]["date"] <= made
              and all(isinstance(v, (int, float)) and math.isfinite(v) for v in (e["combined"], e["anchor"]))}
        ledger.record(path, [ledger.make_stock_row(made, t, e, today[t]["group"],
                                                   {"target_mean": tg[t]["target"], "price": tg[t]["price"], "upside": tg[t]["upside"], "realistic": tg[t]["realistic"]}
                                                   if t in tg else None, tg[t].get("currency") if t in tg else None)
                             for t, e in ok.items()])

    def eur_close(t):
        if t in used:
            return used[t]
        c = eur_closes(prices.load(t, price_root), currency_of(t, fund_root, inst), eurusd)
        return c if c is not None and not c.dropna().empty else None

    def split_close(t):
        o = ohlc.load_ohlc(t, ohlc_root)
        return None if o.empty else o["close"]

    ledger.score_stock(path, eur_close, spy_eur, split_close)
    return ledger.stock_summary(ledger.read(path), None if full or not expected else "open session")


def write_forecasts(out_dir: Path, subs, desk: dict, cards_doc: dict | None, price_root=None, ohlc_root=None, fund_root=None,
                    hist_path=None, instruments_path="config/instruments.toml", ledger_path=None) -> dict:
    price_root = price_root or prices.ROOT
    d = build_forecasts(subs, desk, cards_doc, price_root, ohlc_root or ohlc.ROOT, fund_root or fundamentals.ROOT,
                        hist_path or history.PATH, instruments_path, ledger_path or Path(price_root).parent / "ledger" / "forecasts.jsonl")
    (Path(out_dir) / "forecasts.json").write_text(json.dumps(d, allow_nan=False), encoding="utf-8")
    return d
