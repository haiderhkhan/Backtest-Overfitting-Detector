# Limitations — read before believing any number

Blunt list of why every result from `examples/real_psx_run.py` is an
**upper bound**, not a forecast.

1. **Survivorship bias.** `data/universe.yaml` is today's liquid KSE-100
   subset applied to ten years of history. Companies that shrank, delisted
   or collapsed are not in it. Backtesting only the survivors inflates
   returns and hides drawdowns. The psxdata API has no point-in-time index
   membership, so this cannot be fixed with this data source alone.
2. **Trading costs are a rough flat estimate, not realistic.** The engine
   charges one flat rate, `cost_bps`, on every buy and sell when its picks
   change: 25 or 50 basis points (0.25% or 0.50%) in the newer sweeps (v3,
   v4, v5), nothing in the first sweep (v1) or in half of the second (v2).
   Those rates are guesses; real PSX costs differ by broker and by stock.
   Slippage, borrow cost and market impact are still left out, and so are
   the small trades that reset the weights after prices move. Every trade
   fills at the weekly close. Short-lookback, short-holding configs trade
   the most, so they are the most flattered by this.
3. **PSX liquidity.** Many names trade thinly. The stale-price warnings in
   `data/returns.py` are the symptom; the disease is that fills at the
   printed close are fiction for illiquid stocks, and equal-weighting a
   thin name is not achievable at size.
4. **Short selling is largely theoretical on PSX.** Regulated short
   selling exists only for a limited eligible-scrips list with margin and
   uptick constraints, and stock borrow is scarce. The short leg of the
   long-short portfolio should be read as "what a hedge would have done",
   not as something you could have executed. All of v1 and half of v2 have
   that short leg. The newer sweeps (v3, v4, v5) are long-only and have
   none. Their return is the picks minus the average of all the stocks, so
   it says if the picks beat the average, not how much money they made.
5. **Thin history vs walk-forward folds.** Ten years of weekly data with
   3-year train / 6-month test windows yields roughly 14 folds; shorter
   trial series (long lookbacks) yield fewer. The decay ratio is a noisy
   average of noisy Sharpes. Warnings fire below 5 folds, but even 10 is
   not a lot.
6. **The universe is current-constituent and hand-picked.** Forty-odd
   names is enough to run the machinery, not enough for a credible
   quintile sort (top/bottom quintile = ~9 names each).
7. **Corporate actions.** Prices come as the API serves them. Whether they
   are adjusted for splits, bonus shares and rights issues is not
   documented; unadjusted prices create fake momentum breaks.
8. **Two crude engines.** Momentum and a value proxy. The detector will
   grade whatever you feed it; it cannot tell you the engine is crude.
9. **"Value" is a price proxy, not fundamentals.** psxdata exposes no
   historical earnings or book values (only filing lists, and today's P/E
   with no history). `engine/value.py` therefore ranks on multi-year past
   price reversal (fall the most = "cheap"). That is the De Bondt-Thaler
   long-term reversal effect, which correlates with value but is not
   book-to-price. Every value trial carries `value_proxy:
   long_horizon_reversal` in its params so nobody mistakes it for the
   real thing. A "momentum vs value" comparison on this proxy is weaker
   than it would be with fundamentals, because both signals are built
   from the same price series.
10. **Walk-forward is not a test on unseen data.** The pipeline
    (`overfitting_detector/pipeline.py`) first picks the trial with the
    best Sharpe over its full history. Only then does walk-forward cut that
    same history into windows, so every test window already helped to pick
    the winner. The decay ratio checks if the winner stayed consistent over
    time, not how the winner would do on new data. It is also too kind:
    even a winner with no skill will often pass, because its lucky weeks
    are in the test windows too. Read a low ratio as a warning and a high
    one as weak evidence. Where the report says "out-of-sample" for this
    check, it means "the window right after", not "unseen". PBO is the
    check that picks on one half of the history and tests on the other.
