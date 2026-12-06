from datetime import datetime, timedelta
from math import exp, log, sqrt

import numpy as np
import pytest

from options_pricing import black76
from options_pricing.arbitrage import check_grid, check_surface
from options_pricing.chain import NY, QuoteIV, year_fraction
from options_pricing.surface import Surface, fit_surface


def test_joint_fit_recovers_synthetic_smiles_and_interpolation():
    start = datetime(2022, 7, 1, 16, tzinfo=NY)
    quotes = []
    for days in (30, 90, 270):
        expiry = start + timedelta(days=days)
        t = year_fraction(start, expiry)
        f, d, theta = 100*exp(0.02*t), exp(-0.03*t), 0.05*t
        rho, eta, gamma = -0.55, 1, 0.35
        for k in np.linspace(-0.17, 0.14, 33):
            x = k*eta / (theta**gamma * (1+theta)**(1-gamma))
            w = theta/2 * (1 + rho*x + sqrt(1 + 2*rho*x + x*x))
            strike = f*exp(k)
            iv = sqrt(w/t)
            option = "call" if k >= 0 else "put"
            mid = black76(option, f, strike, t, iv, 0.03)
            spread = min(mid/10, 0.01)
            quotes.append(QuoteIV("SPXW", expiry, t, strike, option, mid-spread, mid+spread,
                                  f, d, iv, 0, "newton"))
    surface, used, _ = fit_surface(quotes, start)
    assert used == quotes
    assert check_surface(surface)["violations"] == 0
    for q in used:
        assert surface.implied_vol(q.strike, q.expiry) == pytest.approx(q.iv, abs=2e-4)
    expiry = start + timedelta(days=60)
    t = year_fraction(start, expiry)
    f, d = surface.carry(t)
    assert f == pytest.approx(100*exp(0.02*t))
    assert d == pytest.approx(exp(-0.03*t))
    assert surface.implied_vol(f, expiry) == pytest.approx(sqrt(0.05), abs=1e-4)
    for edge in (surface.k_min, surface.k_max):
        assert surface.implied_vol(f*exp(edge), expiry) > 0
    for strike, when in ((f*exp(0.151), expiry), (f, start), (f, start+timedelta(days=300))):
        with pytest.raises(ValueError):
            surface.implied_vol(strike, when)


def test_checker_exposes_butterfly_and_calendar_violations():
    t = np.array([0.25, 0.5])
    k = np.log([0.9, 1, 1.1])
    strikes = np.array([[90, 100, 110], [90, 100, 110]])
    calls = [[15, 12, 3], [15, 8, 4]]
    variance = [[0.03, 0.03, 0.03], [0.04, 0.04, 0.02]]
    checks = check_grid(t, k, strikes, calls, variance)
    assert checks["decreasing_calls"]["violations"] == 0
    assert checks["convex_calls"]["violations"] == 1
    assert checks["convex_calls"]["location"]["strike"] == 100
    assert checks["calendar"]["violations"] == 1
    assert checks["calendar"]["location"]["k"] == pytest.approx(log(1.1))


def test_checker_detects_insufficient_butterfly_margin_between_knots():
    # theta*phi² peaks at 0.5 for gamma=0.25. Both endpoint tests alone would pass.
    s = Surface("", [], [1, 2], [100, 100], [1, 1], [0.01, 4], 0, 3.3, 0.25, -0.1, 0.1)
    checks = check_surface(s)["checks"]
    assert checks["butterfly_curvature"]["violations"] == 1
    assert checks["butterfly_curvature"]["location"]["theta"] == 0.5
