from dataclasses import replace
from datetime import datetime
from math import exp, log

import numpy as np
import pytest

from options_pricing import Surface, black76
from options_pricing.chain import NY, QuoteIV, year_fraction
from options_pricing.skew import EXPIRIES, _wing, skew_report


def quote(k, slope=-0.5, expiry=datetime(2022, 7, 15, 9, 30, tzinfo=NY)):
    f, rate = 100, 0.03
    t = year_fraction(datetime(2022, 7, 1, 16, tzinfo=NY), expiry)
    option = "call" if k > 0 else "put"
    strike, vol = f*exp(k), 0.24 + slope*k
    args = (option, f, strike, t)
    mid = black76(*args, vol, rate)
    width = mid - black76(*args, vol - 0.001, rate)
    return QuoteIV("SPX", expiry, t, strike, option,
                   mid-width, mid+width, f, exp(-rate*t), vol, 0, "newton")


@pytest.mark.parametrize("target", [-0.05, 0.05])
def test_market_wing_interpolates_bounds_and_mid_in_log_strike(target):
    left, right = quote(target-0.002), quote(target+0.006)
    actual = _wing([right, left], target)
    # The interpolation weight at target is 1/4. Bid IV is 0.001 below each midpoint IV.
    assert actual[0] == pytest.approx(100*(0.24 - 0.5*target - 0.001))
    assert actual[1] == pytest.approx(100*(0.24 - 0.5*target))
    expected = 0.75*_wing([left], log(left.strike/left.forward)) + 0.25*_wing([right], log(right.strike/right.forward))
    np.testing.assert_allclose(actual, expected)
    assert actual[0] < actual[1] < actual[2]


@pytest.mark.parametrize("points", [[0.04, 0.049], [0.035, 0.055], [-0.05]])
def test_market_comparison_requires_nearby_same_side_quotes(points):
    with pytest.raises(ValueError, match="liquid bracket"):
        _wing([quote(k) for k in points], 0.05)


def test_uninvertible_ask_is_reported():
    with pytest.raises(ValueError, match="unusable IV bound"):
        _wing([replace(quote(0.05), ask=150)], 0.05)


def test_signed_difference_and_crossed_bid_ask_bounds_for_upward_smiles():
    quotes = []
    for day in EXPIRIES:
        expiry = datetime(day.year, day.month, day.day, 9, 30, tzinfo=NY)
        for k in (-0.052, -0.048, 0.048, 0.052):
            quotes.append(quote(k, slope=0.5, expiry=expiry))
    surface = Surface("2022-07-01T16:00:00-04:00", [], [0.01, 0.5], [100, 100], [1, 1], [0.0006, 0.03],
                      0, 0.5, 0.3, -0.25, 0.15)
    rows, image = skew_report(quotes, surface)
    assert image.startswith(b"\x89PNG")
    assert len(rows) == len(EXPIRIES)
    for row in rows:
        assert row["difference_points"] == pytest.approx(-5)
        assert row["low_points"] == pytest.approx(row["down_bid_iv_pct"] - row["up_ask_iv_pct"])
        assert row["high_points"] == pytest.approx(row["down_ask_iv_pct"] - row["up_bid_iv_pct"])
        assert row["low_points"] < -5 < row["high_points"] < 0
