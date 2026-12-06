"""Independent sufficient-condition and finite-difference checks for fitted SSVI surfaces."""

from math import log, sqrt

import numpy as np

from .analytic import black76


def _worst(values, tolerance, **coordinates):
    values = np.asarray(values)
    if not np.all(np.isfinite(values)):
        raise ValueError("arbitrage diagnostics require finite margins")
    i = np.unravel_index(np.argmin(values), values.shape)
    return dict(min_margin=float(values[i]), tolerance=tolerance,
                violations=int(np.count_nonzero(values < -tolerance)),
                location={name: float(np.broadcast_to(data, values.shape)[i])
                          for name, data in coordinates.items()})


def check_grid(times, k, strikes, calls, variance):
    """Accept independently supplied slices, including non-SSVI surfaces for negative controls."""
    t, k = np.asarray(times), np.asarray(k)
    strikes, calls, variance = map(np.asarray, (strikes, calls, variance))
    if (t.ndim != 1 or k.ndim != 1 or len(t) < 2 or len(k) < 3
            or any(a.shape != (len(t), len(k)) for a in (strikes, calls, variance))
            or not np.all(np.diff(t) > 0) or not np.all(np.diff(k) > 0)
            or not np.all(np.diff(strikes, axis=1) > 0)):
        raise ValueError("expected increasing maturities, moneyness and strikes on a rectangular grid")
    slopes = np.diff(calls, axis=1) / np.diff(strikes, axis=1)
    return dict(
        decreasing_calls=_worst(-slopes, 1e-10, time=t[:, None], k=k[:-1], strike=strikes[:, :-1]),
        convex_calls=_worst(np.diff(slopes, axis=1), 1e-10,
                            time=t[:, None], k=k[1:-1], strike=strikes[:, 1:-1]),
        calendar=_worst(np.diff(variance, axis=0), 1e-12, time=t[:-1, None],
                        next_time=t[1:, None], k=k, strike=strikes[:-1]),
    )


def check_surface(surface):
    t, theta = np.asarray(surface.times), np.asarray(surface.theta)
    rho, eta, gamma = surface.rho, surface.eta, surface.gamma
    if (not np.all(np.isfinite(theta) & (theta > 0)) or not abs(rho) < 1 or not eta > 0
            or not 0 <= gamma <= 0.5 or not np.all(np.diff(t) > 0)):
        raise ValueError("invalid SSVI parameters or maturity knots")
    # On the supported theta interval, only the second butterfly test can peak in the interior.
    points = np.unique(np.r_[theta, np.clip(1 - 2*gamma, min(theta), max(theta))])
    phi = eta / (points**gamma * (1 + points)**(1 - gamma))
    ratio = (1 - gamma) / (1 + points)  # derivative of theta*phi, divided by phi
    checks = dict(
        atm_order=_worst(np.diff(theta), 0.0, time=t[:-1], next_time=t[1:]),
        calendar_derivative_lower=_worst(ratio, 0.0, theta=points),
        calendar_derivative_upper=_worst(1 + sqrt(1-rho**2) - rho**2 * ratio, 0.0, theta=points),
        wing_slope=_worst(4 - points*phi*(1 + abs(rho)), 0.0, theta=points),
        butterfly_curvature=_worst(4 - points*phi**2*(1 + abs(rho)), 0.0, theta=points),
    )
    # The wing-slope inequality is strict, including equality at a knot.
    checks["wing_slope"]["violations"] = int(np.count_nonzero(points*phi*(1 + abs(rho)) >= 4))

    times = np.r_[np.linspace(t[:-1], t[1:], 4, endpoint=False).T.ravel(), t[-1]]
    k = np.linspace(surface.k_min, surface.k_max, 161)
    strikes, calls, variances = [], [], []
    for maturity in times:
        f, d = surface.carry(maturity)
        w = surface.total_variance(k, maturity)
        if np.any(w <= 0):
            raise ValueError("nonpositive total variance")
        ks = f * np.exp(k)
        rate = -log(d) / maturity
        calls.append([black76("call", f, strike, maturity, sqrt(v / maturity), rate)
                      for strike, v in zip(ks, w)])
        strikes.append(ks)
        variances.append(w)
    checks.update(check_grid(times, k, strikes, calls, variances))
    return dict(grid=dict(maturities=len(times), strike_points=len(k), time_min=t[0], time_max=t[-1],
                          k_min=k[0], k_max=k[-1], strike_min=np.min(strikes), strike_max=np.max(strikes)),
                checks=checks, violations=sum(entry["violations"] for entry in checks.values()))
