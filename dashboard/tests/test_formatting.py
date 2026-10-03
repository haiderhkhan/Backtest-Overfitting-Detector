import pytest

from dashboard import formatting as f


def _report(warnings=None):
    return {
        "metrics": {
            "dsr": {"warnings": []},
            "pbo": {"warnings": warnings or []},
            "decay_ratio": {"warnings": ["only 2 folds (< 4): insufficient history for a reliable decay ratio"]},
        },
        "thresholds": {"pbo": {"green": 0.2, "yellow": 0.4}, "dsr": {"green": 0.95, "yellow": 0.5},
                       "decay_ratio": {"green": 0.7, "yellow": 0.4}},
    }


def test_grade_color_and_emoji_fall_back_to_unknown():
    assert f.grade_color("green") == f.GRADE_COLORS["green"]
    assert f.grade_color("purple") == f.GRADE_COLORS["unknown"]
    assert f.grade_emoji("red") == "🔴"
    assert f.grade_emoji("??") == "⚪"


def test_format_value_and_pct():
    assert f.format_value(None) == "n/a"
    assert f.format_value(0.31456) == "0.31"
    assert f.format_value(2, 0) == "2"
    assert f.format_value("x") == "x"
    assert f.format_pct(0.934) == "93.4%"
    assert f.format_pct(None) == "n/a"


def test_collect_warnings_keeps_metric_order():
    ws = f.collect_warnings(_report(["only 3 strategies (< 5); PBO is coarse"]))
    assert [m for m, _ in ws] == ["pbo", "decay_ratio"]


def test_has_insufficient_history():
    assert f.has_insufficient_history(_report())
    clean = {"metrics": {"dsr": {"warnings": []}}}
    assert not f.has_insufficient_history(clean)


def test_threshold_caption_direction():
    th = _report()["thresholds"]
    assert f.threshold_caption("pbo", th).startswith("green < 0.20")
    assert f.threshold_caption("dsr", th).startswith("green > 0.95")


def test_metric_title():
    assert f.metric_title("pbo").startswith("Probability")
    assert f.metric_title("other") == "other"


# --- Stage 2: banner / cards / context strip, one synthetic report per state ---

from overfitting_detector import generate_health_report  # noqa: E402


def _make(dsr=0.99, pbo=0.05, decay=0.9, num_folds=8, num_strategies=16):
    d = {"dsr": dsr, "raw_sharpe": 0.1, "expected_max_sr": 0.05, "sharpe_std_error": 0.02,
         "overfitting_gap": 0.05, "num_trials": 256, "num_trials_raw": 256, "num_trials_effective": 14,
         "periods_per_year": 52, "warnings": []}
    p = {"pbo": pbo, "lambdas": [0.5, -0.2], "num_combinations": 70,
         "num_strategies": num_strategies, "warnings": []}
    w = {"folds": None, "decay_ratio": decay, "num_folds": num_folds, "warnings": []}
    return generate_health_report(d, p, w)


def _cards(rep):
    cards = {k: f.card_model(k, m, rep["overall"]["driven_by"]) for k, m in rep["metrics"].items()}
    for k, c in cards.items():  # never re-grade: the card carries the report's grade as is
        assert c["grade"] == rep["metrics"][k]["grade"]
    return cards


def test_all_green_state():
    rep = _make()
    cards = _cards(rep)
    assert rep["overall"]["label"] == "PASS"
    assert all(c["style"] == "green" and c["word"] == "PASS" and c["reason"] is None for c in cards.values())
    assert cards["pbo"]["sub_line"] == "70 splits, 16 strategies"  # read from report, not hard-coded
    assert cards["dsr"]["sub_line"] == "256 trials tested"
    assert cards["decay_ratio"]["sub_line"] == "8 folds"


def test_yellow_state_marks_driver():
    cards = _cards(_make(dsr=0.70))
    assert cards["dsr"]["style"] == "yellow" and cards["dsr"]["word"] == "WARN"
    assert cards["dsr"]["color"] == f.GRADE_COLORS["yellow"]
    assert cards["dsr"]["is_driver"] and not cards["pbo"]["is_driver"]


def test_red_state():
    cards = _cards(_make(pbo=0.70))
    assert cards["pbo"]["style"] == "red" and cards["pbo"]["word"] == "FAIL"
    assert cards["pbo"]["icon"] == "🔴" and cards["pbo"]["is_driver"]


def test_no_differentiation_gets_neutral_badge_but_keeps_report_grade_and_verdict():
    rep = _make(pbo=0.50)
    c = _cards(rep)["pbo"]
    assert c["word"] == "Strategies indistinguishable"
    assert c["style"] == "unknown" and c["color"] == f.GRADE_COLORS["unknown"]
    assert c["grade"] == "red"  # report grade untouched
    assert c["verdict"] == rep["metrics"]["pbo"]["verdict"]


def test_folds_below_five_flag_low_evidence():
    assert _cards(_make(num_folds=4))["decay_ratio"]["low_evidence"]
    assert not _cards(_make(num_folds=5))["decay_ratio"]["low_evidence"]
    assert not f.low_evidence(None)


@pytest.mark.parametrize("decay", [float("nan"), None])
def test_nan_or_null_value_is_grey_with_reason_never_zero(decay):
    c = _cards(_make(decay=decay))["decay_ratio"]
    assert c["style"] == "unknown" and c["value_text"] == "n/a"
    assert c["reason"] and "0.00" not in c["value_text"]


def test_pbo_needs_two_strategies():
    c = _cards(_make(num_strategies=1))["pbo"]
    assert c["reason"] == "Needs at least 2 strategies." and c["value_text"] == "n/a"


def test_direction_is_hard_coded():
    assert f.HIGHER_IS_BETTER == {"pbo": False, "dsr": True, "decay_ratio": True}


@pytest.mark.parametrize("raw,ledger,expected", [
    (708, 256, "DSR trial count (708) and ledger count (256) disagree."),
    (256, 256, None), (None, 256, None), (256, None, None),
])
def test_count_mismatch_note(raw, ledger, expected):
    assert f.count_mismatch_note(raw, ledger) == expected


def test_context_strip_labels_and_optional_keys():
    rep = _make()
    assert dict(f.context_strip(rep)) == {
        "Trials counted in DSR (raw N)": "256", "Effective N (independent bets)": "14",
        "Strategies compared in PBO": "16", "Walk-forward folds": "8", "Tag": "n/a",
    }
    assert dict(f.context_strip({**rep, "tag": "v5"}))["Tag"] == "v5"
    assert dict(f.context_strip({"metrics": {}}))["Effective N (independent bets)"] == "n/a"


# --- the real v5 report, saved as a fixture (never edited) ---

import json  # noqa: E402
from pathlib import Path  # noqa: E402

V5 = Path(__file__).parent / "fixtures" / "v5_report.json"


def test_v5_fixture_through_card_builder():
    rep = json.loads(V5.read_text(encoding="utf-8"))
    cards = _cards(rep)
    assert f.grade_word(rep["overall"]["grade"]) == "FAIL" == rep["overall"]["label"]  # banner
    assert rep["overall"]["driven_by"] == "dsr"
    assert cards["dsr"]["is_driver"] and not cards["pbo"]["is_driver"]
    assert cards["pbo"]["grade"] == "yellow" and cards["pbo"]["word"] == "WARN"
    assert rep["metrics"]["pbo"]["diagnosis"] == "ok"
    assert cards["pbo"]["sub_line"] == "70 splits, 256 strategies"
    assert cards["decay_ratio"]["sub_line"] == "7 folds" and not cards["decay_ratio"]["low_evidence"]
    strip = dict(f.context_strip(rep))
    assert strip["Trials counted in DSR (raw N)"] == "708" and strip["Strategies compared in PBO"] == "256"
    assert strip["Tag"] == "psx_momentum_v5_combo_kse100_liquid_starter_2026-10-03"


@pytest.mark.parametrize("key", ["raw_sharpe_annualized", "expected_max_sr_annualized"])
def test_v5_fixture_missing_annualized_keys_are_grey_na_never_zero(key):
    details = json.loads(V5.read_text(encoding="utf-8"))["metrics"]["dsr"]["details"]
    assert key not in details  # the fixture predates Stage 1
    out = f.detail_field(details, key)
    assert out["text"] == "n/a" and out["color"] == f.GRADE_COLORS["unknown"]
    assert key in out["reason"]
    assert f.detail_field(details, "raw_sharpe", 4)["text"] == "0.1067"  # present keys still show
    assert f.detail_field({"x": float("nan")}, "x")["reason"] == "x is null or NaN in the report."
