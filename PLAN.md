# Options pricing and implied volatility surface

Build a Python library for vanilla option pricing, then use it to reconstruct the SPX implied volatility surface from a single observed trading day. The final result should let a reader reproduce the fit, inspect its pricing errors, verify butterfly and calendar conditions, and see how implied volatility varied with strike that day.

## Repository layout

| Path | Purpose |
| --- | --- |
| `src/options_pricing/` | Installable package. Add `analytic.py`, `greeks.py`, `implied_vol.py`, `lattice.py`, and `monte_carlo.py` as each engine lands. |
| `src/options_pricing/chain.py`, `surface.py`, `report.py` | Planned modules for quote normalization, constrained calibration, and the replayable SPX analysis. |
| `tests/` and `tests/fixtures/` | Numerical reference cases, small synthetic chains, and pipeline regression tests that run offline. |
| `data/raw/` | Local vendor inputs. Preserve the downloaded file and record its checksum. Git ignores the data files. |
| `reports/` | Dated run manifest, fitted parameters, diagnostics, figures, and interpretation. |
| `pyproject.toml` | Add package metadata, dependencies, and test configuration with the first executable milestone. |
| `PLAN.md`, `LOG.md`, `README.md` | Project plan, chronological work log, and finished project explanation, respectively. |

## Milestones and acceptance checks

- [x] **0. Establish the workspace.** Create the source, test, input, and report directories. Record the proposed design here and the handoff in `LOG.md`.

- [ ] **1. Secure one usable SPX snapshot.** Start with the Cboe Option EOD Summary sample. Use an OptionsDX SPX sample if necessary. Select one date and one quote timestamp with paired calls and puts, several strikes on both sides of the forward, and at least two distinct expiries. Record the source URL, filename, SHA-256, snapshot time and zone, option roots, expiry settlement conventions, and permitted use of the file. **Pass when** the local file can be identified by checksum and an inventory shows usable bid/ask pairs and strike coverage per expiry. [Cboe sample and field descriptions](https://datashop.cboe.com/option-eod-summary)

- [ ] **2. Establish analytic reference prices.** Package European call and put pricers for Black–Scholes with continuous dividend yield, Black–76 on a forward, and Bachelier on a forward. Specify discounting, ACT/365F time, per-unit prices, annualized lognormal volatility, and normal volatility in price units per square-root year. Handle expiry and zero volatility explicitly. **Pass when** independent reference values, put–call parity, the discounted deterministic payoff, and equivalence of the two lognormal models under consistent forwards all pass in the offline test suite. Include a negative-forward Bachelier case.

- [ ] **3. Verify Greeks and recover implied volatility.** Implement analytic delta, gamma, vega, theta, and rho and compare with finite differences. Document the bumped variable, what stays fixed, and units for each model. Invert admissible European prices with Newton–Raphson and analytic vega. Switch to bracketed Brent iteration on a small vega, an out-of-bracket step, or stalled convergence. Return an explicit status for boundary prices and failures. **Pass when** finite-difference estimates stabilize against analytic Greeks across several bump sizes away from payoff kinks, and round-trip tests reprice known volatilities within a declared price tolerance. Exercise the fallback, impossible prices, and expiry.

- [ ] **4. Price American exercise on a lattice.** Implement a Cox–Ross–Rubinstein tree with early exercise and Richardson extrapolation across step counts. Compare raw and extrapolated convergence on a common refinement sequence and watch for even/odd oscillations. **Pass when** European-mode prices approach the analytic reference, a non-dividend-paying American call with positive rates approaches its European value, and an American put with an exercise premium agrees with an independent reference within a recorded tolerance. Check intrinsic and European lower bounds after extrapolation.

- [ ] **5. Price European payoffs by simulation.** Use seeded pseudorandom normals and scrambled Sobol sequences, antithetic pairs, and discounted terminal underlying as a control with known expectation. JIT-compile the numerical hot path with Numba. **Pass when** repeated runs reproduce the same seeded results and a comparison at equal payoff counts reports pricing error against Black–Scholes, variance across independent runs, and warm runtime after compilation. Use independent scrambles for Sobol uncertainty and independent pairs for antithetic uncertainty.

- [ ] **6. Extract a clean SPX volatility chain.** Normalize the selected snapshot, keep exact settlement timestamps, and report counts and reasons for removing invalid, crossed, duplicate, expired, or unusably wide quotes. Record the spread cutoff. Use documented discount factors per expiry and infer forwards from liquid matched call/put quotes using parity. Invert out-of-the-money midquotes with Black–76. Retain bid/ask, time to expiry, strike, forward, IV, repricing error, and solver status. **Pass when** a small synthetic chain recovers its known forwards and IVs, real-data counts reconcile from input through fit, and each accepted IV reprices its midpoint within the declared tolerance.

- [ ] **7. Calibrate and verify the surface.** Fit SSVI jointly in log-forward moneyness `k = log(K/F)` and total variance `w = IV² × T`. Interpolate nondecreasing at-the-money total variance between expiries and enforce the published SSVI sufficient conditions throughout the supported domain. Expose queries by strike and expiry, with documented forward and discount interpolation and a stated domain. Record the objective, weighting, parameter bounds, and price residuals relative to bid/ask spreads by expiry. [Gatheral and Jacquier, *Arbitrage-free SVI volatility surfaces*](https://arxiv.org/abs/1204.0646)

  **Pass when** a separate checker verifies the fitted parameter inequalities and checks discounted calls are decreasing and convex in strike and total variance is nondecreasing in maturity at fixed `k`. Include intermediate maturities and the edges of the supported strike range. Report grid extent, tolerances, worst margins, locations, and violation counts. Require zero violations beyond tolerance. Test the checker with a convexity-breaking slice and a calendar-crossing pair.

- [ ] **8. Explain the observed skew and reproduce the run.** Overlay market IVs and fitted smiles at selected expiries. Within liquid strike coverage, compare IV at equal absolute log-forward moneyness on either side of the forward. Report the strikes, expiries, difference in volatility points, and how that difference compares with bid/ask uncertainty. Interpret the sign actually observed. **Pass when** one documented command regenerates the surface, fit diagnostics, arbitrage checks, and skew figure from the recorded input in a clean environment. Write the README with the verified setup, usage, results, and limitations.

## Completion record

Close the project in `LOG.md` with the input checksum and date, environment and replay command, test result, and paths to the dated fit report and no-arbitrage diagnostics. Synthetic fixtures support development. The acceptance run requires the observed SPX chain from milestone 1.

The multi-engine scope follows Anurag Patkar’s pricing engine. The analytic reference cases and SPX acceptance run provide independent checks for this implementation. [Quant-Alpha-Pricing-Engine](https://github.com/AnuragPatkar/Quant-Alpha-Pricing-Engine)
