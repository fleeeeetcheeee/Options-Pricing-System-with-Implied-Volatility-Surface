"""Analytic sensitivities per unit of underlying."""

from dataclasses import dataclass
from math import exp, sqrt

from .analytic import Model, OptionType, _black_d1, _cdf, _forward_model, _pdf


@dataclass(frozen=True)
class Greeks:
    delta: float
    gamma: float
    vega: float
    theta: float
    rho: float


def _z_and_scale(model, forward, strike, stddev):
    if model == "bachelier":
        return (forward - strike) / stddev, 1.0
    return _black_d1(forward, strike, stddev), forward


def greeks(model: Model, option: OptionType, underlying: float, strike: float,
           time: float, volatility: float, rate: float, dividend_yield: float = 0.0) -> Greeks:
    """Differentiate at fixed spot for Black–Scholes and fixed forward otherwise."""
    price_fn, forward = _forward_model(model, underlying, time, rate, dividend_yield)
    price = price_fn(option, forward, strike, time, volatility, rate)
    if time == 0 or volatility == 0:
        raise ValueError("Greeks require positive time and volatility")
    if model != "bachelier" and (forward == 0 or strike == 0):
        raise ValueError("lognormal Greeks require a positive underlying and strike")

    stddev = volatility * sqrt(time)
    z, scale = _z_and_scale(model, forward, strike, stddev)
    discount = exp(-rate * time)
    weighted_density = discount * _pdf(z)
    sign = 1 if option == "call" else -1
    delta = discount * sign * _cdf(sign * z)
    gamma = weighted_density / (scale * stddev)
    vega = weighted_density * scale * sqrt(time)
    theta = rate * price - volatility * vega / (2 * time)
    rho = -time * price

    if model == "black_scholes":
        # Spot held fixed: the forward moves with both time and the rate.
        theta -= (rate - dividend_yield) * forward * delta
        rho += time * forward * delta
        carry = exp((rate - dividend_yield) * time)
        delta *= carry
        gamma *= carry * carry
    return Greeks(delta, gamma, vega, theta, rho)
