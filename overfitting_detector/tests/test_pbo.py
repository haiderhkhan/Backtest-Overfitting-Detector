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


# --- Hand-calculated PBO (replaces the old reference loop; queue S6, 2026-10-06) ---

def test_pbo_by_hand_on_a_two_by_two_matrix():
    """2 strategies, 4 weeks, 2 partitions -> 2 splits; every number checkable by hand.

    chunk 0 (weeks 1-2): A = [0.02, 0.04] -> Sharpe +2.12 | B = [0.00, 0.02] -> +0.71
    chunk 1 (weeks 3-4): A = [-0.02, 0.00] -> Sharpe -0.71 | B = [0.00, 0.02] -> +0.71
    split 1: in-sample chunk 0 -> A wins; out of sample (chunk 1) A is worst:
             rank 1 of 2 -> omega = 1/3 -> lambda = ln((1/3)/(2/3)) = ln(1/2) < 0
    split 2: in-sample chunk 1 -> B wins; out of sample (chunk 0) B is worst:
             rank 1 of 2 -> omega = 1/3 -> lambda = ln(1/2) < 0
    Both in-sample winners land in the bottom half -> PBO = 2 / 2 = 1.0.
    """
    m = pd.DataFrame({"A": [0.02, 0.04, -0.02, 0.00], "B": [0.00, 0.02, 0.00, 0.02]},
                     index=pd.date_range("2016-01-08", periods=4, freq="W-FRI"))
    out = compute_pbo(m, num_partitions=2)
    assert out["num_combinations"] == 2 and out["num_strategies"] == 2
    assert out["omegas"] == pytest.approx([1 / 3, 1 / 3])
    assert out["lambdas"] == pytest.approx([math.log(0.5), math.log(0.5)])
    assert out["pbo"] == 1.0
    assert out["warnings"] == ["only 2 strategies (< 5); PBO is coarse",
                               "2 rows per chunk (< 15); per-chunk Sharpes are noisy"]


@pytest.mark.filterwarnings("ignore::RuntimeWarning")  # inf - inf inside the Sharpe maths
def test_dropped_dates_inf_and_alignment_note_are_all_reported():
    m = _matrix(300, 6, 8)
    m.iloc[[10, 50, 90], 2] = np.nan   # 1% of dates dropped -> warning
    m.iloc[120, 4] = np.inf            # kept by dropna; does not crash
    info = {"common_start": "2016-01-08", "common_end": "2021-09-24", "weeks_cut": 0, "weeks_before": 300}
    out = compute_pbo(m, num_partitions=8, alignment=info)
    assert out["warnings"][0].startswith("aligned to common window")
    assert any(w.startswith("dropped 3 of 300 dates") for w in out["warnings"])
    assert out["num_combinations"] == 70 and len(out["lambdas"]) == 70


@pytest.mark.filterwarnings("ignore::RuntimeWarning")
def test_constant_columns_are_excluded_and_ties_still_work():
    m = _matrix(240, 8, 7)
    m["s3"] = m["s0"]          # exact duplicate -> tied Sharpes in every split
    m["s5"] = m["s1"]
    m["s6"] = 0.0              # constant zero
    m["s7"] = 0.001            # constant non-zero (old code: rounding-noise Sharpe ~1e16)
    new = compute_pbo(m, num_partitions=8)
    assert new["warnings"] == ["excluded 2 zero-variance strategies (s6, s7)"]
    assert {**new, "warnings": []} == compute_pbo(m.drop(columns=["s6", "s7"]), num_partitions=8)


# --- S2: zero-variance guard (parked item 17) ---

@pytest.mark.filterwarnings("ignore::RuntimeWarning")
def test_constant_column_among_five_is_excluded_and_never_wins():
    m = _matrix(200, 5, 11)
    m["flat"] = 0.001
    # Before the guard the flat line won EVERY split (all lambdas ln 6, PBO 0); see queue_log S2.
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
