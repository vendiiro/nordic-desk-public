# Project skills

Skills for working on Nordic Desk. Claude Code loads each folder here that holds a `SKILL.md`. In a new session or on another machine, say: "read `.claude/skills/README.md` and use the skills listed there".

Plugin skills (`superpowers:*`, `data:*`, `claude-md-management:*`) are not copied here. `.claude/settings.json` enables their plugins and names the marketplaces.

| Area | Skills | Use for |
|---|---|---|
| Front-end | `impeccable`, `scientific-visualization` | Huurre pages (AGENTS.md: design work goes through `impeccable`), fan chart and other figures |
| Model validation | `statsmodels`, `scikit-learn`, `portfolio-backtest`, `bayes-mcmc-workflow`, `scientific-critical-thinking` | Walk-forward checks with no look-ahead, calibration and coverage tests, survivorship and overfit review |
| Review and trim | `ponytail`, `ponytail-review`, `ponytail-audit`, `ponytail-debt`, `ponytail-gain`, `ponytail-help` | Smallest change, code review, bloat audit |
| Token saving | `caveman`, `caveman-commit`, `caveman-review`, `caveman-compress`, `caveman-stats`, `caveman-help` | Short replies, short commit messages, compressing memory files |

## Not copied

- `token-optimizer` needs its own installed scripts (about 13 MB), so a copy of the skill would not run. Install it as a plugin on each machine.
- Plugin skills such as `superpowers:test-driven-development`, `superpowers:writing-plans`, `data:validate-data` and `data:statistical-analysis` come through `.claude/settings.json`.

## Rules

- Skills are tooling only. No holdings values, amounts, account numbers or personal email go in this folder (AGENTS.md, Privacy).
- Other agents (Codex, Gemini) do not read `.claude/skills`. AGENTS.md points them here.
