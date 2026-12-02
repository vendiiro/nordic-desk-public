# Bayesian GBM forecast fan

Owner chose (2026-11-30) to build a Bayesian GBM first among the forecast models in the plan doc.

Model: daily log returns x ~ N(mu, s2). Prior mu | s2 ~ N(m0, s2/k0), s2 ~ InvGamma(a0, b0), with
m0 = anchor drift / 252, k0 = drift_years * 252, a0 = vol_years * 252 / 2 + 1, b0 = (a0 - 1) * vol^2 / 252
(prior mean variance = vol^2 / 252). Conjugate update gives (mn, kn, an, bn). The log growth over T days is
Student t with 2*an degrees of freedom, location mn*T and scale^2 = bn/an * (T + T^2/kn): the T^2/kn term is the
drift uncertainty, which dominates on long horizons and short histories.

Plain GBM (normal log growth) is kept beside it as a baseline.

Not in this step: the analyst target as an extra observation, the point-in-time comparison on the Forecasts page,
and showing the fan on pages. Those follow as separate PRs (see the plan doc).
