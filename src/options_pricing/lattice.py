"""Cox–Ross–Rubinstein prices for European and American vanilla options."""

from math import exp, expm1, isfinite, log, sqrt
from typing import Literal

import numpy as np

from .analytic import OptionType, _check_inputs, black_scholes


@np.errstate(over="raise", invalid="raise")
def _tree(sign, spot, strike, time, volatility, rate, dividend_yield, steps, american):
    dt = time / steps
    jump = volatility * sqrt(dt)
    drift = (rate - dividend_yield) * dt
    if abs(drift) > jump:
        raise ValueError("CRR transition probability is outside [0, 1]; increase steps")
    p = exp(drift - jump) * expm1(-jump - drift) / expm1(-2 * jump)
    discount = exp(-rate * dt)
    # Every level uses alternating entries of the same stock-price grid.
    stock = spot * np.exp(jump * np.arange(-steps, steps + 1))
    payoff = np.maximum(sign * (stock - strike), 0.0)
    values = payoff[::2]
    for level in range(steps - 1, -1, -1):
        values = discount * ((1 - p) * values[:-1] + p * values[1:])
        if american:
            np.maximum(values, payoff[steps - level:steps + level + 1:2], out=values)
    return float(values[0])


def crr_price(option: OptionType, spot: float, strike: float, time: float,
              volatility: float, rate: float, dividend_yield: float = 0.0, *,
              steps: int = 256, exercise: Literal["american", "european"] = "american",
              extrapolate: bool = False) -> float:
    """Price on N steps, optionally refining to 2N (2N+1 for odd N) and extrapolating."""
    _check_inputs(option, spot, strike, time, volatility, rate)
    if spot < 0 or strike < 0 or not isfinite(dividend_yield):
        raise ValueError("spot and strike must be nonnegative and dividend_yield finite")
    if isinstance(steps, bool) or not isinstance(steps, (int, np.integer)) or steps < 1:
        raise ValueError("steps must be a positive integer")
    steps = int(steps)
    if exercise not in ("american", "european"):
        raise ValueError("exercise must be 'american' or 'european'")
    if not isinstance(extrapolate, bool):
        raise ValueError("extrapolate must be a boolean")

    sign = 1 if option == "call" else -1
    intrinsic = max(sign * (spot - strike), 0.0)
    american = exercise == "american"
    if time == 0:
        return intrinsic
    if volatility == 0 or spot == 0 or strike == 0:
        european = black_scholes(option, spot, strike, time, volatility, rate, dividend_yield)
        if not american:
            return european
        best = max(intrinsic, european)
        if spot and strike and rate * dividend_yield > 0 and rate != dividend_yield:
            # A deterministic discounted payoff can also peak between today and expiry.
            log_ratio = log(abs(rate)) - log(abs(dividend_yield)) + log(strike) - log(spot)
            t = log_ratio / (rate - dividend_yield)
            if 0 < t < time:
                best = max(best, sign * (spot * exp(-dividend_yield * t) - strike * exp(-rate * t)))
        return best

    args = (sign, spot, strike, time, volatility, rate, dividend_yield)
    coarse = _tree(*args, steps, american)
    if not extrapolate:
        return coarse
    fine_steps = 2 * steps + steps % 2
    fine = _tree(*args, fine_steps, american)
    estimate = fine + (fine - coarse) * steps / (fine_steps - steps)

    discounted_spot = spot * exp(-dividend_yield * time)
    discounted_strike = strike * exp(-rate * time)
    lower = max(sign * (discounted_spot - discounted_strike), 0.0)
    upper = discounted_spot if option == "call" else discounted_strike
    if american:
        european = black_scholes(option, spot, strike, time, volatility, rate, dividend_yield)
        lower = max(intrinsic, european)
        upper = max(upper, spot if option == "call" else strike)
    return min(max(estimate, lower), upper)
