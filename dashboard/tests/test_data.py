"""Read-only data layer: params parsing, per-tag counts, ledger, write refusal."""

import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd
import pytest

from dashboard import data
from dashboard.formatting import count_mismatch_note
from overfitting_detector.trial_log import _SCHEMA  # the real table layout

PROXY = '{"factor": "value", "lookback_weeks": 104, "value_proxy": "long_horizon_reversal"}'
PLAIN = '{"factor": "momentum", "lookback_weeks": 26}'


def _db(tmp_path, rows) -> Path:
    """rows = [(tag, params_text, sharpe), ...] written with plain sqlite3."""
    path = tmp_path / "trials.db"
    with closing(sqlite3.connect(path)) as c:
        c.executescript(_SCHEMA)
        c.executemany(
            "INSERT INTO trials VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(f"t{i}", "2026-10-03T00:00:00", '["momentum"]', params, "2016-01-01", "2026-09-18",
              "weekly", 0.0, sharpe, "annualized", 52, 0.1, 0.2, -0.3, 0.0, 3.0, 500, tag)
             for i, (tag, params, sharpe) in enumerate(rows)],
        )
        c.commit()
    return path


def _sha(path) -> str:
    return hashlib.sha1(Path(path).read_bytes()).hexdigest()


def test_parse_params_with_and_without_value_proxy():
    p, err = data.parse_params(PROXY)
    assert err is None and p["value_proxy"] == "long_horizon_reversal"
    assert data.proxy_badge(p) == "price-reversal proxy"
    p, err = data.parse_params(PLAIN)
    assert err is None and data.proxy_badge(p) == ""


@pytest.mark.parametrize("bad", ['{"factor": "value",', None, "[1, 2]", ""])
def test_malformed_params_do_not_crash(bad):
    p, err = data.parse_params(bad)
    assert p is None and err
    assert data.proxy_badge(p) == ""


def test_per_tag_counts(tmp_path):
    db = _db(tmp_path, [("A", PLAIN, 1.0)] * 3 + [("B", PLAIN, 1.0)] * 2 + [(None, PLAIN, 1.0)])
    assert data.trial_counts(db) == {None: 1, "A": 3, "B": 2}


def test_empty_db_gives_empty_counts_and_ledger(tmp_path):
    empty = tmp_path / "empty.db"
    sqlite3.connect(empty).close()  # a DB file with no tables
    assert data.trial_counts(empty) == {}
    assert data.load_ledger(empty, "A").empty


def test_ledger_filters_by_tag_sorts_by_sharpe_and_flags_proxy(tmp_path):
    db = _db(tmp_path, [("A", PLAIN, 0.5), ("A", PROXY, 1.2), ("A", "{broken", 0.9), ("B", PLAIN, 9.9)])
    df = data.load_ledger(db, "A")
    assert list(df["sharpe_ratio"]) == [1.2, 0.9, 0.5]  # tag B excluded, best first
    assert list(df["proxy"]) == ["price-reversal proxy", "", ""]
    assert df["params_error"].iloc[1].startswith("unreadable params JSON")
    assert pd.isna(df["params_error"].iloc[0])  # pandas stores "no error" as NaN


def test_read_only_connection_refuses_writes_and_leaves_file_unchanged(tmp_path):
    db = _db(tmp_path, [("A", PLAIN, 1.0)])
    before = _sha(db)
    with data.connect_ro(db) as conn:
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            conn.execute("DELETE FROM trials")
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            conn.execute("CREATE TABLE IF NOT EXISTS x (a)")
    assert _sha(db) == before and data.trial_counts(db) == {"A": 1}


def test_missing_db_raises_and_is_not_created(tmp_path):
    missing = tmp_path / "nope.db"
    with pytest.raises(FileNotFoundError):
        data.trial_counts(missing)
    assert not missing.exists()


@pytest.mark.skipif(not data.DEFAULT_DB.is_file(), reason="real data/psx_trials.db not on this machine")
def test_write_to_real_db_through_data_layer_fails():
    before_hash = _sha(data.DEFAULT_DB)
    before = data.trial_counts(data.DEFAULT_DB)
    with data.connect_ro(data.DEFAULT_DB) as conn:
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            conn.execute("DELETE FROM trials WHERE 1 = 0")
    assert data.trial_counts(data.DEFAULT_DB) == before
    assert _sha(data.DEFAULT_DB) == before_hash


def test_stale_fixture_708_against_256_row_ledger_triggers_mismatch_note(tmp_path):
    report = json.loads((Path(__file__).parent / "fixtures" / "v5_report.json").read_text(encoding="utf-8"))
    tag = report["tag"]
    db = _db(tmp_path, [(tag, PLAIN, 1.0)] * 256)
    raw_n = report["metrics"]["dsr"]["details"]["num_trials_raw"]
    assert raw_n == 708
    assert count_mismatch_note(raw_n, data.trial_counts(db)[tag]) == (
        "DSR trial count (708) and ledger count (256) disagree."
    )
