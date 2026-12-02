---
name: bayes-mcmc-workflow
description: Runs and checks Bayesian MCMC analyses (multi-chain R-hat and ESS, burn-in and thinning, pCN vs random-walk Metropolis, Matérn GP helpers). Use for Bayesian estimation notebooks.
---

# Bayes MCMC workflow

- Run multiple chains; report split-R-hat and ESS.
- Check burn-in, chain length and thinning before interpreting results.
- Use pCN for function-space GP priors; random-walk Metropolis (RWMH) as a baseline.
- Shared helpers (course CLAUDE.md, bcpe): grid N=101, h=0.01, ell=0.1, sigma_n=0.05. Keep them consistent across exercise sets.
- Verification: run the notebook top to bottom and compare numbers with the report.
