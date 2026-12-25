"""Read-only web API for the Backtest Health page.

    uvicorn api.main:app --host 127.0.0.1 --port 8000

No statistics here: reports come from report_for_tag(), words and chart rows
from dashboard/. Every route is a GET, the trial log is only ever opened
read-only, and the browser can pick a tag but never a file.

Routes are plain `def`, not `async def`, on purpose: a build is 30 seconds of
blocking work, and FastAPI runs plain functions in threads so the rest of the
server keeps answering.
"""

from __future__ import annotations

import json
import mimetypes
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

from api import reports, schemas
from api.view import build_view, clean, ledger_notes, saved_notice, sharpe_histogram, what_if
from dashboard import data
from dashboard.formatting import coverage_text, hidden_tags_line

WEB_DIST = reports.ROOT / "web" / "dist"
NOT_BUILT = ("The web page is not built yet. In the web folder run:\n"
             "    npm install\n    npm run build\nThen reload this page.")
PAGE_HEADERS = {
    # Check for a newer build every time, so an old page never asks for deleted files.
    "Cache-Control": "no-cache",
    # The page may only use its own files, and no other site may put it in a frame.
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; "
                               "frame-ancestors 'none'",
}

# Some Windows setups list .js as text/plain, and browsers then refuse to run it.
mimetypes.add_type("text/javascript", ".js")


def _only_this_computer(request: Request) -> None:
    """Refuse other computers, however the server was started and whatever host name they
    claim. Refuse other web sites too: a page you visit could ask for one slow build after another."""
    is_local = request.client is not None and request.client.host in ("127.0.0.1", "::1")
    is_other_site = request.headers.get("sec-fetch-site") in ("same-site", "cross-site")
    if not is_local or (is_other_site and request.url.path.startswith("/api/")):
        raise HTTPException(403, "This server only answers its own page, on the computer it runs on.")


router = APIRouter(dependencies=[Depends(_only_this_computer)])
Live = Annotated[reports.LiveState, Depends(reports.live_state)]


@router.get("/api/health", response_model=schemas.Health)
def health() -> dict:
    return {"status": "ok"}


@router.get("/api/sources", response_model=schemas.Sources)
def sources(live: Live) -> dict:
    """What can be shown: the complete tags, why others are hidden, and what opens first."""
    newest = next(iter(live.tags), None)
    return {
        "db_readable": live.readable,
        "live_problem": live.problem,
        "tags": [{"tag": t, "trials": i["trials"], "newest": i["newest"]} for t, i in live.tags.items()],
        "hidden_tags_line": hidden_tags_line(live.hidden),
        "default": {"source": "live" if newest else "saved", "tag": newest},
    }


@router.get("/api/report", response_model=schemas.Report)
def report(live: Live, source: schemas.Source | None = None, tag: str | None = None, refresh: bool = False) -> dict:
    """source=live: the report for `tag`, or for the newest complete tag. source=saved: the
    saved example. No source: live if possible, else the saved example, which says so."""
    if source is None:
        source = "live" if tag or live.tags else "saved"
    if source == "live":
        return _live_answer(live, tag, refresh)
    saved = _saved_report(tag)
    counts = data.trial_counts(live.db) if live.readable else None
    return {"source": "saved", "tag": saved.get("tag"), "computed_at": None, "notice": saved_notice(live.problem),
            "report": saved, "view": build_view(saved, counts)}


@router.get("/api/what-if", response_model=schemas.WhatIf)
def what_if_answer(source: schemas.Source, check: schemas.Check, low: float, high: float,
                   tag: str | None = None) -> dict:
    """What one check would say with other cutoffs. Words only: no report is built or changed,
    and a live report must already be in memory (the page has just shown it)."""
    if source == "saved":
        shown = _saved_report(tag)
    elif not tag:
        raise HTTPException(400, "Say which tag the live report is for.")
    else:
        shown = reports.kept_report(tag)
    if shown is None:
        raise HTTPException(404, f"There is no live report for tag {tag} in memory. Press Refresh to build it.")
    try:
        return what_if(check, shown, (low, high))
    except ValueError as e:  # written for the user to read
        raise HTTPException(422, str(e)) from e


@router.get("/api/ledger", response_model=schemas.Ledger)
def ledger(tag: str) -> dict:
    """Every trial logged under one tag, best Sharpe first, plus the trials per tag."""
    db = reports.db_path()
    counts = data.trial_counts(db)
    if tag not in counts:
        raise HTTPException(404, _no_such_tag(tag))
    trials = data.load_ledger(db, tag)
    return {
        "tag": tag,
        "trials_per_tag": [{"tag": t, "trials": n} for t, n in counts.items()],
        "notes": ledger_notes(trials),
        "histogram": sharpe_histogram(trials),
        "trials": clean(trials.to_dict("records")),
    }


@router.get("/", include_in_schema=False)
def page() -> Response:
    index = WEB_DIST / "index.html"
    if not index.is_file():
        return PlainTextResponse(NOT_BUILT, 503)
    return FileResponse(index, headers=PAGE_HEADERS)


def _saved_report(tag: str | None) -> dict:
    if tag:
        raise HTTPException(400, "The saved example has its own tag, so leave tag out or use source=live.")
    try:
        return reports.saved_report()
    except FileNotFoundError as e:  # said here, or _db_unreadable would blame the trial database
        raise HTTPException(500, "The saved example is missing from the project folder.") from e


def _live_answer(live: reports.LiveState, tag: str | None, refresh: bool) -> dict:
    if not live.readable:
        raise HTTPException(503, live.problem)
    tag = tag or next(iter(live.tags), None)
    if tag is None:
        raise HTTPException(404, live.problem)
    if tag in live.hidden:
        raise HTTPException(409, f"Tag {tag} is hidden from live reports: {coverage_text(live.hidden[tag])}.")
    if tag not in live.tags:
        raise HTTPException(404, _no_such_tag(tag))
    try:
        build = reports.live_report(live.db, tag, refresh)
    except json.JSONDecodeError as e:
        raise HTTPException(
            422, f"Tag {tag} has a trial whose settings cannot be read, so its report cannot be built. "
                 "To see which trial, open the saved example and pick this tag in the trial ledger.") from e
    except ValueError as e:  # report_for_tag() writes these for the user to read
        raise HTTPException(422, f"Could not build the live report: {e}") from e
    view = build_view(build.report, data.trial_counts(live.db), live=(live.tags[tag], data.log_totals(live.db)))
    return {"source": "live", "tag": tag, "computed_at": build.computed_at, "notice": None,
            "report": build.report, "view": view}


def _no_such_tag(tag: str) -> str:
    return f"There is no tag {tag} in the trial database."


# --- errors: one sentence for the user, never a stack trace ---

def _bad_input(request: Request, error: RequestValidationError) -> JSONResponse:
    names = ", ".join(sorted({str(e["loc"][-1]) for e in error.errors()}))
    return JSONResponse({"detail": f"Missing or wrong value for: {names}."}, 422)


def _db_unreadable(request: Request, error: Exception) -> JSONResponse:
    return JSONResponse({"detail": reports.db_problem(error)}, 503)


def _crash(request: Request, error: Exception) -> JSONResponse:
    # uvicorn still prints the full error in the terminal
    return JSONResponse({"detail": "Something went wrong on the server. Its terminal window shows the details."}, 500)


def create_app() -> FastAPI:
    app = FastAPI(title="Backtest Health API", description="Read-only. Reports come from the trial log.",
                  docs_url=None, redoc_url=None)  # these two pages would load scripts from the internet
    # No web site can point its own name at this computer and read along.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    app.add_exception_handler(RequestValidationError, _bad_input)
    for kind in reports.DB_ERRORS:
        app.add_exception_handler(kind, _db_unreadable)
    app.add_exception_handler(Exception, _crash)
    app.include_router(router)
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets", check_dir=False), name="assets")
    return app


app = create_app()
