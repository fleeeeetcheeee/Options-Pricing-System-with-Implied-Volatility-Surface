from datetime import datetime
from math import exp

import pytest

from options_pricing import black76
from options_pricing.chain import NY, extract_chain, year_fraction


VALUATION = datetime(2022, 7, 1, 16, tzinfo=NY)
RATES = [3.0] * 7


def book(root="SPXW", forward=101):
    expiry = datetime(2022, 12, 16, 9 if root == "SPX" else 16, 30 if root == "SPX" else 0, tzinfo=NY)
    t = year_fraction(VALUATION, expiry)
    rows = []
    for strike in (85, 95, 100, 105, 115):
        for option in ("call", "put"):
            mid = black76(option, forward, strike, t, 0.28, 0.03)
            rows.append(dict(contract=f"{root}221216{option[0].upper()}{strike*1000:08}",
                             quote_date="2022-07-01", expiration="2022-12-16",
                             settlement_time="AM" if root == "SPX" else "PM", style="E",
                             strike=str(strike), type=option, bid=str(mid-0.005), ask=str(mid+0.005),
                             bid_size="1", ask_size="1"))
    return rows


def test_recover_two_same_date_forwards_and_ivs():
    rows = book("SPX", 99) + book("SPXW", 101)
    quotes, counts, slices = extract_chain(rows, VALUATION, RATES)
    assert sum(counts.values()) == 20 and counts["accepted"] == counts["itm"] == 10
    assert [s["forward"] for s in slices] == pytest.approx([99, 101])
    assert [s["forward_pairs"] for s in slices] == [5, 5]
    for q in quotes:
        assert q.forward == pytest.approx(99 if q.root == "SPX" else 101)
        assert q.iv == pytest.approx(0.28, abs=1e-8)
        assert q.discount == pytest.approx(exp(-0.03*q.time))
        assert abs(q.repricing_error) <= 1e-8
    # July to December crosses the autumn DST transition.
    assert quotes[0].time == (168*24 - 6.5 + 1) / (365*24)
    assert slices[1]["time"] - slices[0]["time"] == pytest.approx(6.5 / (365*24))


def test_filter_counts_and_insufficient_pairs():
    rows = book()
    rows.append(rows[0].copy())
    rows[2]["ask"] = "0.10"
    rows[4]["bid_size"] = ""
    rows[6].update(bid="1", ask="3")
    rows.append(dict(rows[1], settlement_time="AM"))
    rows.append(dict(rows[1], contract="SPXW220701P00085000", expiration="2022-07-01"))
    rows.append(dict(rows[1], contract="SPY221216P00085000"))
    q, counts, slices = extract_chain(rows, VALUATION, RATES)
    assert not q and slices[0]["pairs"] == 1
    assert counts == dict(other_root=1, invalid_contract=1, expired=1, duplicate=2, invalid_quote=1,
                          crossed=1, wide=1, no_forward=6, itm=0, failed_repricing=0, accepted=0)
    assert sum(counts.values()) == len(rows)


def test_invalid_otm_price_is_counted():
    rows = book()
    rows[-2].update(bid="200", ask="201")
    quotes, counts, _ = extract_chain(rows, VALUATION, RATES)
    assert counts["iv_invalid_price"] == 1
    assert counts["accepted"] == len(quotes) == 4
    assert sum(counts.values()) == len(rows)


def test_empty_curve_and_naive_timestamps_rejected():
    with pytest.raises(ValueError):
        extract_chain([], VALUATION, [None] * 7)
    with pytest.raises(ValueError):
        year_fraction(VALUATION, datetime(2022, 12, 16))
