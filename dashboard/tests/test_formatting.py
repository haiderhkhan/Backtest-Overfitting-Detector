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


# --- Stage 7: sidebar and Overview ---

import copy  # noqa: E402


def test_tag_mismatch_banner():
    assert f.tag_mismatch_banner("v5", "v5") is None
    assert f.tag_mismatch_banner("v5", "v4") == "This report was computed for tag v5. You are viewing tag v4."
    assert f.tag_mismatch_banner(None, "v4") == "This report has no tag recorded. You are viewing tag v4."
    assert f.tag_mismatch_banner("v5", None) is None


@pytest.mark.parametrize("name", ["pbo", "dsr", "decay_ratio"])
def test_slider_range_round_trips(name):
    band = {"pbo": {"green": 0.2, "yellow": 0.4}, "dsr": {"green": 0.95, "yellow": 0.5},
            "decay_ratio": {"green": 0.7, "yellow": 0.4}}[name]
    lo, hi = f.slider_range(name, band)
    assert lo <= hi and f.band_from_range(name, (lo, hi)) == band


@pytest.mark.parametrize("lo,hi", [(0.0, 0.0), (0.1, 0.3), (0.3, 0.9), (0.5, 0.6), (1.0, 1.0)])
def test_sliders_never_change_the_report_grade(lo, hi):
    rep = _make(dsr=0.70, pbo=0.30, decay=0.50)
    before = copy.deepcopy(rep)
    user = {n: f.band_from_range(n, (lo, hi)) for n in rep["metrics"]}
    for name, m in rep["metrics"].items():
        f.what_if_line(name, m, user, rep["thresholds"])
        c = f.card_model(name, m, rep["overall"]["driven_by"])
        assert c["grade"] == before["metrics"][name]["grade"]  # headline = report grade
    assert rep == before  # report dict untouched, maths untouched


def test_what_if_line_only_when_cutoffs_moved():
    rep = _make(dsr=0.70)  # yellow under default cutoffs
    th = rep["thresholds"]
    assert f.what_if_line("dsr", rep["metrics"]["dsr"], th, th) is None
    looser = {**th, "dsr": {"green": 0.60, "yellow": 0.50}}
    assert f.what_if_line("dsr", rep["metrics"]["dsr"], looser, th) == "with your cutoffs this would read: PASS"
    assert rep["metrics"]["dsr"]["grade"] == "yellow"
    nan = _make(decay=float("nan"))
    moved = {**th, "decay_ratio": {"green": 0.1, "yellow": 0.05}}
    assert f.what_if_line("decay_ratio", nan["metrics"]["decay_ratio"], moved, th) is None


def test_combined_warnings_from_v5_fixture():
    rep = json.loads(V5.read_text(encoding="utf-8"))
    out = f.combined_warnings(rep)
    assert [s for s, _ in out] == [f.metric_title("pbo")] + ["Data"] * 4  # sweep_warnings is []
    assert out[0][1].startswith("aligned to common window")


def test_combined_warnings_missing_keys_empty_lists_and_duplicates():
    rep = _make()
    assert f.combined_warnings(rep) == []  # no optional keys at all
    rep["metrics"]["dsr"]["warnings"] = ["same msg"]
    rep["data_warnings"] = None
    rep["sweep_warnings"] = ["same msg", "sweep only"]
    assert f.combined_warnings(rep) == [(f.metric_title("dsr"), "same msg"), ("Sweep", "sweep only")]


def test_old_caution_banner_content_is_all_on_cards_and_overview():
    """The comparison that allows deleting the old banner: nothing it showed is lost."""
    reps = [json.loads(V5.read_text(encoding="utf-8")), _report(["only 3 strategies (< 5); PBO is coarse"])]
    for rep in reps:
        overview = {w for _, w in f.combined_warnings(rep)}
        for name, msg in f.collect_warnings(rep):  # exactly what the banner listed
            assert msg in overview
            assert msg in f.card_model(name, rep["metrics"][name])["warnings"]
    assert f.warnings_heading(_report()).startswith("Insufficient history")


# --- live mode notes ---

def _info(trials, different, found, expected=256):
    return {"trials": trials, "different": different, "found": found, "expected": expected}


def test_coverage_text():
    assert f.coverage_text(_info(256, 256, 256)) == "256 of 256 configs logged"
    assert f.coverage_text(_info(200, 200, 200)) == "200 of 256 configs logged"
    assert f.coverage_text(_info(5, 5, 0, None)) == "expected count unknown"


def test_extra_trials_warning_tells_repeats_from_off_grid_trials():
    assert f.extra_trials_warning(_info(256, 256, 256)) is None
    assert f.extra_trials_warning(_info(200, 200, 200)) is None  # incomplete is not "extra"
    assert "1 repeats params already logged" in f.extra_trials_warning(_info(257, 256, 256))
    doubled = f.extra_trials_warning(_info(512, 256, 256))
    assert "256 repeat params already logged" in doubled and "outside" not in doubled
    off_grid = f.extra_trials_warning(_info(258, 258, 256))
    assert "2 outside its grid" in off_grid and "repeat" not in off_grid
    both = f.extra_trials_warning(_info(259, 258, 256))
    assert "1 repeats params already logged" in both and "2 outside its grid" in both
    # 256 rows can still hide a repeat: 255 configs, one of them twice
    assert "1 repeats" in f.extra_trials_warning(_info(256, 255, 255))
    # grid unknown: nothing can be called off-grid, but a repeat is still a repeat
    assert f.extra_trials_warning(_info(5, 5, 0, None)) is None
    assert "1 repeats" in f.extra_trials_warning(_info(5, 4, 0, None))


def test_total_tries_note():
    assert f.total_tries_note(256, {"trials": 1434, "different": 746}) == (
        "DSR counts 256 trials in this tag. The log holds 1,434 trials in total (at most 746 different "
        "settings), so 256 may understate how much was tried."
    )
    alone = f.total_tries_note(3, {"trials": 3, "different": 3})
    assert "holds no others" in alone and "understate" not in alone


# --- the line that replaces the old caution banner ---

def test_above_tabs_line_for_v5_keeps_heading_and_points_to_overview():
    rep = json.loads(V5.read_text(encoding="utf-8"))
    assert f.overview_indicator(rep) == "4 data warnings, see Overview"
    assert f.above_tabs_warning(rep) == "Warnings — read the verdict with care. 4 data warnings, see Overview."


def test_above_tabs_line_cases():
    rep = _make()
    assert f.above_tabs_warning(rep) is None and f.overview_indicator(rep) is None  # nothing to warn about
    rep["metrics"]["pbo"]["warnings"] = ["only 3 strategies (< 5); PBO is coarse"]
    assert f.above_tabs_warning(rep) == "Insufficient history — read the verdict with care."  # cards hold the text
    rep["data_warnings"] = ["one stale run"]
    rep["sweep_warnings"] = ["aborted", "partial tag"]
    assert f.overview_indicator(rep) == "1 data warning and 2 sweep warnings, see Overview"
    rep["data_warnings"] = ["only 3 strategies (< 5); PBO is coarse"]  # already on the PBO card
    assert f.overview_indicator(rep) == "2 sweep warnings, see Overview"
