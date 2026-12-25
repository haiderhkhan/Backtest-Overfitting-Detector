"""The Sharpe histogram of the ledger tab: made-up Sharpes with known counts."""

import math

import pandas as pd
import pytest

from api.tests.test_api import NEW, _get, _log, _sql, client, db, filled_db, no_db
from api.view import sharpe_histogram
from dashboard.charts import MAX_SHARPE_BINS, sharpe_bins


def _trials(sharpes, basis="annualized"):
    return pd.DataFrame({"sharpe_ratio": sharpes, "sharpe_basis": basis})


def _counts(bins):
    return {(b["start"], b["end"]): b["count"] for b in bins if b["count"]}


def test_known_counts_on_round_edges():
    bins = sharpe_bins([-0.25, -0.2, 0.0, 0.3, 0.3, 0.75])  # spread 1.0 in at most 20 bins: width 0.05
    assert _counts(bins) == {(-0.25, -0.2): 1, (-0.2, -0.15): 1, (0.0, 0.05): 1, (0.3, 0.35): 2, (0.75, 0.8): 1}
    assert len(bins) == 21 and sum(b["count"] for b in bins) == 6  # empty bins stay
    assert all(a["end"] == b["start"] for a, b in zip(bins, bins[1:]))
    assert [b["start"] for b in bins if b["best"]] == [0.75]


@pytest.mark.parametrize("sharpes", [[-2.778, 0.7696], [0.001, 0.0013], [-40.0, 900.0], [0.1 * i for i in range(30)]])
def test_every_trial_is_in_a_bin_and_there_are_never_too_many(sharpes):
    bins = sharpe_bins(sharpes)
    assert 1 <= len(bins) <= MAX_SHARPE_BINS + 1 and sum(b["count"] for b in bins) == len(sharpes)
    best = next(b for b in bins if b["best"])
    assert best["start"] <= max(sharpes) + 1e-9 and max(sharpes) < best["end"] + 1e-9 and best["count"] >= 1


@pytest.mark.parametrize("sharpes", [[0.34], [0.34] * 5, [0.0], [-0.34]])
def test_one_trial_or_all_the_same_is_one_bin(sharpes):
    (only,) = sharpe_bins(sharpes)
    assert only["count"] == len(sharpes) and only["best"]
    assert only["start"] <= sharpes[0] < only["end"]


def test_empty_ledger():
    chart = sharpe_histogram(pd.DataFrame())  # what load_ledger gives for an empty log
    assert sharpe_bins([]) == chart["bins"] == [] and "no trials" in chart["message"]


def test_the_highest_sharpe_is_marked_with_its_unit():
    chart = sharpe_histogram(_trials([0.1, 1.234, -0.5]))
    assert (chart["unit"], chart["best"], chart["best_text"]) == (
        "annualized", 1.234, "Highest Sharpe: 1.23 annualized")
    assert chart["missing_text"] == "All 3 trials have a Sharpe, so none is left out." and chart["message"] is None
    assert sharpe_histogram(_trials([0.1], "per_period"))["unit"] == "per_period"  # taken from the log


def test_missing_sharpes_are_counted_never_drawn_as_zero():
    chart = sharpe_histogram(_trials([0.5, None, math.nan, math.inf]))
    assert sum(b["count"] for b in chart["bins"]) == 1 and chart["best"] == 0.5
    assert chart["missing_text"] == "3 of 4 trials had no Sharpe, so they are not in the chart."
    nothing = sharpe_histogram(_trials([None, None]))
    assert nothing["bins"] == [] and "No trial" in nothing["message"] and nothing["missing_text"].startswith("2 of 2")


def test_mixed_units_give_a_message_and_no_chart():
    chart = sharpe_histogram(_trials([0.5, 0.07], ["annualized", "per_period"]))
    assert chart["bins"] == [] and chart["best"] is None and chart["unit"] is None
    assert "different units (annualized, per_period)" in chart["message"]


def test_the_route_counts_every_trial_of_the_tag(client, db):
    _log(db, NEW, {"lookback_weeks": 99}, seed=9)
    _sql(db, "UPDATE trials SET sharpe_ratio = 9e999 WHERE params LIKE '%99%'")
    ledger = _get(client, f"/api/ledger?tag={NEW}")
    chart = ledger["histogram"]
    assert sum(b["count"] for b in chart["bins"]) == 3 and chart["missing_text"].startswith("1 of 4")
    assert chart["best"] == max(t["sharpe_ratio"] for t in ledger["trials"] if t["sharpe_ratio"] is not None)
