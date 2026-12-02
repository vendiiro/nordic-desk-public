"""Weekly watchlists on the pages: a compact table on Desk (mockup A) and one card tab per type on Ideas (mockup B).

Everything is computed in Python (`watchlists.run_watchlists`); the small script only switches between the lists.
"""
from __future__ import annotations

from .core import esc, pct

CSS = """
.wl-chips { display: flex; gap: var(--space-xs); flex-wrap: wrap; margin: var(--space-sm) 0; }
.wl-chips button { border: var(--rule-hair) solid var(--color-rule-2); background: var(--color-paper); border-radius: 999px; min-height: 36px; padding: 0 var(--space-md); font: inherit; font-size: var(--text-sm); color: var(--color-ink-2); cursor: pointer; transition: background-color var(--dur-micro) var(--ease-out); }
.wl-chips button:hover { background: var(--color-paper-2); }
.wl-chips button[aria-pressed="true"] { background: var(--color-sel); border-color: var(--color-accent); color: var(--color-accent); }
.wl-chips small { color: var(--color-muted); margin-inline-start: var(--space-xs); }
.wl-pane[hidden] { display: none; }
.wl-cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(18rem, 1fr)); gap: var(--space-md); margin-top: var(--space-md); }
.wl-card { border: var(--rule-hair) solid var(--color-rule); border-radius: var(--radius-card); padding: var(--space-md); background: var(--color-paper); }
.wl-card h3 { margin: 0; font-family: var(--font-num); font-size: var(--text-lg); display: flex; justify-content: space-between; align-items: baseline; }
.wl-card p { margin: var(--space-xs) 0 0; font-size: var(--text-sm); color: var(--color-ink-2); }
.wl-meter { height: 6px; background: var(--color-rule); border-radius: 3px; margin-top: var(--space-xs); }
.wl-meter i { display: block; height: 6px; border-radius: 3px; background: var(--color-accent); }
.wl-why { color: var(--color-muted); font-size: var(--text-xs); }
.wl-empty { color: var(--color-muted); }
"""

SCRIPT = """
<script>
document.querySelectorAll('[data-wl-root]').forEach(root => {
  const btns = [...root.querySelectorAll('.wl-chips button')], panes = [...root.querySelectorAll('.wl-pane')];
  btns.forEach(b => b.addEventListener('click', () => {
    btns.forEach(x => x.setAttribute('aria-pressed', String(x === b)));
    panes.forEach(p => { p.hidden = p.dataset.wl !== b.dataset.wl; });
  }));
});
</script>
"""

OVER = ' <span class="tag" title="Would take technology over your cap">over cap</span>'
SOURCE = {"forecast": "Forecasts page", "anchor": "market anchor", "default": "default drift"}


def _updated(doc: dict) -> str:
    return f'Week {esc(doc["week"].split("-W")[1])}, refreshed {esc(doc["date"])}'


def _chips(doc: dict) -> str:
    return '<div class="wl-chips" role="group" aria-label="Watchlist types">' + "".join(
        f'<button type="button" data-wl="{esc(k)}" aria-pressed="{str(i == 0).lower()}">{esc(v["label"])}<small>{esc(v["cadence"])}</small></button>'
        for i, (k, v) in enumerate(doc["lists"].items())) + "</div>"


def _num(x, fmt) -> str:
    return fmt(x) if x is not None else "–"


def _cap_note(lst: dict, doc: dict) -> str:
    if not lst.get("over_cap"):
        return ""
    cap = ((doc.get("interests") or {}).get("risk") or {}).get("tech_max")
    return (f'<p class="note">These stocks would take your technology share over your {pct(cap, 0, False) if cap else "chosen"} cap, so no other list shows them. '
            'Shown for comparison, not as new money.</p>')


def _table(lst: dict) -> str:
    if not lst["rows"]:
        return '<p class="wl-empty">Nothing fits your limits this period.</p>'
    body = "".join(
        f'<tr><th scope="row" class="tk">{esc(r["ticker"])}{OVER if r.get("over_cap") else ""}</th><td class="num r" data-l="Expected 12 m">{_num(r["expected"], lambda v: pct(v, 0))}</td>'
        f'<td class="num r" data-l="Volatility if +500 €">{_num(r["added_vol"], lambda v: f"{v * 100:+.1f} pp")}</td>'
        f'<td class="num r" data-l="Correlation to you">{_num(r["corr"], lambda v: f"{v:.2f}")}</td>'
        f'<td data-l="Theme">{esc(r.get("theme") or "–")}</td></tr>' for r in lst["rows"])
    return ('<div class="table-wrap"><table><thead><tr><th scope="col">Ticker</th><th scope="col" class="r">Expected 12 m</th>'
            '<th scope="col" class="r">Portfolio volatility if you add one step</th><th scope="col" class="r">Correlation to you</th>'
            f'<th scope="col">Theme</th></tr></thead><tbody>{body}</tbody></table></div>')


def _foot(doc: dict) -> str:
    dropped = doc.get("dropped") or []
    d = (f'<p class="note">Left out this week: {esc(", ".join(f"{x["ticker"]} ({x["why"]})" for x in dropped[:6]))}'
         f'{" and more" if len(dropped) > 6 else ""}.</p>') if dropped else ""
    return (f'<p class="note">Ranked by expected 12 m return per unit of risk, inside the limits in your interests file. Expected return from the Forecasts page maths '
            f'where the stock is on the desk, otherwise the market anchor. Research aid, not investment advice.</p>{d}')


def _record(doc: dict) -> str:
    """Our own record of past picks against SPY: only from five matured picks of a type, else how many are being tracked."""
    rec = doc.get("record")
    if not rec or not rec.get("picks"):
        return ""
    shown = [(doc["lists"][k]["label"], v) for k, v in rec["by_list"].items() if v["show"] and k in doc["lists"]]
    if not shown:
        return (f'<p class="note">Record: {rec["picks"]} picks written down since {esc(rec["first"])}; each is checked against SPY after about '
                f'{rec["days"] // 21} months. Nothing to show until five of a type have been checked.</p>')
    bits = "; ".join(f'{esc(n)}: {v["beat"]} of {v["matured"]} beat SPY, average {pct(v["mean_excess"], 1)} against it' for n, v in shown)
    return f'<p class="note">Our record, picks checked against SPY after about {rec["days"] // 21} months in euros: {bits}. Past picks, not a promise about the next.</p>'


def desk_block(doc: dict | None) -> str:
    """The Desk table version. Empty string when no watchlists have been built yet."""
    if not doc or not doc.get("lists"):
        return ""
    panes = "".join(f'<div class="wl-pane" data-wl="{esc(k)}"{"" if i == 0 else " hidden"}>{_cap_note(v, doc)}{_table(v)}</div>' for i, (k, v) in enumerate(doc["lists"].items()))
    return (f'<section class="panel" aria-labelledby="wlw-h" data-wl-root><div class="sec-head"><h2 id="wlw-h">Weekly watchlists</h2>'
            f'<p class="sub">{_updated(doc)}. Names that fit your interests and risk limits.</p></div>{_chips(doc)}{panes}{_foot(doc)}{_record(doc)}</section>')


def _card(r: dict, top: float) -> str:
    fit = max(0.0, min(1.0, r["score"] / top)) if top and r.get("score") is not None else 0.0
    return (f'<article class="wl-card"><h3><span>{esc(r["ticker"])}{OVER if r.get("over_cap") else ""}</span><span class="sub">{esc(r.get("theme") or "")}</span></h3>'
            f'<div class="sub">Fit score</div><div class="wl-meter" role="img" aria-label="Fit {fit:.0%} of the best on this list"><i style="width:{fit * 100:.0f}%"></i></div>'
            f'<p>Expected 12 m <b class="num">{_num(r["expected"], lambda v: pct(v, 0))}</b> ({esc(SOURCE.get(r.get("expected_src"), ""))}), '
            f'portfolio volatility {_num(r["added_vol"], lambda v: f"{v * 100:+.1f} pp")}, correlation {_num(r["corr"], lambda v: f"{v:.2f}")}.</p>'
            f'<p class="wl-why">{esc("; ".join(r.get("reasons") or []))}</p></article>')


def ideas_block(doc: dict | None) -> str:
    """The Ideas card version: one pane of cards per type."""
    if not doc or not doc.get("lists"):
        return ""
    panes = []
    for i, (k, v) in enumerate(doc["lists"].items()):
        top = max([r["score"] for r in v["rows"] if r.get("score") is not None] or [0])
        cards = "".join(_card(r, top) for r in v["rows"]) or '<p class="wl-empty">Nothing fits your limits this period.</p>'
        panes.append(f'<div class="wl-pane" data-wl="{esc(k)}"{"" if i == 0 else " hidden"}>{_cap_note(v, doc)}<div class="wl-cards">{cards}</div></div>')
    return (f'<section class="container sec" aria-labelledby="wli-h" data-wl-root><h2 id="wli-h">Weekly watchlists</h2>'
            f'<p class="sub">{_updated(doc)}. Picks that fit your interests and risk limits.</p>{_chips(doc)}{"".join(panes)}{_foot(doc)}{_record(doc)}</section>')
