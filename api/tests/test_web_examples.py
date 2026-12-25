"""Real answers of the API, saved in a file that the web tests read.

The web tests never start Python. This test keeps their file honest: it fails
as soon as the API answers anything else. After a wanted change, write the
file again with:

    python -m api.tests.test_web_examples
"""

import json
import os
import tempfile
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

import overfitting_detector as od
from api import main, reports
from api.tests.test_api import THIS_PC, _report
from dashboard.formatting import LIMITATIONS_URL
from engine.sweep import GRIDS, build_grid
from overfitting_detector.trial_log import _connect

WEB = reports.ROOT / "web" / "src"
EXAMPLES = WEB / "test" / "api_examples.json"

SAVED = reports.saved_report()
FULL = SAVED["tag"]  # every config of its grid is logged
OLDER = "psx_momentum_v4_value_kse100_liquid_starter_2026-09-01"  # complete too
HALF = "psx_momentum_v3_kse100_liquid_starter_2026-10-04"  # the newest, but only a few configs


def _row(tag, day, i, params, sharpe):
    """One line of the trials table, with a fixed id and date."""
    return (f"{tag}-{i}", f"{day}T09:00:00+00:00", '["momentum"]', params, "2016-10-07", "2026-09-18", "weekly", 0.0,
            sharpe, "annualized", 52, 0.081, 0.142, -0.213, -0.4, 5.1, 517, tag)


def _fill(db: Path) -> None:
    rows = [_row(tag, day, i, json.dumps(config), 0.5)
            for tag, day, grid in ((FULL, "2026-10-03", "v5_combo"), (OLDER, "2026-09-01", "v4_value"))
            for i, config in enumerate(build_grid(GRIDS[grid]))]
    a, b, c, _ = (json.dumps(p) for p in build_grid(GRIDS["v3"])[:4])
    proxied = json.dumps({"factor": "value", "value_proxy": "long_horizon_reversal"})
    for i, (params, sharpe) in enumerate([(a, 0.41), (proxied, 1.23), (b, float("inf")), ("{broken", -0.87), (c, 0.9)]):
        rows.append(_row(HALF, "2026-10-04", i, params, sharpe))
    with _connect(db) as conn:
        conn.executemany(f"INSERT INTO trials VALUES ({','.join('?' * 18)})", rows)
        conn.commit()


def _stub(tag, db, read_only):
    """No maths here. FULL gets the saved v5 report, plus the keys only a live report has
    and minus the warnings a trial log cannot know. OLDER gets a report without a decay ratio."""
    if tag == OLDER:
        report = _report(decay=None, num_folds=4)
    else:
        report = {k: v for k, v in SAVED.items() if k not in ("data_warnings", "sweep_warnings")}
    dsr = report["metrics"]["dsr"]["details"]
    return {**report, "tag": tag, "num_trials": dsr["num_trials_raw"],
            "winner_sharpe_annualized": dsr["raw_sharpe_annualized"]}


def _answers(folder: Path) -> dict:
    db, client = folder / "trials.db", TestClient(main.app, base_url="http://127.0.0.1:8000", client=THIS_PC)
    _fill(db)

    def ask(url):
        response = client.get(url)
        assert response.status_code == 200, response.text
        return response.json()

    with mock.patch.dict(os.environ, BOD_DB_PATH=str(db)), mock.patch.object(od, "report_for_tag", _stub):
        answers = {
            "sources": ask("/api/sources"),
            "live": ask("/api/report"),
            "missing_value": ask(f"/api/report?tag={OLDER}"),
            "saved": ask("/api/report?source=saved"),
            "what_if": ask(f"/api/what-if?source=live&tag={FULL}&check=dsr&low=0&high=0.01"),
            "ledger": ask(f"/api/ledger?tag={HALF}"),
        }
    with mock.patch.dict(os.environ, BOD_DB_PATH=str(folder / "empty" / "trials.db")):
        answers |= {"sources_no_db": ask("/api/sources"), "saved_no_db": ask("/api/report")}

    for answer in answers.values():
        if answer.get("computed_at"):
            answer["computed_at"] = "2026-10-04T15:30:00+05:00"  # else the file changes every second
        if "report" in answer:  # thousands of numbers the page never reads: it draws view.pbo.bins
            answer["report"]["metrics"]["pbo"]["details"]["lambdas"] = []
    return answers


def test_web_tests_read_what_the_api_answers_today(tmp_path):
    saved = json.loads(EXAMPLES.read_text(encoding="utf-8"))
    assert saved == _answers(tmp_path), "Old examples. Run: python -m api.tests.test_web_examples"


def test_the_page_links_the_same_limitations_as_the_reports():
    assert LIMITATIONS_URL in (WEB / "content.ts").read_text(encoding="utf-8")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        text = json.dumps(_answers(Path(tmp)), indent=1, ensure_ascii=False)
    EXAMPLES.write_text(text + "\n", encoding="utf-8", newline="\n")
