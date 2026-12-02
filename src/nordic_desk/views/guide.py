"""The Guide panel (design round 6): a button in the masthead opens a side panel that explains the page's measures,
with the formula typeset as MathML (native in the browser, so it works offline)."""
from __future__ import annotations

from html import escape

from ..glossary import PAGES

CSS = """
.guide-btn { margin-inline-start: auto; border: var(--rule-hair) solid var(--color-accent); color: var(--color-accent); background: var(--color-paper); border-radius: var(--radius-pill); padding: var(--space-2xs) var(--space-sm); min-height: 36px; font-weight: 600; font-size: var(--text-sm); cursor: pointer; }
html.guide-open .guide-btn { display: none; }
.guide { position: fixed; inset-block-start: 0; inset-inline-end: 0; height: 100vh; height: 100dvh; width: min(420px, 100vw); z-index: 30; background: var(--color-paper); border-inline-start: var(--rule-hair) solid var(--color-rule); padding: var(--space-md) var(--space-lg); overflow-y: auto; box-shadow: -8px 0 24px color-mix(in oklab, var(--color-ink) 10%, transparent); }
.guide .gh { display: flex; align-items: start; gap: var(--space-sm); position: sticky; top: calc(var(--space-md) * -1); background: var(--color-paper); padding-block: var(--space-md) var(--space-2xs); margin-block-start: calc(var(--space-md) * -1); z-index: 1; } .guide h2 { flex: 1; }
.guide .gx { border: var(--rule-hair) solid var(--color-rule); background: var(--color-paper); border-radius: var(--radius-pill); width: 36px; height: 36px; cursor: pointer; font-size: 1.2rem; line-height: 1; }
.guide .lead { color: var(--color-muted); font-size: var(--text-sm); margin-block: var(--space-2xs) var(--space-sm); }
.guide .term { border-top: var(--rule-hair) solid var(--color-rule); padding-block: var(--space-sm); }
.guide h3 { font-size: var(--text-md); font-weight: 600; margin-bottom: var(--space-2xs); }
.guide p { font-size: var(--text-sm); color: var(--color-ink-2); } .guide p + p { margin-top: var(--space-2xs); }
.guide .fm { background: var(--color-sel); border-radius: var(--radius-card); padding: var(--space-xs) var(--space-sm); margin-block: var(--space-xs); overflow-x: auto; }
.guide math { font-size: 1.1rem; font-family: "STIX Two Math", "Cambria Math", "Latin Modern Math", serif; }
.guide .mh { font-size: var(--text-lg); margin-block: var(--space-lg) var(--space-2xs); padding-top: var(--space-sm); border-top: 2px solid var(--color-rule-2); }
.guide .foot { font-size: var(--text-xs); color: var(--color-muted); margin-top: var(--space-sm); }
html.guide-open body { padding-inline-end: 420px; }
@media (max-width: 60rem) { html.guide-open body { padding-inline-end: 0; } }
@media (max-width: 40rem) { .guide { width: 100vw; border-inline-start: 0; box-shadow: none; } }
"""
JS = """<script>(()=>{const b=document.querySelector('.guide-btn'),g=document.getElementById('guide');if(!b||!g)return;
const set=(o)=>{g.hidden=!o;document.documentElement.classList.toggle('guide-open',o);b.setAttribute('aria-expanded',o?'true':'false');if(o)g.querySelector('.gx').focus();else b.focus()};
b.addEventListener('click',()=>set(g.hidden));g.querySelector('.gx').addEventListener('click',()=>set(false));
document.addEventListener('keydown',(e)=>{if(e.key==='Escape'&&!g.hidden)set(false)})})()</script>"""


def button(page: str) -> str:
    if page not in PAGES:
        return ""
    return '<button type="button" class="guide-btn" aria-controls="guide" aria-expanded="false">Guide to this page</button>'


def panel(page: str) -> str:
    g = PAGES.get(page)
    if not g:
        return ""
    def block(t) -> str:
        return (f'<div class="term"><h3>{escape(t.name)}</h3><p>{escape(t.plain, quote=False)}</p>'
                + (f'<div class="fm" role="img" aria-label="Formula for {escape(t.name)}"><math display="block">{t.formula}</math></div>' if t.formula else "")
                + f'<p>{escape(t.read, quote=False)}</p></div>')
    terms = "".join(block(t) for t in g.terms)
    if g.methods:
        terms += ('<h3 class="mh">How it is calculated</h3><p class="lead">The models and methods behind this page, in plain words. '
                  'Each one is a simplification of the past, not a view of the future.</p>' + "".join(block(t) for t in g.methods))
    return (f'<style>{CSS}</style><aside id="guide" class="guide" aria-labelledby="guide-h" hidden>'
            f'<div class="gh"><h2 id="guide-h">Guide to this page</h2><button type="button" class="gx" aria-label="Close guide">×</button></div>'
            f'<p class="lead">{escape(g.intro)}</p>{terms}'
            '<p class="foot">Computed from past prices. Not investment advice.</p></aside>' + JS)
