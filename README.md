# Options pricing and implied volatility surface

This project uses European option prices as a reference for reconstructing the SPX implied volatility surface. The analytic pricers and the [July 1, 2022 snapshot inventory](reports/2022-07-01/snapshot.md) are available. The [project plan](PLAN.md) tracks the remaining milestones.

## Run the analytic pricers

Use Python 3.10 or later. From the repository root, install the package and run the offline tests.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest -q
```

```python
from options_pricing import black_scholes

price = black_scholes("call", spot=100, strike=105, time=0.75,
                      volatility=0.24, rate=0.05, dividend_yield=0.02)
print(round(price, 6))  # 7.015989 per unit
```

All three functions accept `"call"` or `"put"` and return the present value per unit of underlying. Supply time as an ACT/365F year fraction (actual elapsed days, including fractional days, divided by 365). Rates and dividend yields are continuously compounded annual decimals. A payoff at time `T` is discounted by `exp(-rate * T)`.

| Function | Underlying input | Annualized volatility |
| --- | --- | --- |
| `black_scholes` | Spot with continuous dividend yield, default zero | Lognormal, e.g. `0.20` for 20% |
| `black76` | Forward for the option expiry | Lognormal, e.g. `0.20` for 20% |
| `bachelier` | Forward for the option expiry, which may be negative | Normal, in price units per square-root year |

At expiry each function returns intrinsic value. With zero volatility each returns the discounted payoff at the deterministic forward. For Black–Scholes that forward is `spot * exp((rate - dividend_yield) * T)`. The forward-model volatility conventions also appear in the [QuantLib formula definitions](https://github.com/lballabio/QuantLib/blob/master/ql/pricingengines/blackformula.hpp).

## Greeks and implied volatility

```python
from options_pricing import black76, greeks, implied_volatility

price = black76("call", forward=100, strike=105, time=0.75, volatility=0.24, rate=0.05)
contract = dict(underlying=100, strike=105, time=0.75, rate=0.05)
risk = greeks("black76", "call", volatility=0.24, **contract)
result = implied_volatility("black76", "call", price=price, **contract)
print(round(result.volatility, 6), result.status)  # 0.24 newton
```

Both functions accept the model names `black_scholes`, `black76` and `bachelier`. Supply spot as `underlying` for Black–Scholes and the expiry forward for the other two. Only Black–Scholes takes a dividend yield.

Each Greek varies one input and holds the other model inputs fixed, including strike. For Black–Scholes, time and rate bumps hold spot and dividend yield fixed, so the forward moves. For Black–76 and Bachelier, the same bumps hold the quoted forward fixed.

| Greek | Change measured | Units |
| --- | --- | --- |
| Delta | First derivative with respect to spot or forward | Price per underlying point |
| Gamma | Second derivative with respect to spot or forward | Price per underlying point squared |
| Vega | First derivative with respect to annualized volatility | Price per 1.0 change in model volatility. Multiply lognormal vega by 0.01 for one percentage point. Bachelier vega uses one unit of normal volatility. |
| Theta | Passage of time toward a fixed expiry, `−∂price/∂T` | Price per year. Divide by 365 for a local per-day estimate. |
| Rho | First derivative with respect to the continuously compounded rate | Price per 1.0 change in rate. Multiply by 0.0001 for one basis point. |

`greeks` requires positive time and volatility. The lognormal models also require positive spot or forward and strike for this calculation. Inputs outside this domain raise `ValueError`.

The IV solver uses analytic vega for Newton steps. Small vega, a step outside the bracket or stalled progress triggers [SciPy’s bracketed Brent method](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.brentq.html). A successful solve reprices the input within `price_tolerance`, which defaults to **1e-10 price units**. When vega is small, even a tiny price change can imply a large volatility change.

| Result status | Meaning |
| --- | --- |
| `newton`, `brent` | The returned annualized volatility reprices within tolerance. |
| `zero_volatility` | Price equals the discounted deterministic payoff. The returned volatility is zero. |
| `upper_bound` | Price equals the lognormal limit at infinite volatility. |
| `expired`, `indeterminate` | Price matches an expired payoff or a lognormal contract whose value is independent of volatility. |
| `invalid_price` | The price is nonfinite, outside the model bounds or inconsistent with the payoff at expiry. |
| `no_convergence` | The solver could not verify a root within the requested price tolerance. |

Only `newton`, `brent` and `zero_volatility` carry a numeric volatility. Boundary checks use the supplied price before applying the solver tolerance. If a quoted price rounds to the deterministic payoff, the quote has lost the information needed to recover a positive volatility.
