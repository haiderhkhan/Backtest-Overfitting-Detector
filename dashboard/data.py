"""Read-only access to the trial log for the dashboard. No Streamlit here.

The library's trial_log._connect() opens read-WRITE and runs CREATE TABLE,
so the dashboard does NOT use it. Every query here goes through
connect_ro(): SQLite URI mode=ro, which makes any write raise. Caching
lives in health_app.py (st.cache_data keyed on (db, tag, trial count)).
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "psx_trials.db"
PROXY_BADGE = "price-reversal proxy"

_LEDGER_SQL = """
SELECT trial_id, created_at, params, sharpe_ratio, sharpe_basis, annualized_return,
       volatility, max_drawdown, num_observations, start_date, end_date
FROM trials WHERE tag = ? ORDER BY sharpe_ratio DESC
"""


def connect_ro(db_path: str | Path):
    """Open the DB read-only. Missing file -> FileNotFoundError (mode=ro
    never creates one). Use as `with connect_ro(p) as conn:`."""
    p = Path(db_path).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"no trial database at {p}")
    return closing(sqlite3.connect(f"{p.as_uri()}?mode=ro", uri=True))


def _has_trials(conn) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='trials'").fetchone() is not None


def trial_counts(db_path: str | Path) -> dict:
    """{tag: number of trials}. Empty dict for an empty DB. Untagged trials
    appear under None."""
    with connect_ro(db_path) as conn:
        if not _has_trials(conn):
            return {}
        return dict(conn.execute("SELECT tag, COUNT(*) FROM trials GROUP BY tag ORDER BY tag"))


def parse_params(text) -> tuple[dict | None, str | None]:
    """(params dict, None) or (None, reason). Malformed JSON never raises."""
    try:
        p = json.loads(text)
    except (TypeError, ValueError) as e:
        return None, f"unreadable params JSON: {e}"
    if not isinstance(p, dict):
        return None, "params JSON is not an object"
    return p, None


def proxy_badge(params: dict | None) -> str:
    """value_proxy lives only inside params; surface it so the caveat is never hidden."""
    return PROXY_BADGE if params and params.get("value_proxy") else ""


def load_ledger(db_path: str | Path, tag: str) -> pd.DataFrame:
    """Every trial for one tag, best Sharpe first, with a `proxy` badge
    column and `params_error` for rows whose params could not be read."""
    with connect_ro(db_path) as conn:
        if not _has_trials(conn):
            return pd.DataFrame()
        df = pd.read_sql(_LEDGER_SQL, conn, params=(tag,))
    parsed = [parse_params(t) for t in df["params"]]
    return df.assign(
        proxy=[proxy_badge(p) for p, _ in parsed],
        params_error=[err for _, err in parsed],
    )
