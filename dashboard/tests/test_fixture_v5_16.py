"""The fresh v5 report (2026-10-06): current code, 256 trials, PBO at the library
default of 16 partitions. Built on a COPY of the DB with no sweep. The old
v5_report.json stays as it is (it still powers the 708-vs-256 mismatch test)."""

import json
from pathlib import Path

import pytest

from dashboard import formatting as f
from dashboard.charts import dsr_chart_data, lambda_bins

REP = json.loads((Path(__file__).parent / "fixtures" / "v5_report_16.json").read_text(encoding="utf-8"))
M = REP["metrics"]


def test_parses_as_strict_json_and_every_card_builds():
    json.dumps(REP, allow_nan=False)  # no NaN anywhere
    cards = {k: f.card_model(k, m, REP["overall"]["driven_by"]) for k, m in M.items()}
    assert all(c["grade"] == M[k]["grade"] for k, c in cards.items())  # never re-graded
    assert REP["overall"]["label"] == "FAIL" and REP["overall"]["driven_by"] == "dsr"  # banner
    assert cards["dsr"]["is_driver"] and cards["dsr"]["word"] == "FAIL"


def test_pbo_at_16_partitions():
    d = M["pbo"]["details"]
    assert d["num_strategies"] == 256 and d["num_combinations"] == 12870 == len(d["lambdas"])
    neg = sum(1 for lam in d["lambdas"] if lam < 0)
    assert neg == 6341 and M["pbo"]["value"] == neg / d["num_combinations"]  # 0.4927
    assert M["pbo"]["grade"] == "red" and M["pbo"]["diagnosis"] == "no_differentiation"
    assert sum(b["count"] for b in lambda_bins(d["lambdas"])) == 12870


def test_pbo_text_is_the_no_differentiation_sentence_not_a_ratio():
    # At 0.49 the report uses its no-differentiation sentence (by design), so no percent here.
    v = M["pbo"]["verdict"]
    assert v.startswith("PBO = 0.49 — no differentiation") and "1-in-" not in v
    c = f.card_model("pbo", M["pbo"])
    assert c["word"] == "Strategies indistinguishable" and c["grade"] == "red"
    assert f.pbo_worse_sentence(M["pbo"]["details"]) == (
        "In 6341 of 12870 splits the winner ranked in the bottom half of strategies on unseen data.")


def test_dsr_with_256_trials_and_annualized_keys_present():
    d = M["dsr"]["details"]
    assert d["num_trials"] == d["num_trials_raw"] == 256 and d["num_trials_effective"] == 14
    assert f.dsr_dual_lines(d) == [
        {"text": "Raw N (256): DSR = 0.011", "headline": True},
        {"text": "Effective N (14): DSR = 0.283", "headline": False},
    ]
    assert f.detail_field(d, "raw_sharpe_annualized")["text"] == "0.77"         # not N/A
    assert f.detail_field(d, "expected_max_sr_annualized")["text"] == "1.60"    # not N/A
    chart = dsr_chart_data(d)
    assert chart["unit"] == "annualized" and chart["note"] is None
    assert M["dsr"]["warnings"] == [
        "dropped 205 dates with non-finite returns before computing effective N (312 of 517 dates used)"]


def test_ledger_count_now_agrees_and_walk_forward_is_unchanged():
    assert f.count_mismatch_note(M["dsr"]["details"]["num_trials_raw"], 256) is None  # 256 == 256
    assert M["decay_ratio"]["value"] == pytest.approx(0.6333, abs=1e-4)
    assert M["decay_ratio"]["details"]["num_folds"] == 7


def test_optional_keys_copied_from_the_old_fixture():
    old = json.loads((Path(__file__).parent / "fixtures" / "v5_report.json").read_text(encoding="utf-8"))
    for k in ("data_warnings", "sweep_warnings", "winner_params", "tag"):
        assert REP[k] == old[k]
