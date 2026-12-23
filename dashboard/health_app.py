"""Backtest Health panel for a REAL run. Reads only; never writes, never runs a sweep.

    streamlit run dashboard/health_app.py

Two sources, picked in the sidebar:
  Live        the report is built from the trial log for the picked tag
  Saved file  the report is read from a JSON file (default: the v5 fixture)
"Live" means live from the trial log: no prices are fetched. Either way the
DB is only ever opened read-only.
The old synthetic demo lives in dashboard/app.py; this file must never
import mock_engine.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dashboard import data  # noqa: E402
from dashboard.formatting import (  # noqa: E402
    FOOTER,
    LIVE_WARNINGS_NOTE,
    band_from_range,
    coverage_text,
    extra_trials_warning,
    hidden_tags_line,
    metric_title,
    slider_range,
    tag_mismatch_banner,
    total_tries_note,
)
from dashboard.health_panel import (  # noqa: E402
    render_dsr_tab,
    render_health_panel,
    render_ledger,
    render_overview_tab,
    render_pbo_tab,
    render_walk_forward_tab,
)
from overfitting_detector import report_for_tag  # noqa: E402

DEFAULT_REPORT = ROOT / "dashboard" / "tests" / "fixtures" / "v5_report_16.json"
LIVE, SAVED = "Live (from the trial log)", "Saved file"

st.set_page_config(page_title="Backtest Health", layout="wide")
st.title("Backtest Health")


@st.cache_data(show_spinner="Building the report from the trial log. This takes about 30 seconds.")
def _live_report(db_path: str, tag: str, n_trials: int, newest: str):
    """(report, time it was computed). n_trials and newest (created_at) are only
    cache keys: a new trial under the tag means a fresh report."""
    return report_for_tag(tag, db_path, read_only=True), datetime.now().strftime("%H:%M")


@st.cache_data(show_spinner=False)
def _ledger(db_path: str, tag: str, n_trials: int):
    """n_trials is part of the cache key: the cache refreshes when the tag gains trials."""
    return data.load_ledger(db_path, tag)


# --- sidebar: source, database, tag picker, refresh ---
live = st.sidebar.radio("Report source", [LIVE, SAVED], key="report_source") == LIVE
if not live:
    path = Path(st.sidebar.text_input("Report JSON file", str(DEFAULT_REPORT)))
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        st.info(f"No report file at {path}. Save a report from examples/real_psx_run.py there.")
        st.stop()
    except json.JSONDecodeError as e:
        st.error(f"{path.name} is not valid JSON: {e}")
        st.stop()

db = st.sidebar.text_input("Trial database (opened read-only)", str(data.DEFAULT_DB))
try:
    counts = data.trial_counts(db)
    tags = data.live_tags(db) if live else {}
    totals = data.log_totals(db) if live else None
except (FileNotFoundError, sqlite3.Error) as e:
    counts, tags = None, {}
    st.sidebar.error(f"Cannot read the trial database: {e}")

picked = None
if live:
    complete = {t: info for t, info in tags.items() if data.is_complete(info)}
    if complete:
        picked = st.sidebar.selectbox(
            "Tag (drives the whole report)", list(complete),
            key="live_tag",  # keeps the choice when a new trial or sweep changes the list
            format_func=lambda t: f"{t} ({complete[t]['trials']} trials)",
        )
    hidden = hidden_tags_line({t: info for t, info in tags.items() if t not in complete})
    if hidden:
        st.sidebar.caption(hidden)
elif counts:
    picked = st.sidebar.selectbox(
        "Ledger tag (changes the ledger only)", list(counts),
        index=list(counts).index(report.get("tag")) if report.get("tag") in counts else 0,  # the report's own tag
        format_func=lambda t: f"{t or '(no tag)'} ({counts[t]} trials)",
    )
if st.sidebar.button("Refresh"):  # must stay above the _live_report() call it clears
    _live_report.clear()
    _ledger.clear()

if live:
    if picked is None:
        st.info("No complete tag to report on. The sidebar says why; Saved file mode still works.")
        st.stop()
    try:
        report, computed_at = _live_report(db, picked, tags[picked]["trials"], tags[picked]["newest"])
    except (ValueError, OSError, sqlite3.Error) as e:  # pandas' DatabaseError is an OSError
        st.error(f"Could not build the live report: {e}")
        st.stop()
    st.caption(f"Report computed at {computed_at}")

tag = report.get("tag")
if tag:
    st.markdown(f"Tag: `{tag}`")  # in full: the picker and the strip below cut long tags off
# DB readable but tag absent -> 0, which correctly trips the mismatch note
ledger_count = counts.get(tag, 0) if counts is not None and tag else None

# --- sidebar: threshold sliders ---
st.sidebar.subheader("Cutoffs (labels only)")
st.sidebar.caption("Moving these never changes the report's grades. Cards show what your cutoffs would say.")
user_thresholds = {
    name: band_from_range(name, st.sidebar.slider(
        metric_title(name), 0.0, 1.0, slider_range(name, band), 0.01, key=f"cutoff_{name}"))
    for name, band in report["thresholds"].items()
}

# Live: the DSR-count-vs-ledger check in the panel always matches (both come from the
# same rows), so it protects nothing here. The extra-trials warning and the
# configs-logged line below do that job instead.
banner = extra_trials_warning(tags[picked]) if live else tag_mismatch_banner(tag, picked)
if banner:
    st.warning(banner, icon="⚠️")

render_health_panel(report, ledger_count, user_thresholds)
if live:  # notes only: nothing here feeds back into a grade
    notes = [f"{coverage_text(tags[picked])}.", total_tries_note(report["num_trials"], totals), LIVE_WARNINGS_NOTE]
    st.info("**About this live report**\n" + "\n".join(f"- {note}" for note in notes))

overview_tab, dsr_tab, pbo_tab, wf_tab, ledger_tab = st.tabs(
    ["Overview", "DSR", "PBO", "Walk-forward", "Trial ledger"]
)
with overview_tab:
    render_overview_tab(report, live=live)
with dsr_tab:
    render_dsr_tab(report)
with pbo_tab:
    render_pbo_tab(report)
with wf_tab:
    render_walk_forward_tab(report)
with ledger_tab:
    if counts is None:
        st.info("No trial database to show.")
    elif not counts:
        st.info("The trial database is empty. Log runs with overfitting_detector.log_trial(...) first.")
    else:
        render_ledger(_ledger(db, picked, counts[picked]), picked, counts)

st.divider()
st.caption(FOOTER)
