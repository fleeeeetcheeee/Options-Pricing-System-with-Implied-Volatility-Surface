"""Compare eight European estimators at the same total number of payoff evaluations."""

from itertools import product
from statistics import mean, median, variance
from time import perf_counter

from options_pricing import black_scholes, monte_carlo_price


def main():
    contract = ("call", 100, 105, 0.75, 0.24, 0.05, 0.02)
    reference = black_scholes(*contract)
    budget = 16384
    print(f"Black–Scholes {reference:.9f}, {budget} payoffs per run, seeds 0–31")
    print("method  pair  control  mean-reference  run variance  median ms")
    for method, paired, control in product(("pseudo", "sobol"), (False, True), (False, True)):
        settings = dict(method=method, antithetic=paired, control_variate=control, payoffs=budget)
        monte_carlo_price(*contract, seed=32, **settings)
        prices, elapsed = [], []
        for seed in range(32):
            start = perf_counter()
            estimate = monte_carlo_price(*contract, seed=seed, **settings)
            elapsed.append(perf_counter() - start)
            prices.append(estimate.price)
        print(f"{method:6} {str(paired):5} {str(control):7} {mean(prices) - reference:+14.7f}"
              f" {variance(prices):13.5g} {1000 * median(elapsed):10.3f}")


if __name__ == "__main__":
    main()
