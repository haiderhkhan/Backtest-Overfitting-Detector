# Architecture

## Flow
Backtest engine -> trial_log (SQLite) -> deflated_sharpe / pbo / walk_forward -> report -> Streamlit "Backtest Health" panel

## Folder layout
```
overfitting_detector/
├── __init__.py
├── trial_log.py        # saves every backtest run
├── deflated_sharpe.py  # DSR
├── pbo.py              # CSCV-based PBO
├── walk_forward.py     # rolling train/test + decay ratio
├── report.py           # combines everything into one dict
└── tests/              # one test file per module
```

## Modules

### trial_log.py
- Class `TrialLog` with `log_trial()` and `get_all_trials()`.
- SQLite file, fresh database for this project.
- Trial count always comes from this log. Never typed in by hand.
- Fields per trial: trial_id, timestamp, factors, params (JSON),
  date_start, date_end, sharpe, ann_return, volatility, max_drawdown,
  skew, kurtosis, n_obs, risk_free_rate, tag (optional).

### deflated_sharpe.py
- `deflated_sharpe_ratio(returns, num_trials, trial_sharpes)`
- Returns: raw Sharpe, expected best-by-luck Sharpe, deflated probability,
  overfitting gap.

### pbo.py
- `compute_pbo(strategy_returns_matrix, num_partitions=16)`
- Input: table with one column per strategy, one row per week.
- Returns: PBO score + rank data for plotting.

### walk_forward.py
- `walk_forward_validate(returns, train_window, test_window, step)`
- Returns: fold-by-fold table + decay ratio.

### report.py
- `generate_health_report(...)` returns one JSON-friendly dict/dataclass.
- Each metric gets: value, status (green/yellow/red/insufficient_data),
  and a one-line plain-English verdict.
- Overall status = the worst individual status.

## Design decisions
1. Weekly log returns everywhere. Risk-free rate 0%, stored per trial.
2. Long format in, wide matrix built internally (see DATA_CONTRACT.md).
3. Thresholds live in a config dict, not hardcoded.
4. Every metric reports `insufficient_data` instead of a fake number
   when its minimum inputs are missing.

## Known limits
- PBO needs many strategies. With one baseline it cannot run yet.
- DSR counts logged trials as N. Similar trials (e.g. lookback 6 vs 7
  months) are highly correlated, so N can overstate the true number of
  independent tries. This makes DSR conservative. Noted, not fixed, in v1.
- About 380 weekly points is a modest sample. Walk-forward gives roughly
  8 folds with a 3-year train and 6-month test. Enough to see a
  trend, not enough for fine detail.

## Default thresholds (configurable)
| Metric | Green | Yellow | Red |
|---|---|---|---|
| PBO | < 0.2 | 0.2 - 0.4 | > 0.4 |
| DSR probability | > 0.95 | 0.80 - 0.95 | < 0.80 |
| Walk-forward decay ratio | >= 0.7 | 0.5 - 0.7 | < 0.5 |
