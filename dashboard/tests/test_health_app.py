"""The app itself, run headless with Streamlit's AppTest on temporary databases."""

import re
import sqlite3
from contextlib import closing
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

import overfitting_detector as od
from dashboard import data

APP = str(Path(__file__).resolve().parents[1] / "health_app.py")
TINY = [{"lookback_weeks": n} for n in (4, 8, 13)]  # a 3-config grid keeps PBO fast
OLD, NEW, HALF = (f"psx_momentum_tiny_u_2026-0{m}-01" for m in (1, 2, 3))


def _sweep(db, tag, configs, created_at):
    for i, params in enumerate(configs):
        r = pd.Series(np.random.default_rng(i).normal(0.002, 0.02, 420),
                      index=pd.date_range("2016-01-01", periods=420, freq="W-FRI"))
        od.log_trial({"factors": ["momentum"], "params": params, "tag": tag}, r, db_path=db)
    with closing(sqlite3.connect(db)) as c:  # log_trial stamps "now"; pin it so the order is known
        c.execute("UPDATE trials SET created_at = ? WHERE tag IS ?", (created_at, tag))
        c.commit()


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "trials.db"
    _sweep(path, OLD, TINY, "2026-01-01T00:00:00")
    _sweep(path, NEW, TINY, "2026-02-01T00:00:00")
    _sweep(path, HALF, TINY[:2], "2026-03-01T00:00:00")
    _sweep(path, None, TINY[:1], "2026-04-01T00:00:00")
    monkeypatch.setattr(data, "DEFAULT_DB", path)
    monkeypatch.setattr(data, "GRIDS", {"v1": data.GRIDS["v1"], "tiny": TINY})
    return path


@pytest.fixture
def built(monkeypatch):
    """Tags whose report was really computed, in order (cache hits do not count)."""
    tags, real = [], od.report_for_tag

    def counting(tag, *args, **kwargs):
        tags.append(tag)
        return real(tag, *args, **kwargs)

    monkeypatch.setattr(od, "report_for_tag", counting)
    return tags


def _run(at):
    at.run()
    assert not at.exception, at.exception
    return at


def _strip(at):
    return {m.label: m.value for m in at.metric}


def test_live_is_the_default_and_the_picker_drives_the_whole_report(db, built):
    before = db.read_bytes()
    at = _run(AppTest.from_file(APP, default_timeout=60))
    picker = at.sidebar.selectbox(key="live_tag")
    assert picker.options == [f"{NEW} (3 trials)", f"{OLD} (3 trials)"]  # complete only, newest first
    assert f"1 tag hidden: {HALF} (2 of 3 configs logged)" in [c.value for c in at.sidebar.caption]
    assert _strip(at)["Tag"] == NEW and built == [NEW]
    assert any(re.fullmatch(r"Report computed at \d\d:\d\d", c.value) for c in at.caption)

    picker.set_value(OLD)
    _run(at)
    assert _strip(at)["Tag"] == OLD and built == [NEW, OLD]
    assert f"Tag: `{OLD}`" in [m.value for m in at.markdown]  # in full: the picker and the strip cut it off
    assert any(OLD in s.value for s in at.subheader)  # the ledger tab followed too
    assert not any("You are viewing tag" in w.value for w in at.warning)
    assert db.read_bytes() == before


def test_report_is_cached_until_a_trial_is_added_or_refresh_is_clicked(db, built):
    at = _run(AppTest.from_file(APP, default_timeout=60))
    _run(at)
    assert built == [NEW]  # plain rerun: from the cache
    od.log_trial({"factors": ["momentum"], "params": {"lookback_weeks": 99}, "tag": NEW},
                 od.get_trial_returns(od.get_all_trials(OLD, db)["trial_id"].iloc[0], db), db_path=db)
    _run(at)
    assert built == [NEW, NEW] and _strip(at)["Trials counted in DSR (raw N)"] == "4"
    next(b for b in at.sidebar.button if b.label == "Refresh").click()
    _run(at)
    assert built == [NEW] * 3


def test_picked_tag_survives_a_newer_sweep(db, built):
    at = _run(AppTest.from_file(APP, default_timeout=60))
    at.sidebar.selectbox(key="live_tag").set_value(OLD)
    _run(at)
    _sweep(db, "psx_momentum_tiny_u_2026-05-01", TINY, "2026-05-01T00:00:00")
    _run(at)
    assert _strip(at)["Tag"] == OLD


def test_live_notes_are_visible_and_extra_trials_are_warned_about(db):
    at = _run(AppTest.from_file(APP, default_timeout=60))
    notes = "\n".join(i.value for i in at.info)
    assert "3 of 3 configs logged" in notes
    assert "DSR counts 3 trials in this tag. The log holds 9 trials in total (3 different" in notes
    assert "not available in live mode" in notes
    assert not any("extra trials" in w.value for w in at.warning)

    _sweep(db, NEW, [TINY[0], {"lookback_weeks": 99}], "2026-02-02T00:00:00")
    _run(at)
    assert _strip(at)["Tag"] == NEW  # still complete, so still on show
    extra = [w.value for w in at.warning if "extra trials" in w.value]
    assert len(extra) == 1 and "1 repeats params" in extra[0] and "1 outside its grid" in extra[0]


def test_overview_never_gives_an_all_clear_in_live_mode():
    def page(live):
        from dashboard.health_panel import render_overview_tab
        render_overview_tab({"metrics": {}}, live=live)

    at = _run(AppTest.from_function(page, kwargs={"live": True}))
    assert not at.success and any("not available in live mode" in i.value for i in at.info)
    at = _run(AppTest.from_function(page, kwargs={"live": False}))
    assert [s.value for s in at.success] == ["No warnings in this report."]


def test_saved_file_mode_still_works_and_computes_nothing(db, built):
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["report_source"] = "Saved file"
    _run(at)
    v5 = "psx_momentum_v5_combo_kse100_liquid_starter_2026-10-03"
    assert _strip(at)["Tag"] == v5
    next(s for s in at.sidebar.selectbox if s.label.startswith("Ledger tag")).set_value(OLD)
    _run(at)
    assert _strip(at)["Tag"] == v5  # this picker moves the ledger, never the report
    assert any("You are viewing tag" in w.value for w in at.warning)  # the banner lives here only
    assert built == []


def test_live_problems_are_shown_not_raised(db, monkeypatch, tmp_path):
    def broken(*args, **kwargs):
        raise ValueError("DSR has nothing to work with")

    monkeypatch.setattr(od, "report_for_tag", broken)
    at = _run(AppTest.from_file(APP, default_timeout=60))
    assert any("DSR has nothing to work with" in e.value for e in at.error)

    monkeypatch.setattr(data, "GRIDS", {"v1": data.GRIDS["v1"]})  # nothing matches: every tag unknown
    at = _run(AppTest.from_file(APP, default_timeout=60))
    assert any("No complete tag" in i.value for i in at.info)
    assert any(c.value.startswith("3 tags hidden") for c in at.sidebar.caption)

    missing = tmp_path / "nope.db"
    monkeypatch.setattr(data, "DEFAULT_DB", missing)
    at = _run(AppTest.from_file(APP, default_timeout=60))
    assert any("Cannot read the trial database" in e.value for e in at.sidebar.error)
    assert not missing.exists()
