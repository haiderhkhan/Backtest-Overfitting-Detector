# Project Memory

This file is **not** a design doc — it's a running log. Its only job is to
make picking this project back up cheap, whether that's next week or after
mid-terms.

## How to use this file

After every Claude Code response, paste a short summary of what happened
under a new entry in the **Session Log** below. Keep entries short — what
changed, what was decided, what's next. Don't paste full code or full
responses.

## Decisions log

Durable decisions that shouldn't need re-litigating. Add to this list;
don't remove old entries.

| Date | Decision |
|---|---|
| 2026-09-18 | Return frequency: weekly |
| 2026-09-18 | Return type: log returns |
| 2026-09-18 | Risk-free rate: 0%, stored explicitly per trial (not hardcoded) |
| 2026-09-18 | Added optional `tag` field to `trials` for PBO comparison grouping |
| 2026-09-18 | Storage: SQLite now, Postgres-migratable later |
| 2026-09-18 | Design phase (all docs) completed before any code |
| 2026-09-18 | Assume 5–10 years of weekly history; guards warn (not raise) when thinner |
| 2026-09-18 | Thresholds: DSR red < 0.50 / yellow 0.50–0.95; decay red < 0.40 / yellow 0.40–0.70 |
| 2026-09-18 | Richer outputs: DSR returns SR_0, sigma_SR, gap; PBO returns lambdas + omegas |
| 2026-09-18 | All four modules return dicts (walk-forward is NOT a tuple) |
| 2026-09-18 | DSR kurtosis convention: non-excess (normal = 3) |
| 2026-09-18 | Per-module .md docs stay at repo root (no docs/ folder) |
| 2026-09-18 | Added `metrics.py` for shared Sharpe/drawdown; DSR consumes per-period (weekly) Sharpes, not annualized |
| 2026-09-18 | Effective-N clustering uses SIGNED correlation (mirrors are separate bets); threshold 0.5 average linkage |
| 2026-09-18 | "Value" engine is a price-reversal proxy until real fundamentals exist; every value trial carries value_proxy |
| 2026-09-18 | DSR headline uses RAW trial count by default; effective-N DSR is always reported beside it, never substituted silently |
| 2026-09-18 | Sharpe unit is explicit everywhere: `sharpe_basis` column in DB, `sharpe_basis` arg on DSR, `get_dsr_inputs()` is the only sanctioned path from log to DSR |
| 2026-09-30 | Docs describe real code behavior; the code is the source of truth over design-time docs |
| 2026-10-03 | Each sweep gets a unique UTC-suffixed tag; run_sweep aborts if the tag already has trials |
| 2026-10-03 | v5 tag 2026-10-03 cleaned from 708 to 256 trials (two full runs plus one interrupted run piled up); backup kept at data/psx_trials.backup-2026-10-03.db |
| 2026-10-04 | Dashboard is read-only: dashboard/data.py opens SQLite with mode=ro and its own SELECTs; it never uses trial_log._connect() |
| 2026-10-04 | Real panel = dashboard/health_app.py; old demo app.py (mock_engine) kept separately; the real app never imports mock_engine |
| 2026-10-04 | Panel reads a saved report JSON (default: v5 fixture); live recompute per tag is a separate, still-open decision |
| 2026-10-04 | Panel never re-grades: shows report grades; cutoff sliders change labels only (what-if line reuses report._grade) |
| 2026-10-04 | Units converted once, in report.py: raw_sharpe_annualized + expected_max_sr_annualized via periods_per_year; raw_sharpe stays weekly |
| 2026-10-04 | PBO lambda range is ±ln(N) (checked in pbo.py); PBO text says "ranked in the bottom half" (below-median rank, not average) |
| 2026-10-04 | Amber note when DSR num_trials_raw differs from the ledger count for the tag (708-vs-256 guard) |
| 2026-10-04 | Non-finite returns (NaN, ±inf) are dropped AND counted in DSR warnings (returns and matrix dates); warn, never raise |
| 2026-10-04 | NaN/None DSR, PBO, decay -> stored as None, grade "unknown" (verdict "not computed" for DSR/PBO; decay keeps its "undefined" verdict); unknown ranks between yellow and red, never PASS; pbo_diagnosis(NaN) = "unknown" |
| 2026-10-06 | PBO uses the library default of 16 partitions; the hard-coded 8 in the scripts was a leftover from the synthetic demo, not a choice (v5 PBO: 0.40 at 8, 0.435 at 12, 0.493 at 16) |
| 2026-10-06 | PBO verdict states the percent of splits where the in-sample winner ranked in the bottom half; no "1-in-N" odds |
| 2026-10-06 | compute_pbo is vectorized with numpy and proven equal to the old per-column loop (random, tied, NaN-date and inf matrices; real v5 data at 8 and 12 partitions) |
| 2026-10-06 | Zero-variance strategies are excluded from PBO with a warning; a zero-variance DSR candidate gives DSR "unknown"; non-finite trial Sharpes leave V with a warning. metrics.sharpe_per_period is unchanged (a NaN version made log_trial fail on NOT NULL, so it was reverted) |
| 2026-10-06 | Fresh fixture dashboard/tests/fixtures/v5_report_16.json (256 trials, 16 partitions); the old v5_report.json stays the dashboard default and powers the 708-vs-256 test |
| 2026-12-24 | The saved report the dashboard opens is now v5_report_16.json (replaces the "stays default" part above). It uses 16 PBO blocks, not 8, and that is why v5 PBO went from 0.40 to 0.49 (same 256 trials; grade yellow -> red). The old v5_report.json is kept only for the tests |
| 2026-12-24 | The dashboard builds its report live from the trial log by default; a saved JSON file is the second option (settles the open decision of 2026-10-04). "Live" never fetches prices or runs a sweep |
| 2026-12-24 | The live picker lists only complete tags: every config in the tag's grid logged at least once. Hidden tags are named with the reason. A tag with no version counts as v1 only if all its configs are v1 configs |
| 2026-12-24 | DSR keeps counting trials per tag; the whole-log total is shown beside it as a note. Changing N is a separate decision |
| 2026-12-25 | Second front end: a React page (web/) on a read-only FastAPI server (api/). Streamlit stays as it is. Both use report_for_tag() and the helpers in dashboard/, so words and numbers are the same |
| 2026-12-25 | The browser does no maths, no grading and no unit changes. The server sends ready words and chart rows (a "view") next to the raw report |
| 2026-12-25 | The web server is GET only and answers this computer only: it checks the address, the host name and which site is asking. The database path comes from BOD_DB_PATH, never from the browser |
| 2026-12-25 | No live report possible = the page opens the saved example and says so. An unknown tag is a 404 and an incomplete tag a 409; neither is quietly swapped for the saved example |
| 2026-12-25 | The web page has no cutoff sliders (left out on purpose); Streamlit keeps them |
| 2026-12-26 | REVERSED: the web page now has cutoff sliders too. What-if only: verdict, cards and report never change. The server gives the words with the same helpers as Streamlit |
| 2026-12-26 | /api/what-if reads the report that is already in memory and never builds one, so a slider is always quick. No report in memory = a 404 that says to press Refresh |
| 2026-12-26 | Ledger histogram: the server makes the bins (round edges, at most 21). Mixed sharpe_basis = a message, no chart |
| 2026-12-26 | The open tab lives in the address (#pbo). A link does not scroll down to the tab, so the verdict is still read first |

## Open questions

Things not yet decided — resolve before the phase that needs them.

- Should the trial log store data and skipped-config warnings? It does not today, so live reports cannot show them.
- Survivorship bias in universe.yaml; psxdata has no point-in-time index membership.
- Thresholds: the v5 PBO grade moved from yellow (0.40 at 8 partitions) to red (0.49 at 16) by partition choice alone, so green/yellow/red recalibration is still open.
- CLOSED: PBO no longer drops misaligned dates silently. compute_pbo() warns
  with the dropped count and %, and raises above 10%. Tested in
  test_pbo.py; see the "Fixed" note in DATA_CONTRACT.md.

## Session log

Newest entry on top.

### 2026-12-26 — Web page: sliders, charts and tab links (Claude Code, session 16)
Branch feat/react-tabs-charts-sliders, made from feat/react-frontend (not in
main yet). New: what-if cutoff sliders with a 0 to 1 zone strip per check, a
Sharpe histogram of every trial in the ledger tab, a "How to read this" line
at each chart, the open tab in the address, "See details" on each card, one
row of tabs on a phone. New route /api/what-if; /api/ledger gained
`histogram`. Fixed on the way: on a phone the DSR tooltip made the page wider
than the screen. No statistic, grade or threshold changed; Streamlit
untouched. 441 Python tests, 40 page tests. DB untouched (same SHA256).
Next: merge feat/react-frontend, then this branch; recalibrate thresholds.

### 2026-12-25 — Web page: React on a read-only Python server (Claude Code, session 15)
Branch feat/react-frontend, made from feat/live-dashboard (not in main yet).
New api/ (FastAPI): health, sources, report, ledger. Live reports are kept in
memory per database, tag, trial count and newest trial, and built once even if
two requests come in together. New web/ (Vite, React, TypeScript, Recharts):
verdict, three cards, how it works, five tabs, limits, glossary. After npm run
build one command runs it all: uvicorn api.main:app --host 127.0.0.1 --port
8000. No statistic, grade or threshold changed; Streamlit untouched. Checked in
a real browser on phone and laptop sizes. Three reviews (server, security,
page) found 13 things, all small to medium except one: "CAUTION" was cut off on
phones. All fixed. 383 Python tests, 26 page tests. DB untouched (same SHA256
before and after).
Next: merge feat/live-dashboard, then this branch; recalibrate thresholds.

### 2026-12-24 — Live dashboard from the trial log (Claude Code, session 14)
Branch feat/live-dashboard, one local commit per stage. Trial log getters
take read_only=True (mode=ro, never creates a file). New
overfitting_detector/pipeline.py: report_for_tag() replaces the two copies of
the pipeline; a PBO that cannot run = None / "unknown" with the reason.
health_app.py: Live or Saved file switch, tag picker drives the whole report,
in-memory cache, Refresh. Live notes: configs logged, extra trials, this tag
vs the whole log (1,434 trials, 546 different settings), warnings not
available. No statistic, grade or threshold changed. Live v5 = the saved
v5_report_16.json on every shared value. 335 tests. DB untouched (SHA256
checked every stage). STATUS.md table recomputed at 16 partitions: v1 PBO
0.24 -> 0.37, v5 0.40 -> 0.49.
Next: review and merge the branch; recalibrate thresholds.

### 2026-10-06 — PBO at 16 partitions, zero-variance guard, fresh v5 fixture (Claude Code, session 13)
Covers the 2026-10-05 fixes and the 2026-10-06 queue (branch queue/2026-10-06).
PBO verdict now a percent of splits. The scripts' hard-coded 8 partitions
removed (a demo leftover); compute_pbo vectorized, identical results (v5:
0.05 s at 8, 0.58 s at 12, 7.6 s at 16, was 5.7 s / 73 s / impractical).
Fresh v5_report_16.json on a DB copy, no sweep: 256 trials, DSR 0.011 (raw)
/ 0.283 (eff N 14), PBO 0.4927 = 6,341 of 12,870 splits, red,
no_differentiation, decay 0.63 over 7 folds, FAIL driven by DSR; every change
vs the old fixture explained. Zero-variance guard in PBO and DSR (the v5 data
has none); the metrics.py NaN change was tried and reverted because log_trial
would fail on NOT NULL. Dashboard: honest effective-N DSR and decay "not
computed" sentences. 294 tests after S4. DB untouched (SHA256 checked every stage).
Next: recalibrate thresholds; decide live report compute.

### 2026-10-04 — Bad-data fix: no more silent NaN/inf (Claude Code, session 12)
Parked items 6-8 closed. deflated_sharpe.py now drops AND counts non-finite
returns (NaN, +/-inf) and non-finite matrix dates, warning in both places
(warn, never raise). report.py: NaN/None DSR, PBO or decay is stored as None
and graded "unknown" (DSR/PBO verdict "not computed"; decay keeps its old
"undefined" verdict); overall is never PASS. pbo_diagnosis(NaN) = "unknown".
DSR line shows "not computed", compare_runs handles None. 265 tests, fixture
and DB unchanged. Next: decide live report compute; fix the two misleading
dashboard sentences (effective-N DSR NaN, decay NaN reason).

### 2026-10-04 — Dashboard build, DASHBOARD_SPEC rev 2 Steps 0-7 (Claude Code, session 11)
Step 0: report.py adds raw_sharpe_annualized / expected_max_sr_annualized
(periods_per_year now in the DSR result; warns if missing). Then built the
real panel, dashboard/health_app.py: banner, 3 cards (driver outlined, grey
for null/NaN, "Strategies indistinguishable" badge, low evidence < 5 folds),
context strip with 708-vs-256 mismatch note, tabs Overview / DSR (dual N,
units labelled) / PBO (binned lambdas, ±ln N, 28 of 70) / Walk-forward
(decay 0.63 = mean OOS / mean IS, checked) / Trial ledger (read-only
data.py, proxy badge, per-tag counts). Sidebar: ledger tag picker, label-only
sliders, refresh. Old caution banner replaced by one above-tabs line.
Proofs: grep shows no writes; DB 1,434 / 674,271 rows before = after; core
imports without streamlit. 185 tests. v5 fixture: FAIL, driven by DSR.
Next: decide live report computation vs saved JSON.

### 2026-09-30 — Docs sync + accidental Phase 1 rebuild reverted (chat + Claude Code, session 10)
A stale ROADMAP.md (all boxes unticked) made a fresh prompt rebuild
trial_log.py from scratch. That removed the old function API and dropped
tests to 63. Reverted with: git restore --source=HEAD --staged --worktree
overfitting_detector/ -> back to 89 tests. Then synced ROADMAP.md (built
through Phase 11, phase order matches phases.md), README roadmap
(dashboard ticked) and DATA_CONTRACT.md (rewritten to match the code:
trials + trial_returns, sharpe_ratio yearly, health-report JSON copied
from report.py). Docs only, no .py touched. Lesson: read memory.md
before any "start building" prompt.

### 2026-09-18 — Phase 11: signed eff-N, PBO diagnosis, value proxy, combo sweep (Claude Code, session 9)
effective_num_trials now signed (1 - corr), |corr| via signed=False; eff N
moved v1 2->2, v2 3->5, v3 4->5. report.py: PBO 0.45-0.55 -> diagnosis
"no_differentiation" with its own verdict. engine/momentum.py core
extracted to run_ranked_portfolio(); engine/value.py = long-horizon
reversal PROXY (psxdata has no fundamentals history), value_proxy stamped
in params. sweep: factor dispatch, GRIDS v4_value (96) + v5_combo (256),
--grid flag on real_psx_run. 89 tests. v4: value winner Sharpe 0.77, DSR
0.06, PBO 0.63 overfit. v5 combo: eff N 14, PBO 0.40, DSR 0.01. All FAIL.
Next: real fundamentals + point-in-time universe (data, not machinery).

### 2026-09-18 — Phase 10: effective N, dual DSR, v3 sweep (Claude Code, session 8)
effective_num_trials(): average-linkage clustering on 1-|corr|, threshold
0.5. DSR now reports dsr_raw_n and dsr_effective_n always; headline chosen
by num_trials_mode (default "raw", explicit). walk_forward returns n_folds
and warns < 5. sweep.py keeps GRIDS for v1/v2/v3; v3 = long-only, cost>0,
160 configs. compare_runs shows all columns. 77 tests. v3 real run: winner
Sharpe 0.34, DSR 0.00, PBO 0.53, decay -0.71 -> FAIL on everything.
Effective N is 2-4 for all sweeps (momentum/reversal mirror-merge).
Gotcha: pandas 3 to_numpy() is read-only; copy before fill_diagonal.

### 2026-09-18 — Phase 9: long_only / cost_bps / direction (Claude Code, session 7)
Engine gained long_only (benchmark-relative), flat cost_bps on turnover,
direction momentum|reversal. Sweep grid versioned (GRID_VERSION="v2",
320 configs, tag = version+universe+date; v1 tag kept). compare_runs.py
prints per-tag DSR/PBO/decay sorted by decay. 71 tests. v2 real run
(offline, ~6 min): winner = zero-cost weekly reversal, Sharpe 0.87, DSR
0.05, PBO 0.14, decay 1.15 -> still FAIL on DSR. Next: v3 grid = costs>0
and long-only only.

### 2026-09-18 — Phase 8: real PSX data + momentum engine (Claude Code, session 6)
psxdata REST API (base https://psxdata-api.fastapicloud.dev, OpenAPI at
psxdata.mintlify.app/openapi.json) works; key sent as X-API-Key though the
API did not actually reject unauthenticated calls. Built data/ (client,
parquet cache, universe.yaml with 45 names, weekly returns with PSX
warnings), engine/ (crude momentum, 90-config sweep logging every config),
examples/real_psx_run.py, docs/LIMITATIONS.md. 66 tests, zero network.
Real run: winner Sharpe 0.17 -> DSR 0.03 / PBO 0.24 / decay -0.51 = FAIL.
Offline rerun from cache verified. Gotcha: .env has a BOM; loader handles it.

### 2026-09-18 — Phase 7 dashboard + STATUS.md (Claude Code, session 4)
Added dashboard/ (formatting.py pure helpers + tests, health_panel.py
presentation-only, mock_engine.py = engine contract, app.py demo).
streamlit is a dev-only dep (requirements-dev.txt); core imports without
it. STATUS.md at root is the return-after-break handoff. All phases done.

### 2026-09-18 — Hardening pass: Sharpe unit safety (Claude Code, session 3)
metrics.py now has sharpe_per_period() / sharpe_annualized() (no ambiguous
default). trials table gained sharpe_basis + periods_per_year columns.
New trial_log.get_dsr_inputs(tag) returns DSR-ready per-period Sharpes.
deflated_sharpe_ratio() takes sharpe_basis ("per_period" | "annualized")
and converts in one place; per-period inputs > 1.0 raise as a unit
mismatch. README Quick Start rewritten and executed against real
signatures. requirements.txt added; graphify-out/ ignored. 43 tests green.

### 2026-09-18 — Phases 1–6 built (Claude Code, session 2)
Committed Phase 0 docs, then built the whole package in one pass:
`overfitting_detector/{metrics,trial_log,deflated_sharpe,pbo,walk_forward,report}.py`,
five test files (40 tests, all green), `example.py` end-to-end on synthetic
data, `.gitignore`. Added `metrics.py` (shared Sharpe/drawdown) so all
modules agree on one Sharpe definition. Walk-forward windows use a small
hand parser ("3Y"/"6M"/"26W") because pandas 3 dropped bare Y/M aliases.
DSR takes WEEKLY (per-period) Sharpes; example shows the /sqrt(52) step.
Next: Phase 6 README Quick Start check, then Phase 7 dashboard.

### 2026-09-18 — Spec reconciliation (Claude Code, session 1)
Read all existing docs. Confirmed: engine doesn't exist yet (we own the
contract), trial log starts at zero, assume 5–10y weekly history. Resolved
conflicts between the new brief and the docs — see decisions log. Updated
ARCHITECTURE (+ §4a Data sufficiency), README, all five module docs,
phases. No code written. Next: wait for "go" → Phase 1 `trial_log.py`.

### 2026-09-18 — Design phase complete
Defined the two-table data contract, wrote README (styled after the PSX War
Room v2 README), ARCHITECTURE.md, five per-module docs, PRD, rules, phases,
and this file. No code written yet. Next: mid-term break, then Phase 1
(`trial_log.py`) in Claude Code.
