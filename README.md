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
