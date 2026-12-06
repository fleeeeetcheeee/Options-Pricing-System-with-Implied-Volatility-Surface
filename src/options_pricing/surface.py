"""Constrained SSVI on log-forward moneyness and ACT/365F maturity."""

from dataclasses import dataclass
from datetime import datetime
from math import exp, isfinite, log, sqrt

import numpy as np
from scipy.optimize import LinearConstraint, minimize
from scipy.special import ndtr

from .chain import year_fraction


K_MIN, K_MAX = -0.25, 0.15


def _smile(k, theta, rho, eta, gamma):
    phi = eta / (theta**gamma * (1 + theta)**(1 - gamma))
    x = phi * k
    h = np.sqrt((x + rho)**2 + (1 - rho**2))
    return 0.5 * theta * (1 + rho*x + h), x, h


@dataclass
class Surface:
    valuation: str
    expiries: list
    times: list
    forwards: list
    discounts: list
    theta: list
    rho: float
    eta: float
    gamma: float
    k_min: float
    k_max: float

    def _check_time(self, t):
        if not self.times[0] <= t <= self.times[-1]:
            raise ValueError("expiry outside calibrated maturities")

    def carry(self, t):
        self._check_time(t)
        f = exp(np.interp(t, self.times, np.log(self.forwards)))
        d = exp(np.interp(t, self.times, np.log(self.discounts)))
        return f, d

    def total_variance(self, k, t):
        self._check_time(t)
        k = np.asarray(k)
        if not np.all(np.isfinite(k) & (k >= self.k_min) & (k <= self.k_max)):
            raise ValueError("strike outside supported log-forward moneyness")
        theta = np.interp(t, self.times, self.theta)
        return _smile(k, theta, self.rho, self.eta, self.gamma)[0]

    def implied_vol(self, strike: float, expiry: datetime) -> float:
        t = year_fraction(datetime.fromisoformat(self.valuation), expiry)
        f, _ = self.carry(t)
        if not isfinite(strike) or strike <= 0:
            raise ValueError("strike must be finite and positive")
        k = log(strike / f)
        # Permit round-off when converting the inclusive k edges back from strike.
        if k < self.k_min - 1e-14 or k > self.k_max + 1e-14:
            raise ValueError("strike outside supported log-forward moneyness")
        return sqrt(self.total_variance(np.clip(k, self.k_min, self.k_max), t) / t)


def fit_surface(quotes, valuation):
    """Jointly fit ATM variance knots and three shared smile parameters to OTM midprices."""
    rows = [q for q in quotes if K_MIN <= log(q.strike / q.forward) <= K_MAX]
    if not rows:
        raise ValueError("no quotes in the fit domain")
    times, idx, counts = np.unique([q.time for q in rows], return_inverse=True, return_counts=True)
    if len(times) < 2:
        raise ValueError("at least two distinct maturities are required")
    representative = {q.time: q for q in rows}
    knots = [representative[t] for t in times]
    mid = np.array([(q.bid + q.ask) / 2 for q in rows])
    halfspread = np.array([max((q.ask - q.bid) / 2, 0.25) for q in rows])
    k = np.array([log(q.strike / q.forward) for q in rows])
    df = np.array([q.discount * q.forward for q in rows])
    dk = np.array([q.discount * q.strike for q in rows])
    sign = np.array([1 if q.option == "call" else -1 for q in rows])
    weight = 1 / (len(times) * counts[idx])

    def objective(params):
        rho, eta, gamma = params[:3]
        theta = times[idx] * np.exp(params[3:][idx])
        w, x, h = _smile(k, theta, rho, eta, gamma)
        s = np.sqrt(w)
        d1 = -k / s + s / 2
        price = sign * (df * ndtr(sign*d1) - dk * ndtr(sign*(d1-s)))
        residual = (price - mid) / halfspread
        norm = np.hypot(1, residual)
        loss = np.sum(weight * (norm - 1))
        dprice_dw = df * np.exp(-0.5*d1**2) / (2*s*np.sqrt(2*np.pi))
        grad = weight * residual / norm * dprice_dw / halfspread
        dw_dlogphi = theta / 2 * (rho + (x + rho)/h) * x
        dw_dlogtheta = w - dw_dlogphi * (gamma + (1-gamma)*theta/(1+theta))
        return loss, np.r_[grad @ (theta/2 * x * (1 + 1/h)),
                           grad @ dw_dlogphi / eta,
                           grad @ (dw_dlogphi * np.log1p(1/theta)),
                           np.bincount(idx, grad * dw_dlogtheta)]

    # log(theta_i) = log(T_i) + log(ATM variance rate_i).
    n = len(times)
    matrix = np.zeros((n-1, n+3))
    matrix[:, 3:] = np.diff(np.eye(n), axis=0)
    ordered = LinearConstraint(matrix, -np.diff(np.log(times)), np.inf)
    initial = np.r_[-0.6, 0.7, 0.4, np.full(n, log(0.25**2))]
    def butterfly(params):
        rho, eta, gamma = params[:3]
        # theta*phi increases to eta; theta*phi² peaks at theta=1-2*gamma.
        peak = 1 - 2*gamma
        factor = peak**peak / (1 + peak)**(1 + peak)
        return 4 - 1e-6 - (1 + abs(rho))*np.array([eta, eta**2 * factor])

    bounds = [(-0.999, 0.999), (0.001, 4), (0, 0.5)] + [(log(0.01**2), log(3**2))]*n
    result = minimize(objective, initial, jac=True, method="SLSQP", bounds=bounds,
                      constraints=[ordered, {"type": "ineq", "fun": butterfly}], options={"maxiter": 500, "ftol": 1e-10})
    theta = times * np.exp(result.x[3:])
    if not result.success or not np.all(np.isfinite(theta)) or np.min(np.diff(theta)) < -1e-10:
        raise RuntimeError(f"SSVI calibration failed: {result.message}")
    theta = np.maximum.accumulate(theta)
    params = result.x.copy()
    params[3:] = np.log(theta / times)
    surface = Surface(valuation.isoformat(), [q.expiry.isoformat() for q in knots], times.tolist(),
                      [q.forward for q in knots], [q.discount for q in knots], theta.tolist(),
                      *map(float, result.x[:3]), K_MIN, K_MAX)
    return surface, rows, dict(objective=float(objective(params)[0]), iterations=result.nit)
