# Options pricing and implied volatility surface

This Python library prices vanilla options and reconstructs the SPX implied volatility surface from the July 1, 2022 end-of-day book. The fit uses 6,194 quotes across 50 settlement times. Independent checks found zero arbitrage violations beyond tolerance. Only 28.9% of fitted prices fell inside the observed bid/ask spreads.

**Downside implied volatility was higher** for all three standard expiries examined. At equal absolute log-forward moneyness of 0.05, the market gap was **6.29 volatility points** on July 15, **5.48** on September 16 and **4.18** on December 16. Each gap remained positive across its interpolated bid/ask range. The sample covers one historical session and lacks intraday quote timestamps. [Strikes, spread bounds and fit limitations](reports/2022-07-01/fit.md#observed-downside-skew)

![Observed SPX smile medians and fitted SSVI curves for three AM expiries, July 1, 2022.](reports/2022-07-01/smiles.png)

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

## American exercise on a binomial tree

`crr_price` uses the same spot, dividend yield, volatility and time conventions as `black_scholes`. With American exercise, each node takes the larger of the immediate payoff and the discounted expected value of continuing. Pass `exercise="european"` to allow exercise only at expiry.

```python
from options_pricing import crr_price

price = crr_price("put", spot=100, strike=100, time=1, volatility=0.25,
                  rate=0.075, dividend_yield=0.05, steps=512, extrapolate=True)
print(round(price, 6))  # 8.584941 per unit
```

`steps=N` gives a raw N-step price by default. With `extrapolate=True`, the pricer also computes a fine tree with M = 2N for even N and M = 2N + 1 for odd N. It estimates the limit as `V_M + (V_M − V_N) × N / (M − N)`. Preserving parity keeps an at-the-money strike aligned the same way on both grids. Strike alignment at other spots can still change, so extrapolation can vary with the chosen grids.

For the example above, the published fixed-point exercise premium is 0.36711123 per unit. Adding the European put value of 8.21782460 gives a reference price of **8.58493583**. Both final extrapolated prices pass the absolute tolerance of **0.0001**. Each raw value below uses the same fine grid as the extrapolated value alongside it. [Andersen, Lake and Offengenden benchmark in QuantLib](https://github.com/lballabio/QuantLib/blob/master/test-suite/americanoption.cpp#L1980-L2053)

| Coarse → fine steps | Raw fine price | Extrapolated price | Extrapolated minus reference |
| --- | ---: | ---: | ---: |
| 127 → 255 | 8.59355011 | 8.58493436 | −0.00000147 |
| 255 → 511 | 8.58926382 | 8.58499428 | +0.00005845 |
| 511 → 1023 | 8.58710036 | 8.58494112 | +0.00000529 |
| 128 → 256 | 8.57977791 | 8.58492046 | −0.00001537 |
| 256 → 512 | 8.58238501 | 8.58499211 | +0.00005628 |
| 512 → 1024 | 8.58366278 | 8.58494055 | +0.00000472 |

The extrapolated American price is bounded below by both immediate exercise and the analytic European price. Its upper bound is the larger of spot and discounted spot for a call, or strike and discounted strike for a put. Extrapolated European prices use discounted intrinsic and discounted spot or strike as bounds. A tree with a transition probability outside [0, 1] raises `ValueError` and requires more steps. At zero volatility the pricer checks the deterministic payoff at expiry and, for American exercise, today and any interior maximum.

## European Monte Carlo pricing

`monte_carlo_price` draws the terminal stock price directly from the Black–Scholes distribution. It returns the discounted price per unit and an estimated standard error in the same units. The seed reproduces both values in the same software environment. Numba compiles the loop that computes discounted payoffs and controls.

```python
from options_pricing import monte_carlo_price

estimate = monte_carlo_price("call", spot=100, strike=105, time=0.75, volatility=0.24,
                             rate=0.05, dividend_yield=0.02, method="sobol",
                             payoffs=16384, seed=7, control_variate=True)
print(estimate.price, estimate.standard_error)
```

- **Pseudorandom sampling** (`method="pseudo"`) draws independent standard normals. With `antithetic=True`, each draw prices both `z` and `−z`. The average of that pair counts as one observation when computing standard error.
- **Scrambled Sobol sampling** (`method="sobol"`) uses eight independently seeded scrambles. Each gets an equal, power-of-two number of normal draws. Standard error is the sample standard deviation of the production scramble means divided by the square root of their count. [SciPy Sobol documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.qmc.Sobol.html)
- **Stock control variate** (`control_variate=True`) subtracts a fitted multiple of the discounted terminal stock’s deviation from its known mean, `spot × exp(−dividend_yield × time)`. An independent pilot fits the coefficient on paths or pair averages and uses one eighth of the budget, rounded down. For Sobol this consumes one scramble and leaves seven for pricing. A constant pilot control gives a coefficient of zero.

`payoffs` includes both legs of every pair and all pilot evaluations. Allow at least two independent observations for pseudorandom sampling. Sobol requires a power-of-two count of at least eight draws or pairs. The control requires at least 16 draws or pairs. Expired contracts, zero volatility, zero spot, and zero strike use their analytic value and return zero sampling error.

### Equal-budget comparison

From an installed checkout, run `python benchmarks/monte_carlo.py`. The example above has a Black–Scholes value of **7.015989430**. Each row uses 32 independently seeded runs of 16,384 total payoffs. Mean error is the average simulated price minus Black–Scholes. Variance is the sample variance of the 32 prices. Median wall time covers sampling and pricing after a separate warm-up and varies by machine.

| Method | Antithetic | Control | Mean error | Run variance | Warm median (ms) |
| --- | --- | --- | ---: | ---: | ---: |
| Pseudorandom | No | No | −0.0090717 | 0.0081588 | 0.157 |
| Pseudorandom | No | Yes | +0.0025044 | 0.0027587 | 0.166 |
| Pseudorandom | Yes | No | −0.0406587 | 0.0059543 | 0.104 |
| Pseudorandom | Yes | Yes | −0.0020127 | 0.00041958 | 0.113 |
| Sobol | No | No | +0.0000306 | 0.0000050527 | 0.883 |
| Sobol | No | Yes | +0.0000038 | 0.0000012078 | 0.893 |
| Sobol | Yes | No | −0.0003045 | 0.0000077860 | 0.827 |
| Sobol | Yes | Yes | +0.0001876 | 0.0000063357 | 0.827 |

On this call the stock control reduced variance for all four sampling configurations. The lowest observed variance came from Sobol with the stock control alone. The fastest median was 0.104 ms for pseudorandom antithetic pairs.

## Replay and query the SPX surface

The final clean replay used Python 3.13.9, NumPy 2.3.5, SciPy 1.16.3, Numba 0.62.1 and Matplotlib 3.10.6. Install the package as above. From the repository root, place the verified daily CSV and sample archive in `data/raw/` as described in the [snapshot record](reports/2022-07-01/snapshot.md). Run the replay command.

```sh
python -m options_pricing.report
```

The command writes the normalized quotes to `data/derived/2022-07-01/chain.csv`, which Git ignores. Each row retains the settlement timestamp, ACT/365F maturity, side, strike, bid, ask, forward, discount, IV, solver status, signed repricing error and fit membership. Aggregate outputs in `reports/2022-07-01/` include the fitted parameters, filter counts, residuals by expiry, independent arbitrage checks, the matched-wing comparison in `skew.csv` and the smile overlay in `smiles.png`. The checked-in fit can also be queried without the vendor files.

```python
import json
from datetime import datetime
from pathlib import Path

from options_pricing import Surface

surface = Surface(**json.loads(Path("reports/2022-07-01/surface.json").read_text()))
expiry = datetime.fromisoformat("2022-07-15T09:30:00-04:00")
print(f"{surface.implied_vol(3800, expiry):.2%}")
```

The query accepts timezone-aware expiry times, including times between fitted settlements. The [fit report](reports/2022-07-01/fit.md) specifies the valid strike range relative to the interpolated forward and the time conventions.
