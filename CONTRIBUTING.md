# Contributing (people and agents)

Works the same for Claude Code, Codex/ChatGPT, Gemini, Copilot and humans. Read `AGENTS.md` first; it is the single source of truth.

1. **Pick work** from a GitHub Issue (label `agent-ready` = scoped enough to start) or `ROADMAP.md`.
2. **Branch** off `main`: `feat/<topic>`, `fix/<topic>`, `docs/<topic>`.
3. **Bigger work:** short spec in `docs/superpowers/specs/`, plan in `plans/`, then tests first.
4. **Tests:** `uv run --no-sync pytest -q path/to/test_file.py` while working; the full suite takes about 7 min and runs in CI.
5. **PR** into `main` using the template; merge with a merge commit. Link the issue (`Closes #n`).
6. **Privacy (every agent, every time):** never commit real holdings, amounts, results, account numbers or personal email. Real data lives only in git-ignored `config/*.local.*`, `data/`, `out/`, `profiles/`. Tests use invented values only. CI scans for this.
7. Pages cite their data sources, say they are not investment advice, and never promise returns.
