"""Allocation page, round 4 (owner's layout B): put stocks in a basket with euro amounts and see what it does to the portfolio.
Left: pick (your holdings, Ideas, any US stock) and the basket; right, sticky: four numbers now → after and the weights now and
after. Every number comes from allocation.build_allocation; the bars are plain HTML. The page script only sends the basket to
the desk's own server (/api/allocation), which recomputes, saves it and rewrites this page, then reloads."""
from __future__ import annotations

import json
from pathlib import Path

from .core import esc, eur, masthead, page, pct, refresh_note
from .forecasts import CSS as FC_CSS

SCRIPT = Path(__file__).with_name("allocation.js")
NEW_ROW = 500  # euros a stock gets when it is put in the basket; the owner types the real amount
SERVER_NOTE = "Changes are recomputed by the desk’s own server: open this page from nordic-desk serve. Opened as a file, it shows the saved basket."

CSS = FC_CSS + """
.two { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 6fr); gap: var(--space-lg); align-items: start; }
.two > .side { position: sticky; top: var(--space-sm); }
.two > .main { display: grid; gap: var(--space-lg); }
@media (max-width: 1000px) { .two { grid-template-columns: 1fr; } .two > .side { position: static; } }
.card2 { border: var(--rule-hair) solid var(--color-rule); border-radius: var(--radius-card); background: var(--color-paper); padding: var(--space-md); display: grid; gap: var(--space-sm); align-content: start; }
.card2 h2 { font-size: var(--text-lg); margin: 0; }
.ctl-l { display: block; font-size: var(--text-sm); color: var(--color-muted); margin-bottom: var(--space-2xs); }
.pick { display: grid; gap: var(--space-sm); }
.chips { display: flex; flex-wrap: wrap; gap: var(--space-2xs); }
.chip, .btn { border: 0; border-radius: var(--radius-pill); padding: 0 var(--space-sm); min-height: 40px; background: var(--color-paper-2); color: var(--color-ink-2);
  font: inherit; font-size: var(--text-sm); white-space: nowrap; cursor: pointer; }
.chip[aria-pressed=true] { background: var(--color-accent); color: var(--color-accent-ink); }
.btn.lnk2 { color: var(--color-accent); }
.chip:disabled, .btn:disabled, .bk input:disabled, .x:disabled { opacity: .6; cursor: progress; }
.addf { display: flex; gap: var(--space-xs); }
.addf input { flex: 1; min-width: 0; font: inherit; min-height: 44px; padding: 0 var(--space-sm); border: var(--rule-hair) solid var(--color-rule-2);
  border-radius: var(--radius-pill); background: var(--color-paper); color: var(--color-ink); }
.bkh { display: flex; justify-content: space-between; align-items: baseline; gap: var(--space-sm); }
.tot { font: 600 var(--text-lg) var(--font-num); white-space: nowrap; }
.bk { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; gap: var(--space-sm); align-items: center; padding-top: var(--space-xs); border-top: var(--rule-hair) solid var(--color-rule); }
.bk .t { font: 600 var(--text-md) var(--font-num); display: block; } .bk .sec { font-size: var(--text-xs); color: var(--color-muted); }
.bk .out { font-size: var(--text-xs); color: var(--color-down); display: block; }
.amt { display: inline-flex; align-items: center; gap: 6px; border: var(--rule-hair) solid var(--color-rule-2); border-radius: var(--radius-card); padding: 0 var(--space-xs); background: var(--color-paper); }
.amt span { color: var(--color-muted); }
.amt input { width: 5.5rem; min-height: 40px; border: 0; background: none; font: var(--text-md) var(--font-num); text-align: end; color: var(--color-ink); }
.x { border: 0; background: var(--color-paper-2); border-radius: 50%; width: 40px; height: 40px; font-size: 18px; color: var(--color-ink-2); cursor: pointer; }
.empty { color: var(--color-ink-2); font-size: var(--text-sm); margin: 0; }
.card2 .empty { display: block; }  /* the Forecasts .empty is a grid, which split the sentence */
.foot-row { display: flex; flex-wrap: wrap; gap: var(--space-xs); align-items: center; }
.srv { font-size: var(--text-sm); color: var(--color-muted); margin: 0; } .srv.err { color: var(--color-down); }
.q { color: var(--color-ink-2); font-size: var(--text-sm); margin: 0; }
.kpis { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }
.kpis > div { padding: var(--space-sm) var(--space-sm) var(--space-sm) 0; display: grid; gap: 2px; align-content: start; }
.kpis > div:nth-child(even) { border-inline-start: var(--rule-hair) solid var(--color-rule); padding-inline-start: var(--space-md); }
.kpis > div:nth-child(n+3) { border-top: var(--rule-hair) solid var(--color-rule); }
.kpis .l { font-size: var(--text-sm); color: var(--color-muted); }
.kpis .v { font: 500 var(--text-xl)/1.15 var(--font-num); }
.kpis .s { font-size: var(--text-xs); color: var(--color-muted); }
@media (max-width: 520px) { .kpis .v { font-size: var(--text-md); } }
.wts { display: grid; gap: var(--space-xs); margin: 0; }
.w { display: grid; grid-template-columns: 4.5rem minmax(0, 1fr) auto; gap: var(--space-xs); align-items: center; }
.w .t { font: 600 var(--text-sm) var(--font-num); }
.w .bars { display: grid; gap: 2px; }
.w .bars i { display: block; height: 10px; border-radius: 2px; min-width: 0; }
.w .n { background: var(--color-s5); } .w .a { background: var(--color-accent); }
.w .e { font: var(--text-xs) var(--font-num); color: var(--color-ink-2); white-space: nowrap; text-align: end; }
.w .e b { color: var(--color-up); font-weight: 600; }
.lg { display: flex; flex-wrap: wrap; gap: var(--space-2xs) var(--space-md); font-size: var(--text-xs); color: var(--color-muted); }
.lg i { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-inline-end: 4px; vertical-align: -1px; }
.warnline { font-size: var(--text-sm); border-inline-start: 3px solid var(--color-own); padding-inline-start: var(--space-sm); color: var(--color-ink-2); margin: 0; }
.nw { white-space: nowrap; }
"""


def _key(a: float, b: float | None, d: int = 1, sign: bool = False) -> str:
    return pct(a, d, sign) if b is None else f"{pct(a, d, sign)} → {pct(b, d, sign)}"


def _kpis(d: dict, a: str | None) -> str:
    f = d["facts"]
    aft = lambda k: (f.get(k) or {}).get(a) if a else None  # noqa: E731
    held = f.get("has_holdings", True)
    now = (lambda x: x) if held else (lambda x: None)
    top_n, top_a = f.get("top_now") or {}, (f.get("top_after") or {}).get(a) if a else None
    vol_n, ret_n = f["vol_now"], f["ret_now"]

    def tile(label, now_v, after_v, sub, d_=1, sign=False):
        if now_v is None and after_v is None:
            v = "–"
        elif now_v is None:
            v = pct(after_v, d_, sign)
        else:
            v = _key(now_v, after_v, d_, sign)
        return f'<div><span class="l">{label}</span><span class="v">{v}</span><span class="s">{sub}</span></div>'
    tmax = d.get("settings", {}).get("tech_max")
    tn, ta = top_n.get("ticker") if held else None, (top_a or {}).get("ticker")
    top_sub = esc(f"{tn} → {ta}" if tn and ta and tn != ta else (ta or tn or ""))
    return ('<div class="kpis" id="al-facts">'
            + tile("Expected volatility", now(vol_n) if held else None, aft("vol_after"), "a year")
            + tile("Expected return, 12 m", now(ret_n) if held else None, aft("ret_after"), "model, not a promise", sign=True)
            + tile("Technology", f["tech_now"], aft("tech_after"), f"of the whole account{f'; cap {pct(tmax, 0, False)}' if tmax else ''}", 0)
            + tile("Largest weight", top_n.get("w") if held else None, (top_a or {}).get("w") if a else None, top_sub or "&nbsp;", 0)
            + "</div>")


def _weights(d: dict, a: str | None) -> str:
    rows = [r for r in d["rows"] if r["now"] > 0 or (a and r["after"].get(a, 0) > 0)]
    if not rows:
        return '<p class="empty">No weights yet.</p>'
    after = lambda r: r["after"][a] if a else r["now"]  # noqa: E731
    rows.sort(key=lambda r: (-after(r), -r["now"], r["ticker"]))
    top = max(max(r["now"], after(r)) for r in rows) or 1
    out = []
    for r in rows:
        add = r["buy"].get(a, 0) if a else 0
        e = pct(r["now"], 0, False) if not a else f'{pct(r["now"], 0, False)} → {pct(after(r), 0, False)}' + (f' <b>+{eur(add)}</b>' if add >= 1 else "")
        out.append(f'<div class="w" data-t="{esc(r["ticker"])}"><span class="t">{esc(r["ticker"])}</span><span class="bars">'
                   f'<i class="n" style="width:{100 * r["now"] / top:.1f}%"></i>'
                   + (f'<i class="a" style="width:{100 * after(r) / top:.1f}%"></i>' if a else "")
                   + f'</span><span class="e">{e}</span></div>')
    lg = '<p class="lg"><span><i class="n" style="background:var(--color-s5)"></i>Now</span>' + (
        '<span><i style="background:var(--color-accent)"></i>After the basket</span>' if a else "") + "</p>"
    return f'<figure class="wts" id="al-weights" aria-label="Weights of each stock in the modelled portfolio, now{" and after the basket" if a else ""}">{"".join(out)}</figure>{lg}'


def _chips(d: dict, basket: dict) -> str:
    def group(name, rows):
        if not rows:
            return ""
        b = "".join(f'<button type="button" class="chip" data-t="{esc(r["ticker"])}" aria-pressed="{str(r["ticker"] in basket).lower()}">{esc(r["ticker"])}</button>'
                    for r in rows)
        return f'<div><span class="ctl-l">{name}</span><div class="chips" role="group" aria-label="{name}">{b}</div></div>'
    rows = d["rows"]
    return (group("Yours", [r for r in rows if r["group"] == "held"])
            + group("Ideas", [r for r in rows if r["group"] == "idea" and not r.get("searched")]))


def _basket(d: dict, basket: dict) -> str:
    by = {r["ticker"]: r for r in d["rows"]}
    out = {x["ticker"]: x["why"] for x in d.get("left_out") or []}
    rows = []
    for t, amt in basket.items():
        r = by.get(t)
        what = ("searched" if r.get("searched") else "yours" if r["group"] == "held" else "idea") if r else "searched"
        sub = f'{esc(r.get("sector") or "Other")} · {what}' if r else what
        miss = f'<span class="out">Not modelled ({esc(out.get(t, "no euro prices"))}): its euros are counted as cash.</span>' if not r else ""
        rows.append(f'<div class="bk" data-t="{esc(t)}"><div><span class="t">{esc(t)}</span><span class="sec">{sub}</span>{miss}</div>'
                    f'<span class="amt"><span aria-hidden="true">€</span><input type="number" inputmode="numeric" min="1" max="1000000" step="1" '
                    f'value="{int(amt)}" aria-label="{esc(t)}, euros"></span>'
                    f'<button type="button" class="x" data-act="drop" aria-label="Remove {esc(t)}">×</button></div>')
    return "".join(rows)


def _fill(d: dict, card_default: int) -> tuple[int, str]:
    amounts = [int(x) for x in d["amounts"]]
    f = card_default if card_default in amounts else amounts[0]
    split = [(r["ticker"], int(r["model_buy"][str(f)])) for r in d["rows"] if r.get("model_buy", {}).get(str(f), 0) >= 1]
    return f, ",".join(f"{t}:{a}" for t, a in sorted(split, key=lambda kv: -kv[1]))


def allocation_page(d: dict, card_default: int, today: str | None = None) -> str:
    head = masthead("Allocation", {"close": d.get("close")})
    foot = ('<footer class="foot"><div class="container"><p>Prices and EUR/USD from Yahoo Finance; holdings from the Nordnet report; '
            'expected returns from the Forecasts page (Black–Litterman on Ledoit–Wolf covariance).</p><p>Not investment advice.</p></div></footer>')
    title = '<header class="fc-head"><h1>Allocation</h1><p class="sub">Put stocks in a basket with euro amounts and see how your portfolio changes. Buys only.</p>'
    if not d.get("available"):
        body = head + f'<main class="container fc">{title}</header><p>{esc(d.get("why") or "No allocation yet.")}</p></main>' + foot
        return page("Allocation", "A basket of buys and what it does to the portfolio.", "huurre", "", CSS, body)
    basket = {str(t): int(a) for t, a in (d.get("basket") or {}).items()}
    total = int(d.get("total") or sum(basket.values()))
    a = str(total) if total and str(total) in [str(x) for x in d["amounts"]] else None  # the numbers after the basket
    ref_line, ref_warn = refresh_note(d.get("refreshed"), today)
    asof = (f'<p class="asof">Prices to {esc(d["close"])}'
            f'{f" · holdings as of {esc(d["holdings_as_of"])}" if d.get("holdings_as_of") else ""}{ref_line}</p>' + ref_warn)
    fill_amt, fill = _fill(d, card_default)
    notes = "".join(f'<p class="warnline">{esc(n)}</p>' for n in [*d.get("notes", []), *((d.get("edit_notes") or {}).get(a) or [])]
                    if not n.startswith("Your ") and "model’s own split" not in n)  # round-3 edit notes do not apply to a basket
    left = [x for x in d.get("left_out") or [] if x["ticker"] not in basket]
    if left:
        notes += '<p class="warnline">Left out: ' + "; ".join(f'{esc(x["ticker"])} ({esc(x["why"])})' for x in left) + "</p>"
    rows = _basket(d, basket)
    empty = (f'<p class="empty">Empty. Pick stocks above, or fill it with the model’s split of <span class="nw">{eur(fill_amt)}</span>.</p>'
             if not basket else "")
    q = ("Now → after buying the basket, the modelled holdings in euros."
         if a else "Today. Put stocks in the basket to see the change.")
    body = f"""{head}<main class="container fc">
{title}{asof}</header>
{notes}
<div class="two">
<div class="main">
<section class="card2" aria-labelledby="al-pick-h"><h2 id="al-pick-h">Add to the basket</h2><div class="pick" id="al-pick">{_chips(d, basket)}
<form class="addf" id="al-addf" role="search"><label class="ctl-l" for="al-add" style="position:absolute;left:-9999px">Any US stock or ETF</label>
<input id="al-add" list="al-addl" autocomplete="off" placeholder="Any US stock or ETF: name or ticker" maxlength="40"><datalist id="al-addl"></datalist>
<button class="btn" type="submit">Add</button></form></div></section>
<section class="card2" aria-labelledby="al-bk-h" id="al-basket"><div class="bkh"><h2 id="al-bk-h">Your basket</h2><span class="tot" id="al-total">{eur(total)}</span></div>
{rows}{empty}
<div class="foot-row"><button type="button" class="btn lnk2" data-act="fill" data-fill="{esc(fill)}">Fill with the model’s split of {eur(fill_amt)}</button>
{'<button type="button" class="btn" data-act="clear">Clear</button>' if basket else ""}</div>
<p class="srv" id="al-srv" role="status">{SERVER_NOTE}</p></section>
</div>
<div class="side"><section class="card2" aria-labelledby="al-eff-h"><h2 id="al-eff-h">What the basket does to your portfolio</h2><p class="q">{q}</p>
{_kpis(d, a)}{_weights(d, a)}</section></div>
</div>
</main>{foot}
<script type="application/json" id="al-data">{json.dumps({"basket": basket, "new_row": NEW_ROW}).replace("</", "<\\/")}</script>
<script>{SCRIPT.read_text(encoding="utf-8")}</script>"""
    return page("Allocation", "A basket of buys and what it does to the portfolio.", "huurre",
                "two columns: basket left, effect right; plain HTML bars, no chart library", CSS, body)
