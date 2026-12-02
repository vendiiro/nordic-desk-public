---
name: portfolio-backtest
description: Runs leakage-safe portfolio backtests with rolling windows, TimeSeriesSplit, transaction costs, turnover and net metrics. Use for DDIF portfolio notebooks.
---

# Portfolio backtest

- Built on the reference code in `ddif/reference/simple-portfolio-code`.
- Use rolling windows with TimeSeriesSplit; never fit on future data.
- Report net-of-cost metrics and turnover, not only gross returns.
- Out of scope (course CLAUDE.md): window-length robustness and the vol-normalised variant.
