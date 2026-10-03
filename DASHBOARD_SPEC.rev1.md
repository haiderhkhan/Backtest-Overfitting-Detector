# Dashboard Spec — "Backtest Health" Panel

> **Status:** Design only. Nothing in this doc is built yet.
> **Rule:** No code or files get created from this spec until the owner says "go".

---

## 1. Purpose

Answer one question in about 5 seconds:

> **"How much do I trust this result?"**

The panel only **reads**. It never runs a backtest, never logs a trial, and never changes the database. This keeps the project's "no cheating" rule intact.

---

## 2. Where the data comes from

Everything comes from the `report` dict returned by `generate_health_report(dsr, overfit, decay)`. It has exactly three top-level keys: `overall`, `metrics`, `thresholds`.

| Panel piece | Reads from |
|---|---|
| Verdict banner | `report["overall"]` → `grade`, `label`, `verdict` |
| Highlighted card | `report["overall"]["driven_by"]` (`"dsr"`, `"pbo"`, or `"decay_ratio"`) |
| 3 metric cards | `report["metrics"][key]` → `value`, `grade`, `verdict`, `warnings` |
| Cutoff caption / sliders | `report["thresholds"]` → `green`, `yellow` per metric |
| DSR tab | `report["metrics"]["dsr"]["details"]` |
| PBO tab | `report["metrics"]["pbo"]["details"]` |
| Walk-forward tab | `report["metrics"]["decay_ratio"]["details"]` |
| Trial ledger tab | `get_all_trials(tag=...)` |

**Metric keys are exactly:** `dsr`, `pbo`, `decay_ratio`.

**Grades are the strings:** `green`, `yellow`, `red`.

### Key paths inside `details`

- **dsr:** `raw_sharpe`, `expected_max_sr`, `sharpe_std_error`, `overfitting_gap`, `num_trials`, `num_trials_mode`, `num_trials_raw`, `num_trials_effective`, `dsr_raw_n`, `dsr_effective_n`
- **pbo:** `num_combinations`, `num_strategies`, `lambdas` (list of logit ranks)
- **decay_ratio:** `num_folds`, `n_folds` (duplicate), `folds` (list of dicts: `fold`, `is_start`, `is_end`, `oos_start`, `oos_end`, `is_sharpe`, `oos_sharpe`, `is_max_drawdown`, `oos_max_drawdown`)

---

## 3. Layout (top to bottom)

| Zone | What's in it |
|---|---|
| **Sidebar** | Tag picker (which trials PBO compares), threshold sliders, refresh button |
| **Verdict banner** | Colour + label + the `verdict` sentence from `report["overall"]` |
| **Context strip** | Trials logged (N), number of folds, number of strategies compared |
| **3 metric cards** | DSR, PBO, Decay ratio |
| **Tabs** | Overview · DSR · PBO · Walk-forward · Trial ledger |
| **Footer** | One line: "These numbers are upper bounds," linking to `docs/LIMITATIONS.md` |

---

## 4. The three cards

Each card shows: **icon + PASS / WARN / FAIL word**, the value, the one-line `verdict`, and any `warnings` as small amber notes under it.

The card named in `overall.driven_by` gets a thicker outline.

| Card | Big number | Sub-line |
|---|---|---|
| DSR | `dsr` value | "{num_trials} trials tested" |
| PBO | `pbo` value | "{num_combinations} splits, {num_strategies} strategies" |
| Decay ratio | `decay_ratio` value | "{num_folds} folds" |

**Colour rules** (from `report["thresholds"]`):

| Metric | Better is | Green | Yellow | Red |
|---|---|---|---|---|
| PBO | lower | < 0.20 | 0.20 – 0.40 | > 0.40 |
| DSR | higher | > 0.95 | 0.50 – 0.95 | < 0.50 |
| Decay ratio | higher | > 0.70 | 0.40 – 0.70 | < 0.40 |

- Colour is **always paired with an icon and a word**, never colour alone.
- The `thresholds` dict stores only `green` and `yellow`. It does **not** store direction. The panel must hard-code "lower is better" for PBO and "higher is better" for the other two.
- Sliders change the labels only. They never change the maths.
- The panel shows `grade` from the report. It never re-grades raw numbers itself.

---

## 5. Tabs

### Overview
- Plain-English explanation of each card (what it checks, in simple words).
- All `warnings` from all three metrics in one list.

### DSR (the Skeptic)
- Chart: `raw_sharpe` vs `expected_max_sr` (the "luck-only bar"), with `overfitting_gap` between them.
- Show N and mode: "{num_trials} trials, mode = {num_trials_mode}".
- Answers the question **"why is this yellow?"** in one sentence.
- If `num_trials_effective` is `null`: show "Effective N not computed. All {N} trials treated as independent (the strict choice)." Never show a blank or `None`.

### PBO (the Cross-Examiner)
- **Binned bar chart** of `lambdas`, with a vertical line at 0. Bars left of 0 = the winner did worse than median out-of-sample.
- Caption: "Highest possible value with {num_strategies} strategies is ln({num_strategies})."
- Text: "In X of {num_combinations} splits, the winner did worse than average on unseen data."
- Do **not** use a smooth curve. Values pile up at the maximum.

### Walk-forward (the Time Traveler)
- Decay ratio shown first (the aggregate).
- Fold table from `folds`.
- Chart: IS Sharpe vs OOS Sharpe per fold.
- Small note: "Each test window is short, so single folds swing a lot. Trust the average more than any one fold."

### Trial ledger
- Table from `get_all_trials(tag=...)`.
- Filter by tag, sort by Sharpe.
- Purpose: makes it impossible to "forget" a trial.

---

## 6. Data flow

```
trials.db ──► panel calls library (read-only) ──► report dict ──► cards / tabs
                     ▲
        selected tag + thresholds
```

- **Recommended:** call the library live for the chosen tag, cached with `st.cache_data` keyed on (tag, trial count). A new trial busts the cache automatically.
- **Not recommended:** loading a saved `health.json`. It can go stale, and a stale number is dangerous in an honesty tool.

---

## 7. Edge cases

| Situation | Panel behaviour |
|---|---|
| `num_strategies` < 2 | PBO card: "Needs at least 2 strategies." No fake number. |
| A value is `null` / `NaN` | Grey card with the reason. Never a silent 0. |
| Non-empty `warnings` | Always visible. Never collapsed by default. |
| Empty database | Friendly empty state pointing to `log_trial()`. |
| Very few trials or folds | "Low evidence" badge next to the verdict. |

---

## 8. Known issues to handle (flagged, not fixed)

1. **Sharpe units are mixed.**
   `details["raw_sharpe"]` is a **weekly** Sharpe (e.g. 0.224). The headline Sharpe (e.g. 1.62) is **annualized** (0.224 × √52 ≈ 1.62). Showing both unlabelled looks like a bug.
   - Panel: label every Sharpe as "weekly" or "annualized".
   - Suggested small change in `report.py` later: pass `raw_sharpe_annualized` through into `details`.

2. **Effective N is not computed yet.** `num_trials_mode` is `"raw"`, and `num_trials_effective` / `dsr_effective_n` are `null`. Handle per section 5 (DSR tab).

3. **Duplicate keys.** `num_folds` and `n_folds` hold the same value. Use `num_folds`. Tidy up later.

4. **Threshold direction is not stored** in `report["thresholds"]`. See section 4.

5. **The PBO pile-up is expected on the demo data.** Most lambdas equal ln(12) ≈ 2.485, meaning the in-sample winner also won out-of-sample. Real PSX sweeps will look messier.

---

## 9. Files (inside the existing `dashboard/` folder)

```
dashboard/
├── app.py           # page wiring only
├── data.py          # cached calls into the library
├── components.py    # verdict banner, metric card, colour logic
└── charts.py        # PBO histogram, DSR bar, IS-vs-OOS fold chart
```

Keeping logic out of `app.py` lets the colour rules be tested without launching Streamlit.

---

## 10. Build order (when permission is given)

0. **Pre-step (touches `report.py`, needs its own "go"):** pass `raw_sharpe_annualized` (and an annualized `expected_max_sr`) through into `metrics["dsr"]["details"]`, so the DSR tab never has to convert units itself. Add a test with a known value (0.224 weekly → about 1.62 annualized).
1. Banner + 3 cards from `report`
2. Trial ledger tab
3. DSR tab
4. PBO tab
5. Walk-forward tab
6. Sidebar: tag picker and threshold sliders
7. Tests for colour / grade logic in `components.py`

---

## 11. Out of scope

- Running or editing backtests from the panel
- Writing to the database
- Live or paper trading
- Visual polish beyond clarity (theme, animation)

---

## 12. Open decisions (owner to choose later)

- **Live compute vs saved JSON:** leaning live compute (section 6).
- **Charts:** Streamlit built-ins first, Plotly only if the PBO histogram needs it.
