# Guide panel: every page explains its own measures (design round 6, foundation)

Source: round 6 review (one reviewer per page, novice-investor lens). Owner's picks: a "Guide to this page" panel on every page; formulas typeset; models explained.

## What it is

- A "Guide to this page" button in the masthead opens a right-hand panel. The page narrows beside it (no overlap above 60 rem; a full-width sheet on the phone) and each side scrolls on its own. The button hides while the panel is open; × and Esc close it.
- Content comes from one place, `glossary.py`: per page an intro, terms (what it is in plain words, how to read the number, optional formula) and "How it is calculated" (models and methods: EWMA, GARCH-t, Markov regimes, block bootstrap, best-calibrated model, Kupiec/Christoffersen, Black–Litterman, Ledoit–Wolf, combined expected return, volatility sizing, point-in-time back-test).
- Formulas are MathML (native in the browser, no library, works offline). Text inside a formula must sit in token elements (`mtext`, `mi`, `mn`, `mo`) or the browser drops it; a test checks every formula.
- `views/guide.py` renders button and panel; `core.masthead(current, meta, root, guide=None)` adds them. Today passes `guide="Today"`.

## Rules

- Past data only; no promise wording (tested). Not investment advice line in the panel foot.
- Same Huurre tokens in both themes.

## Not in this round

Own numbers as examples inside the panel; `?` bubbles beside terms that open the right entry; takeaway chart titles, phone tables and per-page copy fixes (see the round 6 review).
