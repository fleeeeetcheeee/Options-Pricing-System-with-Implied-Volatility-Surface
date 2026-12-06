"""Extract the European SPX/SPXW chain from a HistoricalData.net daily book."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from math import exp, isfinite
from statistics import median
from zoneinfo import ZoneInfo

import numpy as np

from .analytic import black76
from .implied_vol import implied_volatility


NY = ZoneInfo("America/New_York")
MAX_RELATIVE_SPREAD = 0.50
PRICE_TOLERANCE = 1e-8
TENORS = (1 / 12, 0.25, 1, 2, 5, 10, 30)


def year_fraction(start, end):
    if start.utcoffset() is None or end.utcoffset() is None:
        raise ValueError("valuation and expiry must include time zones")
    return (end.astimezone(timezone.utc) - start.astimezone(timezone.utc)).total_seconds() / (365 * 86400)


@dataclass(frozen=True)
class QuoteIV:
    root: str
    expiry: datetime
    time: float
    strike: float
    option: str
    bid: float
    ask: float
    forward: float
    discount: float
    iv: float
    repricing_error: float
    status: str


def extract_chain(rows, valuation, rates_percent):
    """Return accepted OTM quotes, disjoint row counts, and parity diagnostics per expiry."""
    if valuation.utcoffset() is None or len(rates_percent) != len(TENORS):
        raise ValueError("expected a zoned valuation and seven Treasury tenors")
    curve = [(t, r / 100) for t, r in zip(TENORS, rates_percent) if r is not None]
    if not curve or not all(isfinite(r) for _, r in curve):
        raise ValueError("missing or invalid Treasury rates")
    tenors, rates = zip(*curve)
    counts = Counter(dict.fromkeys(("other_root", "invalid_contract", "expired", "duplicate",
                                    "invalid_quote", "crossed", "wide", "no_forward", "itm",
                                    "failed_repricing", "accepted"), 0))
    groups = defaultdict(lambda: defaultdict(list))
    total = 0
    for row in rows:
        total += 1
        contract = row["contract"]
        root = contract[:-15]
        if root not in ("SPX", "SPXW"):
            counts["other_root"] += 1
            continue
        try:
            day = date.fromisoformat(row["expiration"])
            strike = float(row["strike"])
            option = row["type"]
            am = root == "SPX"
            suffix = contract[-15:]
            valid = (row["style"] == "E" and row["quote_date"] == valuation.astimezone(NY).date().isoformat()
                     and row["settlement_time"] == ("AM" if am else "PM")
                     and suffix[:6] == day.strftime("%y%m%d") and option in ("call", "put")
                     and suffix[6] == option[0].upper() and suffix[7:].isdigit()
                     and strike == int(suffix[7:]) / 1000 and strike > 0)
            expiry = datetime.combine(day, time(9, 30) if am else time(16), NY)
        except (ValueError, TypeError):
            valid = False
        if not valid:
            counts["invalid_contract"] += 1
        elif expiry <= valuation:
            counts["expired"] += 1
        else:
            groups[root, expiry][strike, option].append(row)

    accepted, slices = [], []
    for (root, expiry), legs in sorted(groups.items(), key=lambda item: item[0][1]):
        t = year_fraction(valuation, expiry)
        rate = float(np.interp(t, tenors, rates))
        discount = exp(-rate * t)
        clean = {}
        for key, copies in legs.items():
            if len(copies) > 1:
                counts["duplicate"] += len(copies)
                continue
            row = copies[0]
            try:
                bid, ask, bid_size, ask_size = (float(row[c]) for c in ("bid", "ask", "bid_size", "ask_size"))
                valid = all(isfinite(v) and v > 0 for v in (bid, ask, bid_size, ask_size))
            except (TypeError, ValueError):
                valid = False
            if not valid:
                counts["invalid_quote"] += 1
            elif ask < bid:
                counts["crossed"] += 1
            elif ask - bid > MAX_RELATIVE_SPREAD * (bid + ask) / 2:
                counts["wide"] += 1
            else:
                clean[key] = (bid, ask)

        pairs = []
        for (strike, option), (cb, ca) in clean.items():
            if option == "call" and (strike, "put") in clean:
                pb, pa = clean[strike, "put"]
                parity_forward = strike + ((ca + cb) - (pa + pb)) / (2 * discount)
                pairs.append((ca - cb + pa - pb, strike, parity_forward))
        tightest = sorted(pairs)[:15]
        forward = median(p[2] for p in tightest) if len(tightest) >= 3 else None
        if forward is not None and forward <= 0:
            forward = None
        slices.append(dict(root=root, expiry=expiry.isoformat(), time=t, rate=rate, discount=discount,
                           pairs=len(pairs), forward_pairs=len(tightest) if forward else 0, forward=forward))
        if forward is None:
            counts["no_forward"] += len(clean)
            continue
        for (strike, option), (bid, ask) in sorted(clean.items()):
            if option != ("put" if strike < forward else "call"):
                counts["itm"] += 1
                continue
            mid = (bid + ask) / 2
            result = implied_volatility("black76", option, mid, forward, strike, t, rate,
                                        price_tolerance=PRICE_TOLERANCE)
            if result.status not in ("newton", "brent"):
                counts["iv_" + result.status] += 1
                continue
            error = black76(option, forward, strike, t, result.volatility, rate) - mid
            if not isfinite(error) or abs(error) > PRICE_TOLERANCE:
                counts["failed_repricing"] += 1
                continue
            accepted.append(QuoteIV(root, expiry, t, strike, option, bid, ask, forward,
                                    discount, result.volatility, error, result.status))
            counts["accepted"] += 1
    if sum(counts.values()) != total or counts["accepted"] != len(accepted):
        raise RuntimeError("chain counts do not reconcile")
    return accepted, dict(counts), slices
