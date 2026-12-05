from math import exp, log, nan

import pytest

from options_pricing import black_scholes, crr_price


def test_one_step_decision_to_exercise():
    # Up to 125 or down to 80. A 10% risk-free return gives an up probability of 2/3.
    args = ("put", 100, 115, 1, log(1.25), log(1.1))
    continuation = (35 / 3) / 1.1
    assert crr_price(*args, steps=1, exercise="european") == pytest.approx(continuation)
    assert crr_price(*args, steps=1) == 15


@pytest.mark.parametrize("option", ["call", "put"])
def test_european_convergence_with_dividends(option):
    args = (option, 100, 100, 1.5, 0.24, -0.01, 0.03)
    reference = black_scholes(*args)
    for start in (15, 16):
        errors = []
        for steps in (start, 2 * start + start % 2, 4 * start + 3 * (start % 2)):
            raw = crr_price(*args, steps=steps, exercise="european")
            errors.append(abs(raw - reference))
        assert errors[0] > errors[1] > errors[2]
        rich = crr_price(*args, steps=steps, exercise="european", extrapolate=True)
        assert abs(rich - reference) < 1e-4


def test_no_dividend_call_converges_without_early_exercise():
    args = ("call", 100, 100, 1, 0.2, 0.05)
    reference = black_scholes(*args)
    for steps in (255, 256):
        raw = crr_price(*args, steps=steps)
        assert raw == pytest.approx(crr_price(*args, steps=steps, exercise="european"), abs=1e-11)
        assert abs(raw - reference) < 0.008
        assert reference <= crr_price(*args, steps=steps, extrapolate=True) < reference + 1e-5


@pytest.mark.parametrize("coarse_steps", [511, 512])
def test_american_put_against_fixed_point_benchmark(coarse_steps):
    # Andersen–Lake–Offengenden example, fixed-point premium plus European value (see README).
    args = ("put", 100, 100, 1, 0.25, 0.075, 0.05)
    reference = 8.58493583
    fine_steps = 2 * coarse_steps + coarse_steps % 2
    coarse = crr_price(*args, steps=coarse_steps)
    fine = crr_price(*args, steps=fine_steps)
    rich = crr_price(*args, steps=coarse_steps, extrapolate=True)
    assert rich == pytest.approx(fine + (fine - coarse) * coarse_steps / (fine_steps - coarse_steps))
    assert abs(rich - reference) < 1e-4 < abs(fine - reference) < abs(coarse - reference)
    assert rich - black_scholes(*args) == pytest.approx(0.36711123, abs=1e-4)


@pytest.mark.parametrize("args", [
    ("put", 60, 100, 1, 0.2, 0.08, 0),       # immediate exercise
    ("call", 130, 100, 1, 0.15, 0.01, 0.14),  # dividend-paying call
    ("put", 100, 100, 1, 0.25, -0.03, 0),    # waiting can be worth more than intrinsic
])
def test_american_lower_bounds_after_extrapolation(args):
    option, spot, strike, *_ = args
    intrinsic = max(spot - strike if option == "call" else strike - spot, 0)
    value = crr_price(*args, steps=4, extrapolate=True)
    assert value >= max(intrinsic, black_scholes(*args))


def test_zero_volatility_optimum_between_endpoints():
    args = ("call", 100, 90, 10, 0, 0.10, 0.08)
    best_time = log(9 / 8) / 0.02
    expected = 100 * exp(-0.08 * best_time) - 90 * exp(-0.10 * best_time)
    assert expected > max(10, black_scholes(*args))
    assert crr_price(*args, steps=1) == pytest.approx(expected)
    assert crr_price(*args, steps=1, exercise="european") == pytest.approx(black_scholes(*args))


@pytest.mark.parametrize("extrapolate", [False, True])
def test_expiry_and_zero_asset_or_strike(extrapolate):
    assert crr_price("put", 90, 100, 0, 0.2, 0.04, extrapolate=extrapolate) == 10
    assert crr_price("put", 0, 100, 1, 0.2, 0.04, extrapolate=extrapolate) == 100
    assert crr_price("call", 100, 0, 1, 0.2, 0.04, -0.02,
                     extrapolate=extrapolate) == pytest.approx(100 * exp(0.02))


@pytest.mark.parametrize("changes", [
    dict(steps=0), dict(steps=2.5), dict(steps=True), dict(exercise="bermudan"),
    dict(extrapolate="false"), dict(dividend_yield=nan), dict(spot=-1), dict(strike=-1),
    dict(time=-1), dict(volatility=-0.1), dict(option="buy"),
])
def test_invalid_inputs(changes):
    inputs = dict(option="call", spot=100, strike=100, time=1, volatility=0.2, rate=0.05)
    with pytest.raises(ValueError):
        crr_price(**(inputs | changes))


def test_coarse_grid_with_invalid_probability_requires_refinement():
    args = ("put", 40, 42, 1, 0.1, -0.15)
    with pytest.raises(ValueError, match="increase steps"):
        crr_price(*args, steps=1, extrapolate=True)
    assert crr_price(*args, steps=16) > 2
