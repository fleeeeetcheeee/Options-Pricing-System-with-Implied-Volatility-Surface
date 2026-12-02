# Project log

Append a dated entry after each work session. Record completed work and evidence, failed attempts and their resolution, any open blocker, and the exact next step. Keep proposed work in [PLAN.md](PLAN.md).

## 2026-12-02 — Planning and repository setup

- **Starting point.** Branch `start` at `38ba38c` contained the README and MIT license.
- **Completed.** Created the Python package directory, offline test fixture directory, local raw-data directory, and report directory. Added ignore rules for vendor files and Python development artifacts. Wrote the milestone plan and its acceptance checks.
- **Design decisions.** Use analytic European prices as references for the numerical engines. Fit SSVI across expiries and use a comparison of downside and upside IV to describe the observed SPX skew.
- **Verified.** Checked that all four directory paths exist, Git ignores a sample raw-data path and retains the directory marker, and only the setup milestone is marked complete. The README and license match the initial commit.
- **Attempts and blockers.** Setup encountered no failures. The Cboe sample listing was located. The sample’s date, coverage, and suitability still need verification.
- **Resume at milestone 1.** Download the sample into `data/raw/`, record its SHA-256 and timestamp, then inventory paired strikes by expiry before selecting the snapshot for calibration.
