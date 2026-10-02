# Concepts in Plain Words

## Sharpe ratio
Return per unit of risk. Higher is better. Average return (above the
risk-free rate) divided by volatility.

## Overfitting
Tuning a strategy until it fits past data perfectly, including the noise.
It looks great on history and fails on new data.

## Multiple testing (the core problem)
Flip 100 coins 10 times each. Some coin will get 9 heads. That coin is
not special; you just tried many. Same with strategies: try enough
variants and one will look skilled by pure luck.

## Deflated Sharpe Ratio (DSR)
Step 1: work out how high a Sharpe you would expect from the luckiest of
N random strategies. Step 2: check if yours beats that bar, adjusting for
fat tails, skew, and how many weeks of data you have.
Answer: a probability (0 to 1) that the true Sharpe is above zero.

## PBO via CSCV
1. Cut the history into 16 equal chunks.
2. Pick 8 chunks as "training", the other 8 as "testing". Do this for
   every possible way (12,870 ways).
3. Each time: find the best strategy on training. See where it ranks on testing.
4. If it lands in the bottom half, count one failure.

PBO = failures / total splits.
PBO 0.31 means: 31% of the time, the winner falls apart out-of-sample.

## Walk-forward validation
Train on 3 years, test on the next 6 months, slide forward, repeat.
Decay ratio = average test Sharpe / average train Sharpe.
Near 1.0 = holds up. Below 0.5 = doesn't generalise.

## Skewness and kurtosis
Skew = lopsided returns. Kurtosis = fat tails (extreme weeks happen more
than a bell curve says). Both make a plain Sharpe ratio less trustworthy.

## Formulas (for deflated_sharpe.py docstrings)

Expected best Sharpe from N luck-only trials:

$$SR_0 = \sqrt{V}\left[(1-\gamma)\,\Phi^{-1}\!\left(1-\tfrac{1}{N}\right) + \gamma\,\Phi^{-1}\!\left(1-\tfrac{1}{Ne}\right)\right]$$

- $V$ = variance of Sharpe ratios across trials
- $\gamma \approx 0.5772$ (Euler-Mascheroni constant)
- $\Phi^{-1}$ = inverse normal CDF

Deflated Sharpe probability:

$$DSR = \Phi\!\left(\frac{(\widehat{SR}-SR_0)\sqrt{T-1}}{\sqrt{1-\gamma_3\widehat{SR}+\frac{\gamma_4-1}{4}\widehat{SR}^2}}\right)$$

- $T$ = number of observations
- $\gamma_3$ = skew, $\gamma_4$ = raw kurtosis (normal = 3)
- Sharpe must be **per-period (weekly)** here, not annualised. Easy bug to make.
