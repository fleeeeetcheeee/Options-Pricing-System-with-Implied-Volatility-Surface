# Project log

Append a dated entry after each work session. Record completed work and evidence, failed attempts and their resolution, any open blocker, and the exact next step. Keep proposed work in [PLAN.md](PLAN.md).

## 2026-12-02 — Planning and repository setup

- **Starting point.** Branch `start` at `38ba38c` contained the README and MIT license.
- **Completed.** Created the Python package directory, offline test fixture directory, local raw-data directory, and report directory. Added ignore rules for vendor files and Python development artifacts. Wrote the milestone plan and its acceptance checks.
- **Design decisions.** Use analytic European prices as references for the numerical engines. Fit SSVI across expiries and use a comparison of downside and upside IV to describe the observed SPX skew.
- **Verified.** Checked that all four directory paths exist, Git ignores a sample raw-data path and retains the directory marker, and only the setup milestone is marked complete. The README and license match the initial commit.
- **Attempts and blockers.** Setup encountered no failures. The Cboe sample listing was located. The sample’s date, coverage, and suitability still need verification.
- **Resume at milestone 1.** Download the sample into `data/raw/`, record its SHA-256 and timestamp, then inventory paired strikes by expiry before selecting the snapshot for calibration.

## 2026-12-02 — Milestone 1, SPX source selection

- **Cboe.** The download attempt produced no file. Section 7 of the website terms requires users to be at least 18, so this source is unavailable for this project. [Cboe website terms](https://www.cboe.com/terms/)
- **OptionsDX.** The SPX product’s public sample link points to `spy_sample-1.csv`, an ETF sample. The vendor directs users to an account’s orders page for its free historical datasets. [SPX product](https://www.optionsdx.com/product/spx-option-chain/) · [Vendor FAQ](https://www.optionsdx.com/faq/)
- **Pending input.** An OptionsDX SPX file would preserve the original source choice. HistoricalData.net also offers a public sample with daily SPX and SPXW chains and settlement fields. Changing vendors requires a project decision. [Alternative sample](https://historicaldata.net/samples.html)
- **Verification to resume.** Hash the original file, select a single quote timestamp, and group by root and settlement date. Count strikes with exactly one call and one put, positive bids and uncrossed bid/ask quotes on both legs. For European contracts, put–call parity implies the forward exceeds a strike when the call bid exceeds the put ask, and lies below it when the put bid exceeds the call ask. Count both sides separately per expiry and require several strikes on each side for at least two expiries.

## 2026-12-02 — Milestone 1, snapshot secured

- **Decision and input.** The user selected HistoricalData.net. Downloaded its free archive and extracted the July 1, 2022 file into `data/raw/`. Verified the CSV bytes against the archive member, the bundled manifest and the published daily SHA-256. The [snapshot record](reports/2022-07-01/snapshot.md) lists the checksums, source, use terms, settlement conventions and replay command.
- **Result.** Of 19,552 index contracts, 510 expired on the observation date. Across the remaining 19,042 contracts, the [inventory](reports/2022-07-01/inventory.csv) identifies 8,747 usable pairs. Fifty of 51 root/expiry groups have at least three strikes on each side of the forward. The final SPX expiry has no pairs.
- **Verification.** Replayed the SQLite inventory and compared it byte-for-byte with the recorded CSV. An independent Python pass checked contract counts, usable pairs, strike extrema, and all three forward-side counts for every group.
- **Limitation.** This historical file identifies the EOD session only. Exact quote times and freshness are unavailable. The snapshot record distinguishes the 16:00 EDT valuation convention from observed timestamps.
- **Resume at milestone 2.** Add package metadata and implement the European reference pricers and their parity, deterministic-payoff, and model-equivalence tests.

## 2026-12-05 — Milestone 2, analytic reference prices

- Rechecked the daily SPX input SHA-256 and replayed the SQLite inventory. The output matched the recorded CSV byte for byte.
- Packaged Black–Scholes with continuous dividend yield, Black–76 and Bachelier. The [README](README.md) gives the installation command, units and a worked call price.
- Verified six reference prices by independently integrating discounted call and put payoffs with SciPy quadrature. The [offline tests](tests/test_analytic.py) use those fixed values with an absolute tolerance of 1e-11 price units. They also cover parity, consistent spot and forward inputs, expiry, zero volatility, a negative forward and invalid inputs.
- Ran `python -m pytest -q` with Python 3.13.9 and pytest 8.4.2. All 31 tests passed. Built and installed the wheel offline and exercised all three public functions outside the source tree.
- **Resume at milestone 3.** Implement and finite-difference check delta, gamma, vega, theta and rho, documenting the fixed inputs and units. Then implement implied volatility inversion with Newton iteration, a bracketed Brent fallback and explicit boundary and failure statuses.

## 2026-12-05 — Milestone 3, Greeks and implied volatility

- Implemented delta, gamma, vega, theta and rho for all three analytic pricers. Checked each Greek against centered finite differences at three bump sizes for both calls and puts. The [README](README.md) records the units and what stays fixed when bumping spot, forward, time or rate.
- Added implied volatility recovery using Newton steps with analytic vega and SciPy’s bracketed Brent solver. Tests exercise small vega, a Newton overshoot, negative forwards, expiry, model price bounds and an unattainable price tolerance.
- Checked 768 synthetic contracts across three models, both payoff directions, four maturities, four strikes, four volatilities and two rates. The largest absolute repricing error was 9.04e-11 price units or less, within the 1e-10 default. In 79 cases the input price equaled the deterministic payoff at machine precision and the solver returned zero volatility.
- Ran `python -m pytest -q` with Python 3.13.9, SciPy 1.16.3 and pytest 8.4.2. All 81 tests passed in the checkout and against an installed wheel. The README example recovered 0.24 using Newton iteration.
- **Resume at milestone 4.** Build a Cox–Ross–Rubinstein lattice with European and American exercise. Check European convergence against the analytic pricer, then test early exercise and Richardson extrapolation across even and odd step counts.

## 2026-12-05 — Milestone 4, American exercise on a lattice

- Added `crr_price` for European and American calls and puts with continuous dividend yield. The tree compares continuation and immediate exercise at each American node. The [README](README.md#american-exercise-on-a-binomial-tree) documents the extrapolation formula, price bounds and odd/even convergence results.
- Verified European convergence against Black–Scholes and confirmed that the raw American and European trees agree for a non-dividend-paying call at a positive rate. For the independent American put benchmark of 8.58493583, the 512 → 1024 step extrapolation gave 8.58494055. Both the odd and even refinements met the 0.0001 absolute tolerance. [QuantLib fixed-point benchmark](https://github.com/lballabio/QuantLib/blob/master/test-suite/americanoption.cpp#L1980-L2053)
- All 105 tests passed with Python 3.13.9 in the checkout and against an installed wheel. The installed package reproduced the README example. A separate recursive enumeration of 96 small trees agreed with the raw lattice to within 7e-14 price units.
- **Resume at milestone 5.** Implement seeded European payoff simulation and compare pseudorandom and scrambled Sobol estimates against Black–Scholes at equal payoff counts.

## 2026-12-06 — Milestone 5, European Monte Carlo

- Added `monte_carlo_price` for European calls and puts. It supports pseudorandom normals, independently scrambled Sobol draws, antithetic pairs, and a discounted-stock control fitted on an independent pilot. Both legs of each pair and the pilot count toward the total payoff budget.
- Ran `python benchmarks/monte_carlo.py` for all eight configurations with seeds 0–31 and 16,384 payoffs per estimate. For the reference call worth 7.015989430, Sobol with the stock control alone gave the smallest variance, 1.2078e-6, and a mean pricing error of +0.0000038. The [benchmark table](README.md#equal-budget-comparison) records the error, variance and warm end-to-end timing for each configuration.
- All 138 tests passed in the checkout and against the installed wheel with Python 3.13.9, NumPy 2.3.5, SciPy 1.16.3 and Numba 0.62.1. Independent payoff calculations checked standard errors at the path, pair and scramble levels. The installed README example returned identical results in separate Python processes, and the numerical kernel compiled in Numba's nopython mode.
- **Resume at milestone 6.** Normalize the July 1, 2022 SPX snapshot, preserve settlement times, and reconcile quote-filter counts before estimating expiry forwards and extracting out-of-the-money implied volatilities.

## 2026-12-06 — Milestones 6 and 7, SPX chain and SSVI surface

- Replayed the verified July 1 snapshot using the seven-tenor Treasury curve from the vendor archive. Assigned scheduled AM/PM settlement times, filtered and reconciled all 34,898 rows, and inferred expiry forwards from matched quotes. The local cleaned chain has 8,288 unique OTM/ATM quotes with a maximum absolute IV repricing error of 9.96e-9 index points. An independent pass matched their bids, asks and identities to the original CSV and repriced them with a separate implementation.
- Fitted SSVI to 6,194 quotes across 50 distinct settlements. Of those prices, 1,790 (28.9%) fell inside the market spread. The [fit report](reports/2022-07-01/fit.md) records the domain, weights, parameter bounds, clock and discount assumptions. The [expiry table](reports/2022-07-01/expiry_fit.csv) records coverage and residuals.
- The separate checker verified the sufficient inequalities and tested 197 maturities by 161 strikes, including intermediate maturities and both domain edges. It found zero violations beyond tolerance. Synthetic tests recovered known forwards and IVs and detected deliberately broken convexity, calendar order and an interior butterfly bound. [Full diagnostic margins and locations](reports/2022-07-01/arbitrage.json)
- Ran all 145 offline tests in the checkout and against an installed wheel. Running `python -m options_pricing.report` from a fresh output directory with the installed wheel reproduced the private chain, manifest, parameters, expiry diagnostics and arbitrage report byte for byte. The documented 3,800-strike July 15 AM query returned 24.28% IV.
- **Resume at milestone 8.** Overlay observed and fitted smiles, then measure downside versus upside IV at matched absolute log-forward moneyness within liquid coverage and compare the difference with bid/ask uncertainty.

## 2026-12-06 — Milestone 8 and project completion

- **Observed result.** The July 15, September 16 and December 16 standard SPX AM expiries had downside-minus-upside midpoint IV differences of +6.29, +5.48 and +4.18 volatility points at k = ±0.05. The respective bid/ask ranges were +6.05 to +6.52, +5.39 to +5.57 and +4.06 to +4.31. The fitted surface captured the direction at each expiry and placed each gap outside its observed range. [Fit and skew report](reports/2022-07-01/fit.md) · [Smile overlay](reports/2022-07-01/smiles.png) · [Measurement table](reports/2022-07-01/skew.csv)
- **Inputs.** HistoricalData.net July 1, 2022 EOD snapshot, daily CSV SHA-256 `00a1c5086256ac6d66fc07f0045e755904fc240dbb29f90f9245ee5142c51ab2`, archive SHA-256 `8517b069f4d41e44f950dc79a3cdab694359b0fae91664190011e39dd8e48b76`. Verified both digests, matched the daily CSV to its archive member, and reproduced the SQLite inventory byte for byte.
- **Environment and replay.** Built a wheel and installed it offline into a fresh macOS arm64 environment with Python 3.13.9, NumPy 2.3.5, SciPy 1.16.3, Numba 0.62.1, Matplotlib 3.10.6 and pytest 8.4.2. Package dependency checks passed. From a fresh output directory with the raw inputs under `data/raw/` and no prior reports, `python -m options_pricing.report` regenerated the private chain, fitted parameters, manifest, expiry residuals, arbitrage checks, skew CSV and PNG. All seven matched their checkout outputs byte for byte. All five README Python examples ran against the installed package.
- **Numerical engines.** All 152 tests passed in both the checkout and installed environment, including finite-difference Greeks, IV fallback, American exercise bounds and Monte Carlo sampling uncertainty. Separately repeated six payoff quadratures, 768 IV round trips and 96 independently enumerated lattice cases. Worst IV and lattice price errors were 9.04e-11 and 6.76e-14 or less. All eight equal-budget Monte Carlo configurations reproduced the recorded mean errors and run variances at the displayed precision.
- **SPX acceptance.** Independently checked each of 8,288 accepted quotes against its source bid/ask and repriced it within 1e-8 index points. Recomputed all six interpolated wing IV bands with a separate Brent solve. The fit used 6,194 quotes at 50 settlements, with 28.9% inside market spreads. Analytic conditions and a 197-by-161 grid found zero arbitrage violations beyond tolerance. [Fit manifest](reports/2022-07-01/fit_manifest.json) · [Per-expiry diagnostics](reports/2022-07-01/expiry_fit.csv) · [No-arbitrage diagnostics](reports/2022-07-01/arbitrage.json)
- **Scope.** All nine milestones (0–8) are complete. The results describe one historical end-of-day book. Scheduled settlement times, a Treasury par-yield proxy and inferred forwards limit the precision of the analysis. The reported skew ranges cover bid/ask uncertainty conditional on those inputs.
