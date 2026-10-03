"""DSR tab: chart data, dual-N lines, fallback sentence, "why" sentence."""

import json
from pathlib import Path

import pytest

from dashboard import formatting as f
from dashboard.charts import dsr_chart_data
from overfitting_detector import generate_health_report

V5 = json.loads((Path(__file__).parent / "fixtures" / "v5_report.json").read_text(encoding="utf-8"))
V5_DSR = V5["metrics"]["dsr"]


def _with_annualized(**over):
    """Synthetic report built by the real library, so it HAS the annualized keys."""
    d = {"dsr": 0.003, "raw_sharpe": 0.224, "expected_max_sr": 0.2428, "sharpe_std_error": 0.05,
         "overfitting_gap": 0.224 - 0.2428, "num_trials": 708, "num_trials_mode": "raw",
         "num_trials_raw": 708, "num_trials_effective": 14, "dsr_raw_n": 0.003, "dsr_effective_n": 0.295,
         "periods_per_year": 52, "warnings": [], **over}
    p = {"pbo": 0.1, "lambdas": [], "num_combinations": 70, "num_strategies": 16, "warnings": []}
    w = {"folds": None, "decay_ratio": 0.9, "num_folds": 7, "warnings": []}
    return generate_health_report(d, p, w)["metrics"]["dsr"]


# --- chart data ---

def test_chart_uses_annualized_keys_when_present():
    out = dsr_chart_data(_with_annualized()["details"])
    assert out["unit"] == "annualized" and out["note"] is None
    winner, bar = (r["sharpe"] for r in out["rows"])
    assert winner == pytest.approx(1.62, abs=0.01) and bar == pytest.approx(1.751, abs=0.01)
    assert out["gap"] == pytest.approx(winner - bar)
    assert "708" in out["rows"][1]["bar"]


def test_v5_fixture_falls_back_to_weekly_labelled_never_converted():
    d = V5_DSR["details"]
    out = dsr_chart_data(d)
    assert out["unit"] == "weekly"
    assert [r["sharpe"] for r in out["rows"]] == [d["raw_sharpe"], d["expected_max_sr"]]  # as stored
    assert out["note"] == f.ANNUALIZED_UNAVAILABLE and "not in this report" in out["note"]
    assert all(r["sharpe"] != 0 for r in out["rows"])


def test_chart_with_no_sharpes_is_empty_with_reason_not_zero():
    out = dsr_chart_data({})
    assert out["rows"] == [] and out["gap"] is None and out["note"]


def test_sharpe_pair_needs_both_annualized_keys():
    assert f.sharpe_pair({"raw_sharpe": 0.1, "expected_max_sr": 0.2, "raw_sharpe_annualized": 0.7})[2] == "weekly"
    assert f.sharpe_pair({"raw_sharpe_annualized": float("nan"), "expected_max_sr_annualized": 1.0,
                          "raw_sharpe": 0.1, "expected_max_sr": 0.2}) == (0.1, 0.2, "weekly")


# --- dual-N lines ---

def test_v5_fixture_shows_both_dsrs_raw_is_headline():
    lines = f.dsr_dual_lines(V5_DSR["details"])
    assert lines == [
        {"text": "Raw N (708): DSR = 0.003", "headline": True},
        {"text": "Effective N (14): DSR = 0.295", "headline": False},
    ]


def test_headline_follows_num_trials_mode():
    lines = f.dsr_dual_lines(_with_annualized(num_trials_mode="effective")["details"])
    assert [ln["headline"] for ln in lines] == [False, True]


@pytest.mark.parametrize("missing", ["num_trials_effective", "dsr_effective_n"])
def test_null_effective_n_shows_exact_spec_sentence(missing):
    lines = f.dsr_dual_lines(_with_annualized(**{missing: None})["details"])
    assert lines[1]["text"] == (
        "Effective N not computed. All 708 trials treated as independent (the strict choice)."
    )
    assert lines[0]["text"] == "Raw N (708): DSR = 0.003" and lines[0]["headline"]


# --- why red / yellow ---

def test_why_red_on_v5_fixture_names_weekly_units():
    s = f.dsr_why(V5_DSR)
    assert s.startswith("Why red:") and "below the luck-only bar" in s
    assert "0.11 weekly" in s and "0.24 weekly" in s and "708 trials" in s


def test_why_uses_annualized_when_present():
    s = f.dsr_why(_with_annualized())
    assert "1.62 annualized" in s and "1.75 annualized" in s


def test_why_yellow_when_winner_beats_bar_but_not_enough():
    m = {"grade": "yellow", "details": {"overfitting_gap": 0.05, "raw_sharpe": 0.3,
                                        "expected_max_sr": 0.25, "num_trials": 20}}
    assert f.dsr_why(m) == ("Why yellow: the winner's Sharpe (0.30 weekly) beats the luck-only bar "
                            "(0.25 weekly) for 20 trials, but not by enough to rule out luck.")


@pytest.mark.parametrize("grade", ["green", "unknown"])
def test_no_why_sentence_for_green_or_unknown(grade):
    assert f.dsr_why({"grade": grade, "details": {"overfitting_gap": -1.0}}) is None
