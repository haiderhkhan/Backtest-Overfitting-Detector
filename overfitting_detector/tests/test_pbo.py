"""PBO on rigged strategy sets where we KNOW the answer's direction."""

import math

import numpy as np
import pandas as pd
import pytest

from overfitting_detector.pbo import align_to_common_start, compute_pbo


def _matrix(n_rows, n_strats, seed, signal_col=None, signal=0.0):
    rng = np.random.default_rng(seed)
    M = rng.normal(0.0, 0.02, (n_rows, n_strats))
    if signal_col is not None:
        M[:, signal_col] += signal
    idx = pd.date_range("2016-01-08", periods=n_rows, freq="W-FRI")
    return pd.DataFrame(M, index=idx, columns=[f"s{i}" for i in range(n_strats)])


def test_genuine_edge_gives_low_pbo():
    # one strategy has a real, large, persistent edge -> IS winner keeps
    # winning OOS -> PBO near 0
    M = _matrix(320, 10, seed=0, signal_col=3, signal=0.01)
    out = compute_pbo(M, num_partitions=8)
    assert out["pbo"] < 0.10
    assert out["num_combinations"] == math.comb(8, 4)
    assert len(out["lambdas"]) == len(out["omegas"]) == out["num_combinations"]


def test_pure_noise_gives_pbo_near_half():
    M = _matrix(320, 10, seed=1)
    out = compute_pbo(M, num_partitions=8)
    assert 0.3 < out["pbo"] < 0.7


def test_lambda_is_logit_of_omega():
    out = compute_pbo(_matrix(160, 6, seed=2), num_partitions=4)
    for lam, om in zip(out["lambdas"], out["omegas"]):
        assert lam == pytest.approx(math.log(om / (1 - om)))
        assert 0 < om < 1


def test_odd_partitions_rejected():
    with pytest.raises(ValueError):
        compute_pbo(_matrix(100, 5, seed=3), num_partitions=5)


def test_few_strategies_warns():
    out = compute_pbo(_matrix(160, 3, seed=4), num_partitions=4)
    assert any("strategies" in w for w in out["warnings"])


def _with_short_history(n_missing):
    # 100 weekly dates, 5 strategies; strategy s2 starts n_missing weeks late
    M = _matrix(100, 5, seed=5)
    M.iloc[:n_missing, 2] = np.nan
    return M


def test_aligned_matrix_has_no_drop_warning():
    out = compute_pbo(_with_short_history(0), num_partitions=4)
    assert out["warnings"] == []


def test_small_drop_warns_with_count_and_percent():
    out = compute_pbo(_with_short_history(5), num_partitions=4)
    assert any("5 of 100" in w and "5.0%" in w for w in out["warnings"])


def test_large_drop_raises():
    with pytest.raises(ValueError, match="20 of 100"):
        compute_pbo(_with_short_history(20), num_partitions=4)


def test_drop_exactly_at_threshold_warns_not_raises():
    # rule: raise only when drop fraction is strictly ABOVE max_drop_fraction
    out = compute_pbo(_with_short_history(10), num_partitions=4)
    assert any("10 of 100" in w and "10.0%" in w for w in out["warnings"])


def test_pbo_on_aligned_rows_unchanged():
    # known answer: same as running on the matrix with those 5 dates removed by hand
    M = _with_short_history(5)
    expected = compute_pbo(M.iloc[5:], num_partitions=4)
    got = compute_pbo(M, num_partitions=4)
    assert got["pbo"] == expected["pbo"]
    assert got["lambdas"] == expected["lambdas"]


def _staggered_starts():
    # 100 weekly dates, 3 strategies starting at rows 0, 7 and 12 (look-back warm-up)
    M = _matrix(100, 3, seed=6)
    M.iloc[:7, 1] = np.nan
    M.iloc[:12, 2] = np.nan
    return M


def test_align_common_start_is_latest_start():
    # W-FRI dates from 2016-01-08: row 12 is 2016-04-01, row 99 is 2017-12-01
    trimmed, info = align_to_common_start(_staggered_starts())
    assert info == {"common_start": "2016-04-01", "common_end": "2017-12-01",
                    "weeks_before": 100, "weeks_after": 88, "weeks_cut": 12}
    assert list(trimmed.columns) == ["s0", "s1", "s2"]  # no strategy removed
    assert not trimmed.isna().any().any()


def test_align_trims_early_end_too():
    # s0 stops 4 weeks early: last common row is 95 = 2017-11-03
    M = _staggered_starts()
    M.iloc[96:, 0] = np.nan
    _, info = align_to_common_start(M)
    assert info["common_end"] == "2017-11-03"
    assert info["weeks_after"] == 84
    assert info["weeks_cut"] == 16


def test_pbo_on_aligned_equals_hand_trimmed():
    M = _staggered_starts()
    trimmed, _ = align_to_common_start(M)
    got = compute_pbo(trimmed, num_partitions=4)
    expected = compute_pbo(M.iloc[12:], num_partitions=4)
    assert got["pbo"] == expected["pbo"]
    assert got["lambdas"] == expected["lambdas"]


def test_pbo_after_alignment_equals_old_dropna_path():
    # gaps only at the edges -> trimming the window keeps exactly the rows the
    # old silent dropna(how="any") kept, so PBO must match it
    M = _staggered_starts()
    M.iloc[96:, 0] = np.nan
    trimmed, _ = align_to_common_start(M)
    old = compute_pbo(M.dropna(how="any"), num_partitions=4)
    new = compute_pbo(trimmed, num_partitions=4)
    assert new["pbo"] == old["pbo"]
    assert new["lambdas"] == old["lambdas"]


def test_align_keeps_gaps_inside_window():
    # a hole INSIDE the window is not warm-up: it must survive the trim
    # so compute_pbo still reports it
    M = _staggered_starts()
    M.iloc[50:53, 0] = np.nan
    trimmed, info = align_to_common_start(M)
    assert info["weeks_cut"] == 12
    out = compute_pbo(trimmed, num_partitions=4)
    assert any("3 of 88" in w for w in out["warnings"])


def test_alignment_note_in_warnings():
    trimmed, info = align_to_common_start(_staggered_starts())
    out = compute_pbo(trimmed, num_partitions=4, alignment=info)
    assert any("2016-04-01 to 2017-12-01" in w and "cut 12 of 100" in w
               and "uses 88 weeks" in w for w in out["warnings"])


def test_align_rejects_empty_strategy_and_no_common_window():
    M = _staggered_starts()
    M["s2"] = np.nan
    with pytest.raises(ValueError, match="s2"):
        align_to_common_start(M)
    M = _staggered_starts()
    M.iloc[10:, 0] = np.nan  # s0 ends at row 9, s2 starts at row 12
    with pytest.raises(ValueError, match="no common window"):
        align_to_common_start(M)


# --- Equivalence: the numpy compute_pbo must match the old per-column loop ---
# The old implementation (git HEAD before the numpy rewrite), kept HERE ONLY as
# a reference. Delete it once the new version has earned trust.

from itertools import combinations  # noqa: E402

from overfitting_detector.metrics import sharpe_annualized  # noqa: E402
from overfitting_detector.pbo import MIN_ROWS_PER_CHUNK, MIN_STRATEGIES  # noqa: E402


def _reference_compute_pbo(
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
    if N < MIN_STRATEGIES:
        warnings.append(f"only {N} strategies (< {MIN_STRATEGIES}); PBO is coarse")
    rows_per_chunk = T // num_partitions
    if rows_per_chunk < MIN_ROWS_PER_CHUNK:
        warnings.append(
            f"{rows_per_chunk} rows per chunk (< {MIN_ROWS_PER_CHUNK}); "
            "per-chunk Sharpes are noisy"
        )

    # Equal-length contiguous chunks; drop the leftover tail rows.
    usable = rows_per_chunk * num_partitions
    chunks = np.array_split(M.iloc[:usable].to_numpy(), num_partitions)
    half = num_partitions // 2
    all_idx = set(range(num_partitions))

    lambdas: list[float] = []
    omegas: list[float] = []
    for is_idx in combinations(range(num_partitions), half):
        oos_idx = sorted(all_idx - set(is_idx))
        is_mat = np.vstack([chunks[i] for i in is_idx])
        oos_mat = np.vstack([chunks[i] for i in oos_idx])

        is_perf = np.array([sharpe_annualized(is_mat[:, j]) for j in range(N)])
        oos_perf = np.array([sharpe_annualized(oos_mat[:, j]) for j in range(N)])

        best = int(np.argmax(is_perf))
        # rank 1 = worst OOS, N = best OOS
        rank = int((oos_perf < oos_perf[best]).sum() + 1)
        omega = rank / (N + 1)
        lam = math.log(omega / (1 - omega))
        omegas.append(omega)
        lambdas.append(lam)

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


def _assert_same(m, **kw):
    new, ref = compute_pbo(m, **kw), _reference_compute_pbo(m, **kw)
    assert new["num_combinations"] == ref["num_combinations"]
    assert new["lambdas"] == ref["lambdas"] and new["omegas"] == ref["omegas"]  # same values, same order
    assert np.allclose(new["lambdas"], ref["lambdas"], rtol=0, atol=1e-12)
    assert new == ref  # pbo, num_strategies, num_partitions, warnings: everything
    return new


@pytest.mark.parametrize("rows,strats,parts,seed", [
    (60, 5, 4, 1), (200, 12, 8, 2), (130, 7, 6, 3),  # 130 rows: leftover tail rows dropped
    (100, 3, 10, 4),                                  # < 5 strategies and < 15 rows per chunk: warnings
    (320, 20, 12, 5), (330, 9, 16, 6),
])
def test_numpy_pbo_equals_reference_on_random_matrices(rows, strats, parts, seed):
    _assert_same(_matrix(rows, strats, seed, signal_col=0, signal=0.002), num_partitions=parts)


@pytest.mark.filterwarnings("ignore::RuntimeWarning")
def test_constant_columns_are_excluded_and_ties_still_match_reference():
    """Was an equivalence test; the S2 guard deliberately changes the constant
    columns (now excluded). Ties among real columns still match the reference."""
    m = _matrix(240, 8, 7)
    m["s3"] = m["s0"]          # exact duplicate -> tied Sharpes in every split
    m["s5"] = m["s1"]
    m["s6"] = 0.0              # constant zero
    m["s7"] = 0.001            # constant non-zero (old code: rounding-noise Sharpe ~1e16)
    new = compute_pbo(m, num_partitions=8)
    assert new["warnings"] == ["excluded 2 zero-variance strategies (s6, s7)"]
    ref = _reference_compute_pbo(m.drop(columns=["s6", "s7"]), num_partitions=8)
    assert {**new, "warnings": []} == ref


@pytest.mark.filterwarnings("ignore::RuntimeWarning")  # inf - inf inside the Sharpe maths
def test_numpy_pbo_equals_reference_with_dropped_dates_inf_and_alignment_note():
    m = _matrix(300, 6, 8)
    m.iloc[[10, 50, 90], 2] = np.nan   # 1% of dates dropped -> warning
    m.iloc[120, 4] = np.inf            # kept by dropna, same handling both ways
    info = {"common_start": "2016-01-08", "common_end": "2021-09-24", "weeks_cut": 0, "weeks_before": 300}
    out = _assert_same(m, num_partitions=8, alignment=info)
    assert out["warnings"][0].startswith("aligned to common window")
    assert any(w.startswith("dropped 3 of 300 dates") for w in out["warnings"])


# --- S2: zero-variance guard (parked item 17) ---

@pytest.mark.filterwarnings("ignore::RuntimeWarning")
def test_constant_column_among_five_is_excluded_and_never_wins():
    m = _matrix(200, 5, 11)
    m["flat"] = 0.001
    old = _reference_compute_pbo(m, num_partitions=8)
    # Old behaviour, for the record: the flat line had Sharpe ~1e16, won EVERY split
    # in-sample and ranked best out of sample, so every lambda was ln(6) and PBO was 0.
    assert old["lambdas"] == pytest.approx([math.log(6)] * 70) and old["pbo"] == 0.0
    new = compute_pbo(m, num_partitions=8)
    assert new["warnings"] == ["excluded 1 zero-variance strategies (flat)"]
    assert new["num_strategies"] == 5
    assert {**new, "warnings": []} == compute_pbo(m.drop(columns=["flat"]), num_partitions=8)


def test_all_zero_column_is_excluded_the_same_way():
    m = _matrix(200, 5, 12)
    m["never_trades"] = 0.0
    new = compute_pbo(m, num_partitions=8)
    assert new["warnings"] == ["excluded 1 zero-variance strategies (never_trades)"]
    assert {**new, "warnings": []} == compute_pbo(m.drop(columns=["never_trades"]), num_partitions=8)


def test_only_one_real_column_left_gives_unknown_not_a_number():
    from overfitting_detector import generate_health_report
    m = _matrix(100, 1, 13)
    m["flat_a"], m["flat_b"], m["flat_c"], m["flat_d"] = 0.0, 0.001, 0.002, -0.001
    out = compute_pbo(m, num_partitions=4)
    assert out["pbo"] is None and out["num_combinations"] == 0 and out["lambdas"] == []
    assert out["warnings"][0] == "excluded 4 zero-variance strategies (flat_a, flat_b, flat_c, ...)"
    dsr = {"dsr": 0.99, "raw_sharpe": 0.2, "expected_max_sr": 0.1, "sharpe_std_error": 0.05,
           "overfitting_gap": 0.1, "num_trials": 5, "periods_per_year": 52, "warnings": []}
    rep = generate_health_report(dsr, out, {"folds": None, "decay_ratio": 0.9, "num_folds": 6, "warnings": []})
    assert rep["metrics"]["pbo"]["grade"] == "unknown" and rep["metrics"]["pbo"]["diagnosis"] == "unknown"
    assert rep["overall"]["label"] != "PASS"
