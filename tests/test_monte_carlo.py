from itertools import product
from math import exp, sqrt

import numpy as np
import pytest
from scipy.special import ndtri
from scipy.stats import qmc

from options_pricing import black_scholes, monte_carlo_price


CONTRACT = ("put", 100, 105, 0.75, 0.24, -0.01, 0.02)


@pytest.mark.parametrize("method,paired,control", product(("pseudo", "sobol"), (False, True),
                                                          (False, True)))
def test_seeded_estimate_and_independent_error_units(method, paired, control):
    budget = 2048
    settings = dict(seed=27, payoffs=budget, method=method, antithetic=paired, control_variate=control)
    result = monte_carlo_price(*CONTRACT, **settings)
    assert result == monte_carlo_price(*CONTRACT, **settings)

    # Independently build discounted spot and payoff arrays, pairing before pilot regression.
    _, spot, strike, time, vol, rate, yield_ = CONTRACT
    units = budget // (2 if paired else 1)
    pilot = units // 8 if control else 0
    groups = (8 - int(control)) if method == "sobol" else 1
    sizes = ([pilot] if control else []) + [(units - pilot) // groups] * groups
    assert sum(sizes) * (2 if paired else 1) == budget
    beta = 0.0
    observations = []
    for i, (size, seed) in enumerate(zip(sizes, np.random.SeedSequence(27).spawn(len(sizes)))):
        rng = np.random.default_rng(seed)
        if method == "pseudo":
            z = rng.standard_normal(size)
        else:
            u = qmc.Sobol(d=1, scramble=True, bits=52, rng=rng).random_base2(size.bit_length()-1)
            z = ndtri(u.ravel() + 2.0**-53)
        if paired:
            z = np.column_stack([z, -z])
        terminal = spot * np.exp((rate - yield_ - vol**2 / 2) * time + vol * sqrt(time) * z)
        y = exp(-rate * time) * np.maximum(strike - terminal, 0)
        x = exp(-rate * time) * terminal - spot * exp(-yield_ * time)
        if paired:
            y, x = y.mean(axis=1), x.mean(axis=1)
        if control and i == 0:
            beta = np.cov(y, x)[0, 1] / x.var(ddof=1)
        else:
            adjusted = y - beta * x
            observations.extend(adjusted if method == "pseudo" else [adjusted.mean()])
    assert result.price == pytest.approx(np.mean(observations), abs=1e-11)
    assert result.standard_error == pytest.approx(np.std(observations, ddof=1) / sqrt(len(observations)),
                                                  abs=1e-11)


@pytest.mark.parametrize("option", ["call", "put"])
@pytest.mark.parametrize("method", ["pseudo", "sobol"])
def test_estimates_against_black_scholes(option, method):
    contract = (option, *CONTRACT[1:])
    prices = [monte_carlo_price(*contract, payoffs=8192, seed=seed, method=method,
                                antithetic=True, control_variate=True).price for seed in range(16)]
    assert 0 < np.std(prices, ddof=1)
    assert abs(np.mean(prices) - black_scholes(*contract)) < 5 * np.std(prices, ddof=1) / sqrt(16)


@pytest.mark.parametrize("spot,strike,time,vol", [(100, 103, 0, 0.2), (100, 105, 1, 0),
                                                  (0, 105, 1, 0.2), (100, 0, 1, 0.2)])
def test_analytic_boundaries(spot, strike, time, vol):
    for option in ("call", "put"):
        contract = (option, spot, strike, time, vol, -0.02, 0.03)
        result = monte_carlo_price(*contract)
        assert result.price == black_scholes(*contract)
        assert result.standard_error == 0


def test_constant_pilot_control_preserves_small_strike_payoff():
    # At this volatility all sampled discounted stocks round to zero relative to spot.
    strike = 1e-14
    result = monte_carlo_price("put", 100, strike, 1, 40, 0, seed=2, payoffs=32,
                               control_variate=True)
    assert result.price == pytest.approx(strike, rel=1e-14, abs=0)
    assert result.standard_error < 1e-28


@pytest.mark.parametrize("settings", [
    dict(method="other"), dict(seed=-1), dict(seed=True), dict(payoffs=2.5), dict(payoffs=1),
    dict(method="sobol", payoffs=24), dict(method="sobol", payoffs=4),
    dict(antithetic=True, payoffs=3), dict(control_variate=True, payoffs=8),
    dict(control_variate="no"), dict(antithetic=1),
])
def test_invalid_simulation_settings(settings):
    with pytest.raises(ValueError):
        monte_carlo_price(*CONTRACT, **settings)


@pytest.mark.parametrize("change", [dict(spot=-1), dict(strike=-1), dict(time=-1),
                                    dict(dividend_yield=np.nan), dict(volatility=np.inf)])
def test_invalid_contract(change):
    contract = dict(option="call", spot=100, strike=100, time=1, volatility=0.2, rate=0.02)
    with pytest.raises(ValueError):
        monte_carlo_price(**(contract | change))
