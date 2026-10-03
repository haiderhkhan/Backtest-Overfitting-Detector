"""Pure chart-data builders for the dashboard tabs. No Streamlit, no plotting.

Each function turns report values into plain rows a chart can draw.
Nothing is re-graded and units are never converted here.
"""

from __future__ import annotations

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
