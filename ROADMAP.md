# Roadmap

Short overview of what is built and what is next. Detail lives in GitHub Issues (labels `idea`, `feature`, `bug`, `agent-ready`; milestones per theme) and in `docs/superpowers/specs/` + `plans/`.

## Where things stand (2026-11-25)
- `main` has everything up to PR 14's base. Open: PR 15 (agent workflow + holdings import), PR 14 (allocation page).
- Import work: design and plan in `docs/superpowers/specs/2026-11-25-holdings-import-design.md` and `plans/2026-11-25-holdings-import.md`. Done: profiles, importer, tickers, import API, Import page. Next: build/update/site for a profile after saving, fresh review.
- How to work: `AGENTS.md` (rules) then `CONTRIBUTING.md` (steps). New session: read those, `START_HERE.md`, this file, then pick an Issue or the "Now" list.

## Now
- Allocation page redesign (PR 14).
- **Bring your own holdings:** load a Nordnet PDF or CSV into a profile, and the dashboard follows (spec: `docs/superpowers/specs/2026-11-25-holdings-import-design.md`).
- **Agent workflow:** one source of truth for every agent (this file, AGENTS.md, CONTRIBUTING.md, CI).

## Next
- Weekly automatic refresh of Ideas cards on the owner's PC.
- Stress tests; Black-Litterman refinements.

## Ideas (promote to an issue when picked up)
- Add a searched stock to the watchlist from the Forecasts page.
- More broker formats beyond Nordnet.
