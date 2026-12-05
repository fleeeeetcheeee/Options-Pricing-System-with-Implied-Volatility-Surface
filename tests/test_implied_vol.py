from math import exp, inf, nan

import pytest

from options_pricing import bachelier, black76, black_scholes, implied_volatility


@pytest.mark.parametrize("pricer, underlying, strike, time, vol, rate, extra", [
    (black_scholes, 104, 95, 0.7, 0.31, 0.04, (0.018,)),
    (black76, 97, 103, 1.1, 0.22, -0.015, ()),
    (bachelier, -2, -1.3, 0.45, 1.8, 0.03, ()),
    (black76, 100, 130, 1 / 365, 0.95, 0, ()),  # initial vega is tiny
    (bachelier, 4000, 4200, 0.5, 650, -0.005, ()),  # expand the normal-vol bracket
])
@pytest.mark.parametrize("option", ["call", "put"])
def test_volatility_round_trip(pricer, underlying, strike, time, vol, rate, extra, option):
    price = pricer(option, underlying, strike, time, vol, rate, *extra)
    result = implied_volatility(pricer.__name__, option, price, underlying, strike, time,
                                rate, *extra)
    assert result.status in {"newton", "brent"}
    assert result.volatility == pytest.approx(vol, abs=1e-6)
    repriced = pricer(option, underlying, strike, time, result.volatility, rate, *extra)
    assert abs(repriced - price) <= 1e-10
    if time == 1 / 365:
        assert result.status == "brent"
    if pricer is black_scholes:
        assert result.status == "newton"


@pytest.mark.parametrize("option, price, status", [
    ("call", 0, "zero_volatility"), ("put", 5, "zero_volatility"),
    ("call", 95, "upper_bound"), ("put", 100, "upper_bound"),
    ("put", 4.99, "invalid_price"), ("call", 95.01, "invalid_price"),
    ("call", -1e-12, "invalid_price"), ("put", nan, "invalid_price"),
    ("call", inf, "invalid_price"),
])
def test_black_bounds(option, price, status):
    result = implied_volatility("black76", option, price, 95, 100, 1, 0)
    assert result.status == status
    assert result.volatility == (0 if status == "zero_volatility" else None)


def test_discounted_spot_cap_and_normal_price_above_forward():
    result = implied_volatility("black_scholes", "put", 95 * exp(-0.03), 100, 95, 1, 0.03, 0.02)
    assert result.status == "upper_bound"
    result = implied_volatility("bachelier", "call", 120, 5, 2, 1, 0)
    assert result.status in {"newton", "brent"}
    assert abs(bachelier("call", 5, 2, 1, result.volatility, 0) - 120) <= 1e-10


def test_newton_overshoot_uses_brent():
    price = black76("call", 100, 155, 0.25, 0.7, 0)
    result = implied_volatility("black76", "call", price, 100, 155, 0.25, 0)
    assert result.status == "brent"
    assert result.volatility == pytest.approx(0.7, abs=1e-10)


def test_tiny_positive_premium_retains_time_value():
    price = black76("call", 100, 150, 0.1, 0.17, 0)
    assert 0 < price < 1e-10
    result = implied_volatility("black76", "call", price, 100, 150, 0.1, 0)
    assert result.volatility == pytest.approx(0.17, abs=1e-8)


def test_unattainable_price_tolerance():
    result = implied_volatility("black76", "call", 1.11, 100, 99, 1, 0, price_tolerance=1e-25)
    assert result.status == "no_convergence" and result.volatility is None


@pytest.mark.parametrize("model", ["black_scholes", "black76", "bachelier"])
@pytest.mark.parametrize("price, status", [(5, "expired"), (4.99, "invalid_price"),
                                            (5.01, "invalid_price")])
def test_expiry(model, price, status):
    result = implied_volatility(model, "put", price, 95, 100, 0, 0.03)
    assert result.status == status and result.volatility is None


@pytest.mark.parametrize("underlying, strike, price", [(0, 100, 100), (100, 0, 0)])
def test_volatility_independent_put(underlying, strike, price):
    result = implied_volatility("black76", "put", price, underlying, strike, 1, 0)
    assert result.status == "indeterminate" and result.volatility is None


@pytest.mark.parametrize("kwargs", [
    dict(model="other"), dict(price_tolerance=0), dict(price_tolerance=nan),
    dict(dividend_yield=0.01), dict(time=-0.1), dict(option="buy"),
])
def test_invalid_solver_arguments(kwargs):
    args = dict(model="black76", option="call", price=2, underlying=100, strike=100, time=1, rate=0)
    with pytest.raises(ValueError):
        implied_volatility(**(args | kwargs))
