"""Replay the recorded July 1, 2022 chain extraction, SSVI fit and independent checks."""

import csv
import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import datetime
from io import StringIO
from math import log
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

import numpy as np

from .analytic import black76
from .arbitrage import check_surface
from .chain import MAX_RELATIVE_SPREAD, NY, PRICE_TOLERANCE, extract_chain
from .skew import skew_report
from .surface import fit_surface


DAY = "2022-07-01"
SOURCE_HASH = "00a1c5086256ac6d66fc07f0045e755904fc240dbb29f90f9245ee5142c51ab2"
ARCHIVE_HASH = "8517b069f4d41e44f950dc79a3cdab694359b0fae91664190011e39dd8e48b76"


def _write(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as file:
        file.write(body.encode("utf-8") if isinstance(body, str) else body)
    Path(file.name).replace(path)


def _csv(rows):
    out = StringIO()
    writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def replay(root=Path(".")):
    raw = root / "data/raw"
    source = (raw / f"{DAY}_options.csv").read_bytes()
    if hashlib.sha256(source).hexdigest() != SOURCE_HASH:
        raise ValueError("daily CSV differs from the recorded snapshot")
    archive = raw / "options_sample_2022H2.zip"
    digest = hashlib.sha256()
    with archive.open("rb") as file:
        for chunk in iter(lambda: file.read(1024*1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != ARCHIVE_HASH:
        raise ValueError("rate-curve archive differs from the recorded sample")
    with ZipFile(archive) as file:
        rates = json.loads(file.read("day_by_date/manifest.json"))["rates"][DAY]
    valuation = datetime(2022, 7, 1, 16, tzinfo=NY)
    quotes, counts, slices = extract_chain(csv.DictReader(StringIO(source.decode())), valuation, rates)
    surface, fit_rows, optimizer = fit_surface(quotes, valuation)
    checks = check_surface(surface)
    if checks["violations"]:
        raise RuntimeError(f"surface failed independent checks: {checks}")

    fitted = set(fit_rows)
    chain_rows = [dict(asdict(q), expiry=q.expiry.isoformat(), used_in_fit=q in fitted) for q in quotes]
    by_expiry = defaultdict(list)
    for q in fit_rows:
        by_expiry[q.expiry.isoformat()].append(q)
    accepted = Counter(q.expiry.isoformat() for q in quotes)
    inside_total = 0
    for summary in slices:
        expiry = summary["expiry"]
        rows = by_expiry[expiry]
        inside = 0
        errors, spread_errors = [], []
        for q in rows:
            iv = surface.implied_vol(q.strike, q.expiry)
            value = black76(q.option, q.forward, q.strike, q.time, iv, -log(q.discount)/q.time)
            error = value - (q.bid + q.ask)/2
            errors.append(error)
            if q.ask > q.bid:
                spread_errors.append(abs(error) / (q.ask - q.bid))
            inside += int(q.bid <= value <= q.ask)
        inside_total += inside
        observed_k = [log(q.strike / q.forward) for q in rows]
        summary.update(accepted=accepted[expiry], fit=len(rows), inside=inside,
                       min_fitted_k=min(observed_k, default=None), max_fitted_k=max(observed_k, default=None),
                       locked=len(rows)-len(spread_errors),
                       mean_price_error=float(np.mean(errors)) if rows else None,
                       price_rmse=float(np.sqrt(np.mean(np.square(errors)))) if rows else None,
                       median_abs_error_in_spreads=float(np.median(spread_errors)) if spread_errors else None,
                       p95_abs_error_in_spreads=float(np.percentile(spread_errors, 95)) if spread_errors else None)
    manifest = dict(date=DAY, source_sha256=SOURCE_HASH, archive_sha256=ARCHIVE_HASH,
                    valuation=valuation.isoformat(), treasury_percent=rates,
                    max_relative_spread=MAX_RELATIVE_SPREAD, iv_price_tolerance=PRICE_TOLERANCE,
                    input_rows=sum(counts.values()), row_outcomes=counts,
                    solver_status=dict(Counter(q.status for q in quotes)),
                    max_abs_iv_repricing_error=max(abs(q.repricing_error) for q in quotes),
                    outside_fit_domain=len(quotes)-len(fit_rows), fitted_quotes=len(fit_rows),
                    fitted_expiries=len(surface.times), inside_bid_ask=inside_total, optimizer=optimizer)
    skew_rows, figure = skew_report(fit_rows, surface)
    report_dir = root / "reports" / DAY
    _write(root / "data/derived" / DAY / "chain.csv", _csv(chain_rows))
    _write(report_dir / "expiry_fit.csv", _csv(slices))
    for name, payload in (("surface", asdict(surface)), ("arbitrage", checks), ("fit_manifest", manifest)):
        _write(report_dir / f"{name}.json", json.dumps(payload, indent=2, allow_nan=False) + "\n")
    _write(report_dir / "skew.csv", _csv(skew_rows))
    _write(report_dir / "smiles.png", figure)
    return manifest


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
