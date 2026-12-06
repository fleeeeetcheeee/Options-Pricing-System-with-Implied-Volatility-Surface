"""Seeded simulation of discounted European payoffs under Black–Scholes."""

from dataclasses import dataclass
from math import exp, isfinite, sqrt
from typing import Literal

import numpy as np
from numba import njit
from scipy.special import ndtri
from scipy.stats import qmc

from .analytic import OptionType, _check_inputs, black_scholes


@dataclass(frozen=True)
class MonteCarloResult:
    price: float
    standard_error: float


@njit
def _payoff_samples(normals, sign, mean_stock, discounted_strike, stddev, antithetic):
    payoffs = np.empty(normals.size)
    controls = np.empty(normals.size)
    drift = -0.5 * stddev * stddev
    for i, z in enumerate(normals):
        shock = stddev * z
        stock = mean_stock * exp(drift + shock)
        payoff = max(sign * (stock - discounted_strike), 0.0)
        control = stock - mean_stock
        if antithetic:
            opposite = mean_stock * exp(drift - shock)
            payoff = 0.5 * (payoff + max(sign * (opposite - discounted_strike), 0.0))
            control = 0.5 * (control + (opposite - mean_stock))
        payoffs[i] = payoff
        controls[i] = control
    return payoffs, controls


def monte_carlo_price(option: OptionType, spot: float, strike: float, time: float,
                      volatility: float, rate: float, dividend_yield: float = 0.0, *,
                      payoffs: int = 16384, seed: int = 0,
                      method: Literal["pseudo", "sobol"] = "pseudo",
                      antithetic: bool = False, control_variate: bool = False) -> MonteCarloResult:
    """Return price and sampling standard error within a total payoff evaluation budget."""
    _check_inputs(option, spot, strike, time, volatility, rate)
    if spot < 0 or strike < 0 or not isfinite(dividend_yield):
        raise ValueError("spot and strike must be nonnegative and dividend_yield finite")
    if method not in ("pseudo", "sobol"):
        raise ValueError("method must be 'pseudo' or 'sobol'")
    if not isinstance(antithetic, bool) or not isinstance(control_variate, bool):
        raise ValueError("antithetic and control_variate must be boolean")
    if isinstance(seed, bool) or not isinstance(seed, (int, np.integer)) or seed < 0:
        raise ValueError("seed must be a nonnegative integer")
    if isinstance(payoffs, bool) or not isinstance(payoffs, (int, np.integer)) or payoffs < 2:
        raise ValueError("payoffs must be an integer of at least two")
    units, remainder = divmod(int(payoffs), 2 if antithetic else 1)
    if remainder or units < 2:
        raise ValueError("antithetic sampling requires at least two complete pairs")

    # Eight independent equal-size scrambles keep Sobol error estimates reproducible.
    batches = 8 if method == "sobol" else 1
    if method == "sobol" and (units < batches or units & (units - 1)):
        raise ValueError("Sobol requires a power of two and at least eight samples or pairs")
    pilot = 0
    if control_variate:
        pilot = units // 8
        if pilot < 2:
            raise ValueError("the control pilot requires at least 16 samples or pairs")
    if time == 0 or volatility == 0 or spot == 0 or strike == 0:
        price = black_scholes(option, spot, strike, time, volatility, rate, dividend_yield)
        return MonteCarloResult(price, 0.0)

    mean_stock = spot * exp(-dividend_yield * time)
    discounted_strike = strike * exp(-rate * time)
    stddev = volatility * sqrt(time)
    sign = 1 if option == "call" else -1
    seeds = np.random.SeedSequence(seed)

    def sample(size):
        rng = np.random.default_rng(seeds.spawn(1)[0])
        if method == "sobol":
            engine = qmc.Sobol(d=1, scramble=True, bits=52, rng=rng)
            uniforms = engine.random_base2(size.bit_length() - 1)[:, 0]
            # Midpoints of the 52-bit cells keep the inverse normal finite at both ends.
            normals = ndtri(uniforms + 2.0**-53)
        else:
            normals = rng.standard_normal(size)
        return _payoff_samples(normals, sign, mean_stock, discounted_strike, stddev, antithetic)

    beta = 0.0
    if pilot:
        y, x = sample(pilot)
        x -= x.mean()
        sum_squares = x @ x
        if sum_squares > 0:
            beta = (x @ (y - y.mean())) / sum_squares
        if method == "sobol":
            batches -= 1

    size = (units - pilot) // batches
    observations = np.empty(batches)
    for i in range(batches):
        y, x = sample(size)
        adjusted = y - beta * x
        if method == "pseudo":
            observations = adjusted
            break
        observations[i] = adjusted.mean()
    price = float(observations.mean())
    error = float(observations.std(ddof=1) / sqrt(observations.size))
    if not isfinite(price) or not isfinite(error):
        raise FloatingPointError("simulated price or standard error exceeds floating-point range")
    return MonteCarloResult(price, error)
