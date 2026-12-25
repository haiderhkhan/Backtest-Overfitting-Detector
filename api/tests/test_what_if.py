"""The what-if sliders: made-up reports with known answers. The report itself must never change."""

import copy

import pytest

from api import reports, view
from api.tests.test_api import NEW, SAVED, _get, _log, _report, _stub_report, client, db, filled_db, no_db
from dashboard import formatting as f

READS = "with your cutoffs this would read: "


def _url(check, low, high, source="saved"):
    return f"/api/what-if?source={source}&check={check}&low={low}&high={high}"


# --- what each block shows ---

@pytest.mark.parametrize("name, low, high", [("dsr", 0.50, 0.95), ("pbo", 0.20, 0.40), ("decay_ratio", 0.40, 0.70)])
def test_blocks_start_at_the_cutoffs_of_the_report_and_say_nothing(name, low, high):
    report = _report()
    block = view.what_if(name, report)
    assert (block["low"], block["high"], block["line"]) == (low, high, None)
    assert block["caption"] == f.threshold_caption(name, report["thresholds"])
    assert view.what_if(name, report, (low, high)) == block  # sent by the browser: the same


def test_blocks_follow_the_report_not_the_default_cutoffs():
    report = _report()
    report["thresholds"]["dsr"] = {"green": 0.8, "yellow": 0.3}
    assert [view.what_if("dsr", report)[k] for k in ("low", "high")] == [0.3, 0.8]


def test_the_labels_name_the_right_slider():
    for name, low in (("dsr", "Yellow"), ("pbo", "Green"), ("decay_ratio", "Yellow")):  # PBO: lower is better
        block = view.what_if(name, _report())
        assert block["low_label"].startswith(low) and not block["high_label"].startswith(low)


@pytest.mark.parametrize("decay, marker, text", [
    (0.9, 0.9, "0.9000"), (0.0, 0.0, "0.0000"), (1.0, 1.0, "1.0000"),
    (-0.51, 0.0, "-0.5100 (below 0)"), (1.15, 1.0, "1.1500 (above 1)"), (None, None, "n/a"),
])
def test_a_number_off_the_strip_sits_at_the_edge_with_its_true_value(decay, marker, text):
    block = view.what_if("decay_ratio", _report(decay=decay))
    assert (block["marker"], block["value_text"]) == (marker, text)


def test_the_zones_run_from_left_to_right():
    words = {name: [z["word"] for z in view.what_if(name, _report())["zones"]] for name in view.METRICS}
    assert words == {"dsr": ["FAIL", "WARN", "PASS"], "pbo": ["PASS", "WARN", "FAIL"],
                     "decay_ratio": ["FAIL", "WARN", "PASS"]}


# dsr 0.99, pbo 0.05, decay 0.9 in _report()
@pytest.mark.parametrize("name, cutoffs, word", [
    ("dsr", (0.10, 0.98), "PASS"), ("dsr", (0.50, 1.0), "WARN"), ("dsr", (1.0, 1.0), "FAIL"),
    ("pbo", (0.10, 0.40), "PASS"), ("pbo", (0.02, 0.40), "WARN"), ("pbo", (0.01, 0.02), "FAIL"),
    # exactly on a cutoff: never PASS, still WARN, as in the report
    ("dsr", (0.50, 0.99), "WARN"), ("dsr", (0.99, 1.0), "WARN"),
    ("pbo", (0.05, 0.40), "WARN"), ("pbo", (0.01, 0.05), "WARN"),
    ("decay_ratio", (0.40, 0.90), "WARN"), ("decay_ratio", (0.90, 1.0), "WARN"), ("decay_ratio", (0.9, 0.9), "WARN"),
])
def test_moved_cutoffs_give_the_expected_word(name, cutoffs, word):
    assert view.what_if(name, _report(), cutoffs)["line"] == READS + word


def test_strategies_too_alike_keep_their_caution_even_when_the_cutoffs_say_pass():
    block = view.what_if("pbo", _report(pbo=0.5), (0.8, 0.9))
    assert block["line"] == READS + "PASS" and block["caution"] == f.NO_DIFF_EXPLAINED
    assert [view.what_if(n, _report())["caution"] for n in view.METRICS] == [None] * 3


@pytest.mark.parametrize("report, name", [(_report(decay=None), "decay_ratio"), (_report(pbo=float("nan")), "pbo"),
                                          (_report(num_strategies=1), "pbo")])
def test_a_check_without_a_number_gives_the_reason_of_its_card(report, name):
    block = view.what_if(name, report, (0.1, 0.2))
    assert block["reason"] and block["reason"] == f.card_model(name, report["metrics"][name])["reason"]
    assert block["line"] is None


@pytest.mark.parametrize("cutoffs", [(0.0, 0.0), (0.0, 1.0), (0.3, 0.6), (1.0, 1.0)])
def test_the_report_is_identical_before_and_after(cutoffs):
    report = _report(pbo=0.3, decay=0.5)
    before, page = copy.deepcopy(report), view.build_view(report, None)
    for name in view.METRICS:
        view.what_if(name, report, cutoffs)
    assert report == before and view.build_view(report, None) == page


# --- the route ---

def test_route_answers_for_the_saved_report(client, no_db):
    page = _get(client, "/api/report?source=saved")
    start = {b["name"]: b for b in page["view"]["what_if"]}
    assert list(start) == ["dsr", "pbo", "decay_ratio"]
    assert _get(client, _url("dsr", 0.5, 0.95)) == start["dsr"]  # not moved
    moved = _get(client, _url("dsr", 0, 0.01))  # the saved DSR is 0.011
    assert moved["line"] == READS + "PASS" and moved["caption"].startswith("green > 0.01")
    assert _get(client, "/api/report?source=saved") == page  # same grades, same verdict


def test_live_what_if_reads_the_report_in_memory_and_never_builds(client, db, monkeypatch):
    built = _stub_report(monkeypatch)
    url = _url("dsr", 0, 0.01, "live") + f"&tag={NEW}"
    monkeypatch.setattr(reports, "_builds", {})
    assert "Refresh" in _get(client, url, 404)["detail"] and built == []
    before = _get(client, f"/api/report?source=live&tag={NEW}")
    _log(db, NEW, {"lookback_weeks": 99}, seed=9)  # a new trial: the next report would take 30 seconds
    assert _get(client, url)["line"] == READS + "PASS" and built == [NEW]
    assert reports.kept_report(NEW)["overall"] == before["report"]["overall"] == SAVED["overall"]


@pytest.mark.parametrize("low, high, words", [
    (-0.01, 0.5, "from 0 to 1"), (0.5, 1.01, "from 0 to 1"), ("nan", 0.5, "from 0 to 1"), (0.5, "inf", "from 0 to 1"),
    (0.6, 0.5, "wrong order"), ("abc", 0.5, "low"),
])
def test_bad_cutoffs_are_refused_in_plain_words(client, no_db, low, high, words):
    for check in view.METRICS:
        assert words in _get(client, _url(check, low, high), 422)["detail"]


def test_other_bad_input(client, no_db):
    assert "check" in _get(client, _url("sharpe", 0.1, 0.2), 422)["detail"]
    assert "nope" in _get(client, _url("dsr", 0.1, 0.2, "live") + "&tag=nope", 404)["detail"]
    assert "tag" in _get(client, _url("dsr", 0.1, 0.2, "live"), 400)["detail"]
    assert "saved" in _get(client, _url("dsr", 0.1, 0.2) + "&tag=x", 400)["detail"]


def test_route_uses_the_shared_helpers(client, no_db, monkeypatch):
    """If someone copies the grading into api/, this fails."""
    monkeypatch.setattr(f, "what_if_line", lambda *a: "from the helper")
    monkeypatch.setattr(f, "threshold_caption", lambda *a: "caption helper")
    block = _get(client, _url("pbo", 0.1, 0.2))
    assert (block["line"], block["caption"]) == ("from the helper", "caption helper")
