"""Recover the volatility that reproduces a European option price."""

from dataclasses import dataclass
from math import exp, inf, isfinite, sqrt, ulp

from scipy.optimize import brentq

from .analytic import Model, OptionType, _forward_model, _pdf
from .greeks import _z_and_scale


@dataclass(frozen=True)
class ImpliedVolResult:
    volatility: float | None
    status: str


def implied_volatility(model: Model, option: OptionType, price: float, underlying: float,
                       strike: float, time: float, rate: float, dividend_yield: float = 0.0,
                       *, price_tolerance: float = 1e-10) -> ImpliedVolResult:
    """Solve in annualized volatility units using absolute, per-unit price tolerance."""
    if not isfinite(price_tolerance) or price_tolerance <= 0:
        raise ValueError("price_tolerance must be positive and finite")
    price_fn, forward = _forward_model(model, underlying, time, rate, dividend_yield)
    lower = price_fn(option, forward, strike, time, 0.0, rate)
    discount = exp(-rate * time)
    upper = inf if model == "bachelier" else discount * (forward if option == "call" else strike)
    if not isfinite(price) or price < lower or price > upper:
        return ImpliedVolResult(None, "invalid_price")
    if time == 0:
        return ImpliedVolResult(None, "expired" if price == lower else "invalid_price")
    if model != "bachelier" and (forward == 0 or strike == 0):
        return ImpliedVolResult(None, "indeterminate")
    if price == lower:
        return ImpliedVolResult(0.0, "zero_volatility")
    if price == upper:
        return ImpliedVolResult(None, "upper_bound")

    def residual(vol):
        return price_fn(option, forward, strike, time, vol, rate) - price

    # Preserve tiny time values when the requested absolute tolerance exceeds the premium.
    boundary_distance = min(price - lower, upper - price)
    newton_tolerance = min(price_tolerance, max(ulp(price), 1e-8 * boundary_distance))
    root_time = sqrt(time)
    vol = 1.0 if model == "bachelier" else 0.2
    lo, hi = 0.0, 2 * vol
    while residual(hi) < 0:
        hi *= 2
        if not isfinite(hi):
            return ImpliedVolResult(None, "no_convergence")

    previous_error = inf
    for _ in range(12):
        error = residual(vol)
        if abs(error) <= newton_tolerance:
            return ImpliedVolResult(vol, "newton")
        if error < 0:
            lo = vol
        else:
            hi = vol
        z, scale = _z_and_scale(model, forward, strike, vol * root_time)
        vega = discount * _pdf(z) * scale * root_time
        if vega <= 1e-14 or abs(error) >= previous_error:
            break
        step = vol - error / vega
        if not lo < step < hi:
            break
        previous_error, vol = abs(error), step

    vol, info = brentq(residual, lo, hi, xtol=ulp(0.0), full_output=True, disp=False)
    if info.converged and abs(residual(vol)) <= price_tolerance:
        return ImpliedVolResult(vol, "brent")
    return ImpliedVolResult(None, "no_convergence")
