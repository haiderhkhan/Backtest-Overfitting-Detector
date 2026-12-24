# Data Contract

Names below are copied from the code: `overfitting_detector/trial_log.py`
(tables), `pbo.py` (matrix), `report.py` (health report), `pipeline.py`
(extra report keys).

## Weekly returns (long format) — table `trial_returns`
The engine passes `log_trial()` a pandas Series of weekly log returns
indexed by week-ending date. It is stored as:
| Column | Type | Note |
|---|---|---|
| trial_id | TEXT | links to `trials.trial_id` |
| period_end_date | TEXT | week-end date, YYYY-MM-DD |
| return_value | REAL | weekly log return |

## Internal wide matrix (built for PBO)
- Built by `get_returns_matrix()`.
- Rows = period_end_date, columns = trial_id, values = return_value.
- Trials with different dates: a trial missing a date gets NaN there.
  `compute_pbo()` then drops every date where ANY trial is NaN
  (`dropna(how="any")`).
- Any drop adds a warning: "dropped X of Y dates (Z%)".
- If the dropped fraction is strictly above `max_drop_fraction`
  (default 0.10), `compute_pbo()` raises `ValueError`. Exactly 10% warns.
- To use trials with different look-back warm-ups (or early ends), first
  call `align_to_common_start(matrix)`. It keeps only rows from the latest
  first date to the earliest last date (never removes a column) and returns
  {common_start, common_end (YYYY-MM-DD), weeks_before, weeks_after,
  weeks_cut}. Pass that dict to `compute_pbo(..., alignment=...)` so the
  cut shows in warnings. Gaps inside the window still warn or raise.
- After dropping, rows must be at least `num_partitions` (default 16),
  else `compute_pbo()` raises. Fewer than 15 rows per chunk only warns.

> **Fixed (2026-09-30):** dropping misaligned dates used to be silent.
> It now always warns with the count and %, and raises above the threshold.

## Trial log record — table `trials`
Summary stats are computed inside `log_trial()` from the returns.
| Column | Type | Note |
|---|---|---|
| trial_id | TEXT | primary key; random UUID if not given |
| created_at | TEXT | UTC time, ISO format |
| factors | TEXT | JSON list |
| params | TEXT | JSON dict |
| start_date | TEXT | YYYY-MM-DD |
| end_date | TEXT | YYYY-MM-DD |
| frequency | TEXT | always 'weekly' |
| risk_free_rate | REAL | annual, default 0.0 |
| sharpe_ratio | REAL | ANNUALISED (see sharpe_basis) |
| sharpe_basis | TEXT | always 'annualized' |
| periods_per_year | INTEGER | 52 |
| annualized_return | REAL | |
| volatility | REAL | annualised |
| max_drawdown | REAL | |
| skewness | REAL | |
| kurtosis | REAL | raw, normal = 3 (not excess) |
| num_observations | INTEGER | number of weeks |
| tag | TEXT | optional; groups trials for PBO/DSR |

DSR needs the weekly Sharpe, not the yearly one. Use `get_dsr_inputs()`,
which does that conversion in one place.

## Health report — output of `generate_health_report()`
JSON-friendly dict. Grades are `green | yellow | red | unknown`
(`unknown` = value missing or NaN). Labels: green = PASS,
yellow/unknown = CAUTION, red = FAIL. The overall grade is the worst
of the three checks.
```json
{
  "overall": {
    "grade": "green | yellow | red | unknown",
    "label": "PASS | CAUTION | FAIL",
    "driven_by": "dsr | pbo | decay_ratio",
    "verdict": "FAIL: worst check is dsr — ..."
  },
  "metrics": {
    "dsr": {
      "value": 0.0, "grade": "", "verdict": "", "warnings": [],
      "details": {
        "raw_sharpe": 0.0, "expected_max_sr": 0.0, "sharpe_std_error": 0.0,
        "overfitting_gap": 0.0, "num_trials": 0, "num_trials_mode": "raw",
        "num_trials_raw": 0, "num_trials_effective": 0,
        "dsr_raw_n": 0.0, "dsr_effective_n": 0.0,
        "raw_sharpe_annualized": 0.0, "expected_max_sr_annualized": 0.0
      }
    },
    "pbo": {
      "value": 0.0, "grade": "", "verdict": "", "warnings": [],
      "diagnosis": "ok | overfit | no_differentiation",
      "details": {"num_combinations": 0, "num_strategies": 0, "lambdas": []}
    },
    "decay_ratio": {
      "value": 0.0, "grade": "", "verdict": "", "warnings": [],
      "details": {
        "num_folds": 0, "n_folds": 0,
        "folds": [{
          "fold": 0, "is_start": "YYYY-MM-DD", "is_end": "YYYY-MM-DD",
          "oos_start": "YYYY-MM-DD", "oos_end": "YYYY-MM-DD",
          "is_sharpe": 0.0, "oos_sharpe": 0.0,
          "is_max_drawdown": 0.0, "oos_max_drawdown": 0.0
        }]
      }
    }
  },
  "thresholds": {
    "pbo": {"green": 0.20, "yellow": 0.40},
    "dsr": {"green": 0.95, "yellow": 0.50},
    "decay_ratio": {"green": 0.70, "yellow": 0.40}
  }
}
```
Notes:
- `raw_sharpe` and `expected_max_sr` are WEEKLY. The two `_annualized` keys
  are the same numbers per year (× √52), converted once in `report.py`.
- `decay_ratio.value` can be `null` (too little history); its grade is then `unknown`.
- `pbo.diagnosis` is `no_differentiation` when PBO is between 0.45 and 0.55
  (the strategies can't be told apart), `overfit` above 0.55, else `ok`.
- `thresholds` shows the bands actually used (defaults above, or overrides).

## Extra report keys — output of `report_for_tag()`
`report_for_tag(tag, db_path, read_only=False)` builds the report above for
every trial under one tag, and adds four top-level keys:
| Key | Type | Note |
|---|---|---|
| tag | str | the tag the report covers |
| num_trials | int | trials logged under the tag; the raw count DSR used |
| winner_params | dict | params of the trial with the highest logged Sharpe |
| winner_sharpe_annualized | float | that trial's Sharpe, ANNUALISED, as logged |

`examples/real_psx_run.py` adds two more. They are not stored in the trial
log, so a report built from the log (the live dashboard) never has them:
| Key | Type | Note |
|---|---|---|
| data_warnings | list[str] | price-data problems found while loading |
| sweep_warnings | list[str] | configs the sweep skipped, and why |

When a check cannot run:
- PBO: `value` is `null`, `grade` and `diagnosis` are `unknown`, and
  `warnings` holds the reason ("PBO could not run: ...").
- DSR or walk-forward: `report_for_tag()` raises `ValueError` with the
  reason. An empty or `None` tag, or a tag with no trials, does the same.
