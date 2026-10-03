"""Backtest Health panel for a REAL run. Reads only; never writes, never runs a sweep.

    streamlit run dashboard/health_app.py

Stage 2: the report comes from a saved JSON file (default: the v5 fixture).
Stage 3 replaces this with live, read-only library calls per tag.
The old synthetic demo lives in dashboard/app.py; this file must never
import mock_engine.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dashboard.health_panel import render_health_panel  # noqa: E402

DEFAULT_REPORT = ROOT / "dashboard" / "tests" / "fixtures" / "v5_report.json"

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

render_health_panel(report)  # ledger_count arrives with the data layer in Stage 3
