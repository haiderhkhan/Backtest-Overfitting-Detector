"""Backtest Health panel for a REAL run. Reads only; never writes, never runs a sweep.

    streamlit run dashboard/health_app.py

The report comes from a saved JSON file (default: the v5 fixture); live
report computation is a separate decision. The trial ledger is read live
from the DB through dashboard.data, which opens SQLite read-only.
The old synthetic demo lives in dashboard/app.py; this file must never
import mock_engine.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dashboard import data  # noqa: E402
from dashboard.formatting import (  # noqa: E402
    FOOTER,
    band_from_range,
    metric_title,
    slider_range,
    tag_mismatch_banner,
)
from dashboard.health_panel import (  # noqa: E402
    render_dsr_tab,
    render_health_panel,
    render_ledger,
    render_overview_tab,
    render_pbo_tab,
    render_walk_forward_tab,
)

DEFAULT_REPORT = ROOT / "dashboard" / "tests" / "fixtures" / "v5_report_16.json"

st.set_page_config(page_title="Backtest Health", layout="wide")
st.title("Backtest Health")

path = Path(st.sidebar.text_input("Report JSON file", str(DEFAULT_REPORT)))
try:
    report = json.loads(path.read_text(encoding="utf-8"))
except FileNotFoundError:
    st.info(f"No report file at {path}. Save a report from examples/real_psx_run.py there.")
    st.stop()
except json.JSONDecodeError as e:
    st.error(f"{path.name} is not valid JSON: {e}")
    st.stop()


@st.cache_data(show_spinner=False)
def _ledger(db_path: str, tag: str, n_trials: int):
    """n_trials is part of the cache key: the cache refreshes when the tag gains trials."""
    return data.load_ledger(db_path, tag)


db = st.sidebar.text_input("Trial database (opened read-only)", str(data.DEFAULT_DB))
try:
    counts = data.trial_counts(db)
except (FileNotFoundError, sqlite3.Error) as e:
    counts = None
    st.sidebar.error(f"Cannot read the trial database: {e}")

tag = report.get("tag")
# DB readable but tag absent -> 0, which correctly trips the mismatch note
ledger_count = counts.get(tag, 0) if counts is not None and tag else None

# --- sidebar: ledger tag picker, refresh, threshold sliders ---
picked = None
if counts:
    tags = list(counts)
    picked = st.sidebar.selectbox(
        "Ledger tag (changes the ledger only)", tags,
        index=tags.index(tag) if tag in counts else 0,  # default: the report's own tag
        format_func=lambda t: f"{t or '(no tag)'} ({counts[t]} trials)",
    )
if st.sidebar.button("Refresh ledger"):
    _ledger.clear()  # cached DB reads only; the report file is re-read every run anyway

st.sidebar.subheader("Cutoffs (labels only)")
st.sidebar.caption("Moving these never changes the report's grades. Cards show what your cutoffs would say.")
user_thresholds = {
    name: band_from_range(name, st.sidebar.slider(
        metric_title(name), 0.0, 1.0, slider_range(name, band), 0.01, key=f"cutoff_{name}"))
    for name, band in report["thresholds"].items()
}

banner = tag_mismatch_banner(tag, picked)
if banner:
    st.warning(banner, icon="⚠️")

render_health_panel(report, ledger_count, user_thresholds)

overview_tab, dsr_tab, pbo_tab, wf_tab, ledger_tab = st.tabs(
    ["Overview", "DSR", "PBO", "Walk-forward", "Trial ledger"]
)
with overview_tab:
    render_overview_tab(report)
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
