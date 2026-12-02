# Keyboard access round: plan (2026-11-27)

Status: plan only, nothing built. Branch off `main`, one PR per step below. Written so any agent (Claude Code, Codex, Gemini, Copilot) or person can pick it up without the Claude plugin that prompted it. The rules from the plugin skill are copied into "Rules" so they travel with the repo.

## Why

Nordic Desk is a personal desk used on a PC and a phone. Round 6 (`reports/round6/`) found keyboard gaps while reviewing for novices. Keyboard access also helps the owner: fast stock search, no mouse for tables, screen-reader friendly pages. All pages are rendered by Python in `src/nordic_desk/views/`; behaviour is a few small scripts (`analysis.js`, `forecasts.js`, `stocksearch.js`, `allocation.js`, `importpage.js`, inline script in `guide.py`).

## Rules (copied from the keyboard skill; follow them in every step)

1. Everything operable by mouse works with Tab, Shift+Tab, Enter and Space. Custom widgets carry the right role. No hover-only actions without a keyboard equivalent.
2. Never `outline: none` without an immediate replacement. One system-wide ring: `:focus-visible { outline: 2px solid var(--color-focus); outline-offset: 2px; }` (already in `views/core.py`). Ring contrast is at least 3:1 against its background in both themes (Huurre and Aamu).
3. Modal surfaces trap Tab inside, close on Escape, and put focus back on the control that opened them. Non-modal docked panels do not trap but still restore focus on close.
4. Tab order equals reading order. A skip link is the first focusable element. In groups of related controls (toolbar, tabs, segmented buttons, grid rows) one item has `tabindex="0"` and arrows move between them.
5. Shortcuts never override browser keys. Plain-key shortcuts only when focus is not in a text field. Show them in the control's tooltip or label.
6. Respect `prefers-reduced-motion` for any new motion.

## Audit: what is already good

- Global `:focus-visible` ring with `--color-focus` (`core.py:62`), `.chip`, `.theme`, `.amt` variants.
- Forecasts stock drawer: `role="dialog"`, `aria-modal`, Tab trap, Escape, restores focus (`forecasts.js` about line 254-265).
- Stock search combobox: `role="combobox"`, listbox, Escape, live status (`stocksearch.py/.js`).
- Analysis price chart: focusable, arrow keys read a day (`analysis.js:165`); signal cells open their tip on focus (`analysis.py:366`).
- Live regions on search status, forecast summary, Impact scenario.

## Audit: gaps (ordered by value)

1. **No skip link.** `core.masthead()` puts the logo and nine nav links before the content on every page. Add "Skip to main content" as the first element and an `id="main"` target on each page (`core.page` and `today.py`).
2. **Guide panel on phone behaves as a modal without being one.** Under 40rem it covers the page (`guide.py`, `width: 100vw`) but Tab still reaches the page behind it. Desktop docked mode is fine. On phone: `role="dialog" aria-modal="true"`, trap Tab, make the page `inert` while open. Keep Escape and focus return (already there).
3. **Focus rings drift.** Offsets and colours differ per component (`forecasts.py:31-32`, `core.py:136`, `cards.py:33`). Collapse into tokens `--focus-offset` / `--focus-offset-inset` and use them everywhere; check 3:1 on the Aamu theme.
4. **Analysis "boxes" are focusable `div`s** (`analysis.py:154`, `tabindex="0"`, no role). Make them real `button`s (or `role="button"` with Enter/Space) that open the explanation popover; Escape closes and returns focus. Same check for the info icons.
5. **Signal screener table.** One tab stop per cell (`analysis.py:319`) means a stock row costs many Tabs. Use a roving grid: one tab stop for the table, arrows move cell to cell, Enter opens the stock page.
6. **Forecasts segmented controls** (`.seg`, `aria-pressed`) and Ideas group buttons: make them a toolbar or tablist with roving `tabindex` and arrow keys, instead of every button being a tab stop.
7. **Sortable tables** (calls ledger, Ideas) need `aria-sort` on headers and header buttons reachable by keyboard. Check each; fix where missing.
8. **Basket on Allocation**: adding and removing stocks must work without a pointer and announce the result in a live region; verify and fix.
9. **Shortcuts (optional, last).** `/` focuses the stock search on Forecasts, Analysis and Allocation; `?` opens the Guide; Escape closes whatever is open. List them in the Guide.
10. **Collapsible `details` sections** on Forecasts: confirm summary toggles on Enter and Space and the key figure is inside the summary text so screen readers read it.

## Redesign candidates (decide with the owner, mockups first)

These need a visual decision, not just markup. Follow the repo flow: mockups at 1280 and 390 px, owner picks, then build.

- **Masthead:** where the skip link shows, and whether the phone nav row becomes a menu button (roving focus) or stays a scroll row.
- **Guide panel on phone:** full-screen sheet with visible Close at the top, or bottom sheet.
- **Analysis screener:** a visible "row focus" state that reads as a row highlight, not only a ring, since the grid has one tab stop.
- **Focus ring look on Aamu:** the warm theme may need a darker ring colour.
- **Keyboard hints:** where shortcuts show (Guide only, or a small `?` in the bar).

## Steps (one PR each, test-first)

| # | Step | Files | Tests (invented data only) |
|---|------|-------|------|
| 0 | Write `.ux-profile.md` at repo root: ring 2px / offset 2px / 3:1, touch target 44 px, themes Huurre + Aamu, phone 390 px. Tracked, no private data. | new file | none |
| 1 | Skip link + `id="main"` on every page | `core.py`, `today.py`, pages | render each page; assert first focusable is the skip link and target exists |
| 2 | Focus ring tokens, remove one-off rings | `core.py`, `forecasts.py`, `cards.py` | CSS contains no `outline: none`/`0` without a `:focus-visible` or `:focus-within` replacement |
| 3 | Guide modal on phone | `guide.py` | script test via Playwright: Tab stays inside, Escape returns focus |
| 4 | Analysis boxes to buttons, info popover keys | `analysis.py`, `analysis.js` | rendered HTML has no `div tabindex`; popover test |
| 5 | Roving grid for screener, toolbar for `.seg` and Ideas groups | `analysis.js`, `forecasts.js`, `cards.py` | arrow key tests |
| 6 | `aria-sort`, basket announcements | table views, `allocation.js` | HTML assertions |
| 7 | Shortcuts (optional) | `stocksearch.js`, `guide.py` | key tests |

Verify each step in a browser at 1280 and 390 px with the keyboard only (Tab through the whole page, open and close every overlay), in both themes. Headless Chrome has a 504 px minimum window: use Playwright `browser_resize` or a 390 px iframe.

## Continuing in Codex or another environment

1. Read `AGENTS.md`, then this file. Nothing here depends on Claude-only tools.
2. `uv sync`, then run only the test file you touch (`uv run --no-sync pytest tests/test_views_*.py -q`). Never two pytest processes at once. The full suite takes about 7 minutes.
3. Start a branch off `main` named `keyboard-step-N`, implement one step, write the failing test first, open a PR, merge with a merge commit. Commit and push only when the owner asks.
4. Rules in this file are the whole spec for keyboard behaviour. If you have the Claude plugin `vectorlab-ux-skills`, `/keyboard` states the same rules; you do not need it.
5. Update `ROADMAP.md` (mark the step) and the "State" section of `START_HERE.md` at the end of each PR so the next agent starts from the truth.
6. Privacy rules in `AGENTS.md` apply: invented prices in tests, no holdings in docs or screenshots.
