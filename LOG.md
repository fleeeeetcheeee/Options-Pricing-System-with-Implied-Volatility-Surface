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
