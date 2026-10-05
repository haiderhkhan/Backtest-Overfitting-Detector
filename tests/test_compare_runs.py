"""examples/compare_runs.py: the summary table survives checks that were not computed."""

import importlib.util
from pathlib import Path

from overfitting_detector import generate_health_report

_SPEC = importlib.util.spec_from_file_location(
    "compare_runs", Path(__file__).resolve().parents[1] / "examples" / "compare_runs.py"
)
compare_runs = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(compare_runs)  # import only; main() (which reads the DB) is not called


def _report(tag, dsr, pbo, decay):
    rep = generate_health_report(
        {"dsr": dsr, "raw_sharpe": 0.1, "expected_max_sr": 0.05, "sharpe_std_error": 0.02,
         "overfitting_gap": 0.05, "num_trials": 5, "num_trials_effective": None, "dsr_raw_n": dsr,
         "dsr_effective_n": None, "periods_per_year": 52, "warnings": []},
        {"pbo": pbo, "lambdas": [], "num_combinations": 70, "num_strategies": 5, "warnings": []},
        {"folds": None, "decay_ratio": decay, "num_folds": 6, "warnings": []},
    )
    return {**rep, "tag": tag, "num_trials": 5, "winner_params": {"lookback": 26},
            "winner_sharpe_annualized": 0.77}


def test_summary_table_does_not_crash_on_none_values():
    table = compare_runs.summary_table([
        _report("good", 0.97, 0.10, 0.80),
        _report("bad", float("nan"), None, float("nan")),
    ])
    good, bad = table.set_index("tag").loc["good"], table.set_index("tag").loc["bad"]
    assert good["dsr_raw_n"] == 0.97 and good["pbo"] == 0.1 and good["decay"] == 0.8
    assert bad[["dsr_raw_n", "pbo", "decay"]].isna().all()  # missing, never a made-up number
    assert bad["pbo_dx"] == "unknown" and bad["grade"] == "CAUTION"
