"""Home page: today at a glance. What changed since the last run, and whether anything needs the owner."""
from __future__ import annotations

from .aamu import sentence
from ..names import short_name
from .core import cls, day, esc, eur, footer, masthead, page, pct
from .huurre import CSS as DESK_CSS

STALE_DAYS = 4  # a long weekend is 3 days without a close

# The page is static and may be read days after it was built, so the age is measured when it is opened.
STALE_JS = f"""<script>
(() => {{
  const w = document.getElementById('stale'), age = Math.floor((Date.now() - Date.parse(w.dataset.close)) / 864e5);
  if (age > {STALE_DAYS}) {{ w.querySelector('span').textContent = age; w.hidden = false; }}
}})();
</script>"""

CSS = DESK_CSS + """
.today { display: grid; gap: var(--space-lg); padding-block: var(--space-lg) var(--space-xl); }
.answer h1 { font-size: var(--text-3xl); }
.answer p { color: var(--color-ink-2); max-width: 70ch; margin-top: var(--space-xs); }
.warn { border: var(--rule-hair) solid var(--color-down); color: var(--color-down); border-radius: var(--radius-card); padding: var(--space-sm) var(--space-md); }
.hero { display: grid; grid-template-columns: minmax(0, 7fr) minmax(0, 5fr); gap: var(--gap); align-items: end; }
.hero .fig { display: block; font-family: var(--font-display); font-weight: var(--display-weight); font-size: clamp(2.6rem, 8vw, 5rem); line-height: 1; letter-spacing: var(--tracking-display); font-variant-numeric: tabular-nums; }
.hero p.lead { color: var(--color-ink-2); max-width: 48ch; margin-top: var(--space-xs); }
.kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); }
.kpi { padding: var(--space-sm) var(--space-md); display: grid; gap: var(--space-2xs); align-content: start; }
.kpi .num { font-size: var(--text-lg); font-weight: 600; }
.stack { display: grid; gap: var(--gap); }
:root[data-theme="aamu"] .answer h1, :root[data-theme="aamu"] .panel h2 { text-transform: uppercase; }
:root[data-theme="aamu"] .hero { border-bottom: 2px solid var(--color-ink); padding-bottom: var(--space-lg); }
:root[data-theme="aamu"] .hero .fig { font-weight: 800; font-size: clamp(3rem, 10vw, 6.5rem); }
:root[data-theme="aamu"] .kpi, :root[data-theme="aamu"] .panel { border-width: 2px; border-color: var(--color-ink); }
/* Aalto-wave look (design round 6): a sky band with the answer and the portfolio, an Aalto-vase wave, then the numbers in blue-topped cards. */
.sky, .today { --sky-ink: oklch(38% 0.17 262); }
.sky { --sky: oklch(93% 0.045 236); background: var(--sky); }
.sky .bar { background: transparent; border-bottom: 0; }
.sky-in { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: var(--gap); align-items: end; padding-block: var(--space-xl) var(--space-md); }
.eyebrow { font-size: var(--text-xs); letter-spacing: 0.08em; text-transform: uppercase; font-weight: 600; color: var(--sky-ink); }
.sky .fig { color: var(--sky-ink); text-align: right; }
.sky .pl { display: block; text-align: right; }
.sky p.lead { margin-inline-start: auto; text-align: right; }
.wave { width: 100%; height: 84px; display: block; }
.wave .fill { fill: var(--color-paper); } .wave .line { fill: none; stroke: var(--sky-ink); stroke-width: 2; vector-effect: non-scaling-stroke; }
.kpis { border: 0; gap: var(--gap); margin-block: var(--space-md) 0; }
.kpi { border: var(--rule-hair) solid var(--color-rule); border-top: 3px solid var(--sky-ink); border-radius: var(--radius-card); background: var(--color-paper); }
:root[data-theme="aamu"] .sky { background: none; } :root[data-theme="aamu"] .wave { display: none; }
:root[data-theme="aamu"] .sky .bar { background: var(--color-paper-2); }
:root[data-theme="aamu"] .sky .fig, :root[data-theme="aamu"] .sky .pl, :root[data-theme="aamu"] .sky p.lead { text-align: start; color: inherit; margin-inline-start: 0; }
:root[data-theme="aamu"] .eyebrow { display: none; }
.two { display: grid; grid-template-columns: minmax(0, 7fr) minmax(0, 5fr); gap: var(--gap); align-items: start; }
.today tbody th { white-space: normal; }
.changes { margin: 0; padding-inline-start: var(--space-lg); display: grid; gap: var(--space-2xs); }
@media (max-width: 60rem) {
  .two, .hero, .sky-in { grid-template-columns: minmax(0, 1fr); }
  .kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .sky .fig, .sky .pl, .sky p.lead { text-align: start; margin-inline-start: 0; }
}
"""


def today_page(desk: dict, aamu: dict, alerts: list, verdicts: dict, goal: dict | None = None, alloc: dict | None = None,
               card_default: int = 2000) -> str:
    meta, p = desk["meta"], aamu["portfolio"]
    from ..analysis import analysis_href
    href = lambda t: analysis_href(t) or "desk.html"  # noqa: E731
    changed = [(t, v) for t, v in verdicts.items() if v.get("changed")]
    items = ([f'<li><a href="cards.html#{esc(a["ticker"])}">{esc(a["name"])}</a> is now {esc(a["now"])}'
              + (f', was {esc(a["before"])}' if a.get("before") else "") + ".</li>" for a in alerts]
             + [f'<li><a href="{esc(href(t))}">{esc(v.get("name") or t)}</a> verdict is now '
                f'<span class="tag {v["cls"]}">{esc(v["verdict"])}</span>.</li>' for t, v in changed])
    n = len(items)
    if n:
        answer = f'<h1>{n} thing{"s" if n > 1 else ""} changed since the last run</h1><p>Look at these before anything else.</p>'
    else:
        answer = ('<h1>Nothing needs you today</h1><p>No threshold crossed and no verdict changed since the last run. '
                  'Holding as you are is a valid answer.</p>')
    stale = (f'<p class="warn" id="stale" data-close="{esc(meta["close"])}" hidden>Prices are <span></span> days old (US close {day(meta["close"])}). '
             'Run <code>nordic-desk update</code>, then <code>site</code>.</p>')
    held = [(t, v) for t, v in verdicts.items() if v.get("group") == "held" and v.get("verdict")]
    rows = "".join(f'<tr><th scope="row"><a href="{esc(href(t))}" title="{esc(v.get("name") or t)}">{esc(short_name(v.get("name") or t, t))}</a> <span class="tk">{esc(t)}</span></th>'
                   f'<td><span class="tag {v["cls"]}" title="{esc(v["line"])}">{esc(v["verdict"])}</span></td>'
                   f'<td class="num r">{pct(v["expected"], 1) if v.get("expected") is not None else "–"}</td></tr>' for t, v in held)
    hold = (f'<section class="panel flush" aria-labelledby="h-h"><div class="sec-head"><h2 id="h-h">Your holdings</h2>'
            f'<p class="sub">Entry verdict for 6–12 months and expected 12 m.</p></div><div class="table-wrap"><table><thead><tr>'
            f'<th scope="col">Holding</th><th scope="col">Verdict</th><th scope="col" class="r">Expected 12 m</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div></section>') if rows else ""
    from .goal import summary_line
    line = summary_line(goal) if goal else None
    longer = (f'<section class="panel" aria-labelledby="g-h"><h2 id="g-h">Long range</h2><p>{esc(line)}</p>'
              '<p><a href="goal.html">See the range, the saving it takes and how far to trust it</a></p></section>') if line else ""
    alloc_sec = ""
    if alloc and alloc.get("available"):
        a = str(card_default) if str(card_default) in [str(x) for x in alloc["amounts"]] else str(alloc["amounts"][0])
        mb = lambda r: (r.get("model_buy") or r["buy"])[a]  # noqa: E731  the model's split, not the owner's basket
        b = sorted(((r["ticker"], mb(r)) for r in alloc["rows"] if mb(r) >= 1), key=lambda kv: -kv[1])
        what = ", ".join(f'<span class="nw">{esc(t)} {eur(x)}</span>' for t, x in b) or "no buy brings the weights closer to the targets"
        alloc_sec = (f'<section class="panel" aria-labelledby="al-h"><h2 id="al-h">Next money</h2><p>Next {eur(int(a))}: {what}.</p>'
                     '<p><a href="allocation.html">See the target weights and how the split was made</a></p></section>')
    spy = aamu["spy_overnight"]
    kpi = lambda label, val: f'<div class="kpi"><span class="pl">{label}</span><span class="num {cls(val[1])}">{val[0]}</span></div>'  # noqa: E731
    kpis = "".join([kpi("Overnight", (eur(p["overnight"], 0, True), p["overnight"])), kpi("On cost", (pct(p["since_cost_pct"]), p["since_cost_pct"])),
                    kpi("Currency, overnight", (eur(p["fx_effect_1d"], 0, True), p["fx_effect_1d"])), kpi("SPY overnight", (pct(spy, 2), spy))])
    changed_sec = (f'<section class="panel" aria-labelledby="c-h"><h2 id="c-h">Changed since the last run</h2>'
                   f'<ul class="changes">{"".join(items)}</ul></section>') if items else ""
    wave = ('<svg class="wave" viewBox="0 0 1200 84" preserveAspectRatio="none" aria-hidden="true" focusable="false">'
            '<path class="fill" d="M0 44 C120 10 220 78 360 46 S600 6 760 44 S1040 80 1200 36 V84 H0Z"/>'
            '<path class="line" d="M0 44 C120 10 220 78 360 46 S600 6 760 44 S1040 80 1200 36"/></svg>')
    body = f"""
<div class="sky">
{masthead("", meta, guide="Today")}
<div class="container sky-in hero" aria-label="Today at a glance">
  <div class="answer"><span class="eyebrow">Tänään · Today</span>{answer}</div>
  <div><span class="pl">Portfolio, in euros</span><span class="fig">{eur(p["value"])}</span>
    <p class="lead">{esc(sentence(p, spy))}</p></div>
</div>
{wave}
</div>
<main class="container today">
  {stale}
  <div class="kpis" aria-label="Key numbers">{kpis}</div>
  <div class="two">
    {hold}
    <div class="stack">{changed_sec}{longer}{alloc_sec}</div>
  </div>
</main>
{footer(meta)}"""
    return page("Nordic Desk", "Today: what changed since the last run and whether anything needs you.", "huurre",
                "P3 H3 E3 S3 R3 V3 · weakest: E, the quiet day is the common day", CSS, body, STALE_JS)
