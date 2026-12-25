"""Pure formatting helpers for the dashboard. No Streamlit, no statistics.

Everything here turns values that ALREADY exist in a health report dict
into strings and colours. Nothing is recomputed. Tested in
dashboard/tests/test_formatting.py.
"""

from __future__ import annotations

import math

# The library's own banding, reused (not copied) so slider labels can never
# drift from report.py. Used ONLY for the secondary "what if" line.
from overfitting_detector.report import _grade

GRADE_COLORS = {
    "green": "#2e7d32",
    "yellow": "#f9a825",
    "red": "#c62828",
    "unknown": "#757575",
}

GRADE_EMOJI = {"green": "🟢", "yellow": "🟡", "red": "🔴", "unknown": "⚪"}

METRIC_TITLES = {
    "dsr": "Deflated Sharpe Ratio",
    "pbo": "Probability of Backtest Overfitting",
    "decay_ratio": "Walk-Forward Decay Ratio",
}

# report["thresholds"] stores no direction, so the panel hard-codes it (spec §4).
HIGHER_IS_BETTER = {"pbo": False, "dsr": True, "decay_ratio": True}
GRADE_WORDS = {"green": "PASS", "yellow": "WARN", "red": "FAIL", "unknown": "N/A"}
MIN_FOLDS = 5  # fewer walk-forward folds -> "Low evidence" badge (spec §7)
NO_DIFF_BADGE = "Strategies indistinguishable"


def grade_color(grade: str) -> str:
    """Hex colour for a grade string; grey for anything unexpected."""
    return GRADE_COLORS.get(grade, GRADE_COLORS["unknown"])


def grade_emoji(grade: str) -> str:
    return GRADE_EMOJI.get(grade, GRADE_EMOJI["unknown"])


def metric_title(name: str) -> str:
    return METRIC_TITLES.get(name, name)


def format_value(value, decimals: int = 2) -> str:
    """None -> 'n/a'; numbers -> fixed decimals; anything else -> str()."""
    if value is None:
        return "n/a"
    if isinstance(value, (int, float)):
        return f"{value:.{decimals}f}"
    return str(value)


def format_pct(value) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def collect_warnings(report: dict) -> list[tuple[str, str]]:
    """Every warning in the report as (metric name, message), in metric order."""
    out = []
    for name, m in report.get("metrics", {}).items():
        for w in m.get("warnings", []):
            out.append((name, w))
    return out


def has_insufficient_history(report: dict) -> bool:
    """True if any module flagged thin data. Text match on the messages the
    modules emit ('insufficient history', 'T=..', 'rows per chunk', ...)."""
    keys = ("insufficient history", "unreliable", "rows per chunk", "only ")
    return any(any(k in msg for k in keys) for _, msg in collect_warnings(report))


def threshold_caption(name: str, thresholds: dict) -> str:
    """One-line 'green < 0.20 | yellow <= 0.40 | red > 0.40' style caption."""
    band = thresholds[name]
    if not HIGHER_IS_BETTER[name]:
        return f"green < {band['green']:.2f} · yellow ≤ {band['yellow']:.2f} · red > {band['yellow']:.2f}"
    return f"green > {band['green']:.2f} · yellow ≥ {band['yellow']:.2f} · red < {band['yellow']:.2f}"


def grade_word(grade: str) -> str:
    return GRADE_WORDS.get(grade, GRADE_WORDS["unknown"])


def is_missing(value) -> bool:
    """None or NaN. These get a grey card with a reason, never a silent 0."""
    return value is None or (isinstance(value, float) and math.isnan(value))


def low_evidence(num_folds) -> bool:
    return num_folds is not None and num_folds < MIN_FOLDS


def count_mismatch_note(num_trials_raw, ledger_count) -> str | None:
    """Amber note when DSR counted a different number of trials than the
    ledger holds for the tag (the 708-vs-256 guard). None = nothing to say."""
    if num_trials_raw is None or ledger_count is None or num_trials_raw == ledger_count:
        return None
    return f"DSR trial count ({num_trials_raw}) and ledger count ({ledger_count}) disagree."


def _sub_line(name: str, d: dict) -> str:
    n = lambda key: format_value(d.get(key), 0)  # noqa: E731
    if name == "dsr":
        return f"{n('num_trials')} trials tested"
    if name == "pbo":
        return f"{n('num_combinations')} splits, {n('num_strategies')} strategies"
    return f"{n('num_folds')} folds"


def card_model(name: str, metric: dict, driven_by: str | None = None) -> dict:
    """Everything one metric card shows. `grade` is the report's grade,
    untouched; `style` only picks the colour (grey for missing / neutral)."""
    d = metric.get("details") or {}
    grade = metric.get("grade", "unknown")
    style, word, reason = grade, grade_word(grade), None
    value_text = format_value(metric.get("value"))
    if is_missing(metric.get("value")):
        style, word, value_text = "unknown", grade_word("unknown"), "n/a"
        reason = "No number in the report (null or NaN), so there is no grade."
    elif name == "pbo" and d.get("num_strategies") is not None and d["num_strategies"] < 2:
        style, word, value_text = "unknown", grade_word("unknown"), "n/a"
        reason = "Needs at least 2 strategies."
    elif name == "pbo" and metric.get("diagnosis") == "no_differentiation":
        style, word = "unknown", NO_DIFF_BADGE
    return {
        "title": metric_title(name),
        "grade": grade,
        "style": style,
        "word": word,
        "icon": grade_emoji(style),
        "color": grade_color(style),
        "value_text": value_text,
        "verdict": metric.get("verdict", ""),
        "warnings": list(metric.get("warnings", [])),
        "sub_line": _sub_line(name, d),
        "is_driver": name == driven_by,
        "reason": reason,
        "low_evidence": name == "decay_ratio" and low_evidence(d.get("num_folds")),
    }


def context_strip(report: dict) -> list[tuple[str, str]]:
    """(label, value) pairs for the strip under the banner. Each count has its
    own label so raw N, effective N, strategies and folds cannot be confused."""
    m = report.get("metrics", {})
    dsr = m.get("dsr", {}).get("details") or {}
    pbo = m.get("pbo", {}).get("details") or {}
    wf = m.get("decay_ratio", {}).get("details") or {}
    return [
        ("Trials counted in DSR (raw N)", format_value(dsr.get("num_trials_raw"), 0)),
        ("Effective N (independent bets)", format_value(dsr.get("num_trials_effective"), 0)),
        ("Strategies compared in PBO", format_value(pbo.get("num_strategies"), 0)),
        ("Walk-forward folds", format_value(wf.get("num_folds"), 0)),
        ("Tag", report.get("tag") or "n/a"),
    ]


def detail_field(details: dict, key: str, decimals: int = 2) -> dict:
    """One value from a metric's `details` for display. Missing key or
    null/NaN -> grey 'n/a' with the reason, never a silent 0."""
    v = details.get(key)
    if key not in details:
        reason = f"{key} is not in this report (it was made before this field existed)."
    elif is_missing(v):
        reason = f"{key} is null or NaN in the report."
    else:
        return {"text": format_value(v, decimals), "color": None, "reason": None}
    return {"text": "n/a", "color": grade_color("unknown"), "reason": reason}


# --- DSR tab ---

ANNUALIZED_UNAVAILABLE = (
    "Annualized values are not in this report (it predates them), "
    "so weekly values are shown. The panel never converts units."
)


def sharpe_pair(details: dict) -> tuple:
    """(winner Sharpe, luck-only bar, unit). Annualized if the report has
    both annualized keys, else the weekly pair, labelled. Never converts."""
    a, b = details.get("raw_sharpe_annualized"), details.get("expected_max_sr_annualized")
    if not is_missing(a) and not is_missing(b):
        return a, b, "annualized"
    return details.get("raw_sharpe"), details.get("expected_max_sr"), "weekly"


def dsr_dual_lines(details: dict) -> list[dict]:
    """Raw-N and effective-N DSR, side by side; `headline` follows num_trials_mode."""
    mode = details.get("num_trials_mode") or "raw"
    raw_n = details.get("num_trials_raw")
    eff_n, eff_dsr = details.get("num_trials_effective"), details.get("dsr_effective_n")
    raw_dsr = details.get("dsr_raw_n")
    raw_text = "not computed" if is_missing(raw_dsr) else format_value(raw_dsr, 3)  # never "nan"
    raw = {"text": f"Raw N ({format_value(raw_n, 0)}): DSR = {raw_text}", "headline": mode == "raw"}
    if is_missing(eff_n):
        eff = {"text": f"Effective N not computed. All {format_value(raw_n, 0)} trials treated as "
                       "independent (the strict choice).", "headline": False}
    elif is_missing(eff_dsr):  # N was found; only its DSR failed. Do not claim N is missing.
        eff = {"text": f"Effective-N DSR could not be computed ({format_value(eff_n, 0)} independent bets found).",
               "headline": False}
    else:
        eff = {"text": f"Effective N ({format_value(eff_n, 0)}): DSR = {format_value(eff_dsr, 3)}",
               "headline": mode == "effective"}
    return [raw, eff]


def dsr_why(metric: dict) -> str | None:
    """One sentence answering "why is this red/yellow?". None for green or
    unknown. Uses the report's grade and the sign of its overfitting_gap."""
    grade = metric.get("grade")
    d = metric.get("details") or {}
    gap = d.get("overfitting_gap")
    if grade not in ("red", "yellow") or is_missing(gap):
        return None
    raw, bar, unit = sharpe_pair(d)
    n = format_value(d.get("num_trials"), 0)
    sr = f"{format_value(raw)} {unit}"
    luck = f"{format_value(bar)} {unit}"
    if gap < 0:
        return (f"Why {grade}: the winner's Sharpe ({sr}) is below the luck-only bar ({luck}), "
                f"the best Sharpe you would expect from {n} trials with no skill at all.")
    return (f"Why {grade}: the winner's Sharpe ({sr}) beats the luck-only bar ({luck}) "
            f"for {n} trials, but not by enough to rule out luck.")


def effective_n_caption(details: dict) -> str | None:
    n = details.get("num_trials_effective")
    return None if is_missing(n) else f"{format_value(n, 0)} independent bets after merging near-duplicate strategies"


# --- PBO tab ---

NO_DIFF_EXPLAINED = (
    "The strategies behave too alike for PBO to tell them apart. "
    "Treat this as no evidence, not as safe."
)


def pbo_worse_sentence(details: dict) -> str | None:
    """X = splits where lambda < 0, the same rule pbo.py uses for PBO itself."""
    lambdas, combos = details.get("lambdas"), details.get("num_combinations")
    if not lambdas or is_missing(combos):
        return None
    x = sum(1 for lam in lambdas if lam < 0)
    return f"In {x} of {format_value(combos, 0)} splits the winner ranked in the bottom half of strategies on unseen data."


def lambda_bound_caption(num_strategies) -> str | None:
    """lambda = ln(r / (N + 1 - r)) for OOS rank r in 1..N (pbo.py), so it
    runs from -ln(N) (worst out of sample) to +ln(N) (best out of sample)."""
    if is_missing(num_strategies) or num_strategies < 2:
        return None
    b = math.log(num_strategies)
    return (f"Highest possible value with {num_strategies} strategies is ln({num_strategies}) = {b:.2f} "
            f"(the in-sample winner is also best out of sample); lowest is -{b:.2f}.")


# --- Walk-forward tab ---

# walk_forward.py computes fold Sharpes with metrics.sharpe_annualized
# (weekly Sharpe x sqrt(52)), so these are ANNUALIZED.
FOLD_SHARPE_UNIT = "annualized"
FOLD_SWING_NOTE = ("Each test window is short, so single folds swing a lot. "
                   "Trust the average more than any one fold. "
                   "The test windows (OOS) are not unseen data: the winner was picked on the full history, "
                   "so this only checks if it stayed consistent over time.")

_FOLD_COLUMNS = {
    "fold": "Fold",
    "is_start": "IS start", "is_end": "IS end",
    "oos_start": "OOS start", "oos_end": "OOS end",
    "is_sharpe": f"IS Sharpe ({FOLD_SHARPE_UNIT})", "oos_sharpe": f"OOS Sharpe ({FOLD_SHARPE_UNIT})",
    "is_max_drawdown": "IS max drawdown", "oos_max_drawdown": "OOS max drawdown",
}


def fold_table(folds: list[dict]) -> list[dict]:
    """Folds with readable, unit-labelled column names. Values are passed
    through untouched: dates stay the exact strings the report holds."""
    return [{label: f.get(key) for key, label in _FOLD_COLUMNS.items()} for f in folds or []]


# --- Sidebar and Overview ---

LIMITATIONS_URL = "https://github.com/haiderhkhan/Backtest-Overfitting-Detector/blob/main/docs/LIMITATIONS.md"
FOOTER = f"These numbers are upper bounds. See [docs/LIMITATIONS.md]({LIMITATIONS_URL})."
HISTORY_NOTE = ("The three checks don't use identical history. PBO uses only the weeks all "
                "compared strategies share; walk-forward uses the winner's own history.")
CARD_EXPLAINERS = {
    "dsr": "The chance the winner's Sharpe is real after allowing for how many strategies were tried.",
    "pbo": "How often the in-sample winner ranked in the bottom half of strategies on unseen data.",
    "decay_ratio": ("How much of its Sharpe the winner kept from one stretch of time to the next. "
                    "This checks if it stayed consistent over time. It is not a test on unseen data, "
                    "because the winner was picked on the full history."),
}


def hidden_tags_line(hidden: dict) -> str | None:
    """One line naming every tag the live picker leaves out, and why, so a
    half-finished sweep never vanishes without a word."""
    if not hidden:
        return None
    why = [f"{tag} ({coverage_text(info)})" for tag, info in hidden.items()]
    return f"{len(why)} tag{'' if len(why) == 1 else 's'} hidden: {'; '.join(why)}"


# --- Live mode notes. They sit next to the report and never change a grade. ---
# `info` is one entry of data.live_tags(); `totals` is data.log_totals().

LIVE_WARNINGS_NOTE = (
    "Data warnings and skipped-config warnings are not available in live mode, because the trial log "
    "does not store them. Seeing none here does not mean there were none."
)


def coverage_text(info: dict) -> str:
    if info["expected"] is None:
        return "expected count unknown"
    return f"{info['found']} of {info['expected']} configs logged"


def extra_trials_warning(info: dict) -> str | None:
    """Warn when a tag holds more than one clean pass over its grid."""
    repeats = info["trials"] - info["different"]
    off_grid = 0 if info["expected"] is None else info["different"] - info["found"]
    parts = []
    if repeats:
        parts.append(f"{repeats} repeat{'s' if repeats == 1 else ''} params already logged under it")
    if off_grid:
        parts.append(f"{off_grid} outside its grid")
    if not parts:
        return None
    return f"This tag has extra trials: {' and '.join(parts)}. DSR and PBO count each one as a separate strategy."


def total_tries_note(num_trials: int, totals: dict) -> str:
    """What DSR counted, next to everything the log holds."""
    counted = f"DSR counts {num_trials:,} trials in this tag"
    if totals["trials"] <= num_trials:
        return f"{counted}, and the log holds no others."
    return (f"{counted}. The log holds {totals['trials']:,} trials in total ({totals['different']:,} "
            f"different settings), so {num_trials:,} may understate how much was tried.")


def tag_mismatch_banner(report_tag, picked_tag) -> str | None:
    """Amber banner text when the ledger shows a different tag than the report's."""
    if picked_tag is None or picked_tag == report_tag:
        return None
    if report_tag is None:
        return f"This report has no tag recorded. You are viewing tag {picked_tag}."
    return f"This report was computed for tag {report_tag}. You are viewing tag {picked_tag}."


def slider_range(name: str, band: dict) -> tuple[float, float]:
    """(low, high) for a range slider. PBO: green is the low cutoff; others: yellow is."""
    g, y = band["green"], band["yellow"]
    return (g, y) if not HIGHER_IS_BETTER[name] else (y, g)


def band_from_range(name: str, lo_hi: tuple[float, float]) -> dict:
    lo, hi = lo_hi
    return {"green": lo, "yellow": hi} if not HIGHER_IS_BETTER[name] else {"green": hi, "yellow": lo}


def what_if_line(name: str, metric: dict, user_thresholds: dict, report_thresholds: dict) -> str | None:
    """Secondary label only. The report's grade stays the headline; this
    never feeds back into the report or the card's grade."""
    if user_thresholds.get(name) == report_thresholds.get(name) or is_missing(metric.get("value")):
        return None
    g = _grade(metric["value"], user_thresholds[name], HIGHER_IS_BETTER[name])
    return f"with your cutoffs this would read: {grade_word(g)}"


def combined_warnings(report: dict) -> list[tuple[str, str]]:
    """(source, message) for the Overview: three metric warnings, then
    data_warnings and sweep_warnings when present. Each message kept once."""
    items = [(metric_title(n), w) for n, w in collect_warnings(report)]
    items += [("Data", w) for w in report.get("data_warnings") or []]
    items += [("Sweep", w) for w in report.get("sweep_warnings") or []]
    seen, out = set(), []
    for src, w in items:
        if w not in seen:
            seen.add(w)
            out.append((src, w))
    return out


def warnings_heading(report: dict) -> str:
    """Same heading the old caution banner used, so nothing is lost when it goes."""
    title = "Insufficient history" if has_insufficient_history(report) else "Warnings"
    return f"{title} — read the verdict with care."


def overview_indicator(report: dict) -> str | None:
    """'N data warnings, see Overview' for warnings that would otherwise be
    visible only inside the Overview tab (data / sweep, not already on a card)."""
    sources = [src for src, _ in combined_warnings(report)]
    parts = [f"{n} {kind} warning{'' if n == 1 else 's'}"
             for kind, n in (("data", sources.count("Data")), ("sweep", sources.count("Sweep"))) if n]
    return f"{' and '.join(parts)}, see Overview" if parts else None


def above_tabs_warning(report: dict) -> str | None:
    """Replaces the old caution banner: keeps its heading above the tabs and
    points to Overview-only warnings. Metric warnings sit on the cards."""
    if not combined_warnings(report):
        return None
    ind = overview_indicator(report)
    return warnings_heading(report) + (f" {ind}." if ind else "")
