"""Side-by-side health reports for every sweep tag in the trial DB.

    python examples/compare_runs.py            # table, sorted by decay ratio
    python examples/compare_runs.py --json     # full reports as JSON

Per tag: in-sample winner, its annualized Sharpe, DSR, PBO, walk-forward
decay ratio, and the overall grade. Same report_for_tag() as real_psx_run.py,
run once per tag.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from overfitting_detector import get_all_trials, report_for_tag  # noqa: E402

DB = str(ROOT / "data" / "psx_trials.db")


def _round(x, digits: int):
    """None (a check that was not computed) stays None instead of crashing round()."""
    return None if x is None else round(x, digits)


def summary_table(reports: list[dict]) -> pd.DataFrame:
    rows = []
    for r in reports:
        m = r["metrics"]
        rows.append({
            "tag": r["tag"],
            "trials": r["num_trials"],
            "winner": json.dumps(r["winner_params"], separators=(",", ":")),
            "sharpe": _round(r["winner_sharpe_annualized"], 2),
            "effective_n": m["dsr"]["details"]["num_trials_effective"],
            "dsr_raw_n": _round(m["dsr"]["details"]["dsr_raw_n"], 3),
            "dsr_effective_n": _round(m["dsr"]["details"]["dsr_effective_n"], 3),
            "pbo": _round(m["pbo"]["value"], 3),
            "pbo_dx": m["pbo"].get("diagnosis"),
            "decay": _round(m["decay_ratio"]["value"], 2),
            "n_folds": m["decay_ratio"]["details"]["n_folds"],
            "grade": r["overall"]["label"],
        })
    df = pd.DataFrame(rows)
    return df.sort_values("decay", ascending=False, na_position="last").reset_index(drop=True)


def main(db_path: str = DB, as_json: bool = False) -> None:
    tags = [t for t in get_all_trials(db_path=db_path)["tag"].dropna().unique()]
    if not tags:
        print("no tagged trials in", db_path)
        return
    reports = [report_for_tag(t, db_path) for t in tags]
    if as_json:
        print(json.dumps(reports, indent=2, default=str))
        return
    with pd.option_context("display.width", 200, "display.max_colwidth", 120):
        print(summary_table(reports).to_string(index=False))


if __name__ == "__main__":
    main(as_json="--json" in sys.argv)
