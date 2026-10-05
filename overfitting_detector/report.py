"""Backtest Health Report: one JSON-safe verdict for the dashboard.

Takes the three result dicts (DSR, PBO, walk-forward), grades each one
green / yellow / red against configurable thresholds, writes a one-line
plain-English verdict per metric, and picks the WORST of the three as the
overall verdict.
"""

from __future__ import annotations

import math

from .metrics import PERIODS_PER_YEAR

# These bands are CONVENTIONS, not laws. DSR 0.95 is the usual
# "statistically significant" line; 0.50 is a coin flip. PBO and decay
# bands come from common practice, not a theorem. Override per call via
# the `thresholds` argument once real trial data suggests better cutoffs.
DEFAULT_THRESHOLDS = {
    "pbo": {"green": 0.20, "yellow": 0.40},  # lower is better
    "dsr": {"green": 0.95, "yellow": 0.50},  # higher is better
    "decay_ratio": {"green": 0.70, "yellow": 0.40},  # higher is better
}

# "unknown" (a check that could not be computed) sits between yellow and red:
# it beats a yellow when naming the worst check, but the label for both is
# CAUTION, a red still wins, and nothing with an unknown can ever be PASS.
_SEVERITY = {"green": 0, "yellow": 1, "unknown": 1.5, "red": 2}
# PBO ~ 0.5 is NOT "half your strategies overfit". It means the in-sample
# winner lands anywhere out of sample: the IS ranking carried no
# information. Either the candidates are near-identical or none has an
# edge. That is a different diagnosis from PBO > 0.55 (the IS winner
# reliably does WORSE out of sample, i.e. selection is actively harmful).
NO_DIFFERENTIATION_BAND = (0.45, 0.55)


def pbo_diagnosis(pbo: float | None) -> str:
    if pbo is None or math.isnan(pbo):
        return "unknown"  # NaN fails every comparison below and used to fall through to "ok"
    lo, hi = NO_DIFFERENTIATION_BAND
    if lo <= pbo <= hi:
        return "no_differentiation"
    return "overfit" if pbo > hi else "ok"
_LABEL = {"green": "PASS", "yellow": "CAUTION", "red": "FAIL", "unknown": "CAUTION"}


def _grade(value, band: dict, higher_is_better: bool) -> str:
    """Map a number onto green / yellow / red; None or NaN -> 'unknown'."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "unknown"
    if higher_is_better:
        if value > band["green"]:
            return "green"
        return "yellow" if value >= band["yellow"] else "red"
    if value < band["green"]:
        return "green"
    return "yellow" if value <= band["yellow"] else "red"


def _clean(x):
    """None for None or NaN, else a float: the report stays strict-JSON-safe
    and a missing number can never look like a real one."""
    if x is None:
        return None
    x = float(x)
    return None if math.isnan(x) else x


def _times(x, k: float):
    return None if x is None else x * k


def _pbo_verdict(pbo: float | None, grade: str) -> str:
    if grade == "unknown":
        return "PBO not computed: the value is missing or NaN."
    if pbo_diagnosis(pbo) == "no_differentiation":
        return (
            f"PBO = {pbo:.2f} — no differentiation: the in-sample ranking is noise. "
            "The candidate set does not contain meaningfully different strategies "
            "(or none of them has an edge); this is not evidence of overfitting per se."
        )
    # PBO is a share of splits, so say exactly that. No "1-in-N" odds (lossy:
    # 0.40 printed as 1-in-2) and no claim that the strategy itself is fake.
    tone = {"green": "low", "yellow": "moderate", "red": "high"}[grade]
    return (f"PBO = {pbo:.2f}: {tone} risk. In {_share(pbo)} of splits the in-sample winner "
            "ranked in the bottom half out of sample.")


def _share(p: float) -> str:
    """Percent of splits; never rounds a real nonzero share to '0%' or a partial one to '100%'."""
    if 0 < p < 0.005:
        return "under 1%"
    if 0.995 < p < 1:
        return "over 99%"
    return f"{p:.0%}"


def _dsr_verdict(dsr: float | None, grade: str) -> str:
    if grade == "unknown":
        return "DSR not computed: the value is missing or NaN."
    return {
        "green": f"DSR = {dsr:.2f} — {dsr:.0%} probability the Sharpe is real after correcting for trials tried.",
        "yellow": f"DSR = {dsr:.2f} — only {dsr:.0%} confidence the Sharpe beats what luck alone would produce.",
        "red": f"DSR = {dsr:.2f} — {dsr:.0%}: the Sharpe is no better than the luckiest of the trials you ran.",
    }[grade]


def _decay_verdict(ratio, grade: str) -> str:
    if grade == "unknown":
        return "Decay ratio not computed: the value is missing or NaN."  # cause, if known, is in warnings
    return {
        "green": f"Decay ratio = {ratio:.2f} — out-of-sample keeps {ratio:.0%} of in-sample Sharpe; holds up through time.",
        "yellow": f"Decay ratio = {ratio:.2f} — out-of-sample keeps only {ratio:.0%} of in-sample Sharpe; noticeable decay.",
        "red": f"Decay ratio = {ratio:.2f} — out-of-sample performance largely disappears; likely curve-fit to history.",
    }[grade]


def _folds_as_records(folds) -> list[dict]:
    """DataFrame -> list of dicts with ISO date strings (JSON-safe)."""
    if folds is None or len(folds) == 0:
        return []
    out = folds.copy()
    for col in ("is_start", "is_end", "oos_start", "oos_end"):
        out[col] = out[col].dt.strftime("%Y-%m-%d")
    return out.to_dict(orient="records")


def generate_health_report(
    dsr_result: dict,
    pbo_result: dict,
    walk_forward_result: dict,
    thresholds: dict | None = None,
) -> dict:
    """Combine the three checks into one JSON-serializable report.

    Output shape:
      {
        "overall": {"grade", "label", "driven_by", "verdict"},
        "metrics": {
          "dsr":         {"value", "grade", "verdict", "warnings", "details"},
                       details: weekly raw_sharpe/expected_max_sr plus
                       *_annualized copies.
          "pbo":         {...},
          "decay_ratio": {...},
        },
        "thresholds": <the bands actually used>,
      }
    Any module warning is surfaced under that metric's "warnings" so the
    dashboard can show an "insufficient history" note.
    """
    overrides = thresholds or {}
    th = {k: {**DEFAULT_THRESHOLDS[k], **overrides.get(k, {})} for k in DEFAULT_THRESHOLDS}

    # NaN / None -> None, graded "unknown": stored JSON-safe, never a silent number.
    pbo = _clean(pbo_result["pbo"])
    dsr = _clean(dsr_result["dsr"])
    decay = _clean(walk_forward_result.get("decay_ratio"))
    raw_sr = _clean(dsr_result["raw_sharpe"])
    sr0 = _clean(dsr_result["expected_max_sr"])
    # DSR maths runs on weekly Sharpes; the panel wants annualized ones
    # too. Convert here, once, so the dashboard never touches units.
    dsr_warnings = list(dsr_result.get("warnings", []))
    if "periods_per_year" not in dsr_result:
        dsr_warnings.append(f"periods_per_year missing; assumed {PERIODS_PER_YEAR}")
    ann = math.sqrt(dsr_result.get("periods_per_year", PERIODS_PER_YEAR))

    pbo_grade = _grade(pbo, th["pbo"], higher_is_better=False)
    dsr_grade = _grade(dsr, th["dsr"], higher_is_better=True)
    decay_grade = _grade(decay, th["decay_ratio"], higher_is_better=True)

    metrics = {
        "dsr": {
            "value": dsr,
            "grade": dsr_grade,
            "verdict": _dsr_verdict(dsr, dsr_grade),
            "warnings": dsr_warnings,
            "details": {
                "raw_sharpe": raw_sr,
                "expected_max_sr": sr0,
                "sharpe_std_error": _clean(dsr_result["sharpe_std_error"]),
                "overfitting_gap": _clean(dsr_result["overfitting_gap"]),
                "num_trials": dsr_result.get("num_trials"),
                "num_trials_mode": dsr_result.get("num_trials_mode", "raw"),
                "num_trials_raw": dsr_result.get("num_trials_raw", dsr_result.get("num_trials")),
                "num_trials_effective": dsr_result.get("num_trials_effective"),
                "dsr_raw_n": _clean(dsr_result.get("dsr_raw_n", dsr_result.get("dsr"))),
                "dsr_effective_n": _clean(dsr_result.get("dsr_effective_n")),
                "raw_sharpe_annualized": _clean(dsr_result.get("raw_sharpe_annualized", _times(raw_sr, ann))),
                "expected_max_sr_annualized": _times(sr0, ann),
            },
        },
        "pbo": {
            "value": pbo,
            "grade": pbo_grade,
            "verdict": _pbo_verdict(pbo, pbo_grade),
            "warnings": list(pbo_result.get("warnings", [])),
            "diagnosis": pbo_diagnosis(pbo),
            "details": {
                "num_combinations": pbo_result.get("num_combinations"),
                "num_strategies": pbo_result.get("num_strategies"),
                "lambdas": [float(x) for x in pbo_result.get("lambdas", [])],
            },
        },
        "decay_ratio": {
            "value": decay,
            "grade": decay_grade,
            "verdict": _decay_verdict(decay, decay_grade),
            "warnings": list(walk_forward_result.get("warnings", [])),
            "details": {
                "num_folds": walk_forward_result.get("num_folds"),
                "n_folds": walk_forward_result.get("n_folds", walk_forward_result.get("num_folds")),
                "folds": _folds_as_records(walk_forward_result.get("folds")),
            },
        },
    }

    worst_name = max(metrics, key=lambda k: _SEVERITY[metrics[k]["grade"]])
    worst_grade = metrics[worst_name]["grade"]
    label = _LABEL[worst_grade]
    return {
        "overall": {
            "grade": worst_grade,
            "label": label,
            "driven_by": worst_name,
            "verdict": f"{label}: worst check is {worst_name} — {metrics[worst_name]['verdict']}",
        },
        "metrics": metrics,
        "thresholds": th,
    }
