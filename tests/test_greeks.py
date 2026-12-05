import pytest

from options_pricing import bachelier, black76, black_scholes, greeks


@pytest.mark.parametrize("price, inputs", [
    (black_scholes, dict(spot=104, strike=95, time=0.7, volatility=0.31, rate=0.04,
                         dividend_yield=0.018)),
    (black76, dict(forward=97, strike=103, time=1.1, volatility=0.22, rate=-0.015)),
    (bachelier, dict(forward=-2, strike=-1.3, time=0.45, volatility=1.8, rate=0.03)),
])
@pytest.mark.parametrize("option", ["call", "put"])
def test_centered_differences(price, inputs, option):
    underlying = "spot" if price is black_scholes else "forward"
    args = inputs.copy()
    args["underlying"] = args.pop(underlying)
    analytic = greeks(price.__name__, option, **args)
    base = price(option, **inputs)

    for name, variable in [("delta", underlying), ("gamma", underlying), ("vega", "volatility"),
                           ("theta", "time"), ("rho", "rate")]:
        value = inputs[variable]
        expected = getattr(analytic, name)
        errors = []
        for fraction in (0.002, 0.001, 0.0005):
            h = max(abs(value), 0.1) * fraction
            up = price(option, **(inputs | {variable: value + h}))
            down = price(option, **(inputs | {variable: value - h}))
            if name == "gamma":
                estimate = (up - 2 * base + down) / h**2
            elif name == "theta":
                estimate = (down - up) / (2 * h)
            else:
                estimate = (up - down) / (2 * h)
            errors.append(abs(estimate - expected))
        assert estimate == pytest.approx(expected, rel=1e-5, abs=2e-8), name
        assert errors[-1] <= max(errors[0] / 4, 2e-8), (name, errors)


@pytest.mark.parametrize("model, underlying, strike, time, vol", [
    ("black76", 100, 100, 0, 0.2), ("black_scholes", 100, 100, 1, 0),
    ("black76", 0, 100, 1, 0.2), ("black_scholes", 100, 0, 1, 0.2),
])
def test_greeks_require_an_interior_point(model, underlying, strike, time, vol):
    with pytest.raises(ValueError):
        greeks(model, "call", underlying, strike, time, vol, 0.02)
