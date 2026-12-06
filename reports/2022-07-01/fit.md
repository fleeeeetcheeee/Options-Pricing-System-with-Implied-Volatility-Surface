# July 1, 2022 SPX volatility surface

The HistoricalData.net end-of-day book yielded **8,288 out-of-the-money implied volatilities**. Every accepted Black–76 IV repriced its own midpoint within 1e-8 index points. The smooth SSVI fit used **6,194 quotes across 50 settlement times**. Its prices landed inside **1,790 quoted bid/ask intervals (28.9%)**. The surface passed the analytic and grid arbitrage checks. The limited spread coverage matters when using it to describe an individual quote. [Run counts](fit_manifest.json) · [Residuals by expiry](expiry_fit.csv) · [Arbitrage diagnostics](arbitrage.json)

## Chain construction

The daily CSV and rate archive must match the recorded SHA-256 digests. The feed identifies the session and settlement type. Our valuation convention is July 1 at 16:00 New York time. For the expirations in this snapshot we assign 09:30 to AM opening settlements and 16:00 to PM closing settlements. These are scheduled valuation times. The feed omits exact quote times and the timestamps of the individual component prints that determine the settlement value. ACT/365F uses elapsed UTC seconds, preserving both intraday differences and daylight-saving changes. [Snapshot and source terms](snapshot.md)

| Disjoint row outcome | Count |
| --- | ---: |
| Other contract root | 15,346 |
| Expired by valuation time | 510 |
| Missing, nonpositive or nonfinite bid, ask or displayed size | 771 |
| Spread above 50% of midpoint | 470 |
| ITM leg or discarded side of an exact ATM tie | 9,513 |
| Accepted OTM/ATM midpoint | 8,288 |
| **Input rows** | **34,898** |

The pipeline checks European style, OSI identity, observation date and root/settlement agreement. It drops every copy of a duplicated leg before checking prices. Crossed markets, invalid contracts and duplicates each accounted for zero rows here. Positive locked quotes can pass. Among accepted quotes, 6,406 IVs converged with Newton and 1,882 with Brent. The largest absolute repricing error was 9.96e-9 index points.

Discounts use the archive manifest’s July 1 Treasury par yields at 1 month, 3 months, 1, 2, 5, 10 and 30 years. The annual percentages are 1.27, 1.73, 2.79, 2.84, 2.88, 2.88 and 3.11. We linearly interpolate yields in ACT/365F maturity, hold the endpoints flat, and approximate a zero rate with the resulting yield to compute D = exp(−rT). This par-yield proxy introduces discount-curve model error.

For each distinct root and settlement time, pair calls and puts by strike after quote filtering. Take the 15 pairs with the smallest combined absolute bid/ask widths, breaking ties by strike. Use all available pairs when 3–14 survive. The expiry forward is the median of K + (call mid − put mid)/D across those pairs. Below the forward use puts, and at or above it use calls. The final December 2027 expiry had no eligible pairs. Rates, discounts, pair counts and forwards for every unexpired group are in the [expiry table](expiry_fit.csv).

## SSVI calibration and domain

The fit covers log-forward moneyness k = log(K/F) from **−0.25 to +0.15** and settlement times from **July 5, 2022 at 16:00 EDT to December 18, 2026 at 09:30 EST**, inclusive. The 2,094 accepted quotes outside that moneyness window remain in the local cleaned chain. Some short maturities have narrower observed coverage than the model domain. For July 5, for example, the fitted quotes span k from −0.0911 to +0.0352. Consult the per-expiry coverage before interpreting wing values.

With θ the ATM total variance and x = kφ(θ), the fitted surface is

    φ(θ) = η / [θ^γ (1 + θ)^(1 − γ)]
    w(k,T) = θ/2 × [1 + ρx + √((x + ρ)² + 1 − ρ²)]
    IV(K,T) = √(w(k,T)/T)

SLSQP fits the 50 ATM knots and three shared parameters jointly. Each model price comes from Black–76 using w. For each quote, divide the model-minus-midpoint residual by the larger of half the quoted spread and 0.25 index points. Minimize the mean of √(1 + residual²) − 1 within each expiry, then average equally across expiries. The objective reached 1.19018. The fitted ρ, η and γ are −0.743436, 1.802388 and 0.247674. The expiry table reports price RMSE and median and 95th-percentile absolute errors divided by the actual full spread. Locked markets contribute to the inside-spread count and are omitted from spread ratios. [Full-precision parameters and knots](surface.json)

Parameter bounds are −0.999 ≤ ρ ≤ 0.999, 0.001 ≤ η ≤ 4, 0 ≤ γ ≤ 0.5, and 0.01 ≤ ATM IV ≤ 3 at every knot. The optimizer enforces nondecreasing θ. Between knots, interpolate θ, log F and log D linearly in elapsed time. Queries outside the stated time or moneyness domain raise an error.

## Independent checks

The calendar derivative ratio ∂(θφ)/∂θ divided by φ equals (1−γ)/(1+θ). Its range and the ordered ATM knots satisfy the calendar conditions. For the two butterfly conditions, θφ increases toward η and θφ² attains its maximum at θ = 1−2γ (the limit at zero when γ = 0.5). The optimizer constrains both global maxima multiplied by 1+|ρ| to at most 4−1e-6. A separate checker evaluates the published inequalities over the supported θ interval, including any interior extremum. [Gatheral and Jacquier, Corollary 4.1](https://arxiv.org/pdf/1204.0646)

The grid checker repriced discounted calls at 161 evenly spaced k values, including both edges, at each of 50 expiries and three intermediate times per interval. Across all 197 maturities, the smallest increase in adjacent strike slopes was −1.29e-13 against a tolerance of 1e-10. The smallest calendar increment at fixed k was +1.34e-5 against a tolerance of 1e-12. There were **zero violations beyond tolerance**. The diagnostics give each worst margin and its location. Tests also feed the checker a nonconvex call slice and a pair with crossing total variance. [Grid extent, margins and locations](arbitrage.json)
