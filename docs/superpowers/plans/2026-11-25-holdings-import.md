# Holdings import: plan (2026-11-25)

Design: `docs/superpowers/specs/2026-11-25-holdings-import-design.md`. Layout picked by the owner: three steps (add files, check what we read, build) with four fact tiles (positions, value, cash, history) above the check table. Mockups: `/mnt/project-files/mockups/import/`.

Files seen (formats only, no values in the repo): holdings PDF "Salkkuraportti" (Finnish; name, market price, cost price, quantity, value EUR, result, share; cash row "Likvidit varat"), and the daily-development CSV (UTF-8 or UTF-16, tab or semicolon, comma decimals; date, value, daily %, cumulative %, daily EUR, cumulative EUR, net deposits). The existing parser reads both for the owner. Position history needs Nordnet's transactions export: later phase.

Each task: failing test first (invented data), then code, run only that test file.

1. **Profile paths** (`profile.py`): `--profile`/`NORDIC_DESK_PROFILE` resolves config/data/out roots; default unchanged. Tests: default layout, named profile, path-escape rejected.
2. **Format detection** (`nordnet.py`): PDF vs CSV, encoding and delimiter sniffing, header-word language (fi/sv/en), clear error for unknown layouts. Tests: invented fixtures per layout.
3. **Importer result**: `import_files()` returns `Holdings` + unresolved names + file summaries; tolerant of a CSV only or a PDF only.
4. **Ticker resolution**: instruments map, then universe suggestions (ticker search only), confirmed choices saved to `instruments.local.toml`; "not tracked" keeps the position out of the analysis but in totals.
5. **Server API** (`server.py`): `/api/import` (upload, parse, return summary), `/api/import/confirm`, `/api/import/build` (runs build for the profile). Files only handled in memory/profile folder; same `X-Desk` guard as other APIs.
6. **Import page** (`views/importpage.py` + small js): Huurre tokens, steps layout, four tiles, empty/error states, 1280 and 390 px checks with Playwright; no real data in screenshots.
7. **Build for a profile**: smoke build on a fixture profile; pages free of owner-specific names.
8. Docs: README/AGENTS note, ROADMAP tick; CI privacy check covers `profiles/`.
9. Fresh whole-branch review, fix Critical/Important findings test-first, then PR (only on owner's go-ahead).

Conflict care: another thread edits allocation files and START_HERE; this work touches `nordnet.py`, `server.py`, `config.py`, new files, and the nav in `views/core.py` (one line).
