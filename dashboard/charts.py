"""Pure chart-data builders for the dashboard tabs. No Streamlit, no plotting.

Each function turns report values into plain rows a chart can draw.
Nothing is re-graded and units are never converted here.
"""

from __future__ import annotations

import math
from collections import Counter

from dashboard.formatting import ANNUALIZED_UNAVAILABLE, format_value, is_missing, sharpe_pair


def dsr_chart_data(details: dict) -> dict:
    """Winner's Sharpe vs the luck-only bar (expected best of N no-skill trials).

    Returns {"rows": [{"bar", "sharpe"}, ...], "unit", "gap", "note"}.
    `gap` is winner minus bar in the same unit; `note` explains a fallback.
    """
    raw, bar, unit = sharpe_pair(details)
    if is_missing(raw) or is_missing(bar):
        return {"rows": [], "unit": unit, "gap": None, "note": "No Sharpe values in this report."}
    n = format_value(details.get("num_trials"), 0)
    return {
        "rows": [
            {"bar": "Winner's Sharpe", "sharpe": raw},
            {"bar": f"Luck-only bar (best of {n} no-skill trials)", "sharpe": bar},
        ],
        "unit": unit,
        "gap": raw - bar,
        "note": None if unit == "annualized" else ANNUALIZED_UNAVAILABLE,
    }


LAMBDA_BIN_WIDTH = 0.5  # edges sit on multiples of this, so 0 is always an edge


def lambda_bins(lambdas: list[float], width: float = LAMBDA_BIN_WIDTH) -> list[dict]:
    """Fixed-width histogram of PBO lambdas, empty bins kept, no smoothing.

    Bins are [start, end). Because 0 is an edge, every bin is wholly
    "worse" (end <= 0: winner below the OOS median) or not.
    """
    if not lambdas:
        return []
    ks = [math.floor(lam / width) for lam in lambdas]
    counts = Counter(ks)
    return [
        {"start": round(k * width, 10), "end": round((k + 1) * width, 10),
         "count": counts[k], "worse": (k + 1) * width <= 0}
        for k in range(min(ks), max(ks) + 1)
    ]


MAX_SHARPE_BINS = 20  # one more when both ends stick out over a round number
ONE_VALUE_WIDTH = 0.1  # when every Sharpe is the same there is no spread to divide
SAME = 1e-8  # a smaller spread is only rounding noise


def _round_width(spread: float) -> float:
    """The smallest of 1, 2 or 5 times a power of ten that needs at most MAX_SHARPE_BINS bins."""
    if spread < SAME:
        return ONE_VALUE_WIDTH
    least = spread / MAX_SHARPE_BINS
    power = 10.0 ** math.floor(math.log10(least))
    return next(m * power for m in (1, 2, 5, 10) if m * power >= least)


def sharpe_bins(sharpes: list[float]) -> list[dict]:
    """Histogram of finite Sharpes on round edges, empty bins kept. Bins are
    [start, end). `best` marks the one that holds the highest Sharpe."""
    if not sharpes:
        return []
    width = _round_width(max(sharpes) - min(sharpes))
    ks = [math.floor(round(s / width, 9)) for s in sharpes]  # rounded: 0.3 / 0.1 is 2.9999999999999996
    counts = Counter(ks)
    return [
        {"start": round(k * width, 10), "end": round((k + 1) * width, 10), "count": counts[k], "best": k == max(ks)}
        for k in range(min(ks), max(ks) + 1)
    ]


def fold_chart_rows(folds: list[dict]) -> list[dict]:
    """Long-format rows for an IS vs OOS Sharpe bar pair per fold. A
    missing or NaN Sharpe is left out of the chart, never drawn as 0."""
    rows = []
    for f in folds or []:
        for key, window in (("is_sharpe", "In-sample"), ("oos_sharpe", "Out-of-sample")):
            if not is_missing(f.get(key)):
                rows.append({"fold": f.get("fold"), "window": window, "sharpe": f[key]})
    return rows
