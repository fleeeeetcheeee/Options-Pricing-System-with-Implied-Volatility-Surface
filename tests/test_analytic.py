from math import exp, inf, nan

import pytest

from options_pricing import bachelier, black76, black_scholes


# Independent references from quadrature of the discounted terminal payoff
# against a standard normal density, split at the exercise threshold (±15σ).
@pytest.mark.parametrize("price, args, call, put", [
    (black_scholes, (100, 105, 0.75, 0.24, 0.05, 0.02), 7.015989429988293, 9.6402093303683),
    (black76, (97, 100, 1.5, 0.18, -0.01), 7.336688528812703, 10.38202772265986),
    (bachelier, (-2, -1.5, 0.75, 1.8, 0.03), 0.3946284165155895, 0.8835040351122577),
])
def test_reference_prices(price, args, call, put):
    assert price("call", *args) == pytest.approx(call, abs=1e-11)
    assert price("put", *args) == pytest.approx(put, abs=1e-11)


@pytest.mark.parametrize("strike", [85, 110, 125])
def test_parity_and_spot_forward_equivalence(strike):
    time, rate, yield_ = 1.25, 0.04, 0.015
    spot = 100
    discount = exp(-rate * time)
    forward = spot * exp((rate - yield_) * time)
    prices = {}
    for option in ("call", "put"):
        prices[option] = black_scholes(option, spot, strike, time, 0.2, rate, yield_)
        assert prices[option] == pytest.approx(
            black76(option, forward, strike, time, 0.2, rate), abs=1e-12
        )
    parity = spot * exp(-yield_ * time) - strike * discount
    assert prices["call"] - prices["put"] == pytest.approx(parity, abs=1e-12)
    normal_call = bachelier("call", forward, strike, time, 20, rate)
    normal_put = bachelier("put", forward, strike, time, 20, rate)
    assert normal_call - normal_put == pytest.approx(parity, abs=1e-12)


@pytest.mark.parametrize("option, sign", [("call", 1), ("put", -1)])
@pytest.mark.parametrize("strike", [95, 100, 105])
def test_expiry_and_zero_volatility(option, sign, strike):
    spot, time, rate, yield_ = 100, 2, 0.04, 0.02
    intrinsic = max(sign * (spot - strike), 0)
    for price in (black_scholes, black76, bachelier):
        assert price(option, spot, strike, 0, 0.2, rate) == intrinsic
    discount = exp(-rate * time)
    for price in (black76, bachelier):
        assert price(option, spot, strike, time, 0, rate) == discount * intrinsic
    expected = max(sign * (spot * exp(-yield_ * time) - strike * discount), 0)
    assert black_scholes(option, spot, strike, time, 0, rate, yield_) == pytest.approx(
        expected, abs=1e-12
    )


@pytest.mark.parametrize("option", ["call", "put"])
def test_lognormal_boundaries(option):
    assert black76(option, 0, 100, 1, 0.2, 0) == (100 if option == "put" else 0)
    assert black76(option, 100, 0, 1, 0.2, 0) == (100 if option == "call" else 0)
    assert black76(option, 100, 100, 1, 0.2, 0) == pytest.approx(7.9655674554058, abs=1e-12)


@pytest.mark.parametrize("price", [black_scholes, black76, bachelier])
@pytest.mark.parametrize("args", [
    ("buy", 1, 1, 1, 0.2, 0),
    ("call", 1, 1, -1, 0.2, 0),
    ("put", 1, 1, 1, -0.2, 0),
    ("call", nan, 1, 1, 0.2, 0),
    ("put", 1, 1, 1, 0.2, inf),
])
def test_invalid_inputs(price, args):
    with pytest.raises(ValueError):
        price(*args)


@pytest.mark.parametrize("price", [black_scholes, black76])
def test_lognormal_domain(price):
    for underlying, strike in [(-1, 1), (1, -1)]:
        with pytest.raises(ValueError):
            price("call", underlying, strike, 1, 0.2, 0)
