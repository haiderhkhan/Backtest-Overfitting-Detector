"""Read-only data layer: params parsing, per-tag counts, ledger, write refusal."""

import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd
import pytest

from dashboard import data
from dashboard.formatting import count_mismatch_note, hidden_tags_line
from engine.sweep import GRIDS, build_grid, sweep_tag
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


# --- live picker: which tags are complete ---

NO_VERSION_TAG = "psx_momentum_kse100_liquid_starter_2026-09-18"


@pytest.mark.parametrize("version", GRIDS)
def test_grid_version_comes_from_the_tag_the_sweep_writes(version):
    assert data.grid_version(sweep_tag("some_universe", "2026-10-03T081402Z", version), []) == version


def test_tag_without_a_version_is_v1_only_if_every_config_is():
    v1 = build_grid(GRIDS["v1"])
    assert data.grid_version(NO_VERSION_TAG, v1) == "v1"
    assert data.grid_version(NO_VERSION_TAG, v1[:5]) == "v1"  # half-done, still clearly v1
    assert data.grid_version(NO_VERSION_TAG, v1 + [{"i": 1}]) is None
    # v3 configs hold every v1 key plus more, so they must not pass as v1
    assert data.grid_version(NO_VERSION_TAG, build_grid(GRIDS["v3"])) is None
    assert data.grid_version("my_test", []) is None


def test_coverage_counts_configs_not_rows():
    tag = sweep_tag("u", "2026-10-03", "v4_value")
    logged = [{**c, "value_proxy": "long_horizon_reversal"} for c in build_grid(GRIDS["v4_value"])]
    full = {"found": 96, "expected": 96}
    assert data.grid_coverage(tag, logged) == full  # value_proxy is not a grid key, so it is ignored
    assert data.grid_coverage(tag, logged * 2 + [{"factor": "stray"}]) == full  # extras never hide a tag
    one_missing_one_twice = logged[:-1] + logged[:1]  # 96 rows, but one config never ran
    assert data.grid_coverage(tag, one_missing_one_twice) == {"found": 95, "expected": 96}
    assert data.grid_coverage("my_test", [{"i": 1}]) == {"found": 0, "expected": None}


def test_live_tags_newest_first_untagged_left_out_and_unreadable_params_not_counted(tmp_path):
    v1 = [json.dumps(c) for c in build_grid(GRIDS["v1"])]
    done, partial = sweep_tag("u", "a", "v1"), sweep_tag("u", "b", "v1")
    db = _db(tmp_path, [(done, p, 1.0) for p in v1] + [(partial, p, 1.0) for p in v1[1:]]
             + [(partial, "{broken", 1.0), ("mine", PLAIN, 1.0), (None, PLAIN, 1.0)])
    with closing(sqlite3.connect(db)) as c:
        c.execute("UPDATE trials SET created_at = '2026-11-01T00:00:00' WHERE tag = ?", (partial,))
        c.execute("UPDATE trials SET created_at = '2026-01-01T00:00:00' WHERE tag = 'mine'")
        c.commit()
    before = _sha(db)
    tags = data.live_tags(db)
    assert _sha(db) == before
    assert list(tags) == [partial, done, "mine"]
    assert tags[partial] == {"trials": 90, "different": 90, "newest": "2026-11-01T00:00:00",
                             "found": 89, "expected": 90}
    assert [data.is_complete(i) for i in tags.values()] == [False, True, False]
    assert hidden_tags_line({t: i for t, i in tags.items() if not data.is_complete(i)}) == (
        f"2 tags hidden: {partial} (89 of 90 configs logged); mine (expected count unknown)"
    )
    assert hidden_tags_line({}) is None


def test_live_tags_of_an_empty_db(tmp_path):
    empty = tmp_path / "empty.db"
    empty.touch()
    assert data.live_tags(empty) == {}
    assert data.log_totals(empty) == {"trials": 0, "different": 0}


def test_same_settings_saved_with_fewer_keys_count_once():
    """v1 saved 4 keys and v3 no factor; run_sweep ran them on the engine's defaults."""
    def texts(*versions):
        return [json.dumps({"factor": "momentum", **c} if v == "v5_combo" else c)
                for v in versions for c in build_grid(GRIDS[v])]

    assert data.count_different(texts("v1")) == 90  # filling in defaults never merges real differences
    assert data.count_different(texts("v5_combo")) == 256
    assert data.count_different(texts("v3", "v5_combo")) == 256  # v3 is the momentum half of v5
    # v1 and v2 share lookback x skip x holding {1, 4} x quantiles {3, 5}: 5*2*2*2 = 40 settings
    assert data.count_different(texts("v1", "v2")) == 90 + 320 - 40
    # momentum's defaults are not value's, and an unknown factor gets none
    assert data.count_different(['{"factor": "value"}', '{"factor": "momentum"}', "{}",
                                 '{"factor": "quality"}', '{"factor": ["odd"]}']) == 4


def test_repeated_params_are_found_whatever_the_key_order(tmp_path):
    swapped = json.dumps(dict(reversed(json.loads(PLAIN).items())))
    assert swapped != PLAIN
    db = _db(tmp_path, [("A", PLAIN, 1.0), ("A", swapped, 1.1), ("A", PROXY, 1.2),
                        ("A", "{broken", 1.0), ("A", "{torn", 1.0),  # unreadable, but not the same text
                        ("B", PLAIN, 1.0), (None, '{"i": 1}', 1.0)])
    before = _sha(db)
    tags = data.live_tags(db)
    assert (tags["A"]["trials"], tags["A"]["different"]) == (5, 4)
    assert (tags["B"]["trials"], tags["B"]["different"]) == (1, 1)
    # the whole log: B repeats A's params, and the untagged trial counts too
    assert data.log_totals(db) == {"trials": 7, "different": 5}
    assert _sha(db) == before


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
