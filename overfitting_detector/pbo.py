"""Probability of Backtest Overfitting via CSCV.

Source: Bailey, Borwein, López de Prado, Zhu (2017), "The Probability of
Backtest Overfitting".

Plain-English idea: chop history into S equal chunks. Pick half the chunks
as "in-sample" (IS), the other half as "out-of-sample" (OOS). Find the
strategy that wins IS. Ask: how did that winner rank OOS? Repeat for
EVERY way of choosing the half. If the IS winner usually lands in the
bottom half OOS, your selection process is picking luck, not skill.

PBO = fraction of splits where the IS winner is below the OOS median.
"""

from __future__ import annotations

import math
from itertools import combinations

import numpy as np
import pandas as pd

from .metrics import PERIODS_PER_YEAR, has_zero_variance

MIN_STRATEGIES = 5
MIN_ROWS_PER_CHUNK = 15
_MAX_BATCH_FLOATS = 4_000_000  # ~32 MB per batch array in compute_pbo


def _stack(chunks: np.ndarray, combos: np.ndarray) -> np.ndarray:
    """B x N x rows: for each split, every strategy's returns from the chosen
    chunks, in time order (same rows, same order as np.vstack of those chunks)."""
    picked = chunks[combos]  # B x k x N x rows_per_chunk
    b, k, n, r = picked.shape
    return picked.transpose(0, 2, 1, 3).reshape(b, n, k * r)


def _sharpes(rows: np.ndarray) -> np.ndarray:
    """Annualized Sharpe of every series along the last axis.

    Same arithmetic as metrics.sharpe_annualized (pandas' two-pass mean and
    std, ddof=1, 0.0 when the spread is 0 or NaN), so results match the old
    one-column-at-a-time loop exactly, ties included.
    """
    n = rows.shape[-1]
    if n < 2:
        return np.zeros(rows.shape[:-1])
    mean = rows.sum(axis=-1) / n
    sd = np.sqrt(((mean[..., None] - rows) ** 2).sum(axis=-1) / (n - 1))
    with np.errstate(divide="ignore", invalid="ignore"):
        per_period = np.where((sd == 0) | np.isnan(sd), 0.0, mean / sd)
    return per_period * np.sqrt(PERIODS_PER_YEAR)


def align_to_common_start(matrix: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Keep only the window where EVERY strategy has started and not yet ended.

    Cuts look-back warm-up at the start and any early stop at the end; no
    strategy (column) is removed. A gap INSIDE the window is kept, so
    compute_pbo() still warns or raises on it.
    """
    starts = matrix.apply(pd.Series.first_valid_index)
    ends = matrix.apply(pd.Series.last_valid_index)
    empty = starts[starts.isna()].index.tolist()
    if empty:
        raise ValueError(f"strategies with no returns at all: {empty}")
    common_start, common_end = starts.max(), ends.min()
    if common_start > common_end:
        raise ValueError(
            f"no common window: latest start {common_start.date()} is after "
            f"earliest end {common_end.date()}"
        )
    trimmed = matrix[(matrix.index >= common_start) & (matrix.index <= common_end)]
    return trimmed, {
        "common_start": common_start.date().isoformat(),
        "common_end": common_end.date().isoformat(),
        "weeks_before": len(matrix),
        "weeks_after": len(trimmed),
        "weeks_cut": len(matrix) - len(trimmed),
    }


def compute_pbo(
    strategy_returns_matrix: pd.DataFrame,
    num_partitions: int = 16,
    max_drop_fraction: float = 0.10,
    alignment: dict | None = None,
) -> dict:
    """CSCV probability of backtest overfitting.

    strategy_returns_matrix: T periods (rows) x N strategies (columns).
                             Usually one tagged group from the trial log.
    num_partitions:          S, must be even. 16 -> C(16, 8) = 12870 splits.
    max_drop_fraction:       dates where any strategy is NaN are dropped.
                             Any drop warns; a drop fraction strictly above
                             this raises ValueError.
    alignment:               info dict from align_to_common_start(); if given,
                             it is noted first in warnings.

    Returns pbo, the per-split logits (lambdas) and relative ranks (omegas)
    for plotting, num_combinations, and warnings.
    """
    if num_partitions < 2 or num_partitions % 2:
        raise ValueError("num_partitions must be an even integer >= 2")
    rows_before = len(strategy_returns_matrix)
    M = strategy_returns_matrix.dropna(how="any")
    T, N = M.shape
    dropped = rows_before - T
    drop_fraction = dropped / rows_before if rows_before else 0.0
    if drop_fraction > max_drop_fraction:
        raise ValueError(
            f"{dropped} of {rows_before} dates ({drop_fraction:.1%}) have a missing "
            f"return in some strategy, above max_drop_fraction={max_drop_fraction:.1%}; "
            "a trial likely has a shorter history than the rest"
        )
    if N < 2:
        raise ValueError("need at least 2 strategies to compare")
    if T < num_partitions:
        raise ValueError(f"only {T} rows for {num_partitions} partitions")

    warnings: list[str] = []
    if alignment:
        warnings.append(
            f"aligned to common window {alignment['common_start']} to "
            f"{alignment['common_end']}: cut {alignment['weeks_cut']} of "
            f"{alignment['weeks_before']} weeks (look-back warm-up / early end); "
            f"PBO uses {T} weeks"
        )
    if dropped:
        warnings.append(
            f"dropped {dropped} of {rows_before} dates ({drop_fraction:.1%}) "
            "where some strategy had no return; PBO ran on the rest"
        )
    # A flat line has no real Sharpe (rounding can make it ~1e16 and "win"
    # every split), so it is left out of the comparison, loudly.
    flat = [c for c in M.columns if has_zero_variance(M[c])]
    if flat:
        names = ", ".join(map(str, flat[:3])) + (", ..." if len(flat) > 3 else "")
        warnings.append(f"excluded {len(flat)} zero-variance strategies ({names})")
        M = M.drop(columns=flat)
        N = M.shape[1]
        if N < 2:  # nothing left to compare: pbo None -> graded "unknown" by the report
            return {"pbo": None, "lambdas": [], "omegas": [], "num_combinations": 0,
                    "num_strategies": N, "num_partitions": num_partitions, "warnings": warnings}
    if N < MIN_STRATEGIES:
        warnings.append(f"only {N} strategies (< {MIN_STRATEGIES}); PBO is coarse")
    rows_per_chunk = T // num_partitions
    if rows_per_chunk < MIN_ROWS_PER_CHUNK:
        warnings.append(
            f"{rows_per_chunk} rows per chunk (< {MIN_ROWS_PER_CHUNK}); "
            "per-chunk Sharpes are noisy"
        )

    # Equal-length contiguous chunks; drop the leftover tail rows.
    # Shape S x N x rows, so each strategy's returns sit on the last axis.
    usable = rows_per_chunk * num_partitions
    chunks = M.iloc[:usable].to_numpy(dtype=float).reshape(num_partitions, rows_per_chunk, N).transpose(0, 2, 1)
    half = num_partitions // 2
    all_idx = set(range(num_partitions))
    is_combos = np.array(list(combinations(range(num_partitions), half)), dtype=int)
    oos_combos = np.array([sorted(all_idx - set(c)) for c in is_combos.tolist()], dtype=int)
    # Many splits at once, but cap each batch at ~32 MB per array.
    batch = max(1, _MAX_BATCH_FLOATS // (N * half * rows_per_chunk))

    lambdas: list[float] = []
    omegas: list[float] = []
    for start in range(0, len(is_combos), batch):
        is_perf = _sharpes(_stack(chunks, is_combos[start:start + batch]))
        oos_perf = _sharpes(_stack(chunks, oos_combos[start:start + batch]))

        best = is_perf.argmax(axis=1)  # first max wins ties, like np.argmax before
        # rank 1 = worst OOS, N = best OOS
        ranks = (oos_perf < oos_perf[np.arange(len(best)), best][:, None]).sum(axis=1) + 1
        for rank in ranks.tolist():
            omega = rank / (N + 1)
            omegas.append(omega)
            lambdas.append(math.log(omega / (1 - omega)))

    num_combos = len(lambdas)
    pbo = sum(1 for lam in lambdas if lam < 0) / num_combos
    return {
        "pbo": float(pbo),
        "lambdas": lambdas,
        "omegas": omegas,
        "num_combinations": num_combos,
        "num_strategies": N,
        "num_partitions": num_partitions,
        "warnings": warnings,
    }
