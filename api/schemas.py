"""The exact shape of every answer. web/src/api.ts mirrors these classes."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

Source = Literal["live", "saved"]
Check = Literal["dsr", "pbo", "decay_ratio"]


class Shape(BaseModel):
    model_config = ConfigDict(extra="forbid")  # an unlisted field is an error, never silently dropped


class Health(Shape):
    status: Literal["ok"]


# --- /api/sources ---

class TagInfo(Shape):
    tag: str
    trials: int
    newest: str  # when its newest trial was logged, UTC


class Choice(Shape):
    source: Source
    tag: str | None


class Sources(Shape):
    db_readable: bool
    live_problem: str | None  # why no live report is possible, if so
    tags: list[TagInfo]  # complete tags only, newest first
    hidden_tags_line: str | None
    default: Choice


# --- /api/report ---

class Verdict(Shape):
    grade: str
    label: str
    driven_by: str
    driven_by_title: str
    text: str


class Card(Shape):
    name: str
    title: str
    grade: str  # the report's grade, untouched
    style: str  # which colour and icon to use: green, yellow, red or unknown
    word: str
    icon: str
    color: str
    value_text: str
    verdict: str
    warnings: list[str]
    sub_line: str
    is_driver: bool
    reason: str | None
    low_evidence: bool
    low_evidence_note: str | None
    cutoffs: str


class Zone(Shape):
    grade: str
    word: str


class WhatIf(Shape):
    """One block of sliders. In a report: its own cutoffs. From /api/what-if: the reader's."""
    name: str
    title: str
    reason: str | None  # why there is nothing to compare, if so
    caution: str | None  # always shown, whatever the cutoffs say
    value_text: str
    marker: float | None  # where the number sits on the 0 to 1 strip
    zones: list[Zone]  # from left to right
    low: float  # the two cutoffs, lowest first
    high: float
    low_label: str
    high_label: str
    caption: str
    line: str | None  # what these cutoffs would say; None = nothing moved


class LabelledValue(Shape):
    label: str
    value: str


class Explainer(Shape):
    title: str
    text: str


class SourcedWarning(Shape):
    source: str
    text: str


class Overview(Shape):
    explainers: list[Explainer]
    history_note: str
    warnings_heading: str | None
    warnings: list[SourcedWarning]
    no_warnings_text: str | None


class DsrLine(Shape):
    text: str
    headline: bool


class DsrBar(Shape):
    bar: str
    sharpe: float


class DsrChart(Shape):
    rows: list[DsrBar]
    unit: str
    gap: float | None
    note: str | None


class DsrTab(Shape):
    why: str | None
    lines: list[DsrLine]
    effective_n_caption: str | None
    chart: DsrChart
    gap_text: str | None


class LambdaBin(Shape):
    start: float
    end: float
    count: int
    worse: bool


class PboTab(Shape):
    diagnosis: str | None
    no_diff_text: str | None
    sentence: str | None
    bins: list[LambdaBin]
    bound_caption: str | None


class FoldBar(Shape):
    fold: int | None
    window: str
    sharpe: float


class WalkForwardTab(Shape):
    swing_note: str
    sharpe_unit: str
    folds: list[dict[str, str | int | float | None]]  # keys are the table's column titles
    chart: list[FoldBar]


class LedgerChoice(Shape):
    tag: str
    trials: int
    banner: str | None  # set when this tag is not the report's own


class LedgerLink(Shape):
    tag: str | None
    message: str | None  # why there is no ledger to open, if so
    choices: list[LedgerChoice]


class View(Shape):
    verdict: Verdict
    alerts: list[str]
    cards: list[Card]
    live_notes: list[str]
    what_if: list[WhatIf]
    context: list[LabelledValue]
    overview: Overview
    dsr: DsrTab
    pbo: PboTab
    walk_forward: WalkForwardTab
    ledger: LedgerLink
    footer: str


class Report(Shape):
    source: Source
    tag: str | None
    computed_at: str | None  # None for the saved example: its file does not say
    notice: str | None
    report: dict[str, Any]  # the raw report, see DATA_CONTRACT.md
    view: View


# --- /api/ledger ---

class TagCount(Shape):
    tag: str | None  # None = trials logged without a tag
    trials: int


class Trial(Shape):
    trial_id: str
    created_at: str
    params: str  # as logged, even if it is broken JSON
    sharpe_ratio: float | None
    sharpe_basis: str
    annualized_return: float | None
    volatility: float | None
    max_drawdown: float | None
    num_observations: int
    start_date: str
    end_date: str
    proxy: str
    params_error: str | None


class SharpeBin(Shape):
    start: float
    end: float
    count: int
    best: bool


class SharpeHistogram(Shape):
    unit: str | None  # from sharpe_basis
    bins: list[SharpeBin]
    best: float | None
    best_text: str | None
    missing_text: str | None  # how many trials had no Sharpe
    message: str | None  # why there is no chart, if so


class Ledger(Shape):
    tag: str
    trials_per_tag: list[TagCount]
    notes: list[str]
    histogram: SharpeHistogram
    trials: list[Trial]  # best Sharpe first
