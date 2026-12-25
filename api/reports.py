"""Where a report comes from: built from the trial log and kept in memory, or
the saved example that ships with the project. The log is only opened read-only."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import NamedTuple

import pandas as pd

import overfitting_detector as od
from api.view import clean
from dashboard import data

ROOT = Path(__file__).resolve().parents[1]
SAVED_REPORT = ROOT / "dashboard" / "tests" / "fixtures" / "v5_report_16.json"
DB_ERRORS = (FileNotFoundError, sqlite3.Error, pd.errors.DatabaseError)


class LiveState(NamedTuple):
    """What the trial log can offer right now."""

    db: Path
    readable: bool
    tags: dict[str, dict]  # complete tags, newest first (see data.live_tags)
    hidden: dict[str, dict]  # every other tag
    problem: str | None  # why there is no live report, in one sentence


class Build(NamedTuple):
    version: tuple[int, str]  # (trial count, newest trial): one more trial means a new report
    report: dict
    computed_at: str


_builds: dict[tuple[str, str], Build] = {}  # (database, tag) -> its latest build
_locks: dict[tuple[str, str], Lock] = {}


def db_path() -> Path:
    """Chosen by whoever starts the server (BOD_DB_PATH), never by the browser."""
    return Path(os.environ.get("BOD_DB_PATH") or data.DEFAULT_DB).resolve()


def db_problem(error: Exception) -> str:
    """One plain sentence, without the full path on this computer."""
    if isinstance(error, FileNotFoundError):
        path = db_path()
        shown = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.name
        return f"No trial database was found at {shown}."
    return f"The trial database could not be read: {error.__cause__ or error}."


def live_state() -> LiveState:
    db = db_path()
    try:
        tags = data.live_tags(db)
    except DB_ERRORS as e:
        return LiveState(db, False, {}, {}, db_problem(e))
    complete = {t: info for t, info in tags.items() if data.is_complete(info)}
    hidden = {t: info for t, info in tags.items() if t not in complete}
    problem = None
    if not tags:
        problem = "The trial database has no tagged trials yet."
    elif not complete:
        problem = "The trial database has no complete tag to report on."
    return LiveState(db, True, complete, hidden, problem)


def _version(db: Path, tag: str) -> tuple[int, str]:
    with data.connect_ro(db) as conn:
        return conn.execute("SELECT COUNT(*), MAX(created_at) FROM trials WHERE tag = ?", (tag,)).fetchone()


def live_report(db: Path, tag: str, refresh: bool = False) -> Build:
    """The report for one complete tag, built once (about 30 s) and then kept in memory.

    One build per tag at a time: a request that arrives during a build waits
    and gets that same result, even if it asked for a refresh.
    """
    key = (str(db), tag)
    before = _builds.get(key)
    with _locks.setdefault(key, Lock()):
        version = _version(db, tag)  # read after the wait: a trial may have come in meanwhile
        kept = _builds.get(key)
        if kept and kept.version == version and (not refresh or kept is not before):
            return kept
        report = clean(od.report_for_tag(tag, db, read_only=True))
        build = Build(version, report, datetime.now().astimezone().isoformat(timespec="seconds"))
        _builds[key] = build
        return build


def kept_report(tag: str) -> dict | None:
    """The report already in memory for a tag. Never builds one and never opens the database."""
    kept = _builds.get((str(db_path()), tag))
    return kept and kept.report


def saved_report() -> dict:
    return clean(json.loads(SAVED_REPORT.read_text(encoding="utf-8")))
