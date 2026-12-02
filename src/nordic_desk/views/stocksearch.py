"""Search box markup, style and script shared by Forecasts and Analysis (combobox over desk stocks + the US symbol list)."""
from __future__ import annotations

from pathlib import Path

from .core import esc

SCRIPT = Path(__file__).with_name("stocksearch.js")

CSS = """
.ss { position: relative; width: min(34rem, 100%); }
.ss input { width: 100%; font: inherit; color: var(--color-ink); background: var(--color-paper); border: var(--rule-hair) solid var(--color-rule-2);
  border-radius: var(--radius-pill); min-height: 44px; padding: 0 var(--space-sm) 0 36px; }
.ss::before { content: ""; position: absolute; left: 13px; top: 15px; width: 11px; height: 11px; border: 2px solid var(--color-muted); border-radius: 50%; pointer-events: none; }
.ss::after { content: ""; position: absolute; left: 25px; top: 27px; width: 6px; height: 2px; background: var(--color-muted); transform: rotate(45deg); pointer-events: none; }
.ss input:disabled { color: var(--color-muted); }
.ss-list { position: absolute; left: 0; right: 0; top: calc(100% + 6px); z-index: 10; margin: 0; padding: var(--space-2xs) 0; list-style: none; max-height: min(60vh, 440px); overflow-y: auto;
  background: var(--color-paper); border: var(--rule-hair) solid var(--color-rule-2); border-radius: var(--radius-card);
  box-shadow: 0 12px 32px -12px color-mix(in oklab, var(--color-ink) 35%, transparent); min-width: min(30rem, calc(100vw - 32px)); }
.ss-list[hidden] { display: none; }
.ss-h { padding: var(--space-xs) var(--space-sm) 2px; font-size: var(--text-xs); color: var(--color-muted); }
.ss-msg { padding: var(--space-xs) var(--space-sm); font-size: var(--text-sm); color: var(--color-ink-2); }
.ss-list [role="option"] { display: flex; gap: var(--space-sm); align-items: baseline; padding: var(--space-xs) var(--space-sm); min-height: 40px; cursor: pointer; font-size: var(--text-sm); }
.ss-list [role="option"] .tk { min-width: 4.5em; } .ss-list .nm2 { min-width: 0; overflow-wrap: anywhere; }
.ss-list [role="option"] .meta { margin-inline-start: auto; color: var(--color-muted); font-size: var(--text-xs); white-space: nowrap; }
.ss-list [role="option"]:hover, .ss-list [aria-selected="true"] { background: var(--color-sel); }
.ss-status { font-size: var(--text-sm); color: var(--color-ink-2); display: flex; flex-wrap: wrap; gap: 4px var(--space-2xs); align-items: center; margin-top: var(--space-2xs); }
.ss-status[hidden] { display: none; }
.ss-spin { width: 14px; height: 14px; border: 2px solid var(--color-rule-2); border-top-color: var(--color-accent); border-radius: 50%; animation: ss-rot .8s linear infinite; }
@keyframes ss-rot { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .ss-spin { animation: none; } }
"""


def search_box(input_id: str, label: str) -> str:
    """A labelled combobox; the page script calls window.stockSearch on it."""
    return (f'<label for="{esc(input_id)}" class="ctl-l">{esc(label)}</label>'
            f'<div class="ss"><input id="{esc(input_id)}" type="text" role="combobox" aria-autocomplete="list" aria-expanded="false" '
            f'aria-controls="{esc(input_id)}-list" autocomplete="off" spellcheck="false" placeholder="Name or ticker, any US stock or ETF">'
            f'<ul id="{esc(input_id)}-list" class="ss-list" role="listbox" aria-label="{esc(label)}" hidden></ul></div>'
            f'<p class="ss-status" id="{esc(input_id)}-status" aria-live="polite" hidden></p>')


def script() -> str:
    return SCRIPT.read_text(encoding="utf-8")
