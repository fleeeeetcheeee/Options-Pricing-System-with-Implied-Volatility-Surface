"""European prices per unit. Time is ACT/365F and rates are continuously compounded."""

from math import erf, erfc, exp, isfinite, log, pi, sqrt
from typing import Literal


OptionType = Literal["call", "put"]
Model = Literal["black_scholes", "black76", "bachelier"]


def _check_inputs(option, underlying, strike, time, volatility, rate):
    if option not in ("call", "put"):
        raise ValueError("option must be 'call' or 'put'")
    if not all(map(isfinite, (underlying, strike, time, volatility, rate))):
        raise ValueError("pricing inputs must be finite")
    if time < 0 or volatility < 0:
        raise ValueError("time and volatility must be nonnegative")


def _cdf(z):
    return 0.5 * erfc(-z / sqrt(2))


def _pdf(z):
    return exp(-0.5 * z * z) / sqrt(2 * pi)


def _black_d1(forward, strike, stddev):
    ratio = forward / strike
    log_ratio = log(ratio) if 0 < ratio < float("inf") else log(forward) - log(strike)
    return log_ratio / stddev + stddev / 2


def _spot_forward(spot, time, rate, dividend_yield):
    if not isfinite(dividend_yield):
        raise ValueError("dividend_yield must be finite")
    return spot * exp((rate - dividend_yield) * time)


def _forward_model(model, underlying, time, rate, dividend_yield):
    if model == "black_scholes":
        return black76, _spot_forward(underlying, time, rate, dividend_yield)
    if dividend_yield != 0:
        raise ValueError("dividend_yield applies only to black_scholes")
    if model == "black76":
        return black76, underlying
    if model == "bachelier":
        return bachelier, underlying
    raise ValueError("model must be 'black_scholes', 'black76' or 'bachelier'")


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

    d1 = _black_d1(forward, strike, stddev)
    d2 = d1 - stddev
    return discount * sign * (forward * _cdf(sign * d1) - strike * _cdf(sign * d2))


def black_scholes(option: OptionType, spot: float, strike: float, time: float,
                  volatility: float, rate: float, dividend_yield: float = 0.0) -> float:
    """Black–Scholes price on spot with a continuously compounded annual dividend yield."""
    _check_inputs(option, spot, strike, time, volatility, rate)
    forward = _spot_forward(spot, time, rate, dividend_yield)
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
    return discount * (difference * _cdf(z) + stddev * _pdf(z))
