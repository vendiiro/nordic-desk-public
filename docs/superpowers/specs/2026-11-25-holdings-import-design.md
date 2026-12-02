# Bring your own holdings: design (draft, 2026-11-25)

Goal: anyone loads their Nordnet holdings (PDF or CSV) and the whole dashboard is built from that file. The owner's setup becomes one profile among others.

## Decision (owner)
One **profile folder** per holdings file: `profiles/<name>/` (git-ignored) holds `holdings.local.toml`, `instruments.local.toml` (name to ticker overrides), `goals.local.toml`, `data/`, `out/`. Shared, non-private config (`analysis.toml`, `signals.toml`, `ideas.toml`) stays in `config/`.

## Current state (checked in code)
- `nordnet.parse_report` reads only the Finnish PDF report; name to ticker comes from `config/instruments.toml`. No holdings CSV import. The CSV `read_export` is the daily-development record (time-weighted return), not holdings.
- Paths are hard-coded relative defaults (`config/...`, `data/`, `out/`) in `config.py` and the modules.

## Design
1. **Profile root.** `--profile <name>` (or `NORDIC_DESK_PROFILE`) resolves all private paths to `profiles/<name>/`; default stays today's layout so the owner's setup works unchanged.
2. **Importer** `nordic-desk import <file> --profile <name>`: detects PDF vs CSV and the language (fi/sv/en header words), returns `Holdings` plus a list of **unresolved names**.
3. **Ticker resolution.** Known names via instruments maps; unknown ones are suggested from the universe lists (`universe.py`, ticker search only, no amounts leave the machine) and confirmed by the user into `instruments.local.toml`. Never guess silently; unresolved positions are shown as "not analysed".
4. **Build.** `update`, `build`, `site` read the profile; pages show no owner-specific names. Empty or tiny portfolios get honest empty states.
5. **Later:** an upload view in `serve` on top of the same importer.

## Tests (invented data only)
Parser fixtures for each language and CSV layout, unresolved-name flow, profile path resolution, a smoke build on a fixture profile, and a check that nothing under `profiles/` is tracked.

## Open questions
- Which Nordnet CSV layouts exist for holdings (need one invented sample per layout from the owner's export headers, headers only).
- Mockup for the import/confirm-tickers view before any UI build (check 1280 and 390 px).
