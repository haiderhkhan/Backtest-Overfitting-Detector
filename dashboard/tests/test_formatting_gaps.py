"""Stage 8: branches of dashboard/formatting.py that no earlier test pinned down.

Line coverage was already 100% (stdlib trace); these cover edge BRANCHES.
"""

from dashboard import formatting as f


def test_unexpected_grade_string_falls_back_to_grey_na():
    assert f.grade_word("purple") == "N/A"
    c = f.card_model("dsr", {"value": 0.7, "grade": "purple", "verdict": "v"})
    assert c["word"] == "N/A" and c["color"] == f.GRADE_COLORS["unknown"] and c["icon"] == "⚪"
    assert c["grade"] == "purple"  # passed through, never re-graded


def test_bare_metric_dict_does_not_crash():
    c = f.card_model("pbo", {})
    assert c["value_text"] == "n/a" and c["reason"] and c["sub_line"] == "n/a splits, n/a strategies"
    assert c["warnings"] == [] and c["verdict"] == ""


def test_real_zero_is_shown_as_zero_not_missing():
    assert not f.is_missing(0) and not f.is_missing(0.0)
    c = f.card_model("decay_ratio", {"value": 0.0, "grade": "red", "details": {"num_folds": 6}})
    assert c["value_text"] == "0.00" and c["style"] == "red" and c["reason"] is None
    assert f.detail_field({"x": 0.0}, "x")["text"] == "0.00"


def test_dsr_why_needs_the_gap():
    assert f.dsr_why({"grade": "red", "details": {"raw_sharpe": 0.1, "expected_max_sr": 0.2}}) is None


def test_dual_lines_default_mode_is_raw_and_missing_numbers_are_na():
    lines = f.dsr_dual_lines({"num_trials_effective": 3, "dsr_effective_n": 0.4})
    assert lines[0] == {"text": "Raw N (n/a): DSR = not computed", "headline": True}
    assert lines[1] == {"text": "Effective N (3): DSR = 0.400", "headline": False}


def test_pbo_sentence_needs_num_combinations_and_ignores_exact_zero():
    assert f.pbo_worse_sentence({"lambdas": [-1.0, 0.5]}) is None
    s = f.pbo_worse_sentence({"lambdas": [-1.0, 0.0, 0.5], "num_combinations": 3})
    assert s.startswith("In 1 of 3 splits")  # lambda == 0 is not below the median


def test_threshold_caption_for_decay_is_higher_is_better():
    th = {"decay_ratio": {"green": 0.7, "yellow": 0.4}}
    assert f.threshold_caption("decay_ratio", th) == "green > 0.70 · yellow ≥ 0.40 · red < 0.40"


def test_count_mismatch_flags_ledger_larger_than_dsr_too():
    assert f.count_mismatch_note(256, 708) == "DSR trial count (256) and ledger count (708) disagree."
