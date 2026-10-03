"""Pure formatting helpers for the dashboard. No Streamlit, no statistics.

Everything here turns values that ALREADY exist in a health report dict
into strings and colours. Nothing is recomputed. Tested in
dashboard/tests/test_formatting.py.
"""

from __future__ import annotations

import math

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
