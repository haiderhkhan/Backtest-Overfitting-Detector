"""The web API on temporary databases: no network, and never the real trial log
except one read-only check that its file does not change."""

import copy
import hashlib
import json
import shutil
import sqlite3
import threading
from contextlib import closing
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

import overfitting_detector as od
from api import main, reports, view
from dashboard import charts, data
from dashboard import formatting as f

SAVED = json.loads(reports.SAVED_REPORT.read_text(encoding="utf-8"))
TINY = [{"lookback_weeks": n} for n in (4, 8, 13)]  # a 3-config grid keeps PBO fast
OLD, NEW, HALF = (f"psx_momentum_tiny_u_2026-0{m}-01" for m in (1, 2, 3))
THIS_PC = ("127.0.0.1", 50000)  # where requests come from: address and port


def _log(db, tag, params, seed=0):
    r = pd.Series(np.random.default_rng(seed).normal(0.002, 0.02, 420),
                  index=pd.date_range("2016-01-01", periods=420, freq="W-FRI"))
    od.log_trial({"factors": ["momentum"], "params": params, "tag": tag}, r, db_path=db)


def _sql(db, statement, values=()):
    with closing(sqlite3.connect(db)) as c:
        c.execute(statement, values)
        c.commit()


def _sweep(db, tag, configs, created_at):
    for i, params in enumerate(configs):
        _log(db, tag, params, seed=i)
    # log_trial stamps "now"; pin it so the order of the tags is known
    _sql(db, "UPDATE trials SET created_at = ? WHERE tag IS ?", (created_at, tag))


@pytest.fixture
def client():
    return TestClient(main.app, base_url="http://127.0.0.1:8000", raise_server_exceptions=False, client=THIS_PC)


@pytest.fixture
def no_db(tmp_path, monkeypatch):
    path = tmp_path / "trials.db"
    monkeypatch.setenv("BOD_DB_PATH", str(path))
    monkeypatch.setattr(data, "GRIDS", {"v1": data.GRIDS["v1"], "tiny": TINY})
    return path


@pytest.fixture(scope="session")
def filled_db(tmp_path_factory):
    path = tmp_path_factory.mktemp("log") / "trials.db"
    _sweep(path, OLD, TINY, "2026-01-01T00:00:00")
    _sweep(path, NEW, TINY, "2026-02-01T00:00:00")
    _sweep(path, HALF, TINY[:2], "2026-03-01T00:00:00")
    _sweep(path, None, TINY[:1], "2026-04-01T00:00:00")
    return path


@pytest.fixture
def db(no_db, filled_db):
    """A trial log of this test's own: a copy, so filling it takes no time."""
    shutil.copy(filled_db, no_db)
    return no_db


def _stub_report(monkeypatch, report=SAVED):
    """Skip the real maths when a test is about something else. Returns a list that
    fills with the tag of every build (an answer from memory adds nothing)."""
    built = []

    def build(tag, db, read_only):
        assert read_only is True
        built.append(tag)
        return {**report, "tag": tag, "num_trials": data.trial_counts(db)[tag]}

    monkeypatch.setattr(od, "report_for_tag", build)
    return built


def _get(client, url, status=200):
    """GET, parsed as STRICT JSON: a NaN or Infinity anywhere fails the test."""
    r = client.get(url)
    assert r.status_code == status, r.text
    return json.loads(r.text, parse_constant=lambda c: pytest.fail(f"{c} in the JSON of {url}"))


def _plain(x):
    """The same value after a trip through JSON (tuples become lists, and so on)."""
    return json.loads(json.dumps(x, allow_nan=False))


# --- health and sources ---

def test_health(client):
    assert _get(client, "/api/health") == {"status": "ok"}


def test_sources_list_complete_tags_newest_first_and_name_the_hidden_one(client, db):
    s = _get(client, "/api/sources")
    assert s["db_readable"] is True and s["live_problem"] is None
    assert s["tags"] == [{"tag": NEW, "trials": 3, "newest": "2026-02-01T00:00:00"},
                         {"tag": OLD, "trials": 3, "newest": "2026-01-01T00:00:00"}]
    assert s["hidden_tags_line"] == f"1 tag hidden: {HALF} (2 of 3 configs logged)"
    assert s["default"] == {"source": "live", "tag": NEW}


@pytest.mark.parametrize("kind, readable, reason, live_status", [
    ("missing", False, "No trial database was found at trials.db.", 503),
    ("broken", False, "The trial database could not be read", 503),
    ("empty", True, "no tagged trials", 404),
    ("incomplete", True, "no complete tag", 404),
])
def test_without_a_live_report_the_saved_one_opens_and_says_so(client, no_db, kind, readable, reason, live_status):
    if kind == "broken":
        no_db.write_text("this is not a database")
    elif kind == "empty":
        no_db.touch()
    elif kind == "incomplete":
        _sweep(no_db, HALF, TINY[:2], "2026-03-01T00:00:00")

    s = _get(client, "/api/sources")
    assert s["db_readable"] is readable and s["tags"] == [] and reason in s["live_problem"]
    assert s["default"] == {"source": "saved", "tag": None}

    r = _get(client, "/api/report")  # nothing picked: the server falls back
    assert r["source"] == "saved" and r["computed_at"] is None and r["report"] == SAVED
    assert "not a live report" in r["notice"] and reason in r["notice"]

    # asked for live by name: a clear error, never the saved report
    assert reason in _get(client, "/api/report?source=live", live_status)["detail"]
    assert no_db.exists() is (kind != "missing")  # looking never creates the file


# --- live report ---

def test_live_numbers_equal_report_for_tag(client, db):
    expected = od.report_for_tag(OLD, db, read_only=True)
    r = _get(client, f"/api/report?source=live&tag={OLD}")
    assert (r["source"], r["tag"], r["notice"]) == ("live", OLD, None)
    assert r["report"] == _plain(view.clean(expected))
    assert r["report"]["num_trials"] == 3 and r["report"]["metrics"]["pbo"]["value"] is not None
    assert pd.Timestamp(r["computed_at"]).tzinfo is not None  # a full time, not just HH:MM


def test_nothing_picked_means_the_newest_complete_tag(client, db, monkeypatch):
    _stub_report(monkeypatch)
    assert _get(client, "/api/report")["tag"] == NEW
    assert _get(client, "/api/report?source=live")["tag"] == NEW


def test_view_is_the_dashboard_helpers_and_nothing_else(client, db):
    r = _get(client, f"/api/report?tag={NEW}")
    rep, v = r["report"], r["view"]
    m, info = rep["metrics"], data.live_tags(db)[NEW]
    for card, name in zip(v["cards"], ("dsr", "pbo", "decay_ratio"), strict=True):
        model = f.card_model(name, m[name], rep["overall"]["driven_by"])
        assert card["name"] == name and {k: card[k] for k in model} == model
        assert card["grade"] == m[name]["grade"]  # never graded again
        assert card["cutoffs"] == f.threshold_caption(name, rep["thresholds"])
    assert v["verdict"]["label"] == rep["overall"]["label"] and v["verdict"]["text"] == rep["overall"]["verdict"]
    assert v["verdict"]["driven_by_title"] == f.metric_title(rep["overall"]["driven_by"])
    assert [(c["label"], c["value"]) for c in v["context"]] == f.context_strip(rep)
    assert [(w["source"], w["text"]) for w in v["overview"]["warnings"]] == f.combined_warnings(rep)
    dsr, pbo, wf = (m[k]["details"] for k in ("dsr", "pbo", "decay_ratio"))
    assert v["dsr"]["why"] == f.dsr_why(m["dsr"]) and v["dsr"]["lines"] == f.dsr_dual_lines(dsr)
    assert v["dsr"]["effective_n_caption"] == f.effective_n_caption(dsr)
    assert v["dsr"]["chart"] == charts.dsr_chart_data(dsr)
    assert v["pbo"]["bins"] == charts.lambda_bins(pbo["lambdas"])
    assert v["pbo"]["sentence"] == f.pbo_worse_sentence(pbo)
    assert v["pbo"]["bound_caption"] == f.lambda_bound_caption(pbo["num_strategies"])
    assert v["walk_forward"]["folds"] == f.fold_table(wf["folds"]) and len(wf["folds"]) > 0
    assert v["walk_forward"]["chart"] == charts.fold_chart_rows(wf["folds"])
    assert v["live_notes"] == [f"{f.coverage_text(info)}.", f.total_tries_note(3, data.log_totals(db)),
                               f.LIVE_WARNINGS_NOTE]
    assert v["ledger"] == {"tag": NEW, "message": None, "choices": []}  # the ledger follows the report
    assert v["footer"] == f.FOOTER


def test_live_mode_never_gives_an_all_clear():
    empty = {"metrics": {}}
    assert f.LIVE_WARNINGS_NOTE in view.overview(empty, is_live=True)["no_warnings_text"]
    assert view.overview(empty, is_live=False)["no_warnings_text"] == "No warnings in this report."


def test_extra_trials_are_warned_about_at_the_top(client, db, monkeypatch):
    _stub_report(monkeypatch)
    assert not any("extra trials" in a for a in _get(client, f"/api/report?tag={NEW}")["view"]["alerts"])
    _sweep(db, NEW, [TINY[0], {"lookback_weeks": 99}], "2026-02-02T00:00:00")
    extra = [a for a in _get(client, f"/api/report?tag={NEW}")["view"]["alerts"] if "extra trials" in a]
    assert len(extra) == 1 and "1 repeats params" in extra[0] and "1 outside its grid" in extra[0]


# --- memory: one build per tag ---

def test_a_report_is_kept_until_a_trial_is_added_or_refresh_is_asked(client, db, monkeypatch):
    built = _stub_report(monkeypatch)
    url = f"/api/report?source=live&tag={NEW}"
    first = _get(client, url)
    assert _get(client, url)["computed_at"] == first["computed_at"] and built == [NEW]
    _log(db, NEW, {"lookback_weeks": 99}, seed=9)
    assert _get(client, url)["report"]["num_trials"] == 4 and built == [NEW] * 2
    _sql(db, "UPDATE trials SET created_at = '2030-01-01' WHERE params LIKE '%99%'")  # same count, newer trial
    _get(client, url)
    assert built == [NEW] * 3
    _get(client, url + "&refresh=true")
    assert built == [NEW] * 4
    _get(client, f"/api/report?source=live&tag={OLD}")
    assert built == [NEW] * 4 + [OLD]  # each tag has its own report


def test_a_request_from_just_before_a_new_trial_does_not_build_again(client, db, monkeypatch):
    built = _stub_report(monkeypatch)
    before = reports.live_state()
    _log(db, NEW, {"lookback_weeks": 99}, seed=9)
    url = f"/api/report?source=live&tag={NEW}"
    _get(client, url)
    monkeypatch.setitem(main.app.dependency_overrides, reports.live_state, lambda: before)
    assert _get(client, url)["report"]["num_trials"] == 4 and built == [NEW]


@pytest.mark.parametrize("query", ["", "&refresh=true"])
def test_two_requests_at_once_build_the_report_once(client, db, monkeypatch, query):
    url = f"/api/report?source=live&tag={NEW}{query}"
    builds, answers, arrived = [], [], threading.Semaphore(0)

    class CountingLock:
        """A real lock that also counts the requests that have reached it."""

        def __init__(self):
            self.lock = threading.Lock()

        def __enter__(self):
            arrived.release()
            self.lock.acquire()

        def __exit__(self, *exc):
            self.lock.release()

    def slow(tag, *args, **kwargs):
        builds.append(tag)
        assert arrived.acquire(timeout=30) and arrived.acquire(timeout=30)  # by now both requests are in
        return {**SAVED, "tag": tag, "num_trials": 4}

    monkeypatch.setattr(reports, "Lock", CountingLock)
    if query:  # an older report (3 trials) is in memory, and both requests want a new one
        _stub_report(monkeypatch)
        assert _get(client, url)["report"]["num_trials"] == 3 and arrived.acquire(timeout=30)
    monkeypatch.setattr(od, "report_for_tag", slow)

    threads = [threading.Thread(target=lambda: answers.append(_get(client, url))) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    assert builds == [NEW] and [a["report"]["num_trials"] for a in answers] == [4, 4]
    assert answers[0] == answers[1]


def test_a_failed_build_is_not_kept(client, db, monkeypatch):
    def broken(*args, **kwargs):
        raise ValueError("cannot build a report for tag 'x': DSR has nothing to work with")

    monkeypatch.setattr(od, "report_for_tag", broken)
    assert "DSR has nothing to work with" in _get(client, f"/api/report?tag={NEW}", 422)["detail"]
    _stub_report(monkeypatch)  # whatever was wrong is fixed: the next request builds
    assert _get(client, f"/api/report?tag={NEW}")["report"]["num_trials"] == 3


# --- saved report ---

def test_saved_report_shows_the_fixture_and_invents_nothing(client, no_db):
    r = _get(client, "/api/report?source=saved")
    v = r["view"]
    assert r["report"] == SAVED and r["tag"] == SAVED["tag"]
    assert not {"num_trials", "winner_sharpe_annualized"} & set(r["report"])  # live-only keys stay absent
    assert v["live_notes"] == []
    assert (v["verdict"]["label"], v["verdict"]["driven_by"]) == ("FAIL", "dsr")
    dsr, pbo, decay = v["cards"]
    assert (dsr["value_text"], dsr["word"], dsr["is_driver"]) == ("0.01", "FAIL", True)
    assert (pbo["value_text"], pbo["word"], pbo["style"], pbo["grade"]) == (
        "0.49", "Strategies indistinguishable", "unknown", "red")
    assert (decay["value_text"], decay["word"], decay["low_evidence_note"]) == ("0.63", "WARN", None)
    assert v["pbo"]["no_diff_text"] == f.NO_DIFF_EXPLAINED
    assert v["pbo"]["sentence"].startswith("In 6341 of 12870 splits")
    assert v["dsr"]["gap_text"] == "Gap (winner minus luck-only bar): -0.830 annualized"
    assert len(v["overview"]["warnings"]) == 6  # 1 DSR + 1 PBO + 4 data
    assert v["overview"]["warnings_heading"].endswith("(6)")
    assert v["alerts"] == ["Warnings — read the verdict with care. 4 data warnings, see Overview."]
    assert v["ledger"] == {"tag": None, "message": "No trial database to show.", "choices": []}


def test_saved_report_next_to_another_log_warns_about_both_mismatches(client, db):
    r = _get(client, "/api/report?source=saved")
    assert "not a live report" in r["notice"] and "There is no live report" not in r["notice"]  # live works here
    v = r["view"]
    assert "DSR trial count (256) and ledger count (0) disagree." in v["alerts"]
    choices = {c["tag"]: c for c in v["ledger"]["choices"]}
    assert list(choices) == [OLD, NEW, HALF] and v["ledger"]["tag"] == OLD  # untagged trials cannot be opened
    assert choices[NEW]["trials"] == 3
    assert choices[NEW]["banner"] == f"This report was computed for tag {SAVED['tag']}. You are viewing tag {NEW}."


def test_saved_report_opens_its_own_ledger_when_the_log_has_it(client, db):
    _sql(db, "UPDATE trials SET tag = ? WHERE tag = ?", (SAVED["tag"], HALF))
    ledger = _get(client, "/api/report?source=saved")["view"]["ledger"]
    assert ledger["tag"] == SAVED["tag"]
    assert [c["banner"] for c in ledger["choices"] if c["tag"] == SAVED["tag"]] == [None]


# --- cards for missing values ---

def _report(pbo=0.05, decay=0.9, num_folds=8, num_strategies=16):
    return od.generate_health_report(
        {"dsr": 0.99, "raw_sharpe": 0.1, "expected_max_sr": 0.05, "sharpe_std_error": 0.02, "overfitting_gap": 0.05,
         "num_trials": 256, "num_trials_effective": 14, "periods_per_year": 52, "warnings": []},
        {"pbo": pbo, "lambdas": [0.5, -0.2], "num_combinations": 2, "num_strategies": num_strategies, "warnings": []},
        {"folds": None, "decay_ratio": decay, "num_folds": num_folds, "warnings": []})


def test_missing_value_low_evidence_and_too_few_strategies():
    _, pbo, decay = view.build_view(_report(decay=None, num_folds=4), None)["cards"]
    assert (decay["value_text"], decay["word"], decay["style"]) == ("n/a", "N/A", "unknown") and decay["reason"]
    assert decay["low_evidence_note"] == "Low evidence: fewer than 5 folds."
    assert pbo["word"] == "PASS"
    v = view.build_view(_report(num_strategies=1), None)
    assert v["cards"][1]["reason"] == "Needs at least 2 strategies."
    assert v["pbo"]["sentence"] is None and v["pbo"]["bins"] == []  # no numbers next to "needs 2"


# --- NaN and infinity ---

def test_clean_turns_nan_and_infinity_into_none_at_any_depth():
    nan, inf = float("nan"), float("inf")
    assert view.clean({"a": nan, "b": [1.5, inf, {"c": (-inf, "nan")}], "d": np.float64("nan"), "e": True}) == {
        "a": None, "b": [1.5, None, {"c": [None, "nan"]}], "d": None, "e": True}
    out = view.clean([np.int64(3), np.float64(0.5), np.bool_(True)])
    assert out == [3, 0.5, True] and [type(x) for x in out] == [int, float, bool]


def test_nan_and_infinity_in_a_report_reach_the_browser_as_null(client, db, monkeypatch):
    bad = copy.deepcopy(SAVED)
    bad["metrics"]["decay_ratio"]["value"] = float("nan")
    bad["metrics"]["dsr"]["value"] = float("inf")
    bad["metrics"]["dsr"]["details"]["raw_sharpe_annualized"] = float("-inf")
    bad["metrics"]["decay_ratio"]["details"]["folds"][0]["oos_sharpe"] = np.float64("nan")
    _stub_report(monkeypatch, bad)
    r = _get(client, f"/api/report?tag={NEW}")  # _get fails on any NaN in the body
    m = r["report"]["metrics"]
    assert m["decay_ratio"]["value"] is None and m["dsr"]["value"] is None
    assert m["decay_ratio"]["details"]["folds"][0]["oos_sharpe"] is None
    dsr, _, decay = r["view"]["cards"]
    assert dsr["value_text"] == decay["value_text"] == "n/a" and dsr["reason"] and decay["reason"]
    assert r["view"]["dsr"]["chart"]["unit"] == "weekly"  # half a pair is no pair: falls back, labelled
    first_fold = [row for row in r["view"]["walk_forward"]["chart"] if row["fold"] == 1]
    assert [row["window"] for row in first_fold] == ["In-sample"]  # left out, never drawn as 0


# --- ledger ---

def test_ledger_is_every_trial_best_first_with_counts_for_all_tags(client, db):
    first, second, third = [t for t in od.get_all_trials(NEW, db)["trial_id"]]
    for trial_id, sharpe, params in ((first, 0.5, '{"a": 1}'), (second, 1.2, '{"value_proxy": "x"}'),
                                     (third, float("inf"), "{broken")):
        _sql(db, "UPDATE trials SET sharpe_ratio = ?, params = ? WHERE trial_id = ?", (sharpe, params, trial_id))
    got = _get(client, f"/api/ledger?tag={NEW}")
    assert got["tag"] == NEW
    assert [t["trial_id"] for t in got["trials"]] == [third, second, first]
    assert [t["sharpe_ratio"] for t in got["trials"]] == [None, 1.2, 0.5]  # infinity became null
    assert {t["sharpe_basis"] for t in got["trials"]} == {"annualized"}
    assert [t["proxy"] for t in got["trials"]] == ["", data.PROXY_BADGE, ""]
    assert got["trials"][0]["params_error"].startswith("unreadable") and got["trials"][1]["params_error"] is None
    assert got["notes"] == ["1 trials use a price-reversal proxy for 'value', not real fundamentals.",
                            "1 trials have unreadable params (see the params_error column)."]
    assert {c["tag"]: c["trials"] for c in got["trials_per_tag"]} == {None: 1, OLD: 3, NEW: 3, HALF: 2}


def test_ledger_can_open_an_incomplete_tag(client, db):
    assert len(_get(client, f"/api/ledger?tag={HALF}")["trials"]) == 2


# --- errors, in words a user can read ---

def test_unknown_and_incomplete_tags(client, db):
    assert "nope" in _get(client, "/api/report?source=live&tag=nope", 404)["detail"]
    assert "nope" in _get(client, "/api/ledger?tag=nope", 404)["detail"]
    assert "2 of 3 configs logged" in _get(client, f"/api/report?source=live&tag={HALF}", 409)["detail"]


def test_unreadable_settings_are_explained_in_plain_words(client, db):
    _log(db, NEW, {"lookback_weeks": 99}, seed=9)
    _sql(db, "UPDATE trials SET params = '{broken' WHERE params LIKE '%99%'")
    detail = _get(client, f"/api/report?tag={NEW}", 422)["detail"]
    assert NEW in detail and "settings cannot be read" in detail and "double quotes" not in detail


def test_a_missing_saved_example_is_not_blamed_on_the_database(client, db, tmp_path, monkeypatch):
    monkeypatch.setattr(reports, "SAVED_REPORT", tmp_path / "gone.json")
    detail = _get(client, "/api/report?source=saved", 500)["detail"]
    assert "saved example" in detail and "database" not in detail


def test_ledger_without_a_database(client, no_db):
    assert "No trial database was found" in _get(client, f"/api/ledger?tag={NEW}", 503)["detail"]


@pytest.mark.parametrize("url, word", [("/api/report?source=psx", "source"), ("/api/ledger", "tag"),
                                       ("/api/report?refresh=maybe", "refresh")])
def test_bad_input_gets_one_readable_sentence(client, db, url, word):
    detail = _get(client, url, 422)["detail"]
    assert isinstance(detail, str) and word in detail


def test_a_tag_with_the_saved_report_is_refused_not_ignored(client, db):
    assert "saved" in _get(client, f"/api/report?source=saved&tag={NEW}", 400)["detail"]


def test_a_crash_shows_no_stack_trace(client, db, monkeypatch):
    def crash(*args, **kwargs):
        raise RuntimeError("secret detail")

    monkeypatch.setattr(od, "report_for_tag", crash)
    detail = _get(client, f"/api/report?tag={NEW}", 500)["detail"]
    assert "secret" not in detail and "Traceback" not in detail and "went wrong" in detail


# --- safety: read-only, local only, no file paths ---

def _files(folder):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(folder).iterdir()}


def test_no_request_changes_the_database(client, db):
    before = _files(db.parent)
    for url in ("/api/health", "/api/sources", "/api/report", f"/api/report?tag={OLD}&refresh=true",
                "/api/report?source=saved", f"/api/ledger?tag={NEW}",
                f"/api/what-if?source=live&tag={OLD}&check=dsr&low=0.1&high=0.2"):
        _get(client, url)
    assert _files(db.parent) == before  # same bytes, and no extra file next to it


@pytest.mark.skipif(not data.DEFAULT_DB.is_file(), reason="real data/psx_trials.db not on this machine")
def test_the_real_database_is_only_read(client, monkeypatch):
    monkeypatch.delenv("BOD_DB_PATH", raising=False)
    before = hashlib.sha256(data.DEFAULT_DB.read_bytes()).hexdigest()
    tag = _get(client, "/api/sources")["default"]["tag"]
    assert len(_get(client, f"/api/ledger?tag={tag}")["trials"]) == data.trial_counts(data.DEFAULT_DB)[tag]
    assert hashlib.sha256(data.DEFAULT_DB.read_bytes()).hexdigest() == before


def test_only_get_only_local_and_only_these_inputs(client):
    paths = main.app.openapi()["paths"]
    assert all(list(methods) == ["get"] for methods in paths.values())
    inputs = {p["name"] for methods in paths.values() for p in methods["get"].get("parameters", [])}
    assert inputs == {"source", "tag", "refresh", "check", "low", "high"}  # no file path can be sent
    assert client.post("/api/report").status_code == 405
    assert client.get("/api/health", headers={"host": "evil.example"}).status_code == 400
    assert client.get("/docs").status_code == client.get("/redoc").status_code == 404  # they load outside scripts


@pytest.mark.parametrize("address, status", [("127.0.0.1", 200), ("::1", 200), ("192.168.1.50", 403)])
def test_other_computers_get_nothing_even_if_they_claim_to_be_local(db, address, status):
    asker = TestClient(main.app, base_url="http://localhost:8000", client=(address, 50000))
    for url in ("/api/health", "/api/sources", f"/api/ledger?tag={NEW}"):
        assert asker.get(url).status_code == status, url


@pytest.mark.parametrize("site, status", [("same-origin", 200), ("none", 200), ("same-site", 403), ("cross-site", 403)])
def test_another_web_site_cannot_start_a_slow_build(client, db, monkeypatch, site, status):
    built = _stub_report(monkeypatch)
    answer = client.get(f"/api/report?tag={NEW}&refresh=true", headers={"sec-fetch-site": site})
    assert answer.status_code == status and built == ([NEW] if status == 200 else [])


def test_a_link_on_another_site_may_open_the_page(client, tmp_path, monkeypatch):
    monkeypatch.setattr(main, "WEB_DIST", tmp_path)
    (tmp_path / "index.html").write_text("<title>hello</title>")
    assert client.get("/", headers={"sec-fetch-site": "cross-site"}).status_code == 200


# --- the page itself ---

def test_page_is_served_once_built_and_says_how_to_build_it_before(client, tmp_path, monkeypatch):
    monkeypatch.setattr(main, "WEB_DIST", tmp_path)
    missing = client.get("/")
    assert missing.status_code == 503 and "npm run build" in missing.text
    (tmp_path / "index.html").write_text("<title>hello</title>")
    page = client.get("/")
    assert page.status_code == 200 and "hello" in page.text and page.headers["cache-control"] == "no-cache"
    assert "default-src 'self'" in page.headers["content-security-policy"]  # runs only its own files


def test_sentences_shared_with_the_streamlit_panel_have_not_drifted():
    """health_panel.py writes these inline, so view.py has its own copy. Same words in both, or this fails."""
    panel = (reports.ROOT / "dashboard" / "health_panel.py").read_text(encoding="utf-8")
    ours = Path(view.__file__).read_text(encoding="utf-8")
    for words in ("trials use a price-reversal proxy for 'value', not real fundamentals.",
                  "trials have unreadable params (see the params_error column).",
                  "Gap (winner minus luck-only bar): ", "No warnings from the three checks. ",
                  "No warnings in this report.", "Low evidence: fewer than "):
        assert words in panel and words in ours, words
