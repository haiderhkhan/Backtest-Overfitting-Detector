"""Read-only access to the trial log for the dashboard. No Streamlit here.

By default the library's getters open read-WRITE and run CREATE TABLE, so
the dashboard never calls them that way. Every query here goes through
trial_log.connect_ro(): SQLite URI mode=ro, which makes any write raise.
Caching lives in health_app.py (st.cache_data keyed on (db, tag, trial count)).
"""

from __future__ import annotations

import json
from functools import lru_cache
from inspect import signature
from pathlib import Path

import pandas as pd

from engine.sweep import ENGINES, GRIDS, build_grid
from overfitting_detector.trial_log import _has_trials, connect_ro

DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "psx_trials.db"
PROXY_BADGE = "price-reversal proxy"

_LEDGER_SQL = """
SELECT trial_id, created_at, params, sharpe_ratio, sharpe_basis, annualized_return,
       volatility, max_drawdown, num_observations, start_date, end_date
FROM trials WHERE tag = ? ORDER BY sharpe_ratio DESC
"""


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


def grid_version(tag: str, logged: list[dict]) -> str | None:
    """Which engine.sweep.GRIDS entry a tag was run on, or None if unknown.

    sweep_tag() writes the version into the tag. The one old tag without a
    version was grid v1, so such a tag counts as v1 only if every config
    logged under it is exactly a v1 config.
    """
    named = [v for v in GRIDS if tag.startswith(f"psx_momentum_{v}_")]
    if named:
        return max(named, key=len)  # the longest match, in case one version name starts another
    v1 = build_grid(GRIDS["v1"])
    return "v1" if logged and all(p in v1 for p in logged) else None


def grid_coverage(tag: str, logged: list[dict]) -> dict:
    """{"found", "expected"}: how many configs of the tag's grid were logged at
    least once, comparing only the grid's own keys. Repeated or extra trials
    change nothing. expected is None if the grid is unknown."""
    version = grid_version(tag, logged)
    configs = build_grid(GRIDS[version]) if version else []
    found = sum(any(all(p.get(k) == v for k, v in c.items()) for p in logged) for c in configs)
    return {"found": found, "expected": len(configs) or None}


def is_complete(info: dict) -> bool:
    return info["expected"] is not None and info["found"] == info["expected"]


@lru_cache
def _engine_defaults(factor: str) -> dict:
    """The default settings of the engine run_sweep picks for a factor; {} if unknown."""
    if factor not in ENGINES:
        return {}
    args = signature(ENGINES[factor]).parameters.values()
    return {a.name: a.default for a in args if a.default is not a.empty}


def full_settings(params: dict) -> dict:
    """Saved params plus what the engine used for every key left out. Older grids
    saved fewer keys (v1 four, v2 and v3 no factor) for the same settings."""
    factor = params.get("factor", "momentum")  # the same rule as run_sweep
    return {**_engine_defaults(str(factor)), **params, "factor": factor}


def count_different(texts: list[str]) -> int:
    """How many different settings there are. Key order and left-out defaults do not
    matter; params that cannot be read are compared as plain text."""
    parsed = [(parse_params(t)[0], t) for t in texts]
    return len({t if p is None else json.dumps(full_settings(p), sort_keys=True) for p, t in parsed})


def live_tags(db_path: str | Path) -> dict[str, dict]:
    """{tag: {"trials", "different", "newest", "found", "expected"}}, newest tag
    first. Untagged trials are left out; {} for an empty DB."""
    with connect_ro(db_path) as conn:
        if not _has_trials(conn):
            return {}
        rows = conn.execute("SELECT tag, created_at, params FROM trials "
                            "WHERE tag IS NOT NULL ORDER BY created_at DESC").fetchall()
    by_tag: dict[str, list] = {}
    for tag, created_at, params in rows:
        by_tag.setdefault(tag, []).append((created_at, params))
    return {
        tag: {
            "trials": len(trials),
            "different": count_different([p for _, p in trials]),
            "newest": trials[0][0],
            **grid_coverage(tag, [parse_params(p)[0] or {} for _, p in trials]),
        }
        for tag, trials in by_tag.items()
    }


def log_totals(db_path: str | Path) -> dict:
    """{"trials", "different"} for the WHOLE log, untagged trials included."""
    with connect_ro(db_path) as conn:
        if not _has_trials(conn):
            return {"trials": 0, "different": 0}
        texts = [p for (p,) in conn.execute("SELECT params FROM trials")]
    return {"trials": len(texts), "different": count_different(texts)}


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
