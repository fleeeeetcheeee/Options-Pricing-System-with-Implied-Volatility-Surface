"""Measure matched-wing skew and overlay liquid market smiles for the recorded SPX book."""

from bisect import bisect_left
from datetime import date
from io import BytesIO
from math import exp, log
from statistics import median

import numpy as np
from matplotlib.figure import Figure
from matplotlib.ticker import MultipleLocator

from .implied_vol import implied_volatility


EXPIRIES = (date(2022, 7, 15), date(2022, 9, 16), date(2022, 12, 16))
DISTANCE = 0.05


def _wing(quotes, target):
    """Interpolate midpoint, bid and ask IV in k on one side of the forward."""
    option = "put" if target < 0 else "call"
    side = sorted((q for q in quotes if q.option == option), key=lambda q: q.strike)
    k = [log(q.strike / q.forward) for q in side]
    i = bisect_left(k, target)
    if i < len(k) and abs(k[i] - target) < 1e-14:
        left = right = i
    elif i > 0 and abs(k[i-1] - target) < 1e-14:
        left = right = i-1
    elif 0 < i < len(k) and k[i] - k[i-1] <= 0.01:
        left, right = i-1, i
    else:
        raise ValueError(f"no liquid bracket within 0.01 log-moneyness at {target:+.2f}")

    def interval(q):
        bounds = []
        for price in (q.bid, q.ask):
            result = implied_volatility("black76", q.option, price, q.forward, q.strike,
                                        q.time, -log(q.discount)/q.time)
            if result.volatility is None:
                raise ValueError(f"unusable IV bound for {q.expiry} strike {q.strike}")
            bounds.append(result.volatility)
        return np.array([bounds[0], q.iv, bounds[1]])

    values = interval(side[left])
    if left != right:
        weight = (target - k[left]) / (k[right] - k[left])
        values += weight * (interval(side[right]) - values)
    return 100 * values


def skew_report(quotes, surface):
    figure = Figure(figsize=(10.5, 4.1), facecolor="white")
    axes = figure.subplots(1, 3, sharex=True, sharey=True)
    figure.subplots_adjust(left=0.07, right=0.98, top=0.74, bottom=0.25, wspace=0.14)
    results = []
    for day, ax in zip(EXPIRIES, axes):
        liquid = [q for q in quotes if q.root == "SPX" and q.expiry.date() == day
                  and q.ask-q.bid <= 0.10*(q.ask+q.bid)/2]
        down, up = (_wing(liquid, k) for k in (-DISTANCE, DISTANCE))
        first = liquid[0]
        strikes = [first.forward * exp(k) for k in (-DISTANCE, DISTANCE)]
        fitted = [100*surface.implied_vol(strike, first.expiry) for strike in strikes]
        results.append(dict(expiry=first.expiry.isoformat(), forward=first.forward, abs_k=DISTANCE,
                            down_strike=strikes[0], up_strike=strikes[1],
                            down_bid_iv_pct=down[0], down_mid_iv_pct=down[1], down_ask_iv_pct=down[2],
                            up_bid_iv_pct=up[0], up_mid_iv_pct=up[1], up_ask_iv_pct=up[2],
                            difference_points=down[1]-up[1], low_points=down[0]-up[2],
                            high_points=down[2]-up[0], fit_difference_points=fitted[0]-fitted[1]))

        k = np.array([log(q.strike / q.forward) for q in liquid])
        iv = np.array([100*q.iv for q in liquid])
        centers, medians = [], []
        edges = np.linspace(-0.10, 0.10, 21)
        for left, right in zip(edges[:-1], edges[1:]):
            selected = (k >= left) & (k < right)
            if selected.sum() >= 3:
                centers.append(100*median(k[selected]))
                medians.append(median(iv[selected]))
        grid = np.linspace(max(-0.1, min(k)), min(0.1, max(k)), 151)
        line, = ax.plot(100*grid, 100*np.sqrt(surface.total_variance(grid, first.time)/first.time),
                        color="#146a77", linewidth=2, label="SSVI fit")
        points = ax.scatter(centers, medians, color="#292d42", s=16, label="Market bin median", zorder=3)
        wings = ax.errorbar([-100*DISTANCE, 100*DISTANCE], [down[1], up[1]],
                            yerr=[[down[1]-down[0], up[1]-up[0]], [down[2]-down[1], up[2]-up[1]]],
                            fmt="D", color="#aa4c22", markersize=5, capsize=3, lw=1.4,
                            label="Matched market IV and bid/ask", zorder=4)
        ax.set_title(day.strftime("%d %b %Y"), loc="left", fontsize=11)
        ax.set_xlim(-10, 10)
        ax.xaxis.set_major_locator(MultipleLocator(5))
        ax.grid(axis="y", color="#dce3e5", linewidth=0.7)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Implied volatility (%)")
    figure.supxlabel("Log-moneyness   100 × log(strike / forward)", y=0.125, fontsize=10)
    figure.text(0.07, 0.94, "SPX implied volatility by strike", fontsize=16, weight="bold")
    figure.text(0.07, 0.86, "1 July 2022 end-of-day book  ·  standard AM settlements", fontsize=10)
    figure.legend(handles=[points, line, wings], loc="lower center", ncol=3, frameon=False, fontsize=9)
    image = BytesIO()
    figure.savefig(image, format="png", dpi=150)
    return results, image.getvalue()
