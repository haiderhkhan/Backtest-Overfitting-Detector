"""From one tag in the trial log to its Backtest Health Report.

The one shared path, so the scripts in examples/ and the dashboard cannot
drift apart. No statistics live here: it only calls the library functions
in the agreed order.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .deflated_sharpe import deflated_sharpe_ratio
from .pbo import align_to_common_start, compute_pbo
from .report import generate_health_report
from .trial_log import get_all_trials, get_dsr_inputs, get_returns_matrix, get_trial_returns
from .walk_forward import walk_forward_validate


def _pbo_or_reason(matrix: pd.DataFrame) -> dict:
    """PBO on the weeks every trial shares. If it cannot run (too few trials,
    weeks or overlap), pbo is None with the reason in warnings, which the
    report grades "unknown": no crash and no made-up number."""
    try:
        # cut warm-up / early end so every trial has a return
        aligned, alignment = align_to_common_start(matrix)
        return compute_pbo(aligned, alignment=alignment)  # library default partitions (16)
    except ValueError as e:
        return {"pbo": None, "lambdas": [], "num_combinations": 0,
                "num_strategies": matrix.shape[1], "warnings": [f"PBO could not run: {e}"]}


def report_for_tag(tag: str, db_path: str | Path, read_only: bool = False) -> dict:
    """Health report for every trial under one tag; the winner is the trial
    with the highest logged Sharpe.

    Returns the generate_health_report() dict plus tag, num_trials,
    winner_params and winner_sharpe_annualized.
    read_only=True never creates or changes the database file.

    Raises ValueError, with a message fit to show a user, if there is no tag,
    no trial under it, or DSR / walk-forward cannot run. A PBO that cannot
    run does not raise; it is reported as "unknown".
    """
    if not tag:  # None would make get_all_trials() return EVERY trial in the log
        raise ValueError("no tag given: a report covers one tag, never the whole log")
    trials = get_all_trials(tag, db_path, read_only=read_only)
    if trials.empty:
        raise ValueError(f"no trials logged under tag {tag!r}")
    winner = trials.sort_values("sharpe_ratio").iloc[-1]

    try:
        returns = get_trial_returns(winner["trial_id"], db_path, read_only=read_only)
        matrix = get_returns_matrix(trials["trial_id"].tolist(), db_path, read_only=read_only)
        dsr_inputs = get_dsr_inputs(tag, db_path, read_only=read_only)
        if dsr_inputs["num_trials"] != len(trials):
            raise ValueError("the trial log changed while it was being read; try again")
        # DSR keeps the full matrix and the full trial count; only PBO gets the trimmed one
        dsr = deflated_sharpe_ratio(returns, **dsr_inputs, trial_returns_matrix=matrix)
        walk_forward = walk_forward_validate(returns, train_window="3Y", test_window="6M", step="6M")
    except (KeyError, ValueError) as e:
        raise ValueError(f"cannot build a report for tag {tag!r}: {e.args[0]}") from e

    return {
        **generate_health_report(dsr, _pbo_or_reason(matrix), walk_forward),
        "tag": tag,
        "num_trials": len(trials),
        "winner_params": winner["params"],
        "winner_sharpe_annualized": float(winner["sharpe_ratio"]),
    }
