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


def test_null_effective_n_shows_exact_spec_sentence():
    lines = f.dsr_dual_lines(_with_annualized(num_trials_effective=None)["details"])
    assert lines[1]["text"] == (
        "Effective N not computed. All 708 trials treated as independent (the strict choice)."
    )
    assert lines[0]["text"] == "Raw N (708): DSR = 0.003" and lines[0]["headline"]


@pytest.mark.parametrize("bad", [None, float("nan")])
def test_effective_n_found_but_its_dsr_missing_does_not_claim_n_is_missing(bad):
    """Queue S4: effective N = 14 exists; only its DSR is NaN/None."""
    lines = f.dsr_dual_lines(_with_annualized(dsr_effective_n=bad)["details"])
    assert lines[1] == {"text": "Effective-N DSR could not be computed (14 independent bets found).",
                        "headline": False}
    assert "treated as independent" not in lines[1]["text"] and "nan" not in lines[1]["text"]


def test_nan_decay_verdict_says_not_computed_without_guessing_a_cause():
    """Queue S4: the card shows the report's verdict as-is, so the report must not guess."""
    rep = generate_health_report(
        {"dsr": 0.99, "raw_sharpe": 0.2, "expected_max_sr": 0.1, "sharpe_std_error": 0.05,
         "overfitting_gap": 0.1, "num_trials": 5, "periods_per_year": 52, "warnings": []},
        {"pbo": 0.1, "lambdas": [], "num_combinations": 70, "num_strategies": 16, "warnings": []},
        {"folds": None, "decay_ratio": float("nan"), "num_folds": 7, "warnings": []},
    )
    c = f.card_model("decay_ratio", rep["metrics"]["decay_ratio"])
    assert c["verdict"] == "Decay ratio not computed: the value is missing or NaN."
    assert "Sharpe is ~0" not in c["verdict"] and "no folds" not in c["verdict"]
    assert c["value_text"] == "n/a" and c["style"] == "unknown"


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


def test_effective_n_caption_from_report():
    assert f.effective_n_caption(V5_DSR["details"]) == "14 independent bets after merging near-duplicate strategies"
    assert f.effective_n_caption({"num_trials_effective": None}) is None


# --- PBO tab ---

from dashboard.charts import lambda_bins  # noqa: E402

V5_PBO = V5["metrics"]["pbo"]


def test_lambda_bins_known_answer():
    bins = lambda_bins([-1.2, -0.3, -0.1, 0.0, 0.4, 1.6])
    assert [(b["start"], b["end"], b["count"], b["worse"]) for b in bins] == [
        (-1.5, -1.0, 1, True), (-1.0, -0.5, 0, True), (-0.5, 0.0, 2, True),
        (0.0, 0.5, 2, False),  # lambda == 0 is not "worse": pbo.py counts lambda < 0
        (0.5, 1.0, 0, False), (1.0, 1.5, 0, False), (1.5, 2.0, 1, False),
    ]
    assert lambda_bins([]) == []


def test_v5_fixture_bins_keep_every_lambda_and_match_pbo():
    d = V5_PBO["details"]
    bins = lambda_bins(d["lambdas"])
    assert sum(b["count"] for b in bins) == d["num_combinations"] == 70
    assert sum(b["count"] for b in bins if b["worse"]) == 28


def test_v5_fixture_negative_share_equals_report_pbo():
    d = V5_PBO["details"]
    x = sum(1 for lam in d["lambdas"] if lam < 0)
    assert (x, d["num_combinations"]) == (28, 70)
    assert x / d["num_combinations"] == pytest.approx(V5_PBO["value"])  # 0.40, not forced


def test_v5_fixture_lambdas_stay_inside_ln_n_bound():
    import math
    d = V5_PBO["details"]
    assert max(abs(lam) for lam in d["lambdas"]) <= math.log(d["num_strategies"])


def test_pbo_worse_sentence():
    assert f.pbo_worse_sentence(V5_PBO["details"]) == (
        "In 28 of 70 splits the winner ranked in the bottom half of strategies on unseen data."
    )
    assert f.pbo_worse_sentence({"lambdas": [], "num_combinations": 70}) is None


def test_lambda_bound_caption_uses_ln_n_and_needs_two_strategies():
    assert f.lambda_bound_caption(256).startswith(
        "Highest possible value with 256 strategies is ln(256) = 5.55")
    assert f.lambda_bound_caption(1) is None and f.lambda_bound_caption(None) is None


# --- Walk-forward tab ---

from dashboard.charts import fold_chart_rows  # noqa: E402

V5_WF = V5["metrics"]["decay_ratio"]
KNOWN_FOLDS = [
    {"fold": 1, "is_start": "2019-10-04", "is_end": "2022-09-30", "oos_start": "2022-10-07",
     "oos_end": "2023-03-31", "is_sharpe": 1.2, "oos_sharpe": 0.6, "is_max_drawdown": -0.1,
     "oos_max_drawdown": -0.05},
    {"fold": 2, "is_start": "2020-04-10", "is_end": "2023-03-31", "oos_start": "2023-04-07",
     "oos_end": "2023-09-29", "is_sharpe": 0.8, "oos_sharpe": float("nan"), "is_max_drawdown": -0.2,
     "oos_max_drawdown": -0.07},
]


def test_fold_table_from_known_folds_keeps_dates_as_given_and_labels_units():
    table = f.fold_table(KNOWN_FOLDS)
    assert len(table) == 2
    row = table[0]
    assert row["Fold"] == 1 and row["IS start"] == "2019-10-04" and row["OOS end"] == "2023-03-31"
    assert all(isinstance(row[k], str) for k in ("IS start", "IS end", "OOS start", "OOS end"))
    assert row["IS Sharpe (annualized)"] == 1.2 and row["OOS Sharpe (annualized)"] == 0.6
    assert f.fold_table([]) == [] and f.fold_table(None) == []
    assert f.fold_table([{"fold": 3}])[0]["IS start"] is None  # missing key -> None, not a made-up value


def test_fold_chart_rows_skip_nan_never_zero():
    rows = fold_chart_rows(KNOWN_FOLDS)
    assert rows == [
        {"fold": 1, "window": "In-sample", "sharpe": 1.2},
        {"fold": 1, "window": "Out-of-sample", "sharpe": 0.6},
        {"fold": 2, "window": "In-sample", "sharpe": 0.8},
    ]


def test_v5_fixture_folds_dates_unchanged_and_seven_rows():
    folds = V5_WF["details"]["folds"]
    table = f.fold_table(folds)
    assert len(table) == V5_WF["details"]["num_folds"] == 7
    assert [r["OOS start"] for r in table] == [fd["oos_start"] for fd in folds]
    assert table[0]["OOS Sharpe (annualized)"] == pytest.approx(2.53, abs=0.01)
    assert table[1]["OOS Sharpe (annualized)"] == pytest.approx(-0.91, abs=0.01)
    assert len(fold_chart_rows(folds)) == 14


def test_v5_fixture_decay_equals_mean_oos_over_mean_is():
    folds = V5_WF["details"]["folds"]
    mean_is = sum(fd["is_sharpe"] for fd in folds) / len(folds)
    mean_oos = sum(fd["oos_sharpe"] for fd in folds) / len(folds)
    assert mean_oos / mean_is == pytest.approx(V5_WF["value"], rel=1e-9)  # 0.633, not forced
    assert V5_WF["value"] == pytest.approx(0.633, abs=0.001)


def test_v5_fixture_decay_card_seven_folds_no_low_evidence():
    c = f.card_model("decay_ratio", V5_WF)
    assert c["sub_line"] == "7 folds" and not c["low_evidence"] and c["word"] == "WARN"


@pytest.mark.parametrize("bad", [float("nan"), None])
def test_dsr_line_says_not_computed_never_nan(bad):
    """Parked item 7 follow-up: the ONLY dashboard change. A report whose DSR
    could not be computed shows words, not 'nan'."""
    rep = generate_health_report(
        {"dsr": bad, "raw_sharpe": 0.0, "expected_max_sr": 0.2, "sharpe_std_error": bad,
         "overfitting_gap": -0.2, "num_trials": 708, "num_trials_raw": 708, "num_trials_effective": 14,
         "dsr_raw_n": bad, "dsr_effective_n": bad, "periods_per_year": 52, "warnings": []},
        {"pbo": 0.1, "lambdas": [], "num_combinations": 70, "num_strategies": 16, "warnings": []},
        {"folds": None, "decay_ratio": 0.9, "num_folds": 7, "warnings": []},
    )
    lines = f.dsr_dual_lines(rep["metrics"]["dsr"]["details"])
    assert lines[0]["text"] == "Raw N (708): DSR = not computed"
    assert all("nan" not in ln["text"].lower() for ln in lines)
