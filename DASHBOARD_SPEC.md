# Dashboard Spec — "Backtest Health" Panel

> **Status:** Steps 0-7 done (revision 2 spec, 2026-10-03; built 2026-10-04). Live reports added 2026-12-24, marked **[live]** below. Real app: `dashboard/health_app.py`. The web page (`web/` + `api/`) follows the same rules; what it does differently is in §13.
> **Rule:** Built through Step 7. New work needs a fresh go.
> **Revision note:** Rewritten against the REAL `generate_health_report()` output
> from the v5 combo run, not guesses. Changes vs revision 1 are marked **[rev2]**.

---

## 1. Purpose

Answer one question in about 5 seconds:

> **"How much do I trust this result?"**

The panel only **reads**. It never runs a backtest, never logs a trial, and never changes the database.

---

## 2. Where the data comes from

Everything comes from the `report` dict returned by `generate_health_report(dsr, overfit, decay)`.

**Guaranteed top-level keys:** `overall`, `metrics`, `thresholds`.

**[rev2] Optional top-level keys** (NOT added by `generate_health_report()`; always read with `.get()`):
- **[live]** `tag` (str), `num_trials` (int), `winner_params` (dict), `winner_sharpe_annualized` (float): added by the library's `report_for_tag()`, so every live report has them.
- `data_warnings` (list[str]), `sweep_warnings` (list[str]): added only by `examples/real_psx_run.py`. The trial log does not store them, so a live report never has them.

| Panel piece | Reads from |
|---|---|
| Verdict banner | `report["overall"]` → `grade`, `label`, `verdict` |
| Highlighted card | `report["overall"]["driven_by"]` (`"dsr"`, `"pbo"`, or `"decay_ratio"`) |
| 3 metric cards | `report["metrics"][key]` → `value`, `grade`, `verdict`, `warnings` |
| **[rev2]** PBO diagnosis | `report["metrics"]["pbo"]["diagnosis"]` (plain string, sits OUTSIDE `details`; `"ok"` in the v5 run; other values include `"no_differentiation"`) |
| Cutoff caption / sliders | `report["thresholds"]` → `green`, `yellow` per metric |
| DSR tab | `report["metrics"]["dsr"]["details"]` |
| PBO tab | `report["metrics"]["pbo"]["details"]` |
| Walk-forward tab | `report["metrics"]["decay_ratio"]["details"]` |
| Trial ledger tab | `get_all_trials(tag=...)` |
| **[rev2]** Context strip extras | `report.get("tag")`, `report.get("winner_params")` |

**Metric keys are exactly:** `dsr`, `pbo`, `decay_ratio`. **Grades:** `green`, `yellow`, `red`.

**Thresholds as stored** (verified): `pbo {green 0.2, yellow 0.4}`, `dsr {green 0.95, yellow 0.5}`,
`decay_ratio {green 0.7, yellow 0.4}`.

### Key paths inside `details`

- **dsr:** `raw_sharpe` (WEEKLY), `expected_max_sr` (weekly), `sharpe_std_error`, `overfitting_gap`, `num_trials`, `num_trials_mode`, `num_trials_raw`, `num_trials_effective`, `dsr_raw_n`, `dsr_effective_n`
- **pbo:** `num_combinations`, `num_strategies`, `lambdas`
- **decay_ratio:** `num_folds`, `n_folds` (duplicate), `folds` (list of dicts: `fold`, `is_start`, `is_end`, `oos_start`, `oos_end`, `is_sharpe`, `oos_sharpe`, `is_max_drawdown`, `oos_max_drawdown`)

**[rev2] Where alignment info lives:** the PBO common-window note ("aligned to common window ... cut 205 of 517 weeks ... PBO uses 312 weeks") arrives only as a free-text string in `metrics.pbo.warnings`. There is no structured field for it (see §8, item 4).

---

## 3. Layout (top to bottom)

| Zone | What's in it |
|---|---|
| **Sidebar** | **[live]** Source switch (Live or Saved file), database path, tag picker, refresh button, threshold sliders |
| **[live] Under the title** | "Report computed at HH:MM" (live only) and the full tag name |
| **Verdict banner** | Colour + label + the `verdict` sentence from `report["overall"]` |
| **Context strip** | See below |
| **3 metric cards** | DSR, PBO, Decay ratio |
| **[live] "About this live report"** | Live only: configs logged out of the grid, trials in this tag next to the whole log, and which warnings are not available. Notes only; they never change a grade. |
| **Tabs** | Overview · DSR · PBO · Walk-forward · Trial ledger |
| **Footer** | "These numbers are upper bounds," linking to `docs/LIMITATIONS.md` |

**[rev2] Context strip** shows, each with its own label so they cannot be confused:
- Trials counted in DSR (`num_trials_raw`) and effective N (`num_trials_effective`)
- Strategies compared in PBO (`num_strategies`)
- Folds (`num_folds`)
- Tag (`report.get("tag")`)
- Winner params, collapsed (`report.get("winner_params")`)

If `num_trials_raw` is larger than the number of rows `get_all_trials(tag)` returns for the same tag, show an amber note: "DSR trial count and ledger count disagree." (This guards against the 708-vs-256 problem found on 2026-10-03.) **[live]** It only protects Saved file mode: in live mode both numbers come from the same rows, so they always match. The configs-logged note and the extra-trials warning (§7) do that job there.

---

## 4. The three cards

Each card shows: **icon + PASS / WARN / FAIL word**, the value, the one-line `verdict`, and any `warnings` as small amber notes.
The card named in `overall.driven_by` gets a thicker outline.

| Card | Big number | Sub-line |
|---|---|---|
| DSR | `dsr` value | "{num_trials} trials tested" |
| PBO | `pbo` value | "{num_combinations} splits, {num_strategies} strategies" |
| Decay ratio | `decay_ratio` value | "{num_folds} folds" |

**Colour rules:**

| Metric | Better is | Green | Yellow | Red |
|---|---|---|---|---|
| PBO | lower | < 0.20 | 0.20 – 0.40 | > 0.40 |
| DSR | higher | > 0.95 | 0.50 – 0.95 | < 0.50 |
| Decay ratio | higher | > 0.70 | 0.40 – 0.70 | < 0.40 |

- Colour is **always paired with an icon and a word**.
- `thresholds` stores only `green` and `yellow`, not direction. The panel hard-codes "lower is better" for PBO and "higher is better" for the other two.
- Sliders change labels only. They never change the maths.
- The panel shows `grade` from the report. It never re-grades raw numbers.
- **[rev2]** The card sub-line must read `num_combinations` from the report. Never hard-code it (the v5 run used 70 splits, not the documented default of 12,870).
- **[rev2]** If `pbo.diagnosis == "no_differentiation"`, the PBO card shows its own neutral/grey badge "Strategies indistinguishable" instead of the normal grade styling, plus the report's verdict text.

---

## 5. Tabs

### Overview
- Plain-English explanation of each card.
- **[rev2]** One combined warning list: all `warnings` from the three metrics, plus `data_warnings` and `sweep_warnings` (when present). Never collapsed.
- **[live]** The green "No warnings in this report." is for saved reports only. A live report with an empty list says that data and skipped-config warnings are not available instead.

### DSR (the Skeptic)
- Chart: `raw_sharpe` vs `expected_max_sr` (the "luck-only bar"), with `overfitting_gap` between.
- **[rev2]** Show BOTH results side by side, always labelled:
  - "Raw N ({num_trials_raw} trials): DSR = {dsr_raw_n}"
  - "Effective N ({num_trials_effective} independent bets): DSR = {dsr_effective_n}"
  - Note which one is the headline (`num_trials_mode`, default `"raw"`). The panel never swaps them silently.
  - In the v5 run these were 0.003 vs 0.295, both red.
- **[rev2]** If `num_trials_effective` is `null`, show "Effective N not computed. All {N} trials treated as independent (the strict choice)." If effective N exists but `dsr_effective_n` is `null`, show "Effective-N DSR could not be computed ({N_eff} independent bets found)." (2026-10-06). Both are edge cases, not the default.
- **[rev2]** Every Sharpe is labelled "weekly" or "annualized" (see §8, item 1).
- Answers **"why is this red/yellow?"** in one sentence.

### PBO (the Cross-Examiner)
- Binned bar chart of `lambdas`, vertical line at 0. Bars left of 0 = the winner did worse than median out-of-sample. No smooth curve.
- Caption: "Highest possible value with {num_strategies} strategies is ln({num_strategies})." *(Verify the exact bound against `pbo.py` before building.)*
- Text: "In X of {num_combinations} splits the winner ranked in the bottom half of strategies on unseen data." X = count of `lambdas` below 0 (pbo.py tests below-median RANK, not average return).
- **[rev2]** Show the alignment warning prominently, not buried: "PBO ran on 312 of 517 weeks." Until a structured field exists, display the raw warning string as-is. Do not regex it into numbers.
- **[rev2]** `diagnosis` state: show the string. For `"no_differentiation"` (PBO about 0.45–0.55) explain in plain words: "The strategies behave too alike for PBO to tell them apart. Treat this as 'no evidence', not as 'safe'."

### Walk-forward (the Time Traveler)
- Decay ratio first (the aggregate).
- Fold table from `folds`.
- Chart: IS Sharpe vs OOS Sharpe per fold.
- Note: "Each test window is short, so single folds swing a lot. Trust the average more than any one fold." (v5 example: fold 1 OOS Sharpe 2.53, fold 2 OOS -0.91.)
- **[rev2]** These fold Sharpes are annualized, while `dsr.details.raw_sharpe` is weekly. Label the units on this tab too.

### Trial ledger
- Table from `get_all_trials(tag=...)`.
- Filter by tag, sort by Sharpe.
- **[rev2]** `value_proxy` is NOT a column and NOT in the health dict. It only lives inside the `params` JSON. The ledger parses `params` and shows a "price-reversal proxy" badge on any trial with `value_proxy` set. Without this, the dashboard hides a known caveat.
- **[rev2]** Show a per-tag trial count above the table so partial or duplicated tags are visible.
- Purpose: makes it impossible to "forget" a trial.

---

## 6. Data flow

```
Live:        data/psx_trials.db ──► report_for_tag(tag, db, read_only=True) ──► report dict ──► cards / tabs
Saved file:  report JSON ─────────────────────────────────────────────────────► report dict ──► cards / tabs
```

**[live] Decided 2026-12-24:** the report is built live for the picked tag. "Live" means live from the trial log. It does not fetch prices or run a sweep.

- **[live] Saved file** stays as the second option (default: the v5 fixture `v5_report_16.json`). There the tag picker moves the ledger only, and a banner warns when the two tags differ.
- **[live] The live picker lists only complete tags**, newest first. Complete = every config in the tag's grid (`engine.sweep.GRIDS`) is logged at least once. An old tag with no version counts as v1 only if every config in it is exactly a v1 config. Every hidden tag is named in the sidebar with the reason; untagged trials are left out.
- **[live] Cache:** in memory only (`st.cache_data`), keyed on (DB path, tag, trial count, newest `created_at`), so a new trial under the tag means a fresh report. Building v5 takes about 30 seconds; a spinner says so. Refresh clears the report and ledger caches.
- **[live] Trial count:** DSR counts the picked tag's trials. The whole-log total is shown beside it as context only.
- **[rev2]** The DB path must be a setting, not hard-coded. The real DB is `data/psx_trials.db`; `trials.db` and `example_trials.db` also exist and are the wrong ones for real runs.
- **[live]** `data_warnings` and `sweep_warnings` are built by `real_psx_run.py` and not stored in the log, so a live report does NOT contain them. Live mode says so on screen, because silence would look like "no problems".

---

## 7. Edge cases

| Situation | Panel behaviour |
|---|---|
| `num_strategies` < 2 | PBO card: "Needs at least 2 strategies." No fake number. |
| A value is `null` / `NaN` | Grey card with the reason. Never a silent 0. |
| Non-empty `warnings` | Always visible. Never collapsed by default. |
| Empty database | Friendly empty state pointing to `log_trial()`. |
| Very few trials or folds | "Low evidence" badge. **[rev2]** Folds threshold is **fewer than 5** (matches walk-forward's current warning, was 4). |
| **[rev2]** `diagnosis` is not `"ok"` | Show the diagnosis state on the PBO card and tab (§4, §5). |
| **[rev2]** Optional top-level key missing | Skip that UI piece quietly. |
| **[rev2]** DSR trial count ≠ ledger count for the tag | Amber note in the context strip (§3). |
| **[rev2]** PBO window cut by more than ~25% | Amber "PBO used {x}% of the history" note, from the warning string. |
| **[live]** Incomplete tag, or a tag whose grid is unknown | Left out of the live picker and named in the sidebar: "200 of 256 configs logged" or "expected count unknown". |
| **[live]** Repeated params, or trials outside the tag's grid | Amber warning above the verdict. The tag can still be picked. |
| **[live]** PBO cannot run | Grey PBO card, grade "unknown", with the reason in its warnings. |
| **[live]** DSR or walk-forward cannot run, or the DB cannot be read | A plain message instead of the report. |
| **[live]** No complete tag | A plain message; Saved file mode still works. |

---

## 8. Known issues to handle (flagged, not fixed)

1. **Sharpe units are mixed.** `details["raw_sharpe"]` is **weekly** (v5: 0.1067). The headline Sharpe is **annualized** (0.1067 × √52 ≈ 0.77, matching the winner line). Fold Sharpes are annualized. Panel labels every Sharpe. Step 0 below fixes it at the source.
2. **[rev2] Trial-count integrity.** On 2026-10-03 one tag held 708 trials (two full runs plus one interrupted run). It was cleaned to 256, and a unique-tag-suffix plus abort guard was written (verify with the test suite before relying on it). **[live]** An interrupted sweep still leaves a partial tag, but the live picker now leaves it out and names it in the sidebar (§6). In Saved file mode the §3 count-mismatch note is the defence.
3. **Duplicate keys.** `num_folds` and `n_folds` hold the same value. Use `num_folds`.
4. **[rev2] Alignment info is unstructured.** PBO's common-window cut is only a free-text warning. Suggested later `report.py` change: add `weeks_used` and `weeks_total` to `pbo.details`.
5. **Threshold direction is not stored** in `report["thresholds"]`. Hard-code it in the panel.
6. **[rev2] PBO verdict wording is suspect.** At PBO 0.40 the text says "about a 1-in-2 chance", but 0.40 is 2-in-5. The wording is probably tied to the band, not the value. Needs its own go in `report.py`. The panel shows the report's text as-is and does not rewrite it.
7. **[rev2] `num_combinations` was 70 (C(8,4)) in the v5 run, not 12,870 (16 partitions).** Checked 2026-10-05: the 8 was copied from the synthetic demo `example.py` (commit 99b12d3), before PBO alignment existed; it was not chosen to fit 312 aligned weeks (16 partitions give 19-week chunks, above the 15-week minimum). The scripts now use the library default (16). Panel reads it from the report.
8. **[rev2] Value trials are a price-reversal proxy**, not real fundamentals. Surface it (§5, Trial ledger).
9. **PBO pile-up on demo data is expected** (most lambdas at the maximum). Real PSX sweeps are messier, as the v5 lambdas show.

*(Dropped from rev 1: "Effective N is not computed." It is computed now.)*

---

## 9. Files

**Open decision (owner to choose):** the repo already has `dashboard/formatting.py` (pure helpers + tests), `health_panel.py` (presentation only), `mock_engine.py`, and `app.py` from an earlier session. Revision 1 proposed a different split (`data.py`, `components.py`, `charts.py`).

| Option | What it means |
|---|---|
| **A. Extend existing (recommended)** | Keep `formatting.py` / `health_panel.py` / `app.py`. Add `data.py` (cached library calls) and `charts.py` (PBO histogram, DSR bar, fold chart). Colour logic stays in `formatting.py`. |
| B. Move to rev-1 split | Rename and refactor existing files into `components.py` / `charts.py` / `data.py`. More churn, no new capability. |

Either way: keep logic out of `app.py` so the colour rules are testable without launching Streamlit.

---

## 10. Build order (when permission is given)

0. **Pre-step (touches `report.py`, needs its own "go"):** add `raw_sharpe_annualized` and an annualized `expected_max_sr` to `metrics["dsr"]["details"]`. Test with a known value (0.224 weekly → about 1.62 annualized).
1. Banner + 3 cards + context strip from `report`
2. Trial ledger tab (with `value_proxy` badge and per-tag counts)
3. DSR tab (dual-N)
4. PBO tab (diagnosis state, alignment note)
5. Walk-forward tab
6. Sidebar: tag picker and threshold sliders
7. Tests for colour / grade / diagnosis logic in `formatting.py`

---

## 11. Out of scope

- Running or editing backtests from the panel
- Writing to the database
- Live or paper trading
- Visual polish beyond clarity

---

## 12. Open decisions (owner to choose later)

- **File layout:** A or B (§9). Recommendation: A.
- **Charts:** Streamlit built-ins first, Plotly only if the PBO histogram needs it.
- **[live] Data and sweep warnings:** store them in the trial log so live mode can show them, or leave them in `real_psx_run.py` only (today).

**Decided:**
- **[live] Live compute vs saved JSON** (2026-12-24): live by default, saved file as the second option (§6).
- **[live] Where `tag` and `winner_params` come from** (2026-12-24): the library, `report_for_tag()` (§2).

---

## 13. The web page: sliders, charts and tabs (2026-12-26)

The browser only places things on screen. Every word, grade and number comes from the server.

**"What if the cutoffs were different?"** (under the three cards)
- One block each for DSR, PBO and decay: two sliders, 0 to 1 in steps of 0.01, that can meet but never cross. They start at `report["thresholds"]`. The reset button, another tag or another source puts them back.
- What-if only: the verdict, the cards and the report never change, and the page says so.
- `GET /api/what-if?source=&tag=&check=&low=&high=` answers one block. `low` and `high` are the two cutoffs, lowest first; the server knows which one is green. It uses `band_from_range()`, `what_if_line()` and `threshold_caption()`, so both apps give the same words.
- It never builds a report. A live report must already be in memory, else a 404 says to press Refresh.
- Cutoffs outside 0 to 1, or in the wrong order, get a 422 with a plain sentence.
- The strip shows the three zones and the report's number (4 decimals). A number below 0 or above 1 sits at the edge, with its true value written next to it.
- No number: the reason instead of sliders. PBO `no_differentiation`: the "no evidence, not as safe" sentence stays next to the sliders.

**Trial ledger histogram** (`histogram` in `/api/ledger`)
- The Sharpe of every trial under the tag shown in the table. `sharpe_bins()` in `dashboard/charts.py` makes at most 21 bins on round edges and marks the one with the highest Sharpe.
- The unit comes from `sharpe_basis`. Two units under one tag: a message, no chart.
- Trials without a Sharpe are counted in words, never drawn as 0.

**Every chart** has one "How to read this" line. The walk-forward one says it is not a test on unseen data.

**Tabs**
- The open tab is in the address: `#overview`, `#dsr`, `#pbo`, `#walk-forward`, `#ledger`. Anything else opens Overview. Opening such a link does not scroll down: the verdict still comes first.
- "See details" on a card opens its tab, scrolls there and moves the keyboard focus to it.
- On a phone the tabs are one row that scrolls sideways.
