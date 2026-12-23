# `trial_log.py`

## Purpose

This is the honesty layer. Every backtest you run — a full factor
combination, a single parameter tweak, a rebalancing frequency change —
gets a permanent row here, whether it looked good or not.

DSR and PBO both need to know "how many times did you actually try?" This
module is what makes that number real instead of a guess.

## Storage

SQLite, two tables — see [`ARCHITECTURE.md#data-contract`](./ARCHITECTURE.md#2-data-contract)
for the full schema:

- `trials` — one row per backtest run
- `trial_returns` — one row per week per trial

## Interface

```python
log_trial(trial_metadata: dict, returns: pd.Series, db_path="trials.db") -> str
```
Inserts one row into `trials` and N rows into `trial_returns` (one per week
in the `returns` series). Returns the generated `trial_id`.

`trial_metadata` must contain `factors` and `params`. Optional:
`risk_free_rate` (yearly, defaults to `0.0`), `tag` and `trial_id`. The
dates and the summary stats (`sharpe_ratio`, `annualized_return`,
`volatility`, `max_drawdown`, `skewness`, `kurtosis`, `num_observations`)
are worked out from `returns` inside this function — you don't calculate
them yourself before calling it.

```python
get_all_trials(tag=None, db_path="trials.db", *, read_only=False) -> pd.DataFrame
```
Returns the `trials` table as a DataFrame. Pass `tag` to filter to one
comparison group (e.g. `"round1_finalists"`). With `tag=None` you get
every trial in the log.

```python
get_dsr_inputs(tag=None, db_path="trials.db", *, read_only=False) -> dict
```
Returns `{"num_trials", "trial_sharpes"}` for `deflated_sharpe_ratio()`,
with weekly Sharpes. The log stores yearly ones, so use this and never
convert by hand.

```python
get_trial_returns(trial_id, db_path="trials.db", *, read_only=False) -> pd.Series
```
Returns the weekly log-return series for one trial, indexed by
`period_end_date`. Used by `deflated_sharpe.py`.

```python
get_returns_matrix(trial_ids, db_path="trials.db", *, read_only=False) -> pd.DataFrame
```
Returns a wide DataFrame (dates as rows, one column per `trial_id`),
aligned on `period_end_date`. This is exactly the shape `pbo.py` needs.

### Read-only access

By default every function opens the file for writing and creates the tables
if they are missing. Pass `read_only=True` to a getter when it must not
touch the file, as the dashboard does:

- SQLite opens the file in read-only mode, so any write fails.
- A missing file raises `FileNotFoundError` and is never created.
- A file with no tables gives an empty DataFrame from `get_all_trials()`;
  the other getters raise, as they do for a trial that was never logged.

`connect_ro(db_path)` is the same read-only door for your own `SELECT`s.
`log_trial()` has no read-only option, because its job is to write.

## Why SQLite

File-based, no server to run, trivial to back up or commit alongside the
repo. The schema is simple enough that moving to Postgres later — if the
PSX War Room stack needs it — is a straight table copy, not a redesign.

## What "logging a trial" should feel like in practice

Every time the (future) backtest engine finishes a run, it hands its
output straight to `log_trial()` before anything else happens with it —
before you look at the Sharpe ratio, before you decide if it's worth
keeping. The log has to come first, or the honest-trial-count guarantee
breaks.
