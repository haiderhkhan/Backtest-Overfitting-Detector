# STATUS — read this first when you come back

Last updated: 2026-12-26 (end of Claude Code session 16, sliders and charts on the web page). Written for
Haider returning after a break. On that date all Python and page tests passed.
The results table below was recomputed from the trial log on 2026-12-24.

## What is built and working

| File | Does | State |
|---|---|---|
| `overfitting_detector/metrics.py` | One shared Sharpe (per-period AND annualized, named by unit), drawdown, vol | done |
| `overfitting_detector/trial_log.py` | SQLite log of every trial; `get_dsr_inputs()` hands DSR per-period Sharpes; every getter takes `read_only=True` | done |
| `overfitting_detector/deflated_sharpe.py` | DSR per Bailey & López de Prado; non-excess kurtosis; unit guard; `effective_num_trials()` by SIGNED correlation clustering (mirrors stay separate; `signed=False` for |corr|); reports `dsr_raw_n` AND `dsr_effective_n`, headline picked by explicit `num_trials_mode` (default raw) | done |
| `overfitting_detector/pbo.py` | CSCV / PBO with lambdas + omegas for plotting; 16 partitions by default; warns about dropped dates and zero-variance strategies | done |
| `overfitting_detector/walk_forward.py` | Rolling IS/OOS folds + decay ratio; `n_folds` in result; warns decay_ratio unreliable below 5 folds | done |
| `overfitting_detector/report.py` | Green/yellow/red grading, plain-English verdicts, worst-of overall; PBO in 0.45-0.55 gets a separate `no_differentiation` diagnosis (IS ranking is noise), not an overfitting verdict | done |
| `overfitting_detector/pipeline.py` | `report_for_tag()`: the one path from a tag in the log to its report; used by both example scripts and the dashboard | done |
| `example.py` | End-to-end on synthetic data | done |
| `dashboard/health_app.py` | **The real dashboard.** Live report for the picked tag, or a saved JSON file; read-only | done |
| `dashboard/data.py` | Read-only queries: ledger, which tags are complete, repeats, whole-log totals | done |
| `dashboard/formatting.py`, `charts.py` | Pure text, colour and chart-data helpers (unit-tested) | done |
| `dashboard/health_panel.py` | Streamlit cards and tabs, presentation only, zero stats | done |
| `web/` | **The web page** (React + TypeScript): plain verdict, three cards and what-if cutoff sliders on top, tabs with all the detail and charts below (the open tab is in the address, e.g. `#pbo`). Shows only what `api/` sends: no maths, no grading and no unit changes in the browser | done |
| `api/main.py` | The web server behind the page: GET only, answers this computer only, one readable sentence per error; also serves the built page | done |
| `api/reports.py` | Live reports through `report_for_tag(read_only=True)`, kept in memory until a trial is added, built once even if two requests come in together; also reads the saved example | done |
| `api/view.py`, `api/schemas.py` | Turn a report into ready words and chart rows with the `dashboard/` helpers, NaN -> null; `schemas.py` lists the exact shape of every answer | done |
| `dashboard/mock_engine.py` | Fake engine; the contract doc and the demo's data source | done |
| `dashboard/app.py` | Old standalone demo, no real data | done |
| `data/psx_client.py` | psxdata REST client; key from `.env`; rate-limit + retry/backoff | done |
| `data/cache.py` | Parquet cache; `PSX_OFFLINE=1` forbids network; second run is fully offline | done |
| `data/universe.yaml` + `universe.py` | 45 liquid KSE-100 names, hand-picked (current constituents — survivorship!) | done |
| `data/returns.py` | Daily closes -> weekly log returns; warns on gaps/stale/late-listing/delisting/holidays | done |
| `engine/momentum.py` | `run_ranked_portfolio()` (shared by every factor) + momentum/reversal signal; long-short or long-only (benchmark-relative); flat `cost_bps` on turnover | done |
| `engine/value.py` | "Value" via a PRICE PROXY (long-horizon reversal) because psxdata has no fundamentals history; every trial carries `value_proxy` in params | done |
| `engine/sweep.py` | `GRIDS` keeps every grid (v1 90, v2 320, v3 160, v4_value 96, v5_combo 256 = v3+v4 in one tag); `factor` key dispatches to the engine; EVERY config logged; `sweep_tag(..., version=)` with `run_stamp()` gives every run its own tag ending in a UTC time to the second (e.g. `..._2026-10-03T081402Z`; older tags end in a date only), and `run_sweep` refuses a tag that already has trials | done |
| `examples/compare_runs.py` | One health report per tag: Sharpe, effective_n, dsr_raw_n, dsr_effective_n, PBO, decay, n_folds; sorted by decay | done |
| `examples/real_psx_run.py` | Real PSX data -> sweep -> DSR + PBO + walk-forward -> report JSON; `--grid <key>` picks any grid in `GRIDS` | done |
| `docs/LIMITATIONS.md` | Why every real-data number is an upper bound | done |

Python tests: 441 (191 core + 114 dashboard + 106 web API + 20 engine + 9 data layer + 1 example script).
Page tests: 40 (`npm test` in `web/`).
Data tests use a JSON fixture only — zero network. The dashboard tests also run
the real app without a browser, on temporary databases. The web API tests use
temporary databases too. The page tests read real API answers saved in
`web/src/test/api_examples.json`; a Python test fails when that file is out of
date, and says which command writes it again. How it looks is checked by eye.

## How to run

```bash
pip install -r requirements.txt          # core: numpy, pandas, scipy, pytest
pip install -r requirements-dev.txt      # + streamlit, and fastapi + uvicorn for the web page
cd web; npm install; npm run build; cd .. # build the web page (Node 22.13+); again after changes in web/

uvicorn api.main:app --host 127.0.0.1 --port 8000   # the web page: http://127.0.0.1:8000
python -m pytest                          # all Python tests
cd web; npm test; cd ..                   # the page tests
python example.py                         # end-to-end demo, prints a report
streamlit run dashboard/health_app.py     # the Streamlit dashboard, live from data/psx_trials.db
streamlit run dashboard/app.py            # old demo on made-up data

cp .env.example .env                      # then put PSXDATA_API_KEY in it
python examples/real_psx_run.py           # real PSX: fetch+cache 45 tickers, 256 configs (v5_combo), report
PSX_OFFLINE=1 python examples/real_psx_run.py   # re-run from data/cache/ with no network (~6 min for 320 configs)
python examples/real_psx_run.py --grid v4_value   # or v5_combo, v3, ... (any key of engine.sweep.GRIDS)
python examples/compare_runs.py           # every sweep tag side by side
```

Read `docs/LIMITATIONS.md` before believing the real-data report.

## Real results so far (calibration, not trading)

45 tickers, 2016-09 to 2026-09. Every sweep lives in `data/psx_trials.db`
under its own tag: 7 tags, 1,434 trials, 546 different settings (v5 was run
three times). `examples/compare_runs.py` prints this table. PBO uses 16
partitions; notes from before 2026-10-06 used 8, so their PBO values differ.

Effective N is now SIGNED-correlation clustering (Phase 11). Under the
old |corr| rule it was 2 / 3 / 4 for v1 / v2 / v3; signed it is 2 / 5 / 5,
and the value and combo sweeps land at 8 and 14. Still small: every
config trades the same 45 names.

| sweep | trials | eff. N | in-sample winner | Sharpe | DSR raw N | DSR eff. N | PBO | PBO dx | decay | folds | grade |
|---|---|---|---|---|---|---|---|---|---|---|---|
| v1 long-short momentum, no cost | 90 | 2 | mom lb 26w, hold 4w, quartiles | 0.17 | 0.03 | 0.51 | 0.37 | ok | -0.51 | 12 | FAIL |
| v2 + long_only x cost x direction | 320 | 5 | **reversal** lb 4w, hold 1w, long-short, **0 cost** | 0.87 | 0.05 | 0.84 | 0.12 | ok | 1.15 | 13 | FAIL |
| v3 momentum, executable only | 160 | 5 | mom lb 26w, hold 4w, quintiles, 25 bps | 0.34 | 0.00 | 0.15 | 0.55 | **no_differentiation** | -0.71 | 12 | FAIL |
| v4 value proxy, executable only | 96 | 8 | value lb 104w, skip 52, hold 4w, terciles, 25 bps | 0.77 | 0.06 | 0.50 | 0.63 | overfit | 0.63 | 7 | FAIL |
| v5 combo (v3 + v4 in one tag) | 256 | 14 | same value config as v4 | 0.77 | 0.01 | 0.28 | 0.49 | **no_differentiation** | 0.63 | 7 | FAIL |

Reading the five together:
- **Everything still fails DSR on the raw trial count.** The best Sharpe
  anyone found (0.87 zero-cost reversal, 0.77 value proxy) is about what
  the luckiest of a few hundred no-skill tries would show.
- **v3's PBO of 0.55 is diagnosed as "no differentiation"**: the momentum
  candidates are all the same bet, so the in-sample ranking carries no
  information. That is a different problem from v4's PBO of 0.63, where
  the in-sample winner lands in the bottom half on unseen data in 63% of
  splits: worse than a coin flip.
- **A low PBO is not a pass.** v2 has the best PBO (0.12, green) and v1 is
  yellow (0.37), yet both still fail on DSR.
- **v5 mixes both factors in one set**, the kind of comparison PBO is meant
  for. Effective N rises to 14, but PBO is 0.49: the in-sample winner lands
  in the bottom half on unseen data about half the time, a coin flip. The
  winner is still the same value config and DSR raw N is 0.01. Mixing
  factors made the comparison fairer; it did not make the winner real.
- **The value winner has only 7 walk-forward folds** (it needs 3 years of
  history before its first trade). Decay 0.63 is "yellow" on a thin base.

The core package imports without streamlit installed. Only `dashboard/`
needs it. The web server (`api/`) needs fastapi and uvicorn instead.

## Key conventions you will forget

- Returns are WEEKLY LOG RETURNS with a `DatetimeIndex`.
- The trial log stores ANNUALIZED Sharpe and says so in the `sharpe_basis`
  column. DSR math runs on PER-PERIOD Sharpe. `get_dsr_inputs()` is the only
  sanctioned bridge; never divide by sqrt(52) by hand.
- Kurtosis is NON-excess everywhere (normal = 3).
- All modules return dicts. Walk-forward is a dict, not a tuple.
- Thresholds live in `report.DEFAULT_THRESHOLDS` and are overridable per call.

## Open items and deferred decisions

1. **The engine is still crude.** Flat `cost_bps` is a stand-in for real
   PSX costs (brokerage + CVT + slippage vary by broker and name); 25 bps
   per side is a guess. No borrow cost on shorts, no market impact, no
   volume-based liquidity filter. `mock_engine.py` stays as the contract doc
   and the dashboard's demo source.
1b. **Effective-N convention DECIDED (2026-09-18): signed correlation.**
   distance = 1 - corr, threshold 0.5, average linkage. A strategy and its
   mirror are two selection opportunities, so they stay separate. `|corr|`
   remains available as `signed=False`. The 0.5 threshold is still a
   convention; nobody has justified it beyond "corr above 0.5 is the same
   bet".
1d. **"Value" is a price proxy, not fundamentals.** psxdata has no
   earnings/book history. `engine/value.py` ranks on multi-year past
   reversal and stamps `value_proxy: long_horizon_reversal` on every trial.
   Getting real fundamentals (annual reports, another vendor) is the only
   way to run an honest value factor here. See LIMITATIONS.md item 9.
1c. **v3 says there is nothing here.** The next engine question is not
   "more parameters" but "different signal or different universe": e.g.
   sector-neutral ranking, a volume/liquidity filter, or a broader,
   point-in-time universe. Any of those is a new `GRID_VERSION`.
2. **Survivorship bias is baked into the universe.** `data/universe.yaml`
   is today's constituents. The psxdata API has no point-in-time index
   history. Either accept it (and say so) or source historical membership
   elsewhere.
3. **Corporate-action adjustment of API prices is undocumented.** Spot
   check a few known bonus/rights events before trusting long lookbacks.
4. **Threshold recalibration.** The green/yellow/red bands (PBO 0.20/0.40,
   DSR 0.95/0.50, decay 0.70/0.40) are conventions. Revisit once a few
   dozen real PSX trials are logged and you can see where honest strategies
   actually land. The partition count matters too: v5's PBO is 0.40 (yellow)
   at 8 partitions and 0.49 (red) at 16, on the same trials.
4b. **Live reports cannot show data or skipped-config warnings.** The trial
   log does not store them; the dashboard says so on screen. Storing them
   would be a change to the log's schema.
5. **Reverse-direction unit mismatch is deliberately NOT guarded.** DSR
   raises if per-period inputs look annualized (any |Sharpe| > 1.0). It does
   not raise if annualized inputs look per-period (all tiny). Reason: tiny
   annualized Sharpes are legitimate for bad strategies, so there is no
   threshold that catches the bug without false alarms. `get_dsr_inputs()`
   makes the mistake hard to make in the first place.
6. **README Quick Start** was executed against real signatures on
   2026-12-24. If any function signature changes, re-run that block.
7. **Coverage is not measured.** Add `pytest-cov` if you want a number.
8. **Postgres migration** not started; schema is plain enough to port.
9. **graphify-out/** and **data/cache/** are git-ignored. A fresh clone needs one online run (45 API calls) before `PSX_OFFLINE=1` works.
10. **`.env` has a UTF-8 BOM** (saved by a Windows editor). The loader handles it; do not "fix" the file and break something else.
11. **graphify-out/** is git-ignored and regenerated by `graphify update .`.

## Pick this up first

The pipeline is complete end to end and every sweep so far fails
honestly. The bottleneck is now DATA, not machinery:
1. Find a source of historical PSX fundamentals (annual EPS / book value
   per share, even yearly) so `engine/value.py` can rank on a real
   earnings yield instead of the price proxy.
2. Find or build point-in-time KSE-100 membership to kill the
   survivorship bias in `data/universe.yaml`.
Either one is a bigger improvement to the credibility of every number
here than any further engine or grid change.
