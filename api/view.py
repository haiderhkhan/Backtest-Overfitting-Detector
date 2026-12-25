"""What the page shows for one health report: words, numbers as text, chart rows.

Everything comes from the report itself or from the helpers in dashboard/
that the Streamlit app uses too. Nothing is graded, computed or converted
here, and React only displays the result.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from dashboard import formatting as f
from dashboard.charts import dsr_chart_data, fold_chart_rows, lambda_bins, sharpe_bins

METRICS = ("dsr", "pbo", "decay_ratio")  # card order, same as the Streamlit panel


def clean(x):
    """A copy that is always valid JSON: NaN and infinity become None, numpy
    numbers become plain ones."""
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, np.generic):
        x = x.item()
    return None if isinstance(x, float) and not math.isfinite(x) else x


def build_view(report: dict, counts: dict | None, live: tuple[dict, dict] | None = None) -> dict:
    """The page for one report that went through clean().

    `counts` = trials per tag in the log, None if there is no readable log.
    `live` = (the tag's entry from data.live_tags(), data.log_totals()) for a
    report built from the log, None for the saved example.
    """
    tag, overall, metrics = report.get("tag"), report["overall"], report["metrics"]
    dsr_details = metrics["dsr"].get("details") or {}
    # log readable but tag absent -> 0, which correctly trips the mismatch note
    ledger_count = counts.get(tag, 0) if counts is not None and tag else None
    alerts = (
        f.extra_trials_warning(live[0]) if live else None,
        f.above_tabs_warning(report),
        f.count_mismatch_note(dsr_details.get("num_trials_raw"), ledger_count),
    )
    return {
        "verdict": {
            "grade": overall["grade"],
            "label": overall["label"],
            "driven_by": overall["driven_by"],
            "driven_by_title": f.metric_title(overall["driven_by"]),
            "text": overall["verdict"],
        },
        "alerts": [a for a in alerts if a],  # always on screen, above the tabs
        "cards": [_card(name, report) for name in METRICS],
        "live_notes": _live_notes(report, *live) if live else [],
        "what_if": [what_if(name, report) for name in METRICS],
        "context": [{"label": label, "value": value} for label, value in f.context_strip(report)],
        "overview": overview(report, is_live=live is not None),
        "dsr": _dsr(metrics["dsr"]),
        "pbo": _pbo(metrics["pbo"]),
        "walk_forward": _walk_forward(metrics["decay_ratio"]),
        "ledger": _ledger(tag, counts, is_live=live is not None),
        "footer": f.FOOTER,
    }


_CUTOFF_LABELS = {"green": "Green cutoff, between PASS and WARN", "yellow": "Yellow cutoff, between WARN and FAIL"}


def what_if(name: str, report: dict, low_high: tuple[float, float] | None = None) -> dict:
    """One block of sliders. `low_high` = the two cutoffs the reader picked, lowest first;
    None = the report's own. This only makes words: the report and its grades stay as they are."""
    metric, thresholds = report["metrics"][name], report["thresholds"]
    start = f.slider_range(name, thresholds[name])
    low, high = low_high or start
    if not (0 <= low <= 1 and 0 <= high <= 1):  # NaN fails this too
        raise ValueError("Cutoffs must be numbers from 0 to 1.")
    if low > high:
        raise ValueError(f"The cutoffs are in the wrong order: low ({low:g}) is above high ({high:g}).")
    picked = {**thresholds, name: f.band_from_range(name, (low, high))}
    reason = f.card_model(name, metric)["reason"]
    value = None if reason else metric["value"]
    beyond = "" if value is None or 0 <= value <= 1 else " (below 0)" if value < 0 else " (above 1)"
    zones = ("red", "yellow", "green") if f.HIGHER_IS_BETTER[name] else ("green", "yellow", "red")
    low_label, high_label = f.slider_range(name, _CUTOFF_LABELS)  # PBO is the other way round
    return {
        "name": name,
        "title": f.metric_title(name),
        "reason": reason,  # set when there is no number to compare with
        "caution": None if reason else _no_diff_text(metric),  # so that a kind cutoff never reads as an all-clear
        "value_text": f.format_value(value, 4) + beyond,  # finer than a slider step, so it never looks on the line
        "marker": None if value is None else min(max(value, 0.0), 1.0),  # a number off the strip sits at its edge
        "zones": [{"grade": g, "word": f.grade_word(g)} for g in zones],  # from left to right
        "low": low,
        "high": high,
        "low_label": low_label,
        "high_label": high_label,
        "caption": f.threshold_caption(name, picked),
        "line": None if reason else f.what_if_line(name, metric, picked, thresholds),
    }


def saved_notice(live_problem: str | None) -> str:
    """Shown with every saved report, so it can never pass for a live one."""
    notice = "This is a saved example, not a live report. It was made earlier and ships with the project."
    return f"{notice} There is no live report right now: {live_problem}" if live_problem else notice


def ledger_notes(trials: pd.DataFrame) -> list[str]:
    """Caveats about the trials in one ledger (from data.load_ledger)."""
    if trials.empty:
        return []
    n_proxy, n_bad = int((trials["proxy"] != "").sum()), int(trials["params_error"].notna().sum())
    notes = []
    if n_proxy:
        notes.append(f"{n_proxy} trials use a price-reversal proxy for 'value', not real fundamentals.")
    if n_bad:
        notes.append(f"{n_bad} trials have unreadable params (see the params_error column).")
    return notes


def sharpe_histogram(trials: pd.DataFrame) -> dict:
    """The Sharpe of EVERY trial in one ledger (from data.load_ledger), in bins, best one
    marked. The unit is the log's own `sharpe_basis`; two units never share a chart."""
    chart = {"unit": None, "bins": [], "best": None, "best_text": None, "missing_text": None, "message": None}
    if trials.empty:
        return {**chart, "message": "There are no trials to draw."}
    drawable = trials[np.isfinite(trials["sharpe_ratio"].astype(float))]
    missing = len(trials) - len(drawable)
    chart["missing_text"] = (f"{missing} of {len(trials)} trials had no Sharpe, so they are not in the chart." if missing
                             else f"All {len(trials)} trials have a Sharpe, so none is left out.")
    if drawable.empty:
        return {**chart, "message": "No trial under this tag has a Sharpe, so there is no chart."}
    units = sorted(drawable["sharpe_basis"].unique())
    if len(units) > 1:
        return {**chart, "message": f"The Sharpes under this tag are in different units ({', '.join(units)}). "
                                    "They cannot be compared, so there is no chart."}
    sharpes = [float(s) for s in drawable["sharpe_ratio"]]
    return {**chart, "unit": units[0], "bins": sharpe_bins(sharpes), "best": max(sharpes),
            "best_text": f"Highest Sharpe: {max(sharpes):.2f} {units[0]}"}


def _card(name: str, report: dict) -> dict:
    card = f.card_model(name, report["metrics"][name], report["overall"]["driven_by"])
    return {
        "name": name,
        **card,
        "low_evidence_note": f"Low evidence: fewer than {f.MIN_FOLDS} folds." if card["low_evidence"] else None,
        "cutoffs": f.threshold_caption(name, report["thresholds"]),
    }


def _live_notes(report: dict, info: dict, totals: dict) -> list[str]:
    """What a live report cannot know, or could understate. Notes only: no grade changes."""
    return [f"{f.coverage_text(info)}.", f.total_tries_note(report["num_trials"], totals), f.LIVE_WARNINGS_NOTE]


def overview(report: dict, is_live: bool) -> dict:
    """The trial log stores no data or sweep warnings, so in live mode an empty
    list must not read as an all-clear."""
    warnings = f.combined_warnings(report)
    nothing = (f"No warnings from the three checks. {f.LIVE_WARNINGS_NOTE}" if is_live
               else "No warnings in this report.")
    return {
        "explainers": [{"title": f.metric_title(n), "text": f.CARD_EXPLAINERS[n]} for n in METRICS],
        "history_note": f.HISTORY_NOTE,
        "warnings_heading": f"{f.warnings_heading(report)} ({len(warnings)})" if warnings else None,
        "warnings": [{"source": source, "text": text} for source, text in warnings],
        "no_warnings_text": None if warnings else nothing,
    }


def _dsr(metric: dict) -> dict:
    details = metric.get("details") or {}
    chart = dsr_chart_data(details)
    gap = chart["gap"]
    return {
        "why": f.dsr_why(metric),
        "lines": f.dsr_dual_lines(details),
        "effective_n_caption": f.effective_n_caption(details),
        "chart": chart,
        "gap_text": None if gap is None else f"Gap (winner minus luck-only bar): {gap:+.3f} {chart['unit']}",
    }


def _no_diff_text(metric: dict) -> str | None:
    return f.NO_DIFF_EXPLAINED if metric.get("diagnosis") == "no_differentiation" else None


def _pbo(metric: dict) -> dict:
    details, diagnosis = metric.get("details") or {}, metric.get("diagnosis")
    can_show = f.card_model("pbo", metric)["reason"] is None  # else the card's reason stands alone
    return {
        "diagnosis": diagnosis,
        "no_diff_text": _no_diff_text(metric),
        "sentence": f.pbo_worse_sentence(details) if can_show else None,
        "bins": lambda_bins(details.get("lambdas") or []) if can_show else [],
        "bound_caption": f.lambda_bound_caption(details.get("num_strategies")) if can_show else None,
    }


def _walk_forward(metric: dict) -> dict:
    folds = (metric.get("details") or {}).get("folds") or []
    return {
        "swing_note": f.FOLD_SWING_NOTE,
        "sharpe_unit": f.FOLD_SHARPE_UNIT,
        "folds": f.fold_table(folds),
        "chart": fold_chart_rows(folds),
    }


def _ledger(report_tag: str | None, counts: dict | None, is_live: bool) -> dict:
    """Which tag's ledger the page opens. Live: always the report's own tag.
    Saved: any tag in the log, with a banner when it is not the report's."""
    tags = [t for t in counts or {} if t is not None]
    if not tags:
        message = ("No trial database to show." if counts is None else
                   "The trial database has no tagged trials. Log runs with overfitting_detector.log_trial(...) first.")
        return {"tag": None, "message": message, "choices": []}
    if is_live:
        return {"tag": report_tag, "message": None, "choices": []}
    return {
        "tag": report_tag if report_tag in tags else tags[0],
        "message": None,
        "choices": [{"tag": t, "trials": counts[t], "banner": f.tag_mismatch_banner(report_tag, t)} for t in tags],
    }
