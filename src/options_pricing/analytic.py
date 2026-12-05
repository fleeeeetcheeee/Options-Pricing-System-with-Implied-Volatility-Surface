"""European prices per unit. Time is ACT/365F and rates are continuously compounded."""

from math import erf, erfc, exp, isfinite, log, pi, sqrt
from typing import Literal


OptionType = Literal["call", "put"]


def _check_inputs(option, underlying, strike, time, volatility, rate):
    if option not in ("call", "put"):
        raise ValueError("option must be 'call' or 'put'")
    if not all(map(isfinite, (underlying, strike, time, volatility, rate))):
        raise ValueError("pricing inputs must be finite")
    if time < 0 or volatility < 0:
        raise ValueError("time and volatility must be nonnegative")


def _cdf(z):
    return 0.5 * erfc(-z / sqrt(2))


def black76(option: OptionType, forward: float, strike: float, time: float,
            volatility: float, rate: float) -> float:
    """Black–76 price on a nonnegative forward with annualized lognormal volatility."""
    _check_inputs(option, forward, strike, time, volatility, rate)
    if forward < 0 or strike < 0:
        raise ValueError("Black–76 requires a nonnegative forward and strike")

    sign = 1 if option == "call" else -1
    discount = exp(-rate * time)
    stddev = volatility * sqrt(time)
    if stddev == 0 or forward == 0 or strike == 0:
        return discount * max(sign * (forward - strike), 0.0)
    if forward == strike:
        return discount * forward * erf(stddev / sqrt(8))

    d1 = log(forward / strike) / stddev + stddev / 2
    d2 = d1 - stddev
    return discount * sign * (forward * _cdf(sign * d1) - strike * _cdf(sign * d2))


def black_scholes(option: OptionType, spot: float, strike: float, time: float,
                  volatility: float, rate: float, dividend_yield: float = 0.0) -> float:
    """Black–Scholes price on spot with a continuously compounded annual dividend yield."""
    if not isfinite(dividend_yield):
        raise ValueError("dividend_yield must be finite")
    _check_inputs(option, spot, strike, time, volatility, rate)
    forward = spot * exp((rate - dividend_yield) * time)
    return black76(option, forward, strike, time, volatility, rate)


def bachelier(option: OptionType, forward: float, strike: float, time: float,
              volatility: float, rate: float) -> float:
    """Normal-model price with volatility in price units per square-root year."""
    _check_inputs(option, forward, strike, time, volatility, rate)
    difference = forward - strike if option == "call" else strike - forward
    discount = exp(-rate * time)
    stddev = volatility * sqrt(time)
    if stddev == 0:
        return discount * max(difference, 0.0)

    z = difference / stddev
    density = exp(-0.5 * z * z) / sqrt(2 * pi)
    return discount * (difference * _cdf(z) + stddev * density)
