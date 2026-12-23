"""report_for_tag: same numbers as the library calls, and no crash or fake number when a check cannot run."""

import json
import sqlite3
from contextlib import closing

import numpy as np
import pandas as pd
import pytest

import overfitting_detector as od
from overfitting_detector import pipeline
from overfitting_detector.pipeline import report_for_tag

TAG = "sweep"


def _weekly(n=420, seed=0, mean=0.002, start="2016-01-01"):
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, periods=n, freq="W-FRI")
    return pd.Series(rng.normal(mean, 0.02, n), index=idx)


def _log(db, series, tag=TAG):
    return [
        od.log_trial({"factors": ["m"], "params": {"i": i}, "tag": tag}, s, db_path=db)
        for i, s in enumerate(series)
    ]


@pytest.fixture
def db(tmp_path):
    return tmp_path / "trials.db"


@pytest.mark.parametrize("read_only", [False, True])
def test_matches_calling_the_library_directly(db, read_only):
    # Uneven starts, so PBO's trimmed window differs from the full matrix DSR uses.
    # Trial 3 has by far the highest mean: the known winner.
    series = [_weekly(seed=i, mean=0.008 if i == 3 else 0.001).iloc[8 * i:] for i in range(6)]
    ids = _log(db, series)
    _log(db, [_weekly(seed=99, mean=0.015)], tag="other")  # a better trial under another tag

    winner = od.get_trial_returns(ids[3], db)
    matrix = od.get_returns_matrix(ids, db)
    trimmed, alignment = od.align_to_common_start(matrix)
    expected = od.generate_health_report(
        od.deflated_sharpe_ratio(winner, **od.get_dsr_inputs(TAG, db), trial_returns_matrix=matrix),
        od.compute_pbo(trimmed, num_partitions=16, alignment=alignment),
        od.walk_forward_validate(winner, "3Y", "6M", "6M"),
    )

    report = report_for_tag(TAG, db, read_only=read_only)
    extras = {k: report.pop(k) for k in ("tag", "num_trials", "winner_params", "winner_sharpe_annualized")}
    assert report == expected
    assert extras["tag"] == TAG and extras["num_trials"] == 6 and extras["winner_params"] == {"i": 3}
    assert extras["winner_sharpe_annualized"] == pytest.approx(
        report["metrics"]["dsr"]["details"]["raw_sharpe_annualized"]
    )
    assert report["metrics"]["pbo"]["value"] is not None  # a real PBO run, not the fallback


def _with_holes(n_missing):
    s = _weekly(seed=1)
    return s.drop(s.index[100:100 + n_missing])


@pytest.mark.parametrize(
    "series, reason",
    [
        ([_weekly()], "need at least 2 strategies"),
        ([_weekly(200), _weekly(200, seed=1, start="2021-01-01")], "no common window"),
        ([_weekly(), _with_holes(60)], "have a missing return"),
        ([_weekly(10), _weekly(10, seed=1)], "only 10 rows for 16 partitions"),
    ],
    ids=["one_trial", "no_common_window", "too_many_missing_weeks", "too_few_rows"],
)
def test_pbo_that_cannot_run_is_unknown_with_the_reason(db, series, reason):
    _log(db, series)
    report = report_for_tag(TAG, db, read_only=True)
    pbo = report["metrics"]["pbo"]
    assert pbo["value"] is None and pbo["grade"] == "unknown"
    assert len(pbo["warnings"]) == 1 and reason in pbo["warnings"][0]
    assert report["metrics"]["dsr"]["value"] is not None  # the other checks still ran
    assert report["overall"]["label"] != "PASS"
    json.dumps(report, allow_nan=False)


@pytest.mark.parametrize("tag", [None, ""])
def test_missing_tag_is_rejected_not_read_as_every_trial(db, tag):
    _log(db, [_weekly(seed=i) for i in range(3)])
    with pytest.raises(ValueError, match="tag"):
        report_for_tag(tag, db)


def test_empty_db_and_unknown_tag_say_so(db):
    db.touch()
    with pytest.raises(ValueError, match="no trials logged"):
        report_for_tag(TAG, db, read_only=True)
    _log(db, [_weekly()])
    with pytest.raises(ValueError, match="no trials logged"):
        report_for_tag("typo", db, read_only=True)


def test_dsr_that_cannot_run_raises_a_clear_message(db):
    _log(db, [_weekly(2)])
    with pytest.raises(ValueError, match="'sweep'.*at least 3 return observations"):
        report_for_tag(TAG, db, read_only=True)


def test_trial_without_returns_raises_a_clear_message(db):
    ids = _log(db, [_weekly(), _weekly(seed=1)])
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("DELETE FROM trial_returns WHERE trial_id = ?", (ids[0],))
        conn.commit()
    with pytest.raises(ValueError, match="'sweep'.*no returns logged"):
        report_for_tag(TAG, db, read_only=True)


def test_trials_added_while_reading_stop_the_report(db, monkeypatch):
    _log(db, [_weekly(seed=i) for i in range(3)])
    real = pipeline.get_dsr_inputs

    def late_trial(*args, **kwargs):
        _log(db, [_weekly(seed=9)])  # a sweep logs one more between the two reads
        return real(*args, **kwargs)

    monkeypatch.setattr(pipeline, "get_dsr_inputs", late_trial)
    with pytest.raises(ValueError, match="changed while"):
        report_for_tag(TAG, db, read_only=True)
