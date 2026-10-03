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
