"""Real PSX momentum sweep, end to end, into the overfitting detector.

    python examples/real_psx_run.py                    # default grid (GRID_VERSION)
    python examples/real_psx_run.py --grid v4_value     # any key of engine.sweep.GRIDS
    PSX_OFFLINE=1 python examples/real_psx_run.py       # cache only, no network

Prints the Backtest Health Report as JSON. Trials go to data/psx_trials.db
(git-ignored). The tag encodes grid version + universe + UTC run time, so
every run gets its own tag and never piles onto an old sweep. Compare tags with
examples/compare_runs.py.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from data.cache import PriceCache, fetch_universe  # noqa: E402
from data.returns import weekly_log_returns  # noqa: E402
from data.universe import load_universe  # noqa: E402
from engine.sweep import GRID_VERSION, GRIDS, run_stamp, run_sweep, sweep_tag  # noqa: E402
from overfitting_detector import report_for_tag  # noqa: E402

DB = str(ROOT / "data" / "psx_trials.db")


def main(grid_version: str = GRID_VERSION) -> dict:
    if grid_version not in GRIDS:
        raise SystemExit(f"unknown grid {grid_version!r}; choose from {list(GRIDS)}")
    uni = load_universe()
    prices = fetch_universe(uni["symbols"], uni["start"], uni["end"], cache=PriceCache())
    rets = weekly_log_returns(prices, uni["start"], uni["end"])
    for w in rets["warnings"]:
        print("data warning:", w, file=sys.stderr)

    tag = sweep_tag(uni["name"], run_stamp(), version=grid_version)  # UTC, unique per run
    sweep = run_sweep(rets["returns"], tag=tag, db_path=DB, grid=GRIDS[grid_version])
    for w in sweep["warnings"]:
        print("sweep warning:", w, file=sys.stderr)
    print(f"logged {len(sweep['trial_ids'])} trials under tag {tag!r}", file=sys.stderr)

    report = report_for_tag(tag, DB)
    print(f"in-sample winner: {report['winner_params']}  annualized Sharpe "
          f"{report['winner_sharpe_annualized']:.2f}", file=sys.stderr)
    report["data_warnings"] = rets["warnings"]
    report["sweep_warnings"] = sweep["warnings"]
    return report


if __name__ == "__main__":
    args = sys.argv[1:]
    version = args[args.index("--grid") + 1] if "--grid" in args else GRID_VERSION
    print(json.dumps(main(version), indent=2, default=str))
