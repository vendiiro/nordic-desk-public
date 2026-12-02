"""The stock page's fan: simulated price paths, end-point bars, the range table, the analysts' target on the same scale,
and tabs for the numbers' sources and methods. Every number comes from the payload (`analysis.fan_payload`); the script
only draws and formats. Without script the page still shows the range table, the probabilities and the sources.
A research aid, not investment advice."""
from __future__ import annotations

from pathlib import Path

from .core import esc

SCRIPT = Path(__file__).with_name("fan.js")
YEARS = (("1", "1 year"), ("3", "3 years"), ("5", "5 years"))
STATUS = {"ok": "OK", "warn": "Check", "hidden": "Hidden", "na": "Not available"}

CSS = """
.fan { margin-block: var(--space-xl); display: grid; gap: var(--space-sm); }
.fan-top { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: end; gap: var(--space-xs) var(--space-lg); }
.fan-top h2 { margin: 0; }
.fan .sub { margin: 0; color: var(--color-muted); font-size: var(--text-sm); }
.fan-tabs { display: flex; gap: var(--space-2xs); border-bottom: var(--rule-hair) solid var(--color-rule); }
.fan-tabs button { font: inherit; background: none; border: 0; border-bottom: 2px solid transparent; padding: var(--space-xs) var(--space-sm); min-height: 44px; cursor: pointer; color: var(--color-muted); }
.fan-tabs button[aria-selected="true"] { color: var(--color-ink); border-bottom-color: var(--color-accent); }
.fan-card { border: var(--rule-hair) solid var(--color-rule); border-radius: var(--radius-card); padding: var(--space-sm) var(--space-md); display: grid; gap: var(--space-sm); min-width: 0; }
.fan-ctl { display: flex; flex-wrap: wrap; gap: var(--space-xs) var(--space-md); align-items: center; justify-content: space-between; }
.fan-ctl .seg button { min-height: 44px; }
.fan-chart { position: relative; min-height: 240px; }
.fan-chart svg { display: block; width: 100%; height: auto; overflow: hidden; }
.fan-chart:focus-visible { outline: 2px solid var(--color-accent); outline-offset: 2px; }
.fan-chart .gl { stroke: var(--color-rule); stroke-width: 1; }
.fan-chart .ax { font: 11px var(--font-num); fill: var(--color-muted); }
.fan-chart .now { stroke: var(--color-rule-2); stroke-dasharray: 3 3; }
.fan-chart .b90 { fill: color-mix(in oklab, var(--color-accent) 14%, var(--color-paper)); }
.fan-chart .b50 { fill: color-mix(in oklab, var(--color-accent) 20%, var(--color-paper)); }
.fan-chart .pp { fill: none; stroke-width: 1; opacity: 0.4; }
.fan-chart .pp.up { stroke: var(--color-up); } .fan-chart .pp.dn { stroke: var(--color-down); } .fan-chart .pp.gd { stroke: var(--color-own); }
.fan.nopaths .pp { display: none; }
.fan-chart .hl { fill: none; stroke: var(--color-ink); stroke-width: 1.8; opacity: 0.85; }
.fan-chart .hist { fill: none; stroke: var(--color-ink); stroke-width: 1.6; }
.fan-chart .med { fill: none; stroke: var(--color-accent); stroke-width: 2.4; }
.fan-chart .edge { fill: none; stroke: var(--color-muted); stroke-dasharray: 4 3; }
.fan-chart .dot { fill: var(--color-ink); }
.fan-chart .bar.up { fill: var(--color-up); } .fan-chart .bar.dn { fill: var(--color-down); } .fan-chart .bar.gd { fill: var(--color-own); } .fan-chart .bar { opacity: 0.85; }
.fan-chart .tick { stroke: var(--color-muted); }
.fan-chart .lab { font: 12px var(--font-num); fill: var(--color-ink); }
.fan-chart .lab.strong { font-weight: 700; fill: var(--color-accent); }
.fan-chart .lab.ana { fill: var(--color-own); font-weight: 700; }
.fan-chart .aw { stroke: var(--color-own); stroke-width: 2.4; } .fan-chart .ad { fill: var(--color-own); }
.fan-chart .cross { stroke: var(--color-ink); stroke-width: 1; }
.fan-tip { position: absolute; pointer-events: none; background: var(--color-paper); border: var(--rule-hair) solid var(--color-rule-2); border-radius: var(--radius-card);
  box-shadow: 0 8px 24px -8px color-mix(in oklab, var(--color-ink) 25%, transparent); padding: var(--space-xs) var(--space-sm); font-size: var(--text-sm); z-index: 5; min-width: 150px; }
.fan-tip b { display: block; } .fan-tip .num { font-family: var(--font-num); }
.fan-key { display: flex; flex-wrap: wrap; gap: var(--space-2xs) var(--space-md); font-size: 0.75rem; color: var(--color-muted); margin: 0; }
.fan-key i { display: inline-block; width: 12px; height: 3px; margin-inline-end: 5px; vertical-align: middle; border-radius: 2px; }
.fan-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: var(--space-sm); margin: 0; }
.fan-stats div { border-inline-start: 2px solid var(--color-rule); padding-inline-start: var(--space-xs); }
.fan-stats dt { font-size: var(--text-sm); color: var(--color-muted); }
.fan-stats dd { margin: 0; font: 600 var(--text-lg) var(--font-num); }
.fan-stats small { display: block; font-size: 0.75rem; color: var(--color-muted); font-weight: 400; font-family: var(--font-body); }
.fan-card h3 { margin: 0; font-size: var(--text-md); }
.fan-rng { width: 100%; border-collapse: collapse; font-size: var(--text-sm); }
.fan-rng th, .fan-rng td { padding: var(--space-2xs) var(--space-xs); text-align: end; border-bottom: var(--rule-hair) solid var(--color-rule); }
.fan-rng th:first-child, .fan-rng td:first-child { text-align: start; }
.fan-rng td.rbar { width: 38%; text-align: start; }
.rb { position: relative; height: 12px; background: var(--color-paper-3); border-radius: 6px; }
.rb i { position: absolute; top: 0; bottom: 0; background: color-mix(in oklab, var(--color-accent) 35%, var(--color-paper)); border-radius: 6px; }
.rb u { position: absolute; top: -3px; bottom: -3px; width: 3px; background: var(--color-accent); }
.rb s { position: absolute; top: -4px; bottom: -4px; width: 2px; background: var(--color-ink); }
.fan-pb { display: grid; gap: var(--space-xs); margin: 0; padding: 0; list-style: none; }
.fan-pb li { display: grid; grid-template-columns: minmax(0, 260px) minmax(0, 1fr) 48px; gap: var(--space-sm); align-items: center; font-size: var(--text-sm); }
.fan-pb .tr { height: 10px; background: var(--color-paper-3); border-radius: 5px; overflow: hidden; }
.fan-pb .tr i { display: block; height: 100%; } .fan-pb .up { background: var(--color-up); } .fan-pb .dn { background: var(--color-down); } .fan-pb .gd { background: var(--color-own); }
.fan-pb b { text-align: end; font-family: var(--font-num); }
.fan-note { margin: 0; font-size: var(--text-sm); }
.fan-tag { display: inline-block; font-size: 0.75rem; border: var(--rule-hair) solid var(--color-rule-2); border-radius: 999px; padding: 0 var(--space-xs); color: var(--color-ink-2); }
.fan-src { width: 100%; border-collapse: collapse; font-size: var(--text-sm); }
.fan-src th, .fan-src td { text-align: start; padding: var(--space-2xs) var(--space-xs); border-bottom: var(--rule-hair) solid var(--color-rule); vertical-align: top; }
.fan-src .st { font-weight: 600; white-space: nowrap; } .fan-src .st.ok { color: var(--color-up); } .fan-src .st.warn { color: var(--color-own); } .fan-src .st.hidden { color: var(--color-down); }
.fan-meth p { margin: 0 0 var(--space-xs); max-width: 70ch; }
.fan [hidden] { display: none !important; }
.cons { margin-block: var(--space-xl); display: grid; gap: var(--space-sm); }
.cons h2 { margin: 0; } .cons svg { display: block; width: 100%; height: auto; }
.cons .gl { stroke: var(--color-rule); } .cons .ax { font: 11px var(--font-num); fill: var(--color-muted); }
.cons .band { fill: color-mix(in oklab, var(--color-accent) 14%, var(--color-paper)); }
.cons .px { fill: none; stroke: var(--color-ink); stroke-width: 1.8; } .cons .mean { fill: none; stroke: var(--color-own); stroke-width: 2.2; stroke-dasharray: 6 4; }
.cons .met { fill: var(--color-up); } .cons .miss { fill: var(--color-paper); stroke: var(--color-down); stroke-width: 2.2; } .cons .open { fill: var(--color-muted); }
@media (max-width: 700px) { .cons svg { display: none; } }
@media (max-width: 700px) {
  .fan-chart { display: none; } .fan-key { display: none; }
  .fan-pb li { grid-template-columns: minmax(0, 1fr) 48px; } .fan-pb .tr { grid-column: 1 / -1; order: 3; }
  .fan-rng td.rbar, .fan-rng th.rbar { display: none; }
}
"""


def _money(x) -> str:
    return "–" if x is None else f"{x:,.0f}" if abs(x) >= 100 else f"{x:,.2f}"


def _span(days: int) -> str:
    y = days / 252
    return "under a year" if y < 1 else f"{y:.0f} year" + ("" if round(y) == 1 else "s")


def _pc(x) -> str:
    return "–" if x is None else f"{round(x * 100)} %"


def _sgn(x) -> str:
    return "–" if x is None else f"{x * 100:+.0f} %".replace("-", "−")


def _stats(h: dict, price: float, has_target: bool, target_med: float | None) -> str:
    s = h["stats"]
    tiles = [("Median", _money(s["median"] * price), f'{_sgn(s["median"] - 1)} from today'),
             ("80 % range", f'{_money(s["p10"] * price)}–{_money(s["p90"] * price)}', "10th to 90th percentile"),
             ("Above today’s price", _pc(s["above_now"]), "chance, by the model")]
    if has_target:
        tiles.append(("Above analysts’ median", _pc(s["above_target"]), f"median target {_money(target_med)}"))
    return "".join(f'<div><dt>{a}</dt><dd>{b}<small>{c}</small></dd></div>' for a, b, c in tiles)


def _probs(h: dict, has_target: bool) -> str:
    s = h["stats"]
    items = [("Falls by more than 20 %", s["down20"], "dn"), ("Ends below today’s price", 1 - s["above_now"], "dn"),
             ("Ends above today’s price", s["above_now"], "up")]
    if has_target:
        items += [("Reaches the analysts’ median target", s["above_target"], "gd"), ("Reaches the highest target", s["above_high"], "gd")]
    return "".join(f'<li><span>{a}</span><div class="tr"><i class="{c}" style="width:{max(v * 100, 1):.0f}%"></i></div><b>{_pc(v)}</b></li>' for a, v, c in items)


def _range_table(f: dict) -> str:
    price, lo_all, hi_all = f["price"], 1e9, 0
    for h in f["horizons"].values():
        lo_all, hi_all = min(lo_all, h["stats"]["p10"]), max(hi_all, h["stats"]["p90"])
    a, b = lo_all * 0.8, hi_all * 1.05
    pc = lambda v: (v - a) / (b - a) * 100  # noqa: E731
    rows = []
    for k, label in YEARS:
        s = f["horizons"][k]["stats"]
        rows.append(f'<tr><th scope="row">{label}</th><td class="num">{_money(s["p10"] * price)}</td><td class="num"><b>{_money(s["median"] * price)}</b></td>'
                    f'<td class="num">{_money(s["p90"] * price)}</td><td class="rbar"><div class="rb" aria-hidden="true"><i style="left:{pc(s["p10"]):.0f}%;right:{100 - pc(s["p90"]):.0f}%"></i>'
                    f'<u style="left:{pc(s["median"]):.0f}%"></u><s style="left:{pc(1.0):.0f}%"></s></div></td></tr>')
    return ('<table class="fan-rng"><caption class="sub">Where the price ends up, by the model. Black line: today’s price.</caption><thead><tr><th scope="col">Horizon</th>'
            '<th scope="col">Low (10 %)</th><th scope="col">Median</th><th scope="col">High (90 %)</th><th scope="col" class="rbar">Range</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table>')


def _backtest(b: dict | None) -> str:
    if not b:
        return "<p><b>Backtest.</b> Not measured yet: run <code>nordic-desk fan-check</code>.</p>"
    return (f'<p><b>Backtest.</b> Over {b["n"]:,} past forecasts from {b["stocks"]} stocks, each made with only the data before it, the 10 % to 90 % band held '
            f'{round(b["coverage"] * 100)} % of the next-12-month outcomes (80 % would be exact; plain GBM: {round(b["plain_coverage"] * 100)} %). '
            f'{round(b["below"] * 100)} % fell below the band and {round(b["above"] * 100)} % rose above it. Overlapping months and today’s tickers make this '
            'look better than a fresh test would.</p>')


def _sources(p: dict) -> str:
    checks, src = p.get("checks") or {}, p.get("source") or {}
    rows = [("Prices", src.get("prices") or "Yahoo Finance", "")]
    a = checks.get("analyst") or {}
    rows.append(("Analyst targets", src.get("analysts") or "no analyst data", "" if a.get("checks") else a.get("reason", "")))
    if src.get("second_price"):
        rows.append(("Second price source", src["second_price"], "ticker only"))
    out = [f'<tr><th scope="row">{esc(n)}</th><td>{esc(s)}</td><td class="st"></td><td>{esc(r)}</td></tr>' for n, s, r in rows]
    for group, items in (("Analysts", a.get("checks") or []), ("Company", checks.get("company") or [])):
        for c in items:
            out.append(f'<tr><th scope="row">{group}: {esc(c["name"])}</th><td></td><td class="st {c["status"]}">{STATUS[c["status"]]}</td><td>{esc(c["reason"])}</td></tr>')
    return ('<table class="fan-src"><thead><tr><th scope="col">Number</th><th scope="col">Source</th><th scope="col">Check</th><th scope="col">Why</th></tr></thead>'
            f'<tbody>{"".join(out)}</tbody></table><p class="sub">A number that fails a check is hidden, not guessed. Built {esc(p["built"])}.</p>')


METHODS = """<div class="fan-meth"><p><b>How the paths are made.</b> The model starts from the market’s long-run return and a typical volatility, both worth only a few years of data. The stock’s own daily
returns of the last five years then update both. Every path draws its own return and volatility from that updated belief and walks forward with them, so a short history gives wider paths.</p>
<p><b>How to read it.</b> The bands show where 10 %, 25 %, 50 %, 75 % and 90 % of the paths sit at each date. The bars on the right count where the paths end. The chances come from the model’s
exact distribution, not from counting the drawn paths.</p><p><b>Analysts.</b> The targets are the firms’ own published targets from the last year. The model puts them on the same scale so
you can see how stretched they are. Targets were met after 12 months in about 63 % of cases in the desk’s own rebuilt history, a flattering figure (see <a href="../forecasts.html">Forecasts</a>).</p>
{backtest}<p><b>Limits.</b> The model knows nothing about earnings dates, news or the business. It is not a forecast and not investment advice.</p></div>"""


def _consensus_svg(c: dict) -> str:
    rows, px = c["rows"], c["price"]
    W, H, pl, pr, pt, pb = 900, 300, 46, 16, 12, 26
    d0, d1 = px["d"][0], px["d"][-1]
    t = lambda d: __import__("datetime").date.fromisoformat(d).toordinal()  # noqa: E731
    lo_all = min([*px["v"], *(r["low"] for r in rows)]) * 0.94
    hi_all = max([*px["v"], *(r["high"] for r in rows)]) * 1.04
    X = lambda d: pl + (t(max(d, d0)) - t(d0)) / max(t(d1) - t(d0), 1) * (W - pl - pr)  # noqa: E731
    Y = lambda v: H - pb - (v - lo_all) / (hi_all - lo_all) * (H - pb - pt)  # noqa: E731
    step = next(x for x in (5, 10, 20, 50, 100, 200, 500, 1000, 2000) if (hi_all - lo_all) / x <= 6)
    out = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Consensus target and price over the years">']
    v = int(lo_all // step + 1) * step
    while v < hi_all:
        out.append(f'<line class="gl" x1="{pl}" x2="{W - pr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/><text class="ax" x="{pl - 6}" y="{Y(v) + 4:.1f}" text-anchor="end">{v:,.0f}</text>')
        v += step
    for yr in range(int(d0[:4]) + 1, int(d1[:4]) + 1):
        out.append(f'<text class="ax" x="{X(f"{yr}-01-01"):.1f}" y="{H - 8}" text-anchor="middle">{yr}</text>')
    top = " ".join(f"{X(r['date']):.1f},{Y(r['high']):.1f}" for r in rows)
    bot = " ".join(f"{X(r['date']):.1f},{Y(r['low']):.1f}" for r in reversed(rows))
    out.append(f'<polygon class="band" points="{top} {bot}"/>')
    out.append('<polyline class="px" points="' + " ".join(f"{X(d):.1f},{Y(v):.1f}" for d, v in zip(px["d"], px["v"])) + '"/>')
    out.append('<polyline class="mean" points="' + " ".join(f"{X(r['date']):.1f},{Y(r['mean']):.1f}" for r in rows) + '"/>')
    for r in rows:
        cx, cy = X(r["date"]), Y(r["mean"])
        cls, rad = ("met", 4.5) if r["met12"] is True else ("miss", 4.5) if r["met12"] is False else ("open", 2.5)
        out.append(f'<circle class="{cls}" cx="{cx:.1f}" cy="{cy:.1f}" r="{rad}"/>')
    return "".join(out) + "</svg>"


def consensus_section(p: dict) -> str:
    """What the analysts expected and what happened: monthly consensus mean with the low-high band against the price, each
    month marked by whether the price reached the mean 12 months later. Past data only; targets were rebuilt from Yahoo's history."""
    c = p.get("consensus")
    if not c or not c.get("rows"):
        return ""
    decided = [r for r in c["rows"] if r["met12"] is not None]
    met = sum(r["met12"] for r in decided)
    said = (f'Of {len(decided)} months with a full year behind them, the price reached the consensus mean target in {met} ({round(met / len(decided) * 100)} %).'
            if decided else "Not enough time has passed to say whether any of these targets were met.")
    return f"""<section class="cons" id="consensus" aria-labelledby="cons-h">
  <div><h2 id="cons-h">What analysts expected, and what happened</h2><p class="sub">Monthly consensus target, rebuilt from each firm’s rating actions in Yahoo Finance, against the price · {esc(p["currency"] or "")}</p></div>
  <div class="fan-card">{_consensus_svg(c)}
    <p class="fan-key"><span><i style="background:var(--color-ink)"></i>price</span><span><i style="background:var(--color-own)"></i>consensus mean target</span><span><i style="background:color-mix(in oklab, var(--color-accent) 25%, var(--color-paper))"></i>lowest to highest target</span><span><b style="color:var(--color-up)">●</b> reached 12 months later</span><span><b style="color:var(--color-down)">○</b> not reached</span><span><b style="color:var(--color-muted)">•</b> too recent to say</span></p>
    <p class="fan-note">{said}</p>
    <p class="fan-note sub">Only firms that published an action count, and only today’s tickers; targets are often missed. Not investment advice.</p></div>
</section>"""


def fan_section(p: dict) -> str:
    f = p.get("fan")
    if not f:
        return ""
    price = f["price"]
    a = (p.get("checks") or {}).get("analyst") or {}
    an = p.get("analysts") if a.get("show") else None
    has_t = bool(an)
    h1 = f["horizons"]["1"]
    note = ""
    if not has_t:
        note = f'<p class="fan-note sub">No analyst target is shown: {esc(a.get("reason") or "no analyst data")}.</p>'
    tag = '<span class="fan-tag">Short history: wider paths</span>' if f.get("short_history") else ""
    seg = "".join(f'<button type="button" data-y="{k}" aria-pressed="{"true" if k == "1" else "false"}">{t}</button>' for k, t in YEARS)
    return f"""<section class="fan" id="fan" aria-labelledby="fan-h">
  <div class="fan-top"><div><h2 id="fan-h">Where the price could go</h2><p class="sub">{f["n"]} simulated paths, Bayesian GBM on {_span(f["history_days"])} of daily returns · {esc(p["currency"] or "")} {tag}</p></div></div>
  <div class="fan-tabs" role="tablist" aria-label="Fan sections">
    <button type="button" role="tab" id="fan-t-fan" aria-selected="true" aria-controls="fan-p-fan" data-t="fan">Fan</button>
    <button type="button" role="tab" id="fan-t-src" aria-selected="false" aria-controls="fan-p-src" data-t="src" tabindex="-1">Sources</button>
    <button type="button" role="tab" id="fan-t-meth" aria-selected="false" aria-controls="fan-p-meth" data-t="meth" tabindex="-1">Methods</button>
  </div>
  <div class="fan-card" role="tabpanel" id="fan-p-fan" aria-labelledby="fan-t-fan">
    <div class="fan-ctl"><div class="seg" role="group" aria-label="Horizon">{seg}</div>
      <button type="button" class="chip" id="fan-paths" aria-pressed="true">Show paths</button></div>
    <div class="fan-chart" id="fan-chart" tabindex="0" aria-label="Simulated price paths. Use the arrow keys to read the bands at each date."></div>
    <p class="fan-key"><span><i style="background:var(--color-down)"></i>ends below today</span><span><i style="background:var(--color-up)"></i>above today</span>{'<span id="fan-key-an"><i style="background:var(--color-own)"></i>above analysts’ median</span>' if has_t else ""}<span><i style="background:var(--color-ink)"></i>3 example paths (10/50/90 %)</span><span><i style="background:var(--color-accent)"></i>median</span><span><i style="background:var(--color-muted)"></i>10 % and 90 % edge</span></p>
    <dl class="fan-stats" id="fan-stats">{_stats(h1, price, has_t, an["median"] if an else None)}</dl>
    <h3>Chances in <span id="fan-hz">1 year</span></h3><ul class="fan-pb" id="fan-pb">{_probs(h1, has_t)}</ul>
    {note}{'<p class="fan-note sub" id="fan-an-note" hidden>Analyst targets look 12 months ahead, so they are shown on the 1-year view only.</p>' if has_t else ""}{_range_table(f)}
    <p class="fan-note sub">Past data only; a research aid, not investment advice.</p>
  </div>
  <div class="fan-card" role="tabpanel" id="fan-p-src" aria-labelledby="fan-t-src" hidden>{_sources(p)}</div>
  <div class="fan-card" role="tabpanel" id="fan-p-meth" aria-labelledby="fan-t-meth" hidden>{METHODS.replace("{backtest}", _backtest(p.get("fan_check")))}</div>
</section>"""
