"""Health report: threshold boundaries, worst-of logic, JSON safety."""

import json

import pandas as pd
import pytest

from overfitting_detector.report import DEFAULT_THRESHOLDS, generate_health_report


def _dsr(v):
    return {"dsr": v, "raw_sharpe": 0.2, "expected_max_sr": 0.1,
            "sharpe_std_error": 0.05, "overfitting_gap": 0.1, "num_trials": 5, "warnings": []}


def _pbo(v, warnings=()):
    return {"pbo": v, "lambdas": [0.5, -0.2], "omegas": [0.6, 0.45],
            "num_combinations": 2, "num_strategies": 5, "warnings": list(warnings)}


def _wf(v, folds=True):
    f = pd.DataFrame({
        "fold": [1], "is_start": [pd.Timestamp("2020-01-03")], "is_end": [pd.Timestamp("2021-12-31")],
        "oos_start": [pd.Timestamp("2022-01-07")], "oos_end": [pd.Timestamp("2022-06-24")],
        "is_sharpe": [1.0], "oos_sharpe": [0.8], "is_max_drawdown": [-0.1], "oos_max_drawdown": [-0.05],
    }) if folds else pd.DataFrame()
    return {"folds": f, "decay_ratio": v, "num_folds": len(f), "warnings": []}


@pytest.mark.parametrize("pbo,grade", [(0.19, "green"), (0.20, "yellow"), (0.40, "yellow"), (0.41, "red")])
def test_pbo_bands(pbo, grade):
    rep = generate_health_report(_dsr(0.99), _pbo(pbo), _wf(0.9))
    assert rep["metrics"]["pbo"]["grade"] == grade


@pytest.mark.parametrize("dsr,grade", [(0.96, "green"), (0.95, "yellow"), (0.50, "yellow"), (0.49, "red")])
def test_dsr_bands(dsr, grade):
    rep = generate_health_report(_dsr(dsr), _pbo(0.05), _wf(0.9))
    assert rep["metrics"]["dsr"]["grade"] == grade


@pytest.mark.parametrize("decay,grade", [(0.71, "green"), (0.70, "yellow"), (0.40, "yellow"), (0.39, "red"), (None, "unknown")])
def test_decay_bands(decay, grade):
    rep = generate_health_report(_dsr(0.99), _pbo(0.05), _wf(decay))
    assert rep["metrics"]["decay_ratio"]["grade"] == grade


def test_overall_is_worst_metric_and_names_driver():
    rep = generate_health_report(_dsr(0.99), _pbo(0.05), _wf(0.2))
    assert rep["overall"]["grade"] == "red"
    assert rep["overall"]["label"] == "FAIL"
    assert rep["overall"]["driven_by"] == "decay_ratio"
    assert "decay_ratio" in rep["overall"]["verdict"]


def test_all_green_passes():
    rep = generate_health_report(_dsr(0.99), _pbo(0.05), _wf(0.9))
    assert rep["overall"]["grade"] == "green" and rep["overall"]["label"] == "PASS"


def test_threshold_override_is_merged_not_replaced():
    rep = generate_health_report(_dsr(0.99), _pbo(0.25), _wf(0.9), thresholds={"pbo": {"green": 0.30}})
    assert rep["metrics"]["pbo"]["grade"] == "green"
    assert rep["thresholds"]["pbo"]["yellow"] == DEFAULT_THRESHOLDS["pbo"]["yellow"]
    assert rep["thresholds"]["dsr"] == DEFAULT_THRESHOLDS["dsr"]


def test_warnings_surface_and_output_is_json_safe():
    rep = generate_health_report(_dsr(0.9), _pbo(0.3, ["only 3 strategies"]), _wf(None, folds=False))
    assert rep["metrics"]["pbo"]["warnings"] == ["only 3 strategies"]
    assert rep["metrics"]["decay_ratio"]["details"]["folds"] == []
    json.dumps(rep)  # must not raise
    rep2 = generate_health_report(_dsr(0.9), _pbo(0.3), _wf(0.8))
    assert rep2["metrics"]["decay_ratio"]["details"]["folds"][0]["is_start"] == "2020-01-03"
    d = rep2["metrics"]["dsr"]["details"]
    assert d["num_trials_mode"] == "raw" and d["dsr_raw_n"] == 0.9 and d["dsr_effective_n"] is None
    assert rep2["metrics"]["decay_ratio"]["details"]["n_folds"] == 1
    json.dumps(rep2)


@pytest.mark.parametrize("pbo,dx", [(0.10, "ok"), (0.44, "ok"), (0.45, "no_differentiation"),
                                    (0.50, "no_differentiation"), (0.55, "no_differentiation"), (0.56, "overfit")])
def test_pbo_diagnosis_bands(pbo, dx):
    from overfitting_detector.report import pbo_diagnosis
    assert pbo_diagnosis(pbo) == dx


def test_pbo_near_half_gets_no_differentiation_verdict_not_overfitting():
    rep = generate_health_report(_dsr(0.99), _pbo(0.50), _wf(0.9))
    m = rep["metrics"]["pbo"]
    assert m["diagnosis"] == "no_differentiation"
    assert "no differentiation" in m["verdict"] and "noise" in m["verdict"]
    assert "high risk" not in m["verdict"]
    assert m["grade"] == "red"  # thresholds unchanged; only the diagnosis differs
    worse = generate_health_report(_dsr(0.99), _pbo(0.70), _wf(0.9))["metrics"]["pbo"]
    assert worse["diagnosis"] == "overfit" and "high risk" in worse["verdict"]


def _dsr_weekly(raw, sr0, **extra):
    return {**_dsr(0.9), "raw_sharpe": raw, "expected_max_sr": sr0, **extra}


def test_dsr_details_add_annualized_sharpes_and_keep_weekly_ones():
    rep = generate_health_report(_dsr_weekly(0.224, 0.2428, periods_per_year=52), _pbo(0.1), _wf(0.9))
    d = rep["metrics"]["dsr"]["details"]
    assert d["raw_sharpe"] == 0.224 and d["expected_max_sr"] == 0.2428  # weekly, unchanged
    assert d["raw_sharpe_annualized"] == pytest.approx(1.62, abs=0.01)  # 0.224 * sqrt(52)
    assert d["expected_max_sr_annualized"] == pytest.approx(1.751, abs=0.01)  # 0.2428 * sqrt(52)
    assert "raw_sharpe_basis" not in d  # the key name already says the unit
    assert rep["metrics"]["dsr"]["warnings"] == []  # periods_per_year was given
    assert json.loads(json.dumps(rep)) == rep


def test_missing_periods_per_year_warns_and_assumes_52():
    rep = generate_health_report(_dsr_weekly(0.224, 0.2428, warnings=["T=20 < 30"]), _pbo(0.1), _wf(0.9))
    m = rep["metrics"]["dsr"]
    assert m["warnings"] == ["T=20 < 30", "periods_per_year missing; assumed 52"]
    assert m["details"]["expected_max_sr_annualized"] == pytest.approx(0.2428 * 52 ** 0.5)


def test_annualizing_uses_periods_per_year_from_the_dsr_result():
    # monthly data: sqrt(12), not sqrt(52) -> proves 52 is not hardcoded
    d = generate_health_report(_dsr_weekly(0.3, 0.2, periods_per_year=12), _pbo(0.1), _wf(0.9))["metrics"]["dsr"]["details"]
    assert d["raw_sharpe_annualized"] == pytest.approx(0.3 * 12 ** 0.5)
    assert d["expected_max_sr_annualized"] == pytest.approx(0.2 * 12 ** 0.5)


def test_real_dsr_result_carries_periods_per_year_into_report():
    import numpy as np
    from overfitting_detector import deflated_sharpe_ratio
    rng = np.random.default_rng(0)
    r = pd.Series(rng.normal(0.01, 0.04, 120), index=pd.date_range("2015-01-31", periods=120, freq="ME"))
    dsr = deflated_sharpe_ratio(r, num_trials=5, trial_sharpes=[0.1, 0.2, 0.05, 0.15, 0.3], periods_per_year=12)
    assert dsr["periods_per_year"] == 12
    d = generate_health_report(dsr, _pbo(0.1), _wf(0.9))["metrics"]["dsr"]["details"]
    assert d["raw_sharpe_annualized"] == pytest.approx(dsr["raw_sharpe_annualized"])
    assert d["expected_max_sr_annualized"] == pytest.approx(dsr["expected_max_sr"] * 12 ** 0.5)


# --- NaN / None checks: no crash, "unknown", stored as None (parked items 7, 8) ---

import itertools  # noqa: E402
import math  # noqa: E402

from overfitting_detector.report import _LABEL, pbo_diagnosis  # noqa: E402

NAN = float("nan")


@pytest.mark.parametrize("bad", [NAN, None])
def test_nan_or_none_dsr_does_not_crash_and_is_unknown(bad):
    d = {**_dsr(0.99), "dsr": bad, "dsr_raw_n": bad}
    rep = generate_health_report(d, _pbo(0.05), _wf(0.9))
    m = rep["metrics"]["dsr"]
    assert m["value"] is None and m["grade"] == "unknown"
    assert m["verdict"] == "DSR not computed: the value is missing or NaN."
    assert m["details"]["dsr_raw_n"] is None
    assert rep["overall"]["grade"] != "green" and rep["overall"]["label"] != "PASS"
    assert rep["overall"]["driven_by"] == "dsr"


@pytest.mark.parametrize("bad", [NAN, None])
def test_nan_or_none_pbo_does_not_crash_and_diagnosis_is_not_ok(bad):
    rep = generate_health_report(_dsr(0.99), _pbo(bad), _wf(0.9))
    m = rep["metrics"]["pbo"]
    assert m["value"] is None and m["grade"] == "unknown"
    assert m["diagnosis"] == "unknown"
    assert m["verdict"] == "PBO not computed: the value is missing or NaN."
    assert rep["overall"]["grade"] != "green" and rep["overall"]["label"] != "PASS"


def test_pbo_diagnosis_nan_and_none_are_unknown_not_ok():
    assert pbo_diagnosis(NAN) == "unknown" and pbo_diagnosis(None) == "unknown"
    assert pbo_diagnosis(0.10) == "ok"  # real values unchanged


def test_nan_decay_is_stored_as_none():
    m = generate_health_report(_dsr(0.99), _pbo(0.05), _wf(NAN))["metrics"]["decay_ratio"]
    assert m["value"] is None and m["grade"] == "unknown"


def test_all_three_nan_round_trip_as_strict_json():
    rep = generate_health_report({**_dsr(NAN), "sharpe_std_error": NAN}, _pbo(NAN), _wf(NAN))
    text = json.dumps(rep, allow_nan=False)  # raises if any NaN slipped through
    assert json.loads(text) == rep


@pytest.mark.filterwarnings("ignore::RuntimeWarning")  # scipy skew/kurtosis of a flat line
def test_all_zero_returns_give_unknown_dsr_through_the_real_library():
    import numpy as np
    from overfitting_detector import deflated_sharpe_ratio
    zeros = pd.Series(0.0, index=pd.date_range("2016-01-08", periods=260, freq="W-FRI"))  # never trades
    dsr = deflated_sharpe_ratio(zeros, num_trials=5, trial_sharpes=[0.05, 0.1, 0.02, 0.08, 0.12])
    assert math.isnan(dsr["dsr"])  # the input that used to crash the report
    rep = generate_health_report(dsr, _pbo(0.05), _wf(0.9))
    m = rep["metrics"]["dsr"]
    assert m["grade"] == "unknown" and m["value"] is None and m["details"]["sharpe_std_error"] is None
    assert rep["overall"]["label"] == "CAUTION"
    json.dumps(rep, allow_nan=False)
    # S2 guard: a flat line has NO Sharpe (was 0.0); stored as None, with a warning.
    assert m["details"]["raw_sharpe"] is None
    assert "candidate returns have zero variance; DSR not computed" in m["warnings"]


_VALUES = {
    "dsr": {"green": 0.99, "yellow": 0.70, "red": 0.10, "unknown": None},
    "pbo": {"green": 0.05, "yellow": 0.30, "red": 0.70, "unknown": None},
    "decay_ratio": {"green": 0.90, "yellow": 0.50, "red": 0.10, "unknown": None},
}
_OLD_SEVERITY = {"green": 0, "yellow": 1, "red": 2, "unknown": 1}  # before the tweak


@pytest.mark.parametrize("g", list(itertools.product(["green", "yellow", "red", "unknown"], repeat=3)))
def test_unknown_severity_tweak_never_changes_the_overall_label(g):
    rep = generate_health_report(_dsr(_VALUES["dsr"][g[0]]), _pbo(_VALUES["pbo"][g[1]]),
                                 _wf(_VALUES["decay_ratio"][g[2]]))
    assert [rep["metrics"][k]["grade"] for k in ("dsr", "pbo", "decay_ratio")] == list(g)
    old_label = _LABEL[max(g, key=_OLD_SEVERITY.get)]
    assert rep["overall"]["label"] == old_label  # the tweak never raises (or lowers) the label
    if "unknown" in g:
        assert rep["overall"]["label"] != "PASS"
    if "red" not in g and "unknown" in g:
        assert rep["overall"]["grade"] == "unknown"  # the missing check is the one named


# --- PBO verdict says a PERCENT of splits, never "1-in-N" odds ---

_TAIL = " of splits the in-sample winner ranked in the bottom half out of sample."


@pytest.mark.parametrize("pbo,expected", [
    (0.0, "PBO = 0.00: low risk. In 0%" + _TAIL),
    (0.20, "PBO = 0.20: moderate risk. In 20%" + _TAIL),
    (0.40, "PBO = 0.40: moderate risk. In 40%" + _TAIL),   # old text: "about a 1-in-2 chance"
    (2 / 3, "PBO = 0.67: high risk. In 67%" + _TAIL),
    (0.70, "PBO = 0.70: high risk. In 70%" + _TAIL),       # old text: "about a 1-in-1 chance"
    (0.95, "PBO = 0.95: high risk. In 95%" + _TAIL),       # old text: "about a 1-in-1 chance"
    (1.0, "PBO = 1.00: high risk. In 100%" + _TAIL),
])
def test_pbo_verdict_is_a_percent_of_splits(pbo, expected):
    assert generate_health_report(_dsr(0.99), _pbo(pbo), _wf(0.9))["metrics"]["pbo"]["verdict"] == expected


def test_pbo_verdict_tiny_and_near_one_shares_are_not_rounded_away():
    v = lambda p: generate_health_report(_dsr(0.99), _pbo(p), _wf(0.9))["metrics"]["pbo"]["verdict"]  # noqa: E731
    assert "In under 1% of splits" in v(1 / 12870)   # 1 split of 12,870 is not "0%"
    assert "In over 99% of splits" in v(12869 / 12870)


def test_no_pbo_verdict_quotes_odds_or_claims_the_result_is_fake():
    for p in [i / 100 for i in range(101)]:
        v = generate_health_report(_dsr(0.99), _pbo(p), _wf(0.9))["metrics"]["pbo"]["verdict"]
        assert "1-in-" not in v and "chance" not in v and "selection artifact" not in v
