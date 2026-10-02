# Data Contract

## Input from backtest engine (long format)
| Column | Type | Note |
|---|---|---|
| strategy_id | str | one id per config |
| date | date | week-end date |
| return | float | weekly log return |

## Internal wide matrix (built for PBO)
- Rows = dates, columns = strategy_id, values = return.
- All strategies must share the same date range. Misaligned dates
  are an error, not silently filled.
- Rows must be enough for 16 chunks of a sensible minimum length.

## Trial log record
trial_id, timestamp, factors (list), params (JSON dict), date_start,
date_end, sharpe, ann_return, volatility, max_drawdown, skew, kurtosis,
n_obs, risk_free_rate (default 0.0), tag (optional).

## Health report (JSON-friendly)
```json
{
  "generated_at": "...",
  "n_trials": 0,
  "overall_status": "green | yellow | red | insufficient_data",
  "dsr": {"raw_sharpe": 0, "expected_max_sharpe": 0, "probability": 0, "status": "", "verdict": ""},
  "pbo": {"value": 0, "status": "", "verdict": "", "rank_data": []},
  "walk_forward": {"decay_ratio": 0, "folds": [], "status": "", "verdict": ""}
}
```
