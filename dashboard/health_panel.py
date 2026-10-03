"""Streamlit view of one Backtest Health Report. Pure presentation.

RULE: zero statistics in this file. If a number is not already in the
report dict from report.generate_health_report(), it is not shown.
"""

from __future__ import annotations

import json
from html import escape

import altair as alt
import pandas as pd
import streamlit as st

from dashboard.charts import dsr_chart_data, fold_chart_rows, lambda_bins
from dashboard.formatting import (
    card_model,
    collect_warnings,
    context_strip,
    count_mismatch_note,
    FOLD_SHARPE_UNIT,
    FOLD_SWING_NOTE,
    NO_DIFF_EXPLAINED,
    dsr_dual_lines,
    dsr_why,
    effective_n_caption,
    fold_table,
    lambda_bound_caption,
    pbo_worse_sentence,
    format_value,
    grade_color,
    grade_emoji,
    has_insufficient_history,
    metric_title,
    threshold_caption,
)


def _banner(text: str, color: str) -> None:
    st.markdown(
        f'<div style="background:{color};color:white;padding:0.9rem 1.2rem;'
        f'border-radius:0.5rem;font-size:1.05rem;margin-bottom:1rem">{text}</div>',
        unsafe_allow_html=True,
    )


def _caution_banner(report: dict) -> None:
    warnings = collect_warnings(report)
    if not warnings:
        return
    title = "Insufficient history" if has_insufficient_history(report) else "Data warnings"
    lines = "".join(f"<li><b>{metric_title(m)}</b>: {w}</li>" for m, w in warnings)
    _banner(f"⚠️ <b>{title} — read the verdict with care.</b><ul>{lines}</ul>", grade_color("yellow"))


def _metric_card(name: str, m: dict, thresholds: dict, driven_by: str) -> None:
    c = card_model(name, m, driven_by)
    border = "4px" if c["is_driver"] else "1px"  # the card that set the overall verdict
    notes = "".join(
        f'<div style="font-size:0.75rem;color:{grade_color("yellow")};margin-top:0.2rem">⚠️ {escape(w)}</div>'
        for w in c["warnings"]
    )
    extra = ""
    if c["reason"]:
        extra += f'<div style="font-size:0.8rem;color:#666">{escape(c["reason"])}</div>'
    if c["low_evidence"]:
        extra += '<div style="font-size:0.8rem;color:#666">🔎 Low evidence: fewer than 5 folds.</div>'
    st.markdown(
        f'<div style="border:{border} solid {c["color"]};border-radius:0.5rem;padding:0.5rem 0.8rem">'
        f'<div style="font-size:0.85rem;color:#666">{c["title"]}</div>'
        f'<div style="font-size:1rem;font-weight:600;color:{c["color"]}">{c["icon"]} {escape(c["word"])}</div>'
        f'<div style="font-size:1.8rem;font-weight:600">{c["value_text"]}</div>'
        f'<div style="font-size:0.8rem;color:#666">{c["sub_line"]}</div>'
        f'{extra}'
        f'<div style="font-size:0.9rem;margin-top:0.3rem">{escape(c["verdict"])}</div>'
        f'{notes}'
        f'<div style="font-size:0.75rem;color:#888;margin-top:0.3rem">{threshold_caption(name, thresholds)}</div>'
        "</div>",
        unsafe_allow_html=True,
    )


def _context_strip(report: dict, ledger_count: int | None) -> None:
    items = context_strip(report)
    for col, (label, value) in zip(st.columns(len(items)), items):
        col.metric(label, value)
    raw_n = report["metrics"]["dsr"].get("details", {}).get("num_trials_raw")
    note = count_mismatch_note(raw_n, ledger_count)
    if note:
        st.warning(note)
    if report.get("winner_params"):
        with st.expander("Winner params"):
            st.code(json.dumps(report["winner_params"], indent=2), language="json")


def _pbo_histogram(lambdas: list[float]) -> None:
    st.subheader("PBO: out-of-sample rank of each in-sample winner")
    if not lambdas:
        st.info("No lambda values in the report.")
        return
    df = pd.DataFrame({"lambda": lambdas})
    bars = alt.Chart(df).mark_bar().encode(
        x=alt.X("lambda:Q", bin=alt.Bin(maxbins=30), title="logit of relative OOS rank (λ)"),
        y=alt.Y("count()", title="splits"),
    )
    zero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color="#c62828", strokeWidth=2).encode(x="x:Q")
    st.altair_chart(bars + zero, width="stretch")
    st.caption("Left of the red line = the in-sample winner did WORSE than the median strategy out of sample. PBO is the share of splits on that side.")


def _walk_forward_table(m: dict) -> None:
    st.subheader("Walk-forward folds")
    folds = m["details"].get("folds") or []
    if not folds:
        st.info("No folds in the report.")
        return
    df = pd.DataFrame(folds)
    st.dataframe(df, width="stretch", hide_index=True)
    st.caption(f"Decay ratio = mean OOS Sharpe ÷ mean IS Sharpe = {format_value(m['value'])}")


def render_health_panel(report: dict, ledger_count: int | None = None) -> None:
    """Draw the whole panel from one report dict. Nothing is computed here.
    `ledger_count` = rows in the trial log for the report's tag (None = unknown)."""
    _caution_banner(report)

    overall = report["overall"]
    _banner(
        f"{grade_emoji(overall['grade'])} <b>{overall['label']}</b> — driven by "
        f"<b>{metric_title(overall['driven_by'])}</b><br/>{overall['verdict']}",
        grade_color(overall["grade"]),
    )
    _context_strip(report, ledger_count)

    metrics = report["metrics"]
    cols = st.columns(3)
    for col, name in zip(cols, ("dsr", "pbo", "decay_ratio")):
        with col:
            _metric_card(name, metrics[name], report["thresholds"], overall["driven_by"])

    st.divider()
    _pbo_histogram(metrics["pbo"]["details"].get("lambdas", []))
    st.divider()
    _walk_forward_table(metrics["decay_ratio"])

    with st.expander("Raw report JSON"):
        st.json(report)


def render_ledger(df: pd.DataFrame, tag: str, counts: dict) -> None:
    """Trial ledger for one tag. `df` comes from dashboard.data.load_ledger."""
    st.caption("Trials per tag. A partial or doubled tag shows up here.")
    st.dataframe(
        pd.DataFrame({"tag": [t or "(no tag)" for t in counts], "trials": list(counts.values())}),
        hide_index=True,
    )
    st.subheader(f"{tag}: {counts.get(tag, 0)} trials, best Sharpe first")
    if df.empty:
        st.info("No trials under this tag.")
        return
    n_proxy = int((df["proxy"] != "").sum())
    if n_proxy:
        st.warning(f"{n_proxy} trials use a price-reversal proxy for 'value', not real fundamentals.")
    n_bad = int(df["params_error"].notna().sum())
    if n_bad:
        st.warning(f"{n_bad} trials have unreadable params (see the params_error column).")
    cols = ["proxy", "sharpe_ratio", "sharpe_basis", "params", "annualized_return", "volatility",
            "max_drawdown", "num_observations", "created_at", "trial_id", "params_error"]
    st.dataframe(df[cols], width="stretch", hide_index=True)


def render_dsr_tab(report: dict) -> None:
    """DSR tab: winner's Sharpe vs the luck-only bar, both DSRs, and why."""
    m = report["metrics"]["dsr"]
    d = m.get("details") or {}
    why = dsr_why(m)
    if why:
        st.markdown(f"**{why}**")

    st.subheader("Both trial counts, side by side")
    raw_line, eff_line = dsr_dual_lines(d)
    for line in (raw_line, eff_line):
        st.markdown(f"- {line['text']}" + ("  ← **headline** (num_trials_mode)" if line["headline"] else ""))
    cap = effective_n_caption(d)
    if cap:
        st.caption(cap)

    chart = dsr_chart_data(d)
    st.subheader(f"Winner's Sharpe vs the luck-only bar ({chart['unit']})")
    if chart["note"]:
        st.info(chart["note"])
    if chart["rows"]:
        bars = alt.Chart(pd.DataFrame(chart["rows"])).mark_bar().encode(
            x=alt.X("bar:N", title=None, sort=None),
            y=alt.Y("sharpe:Q", title=f"Sharpe ({chart['unit']})"),
        )
        st.altair_chart(bars, width="stretch")
        st.caption(f"Gap (winner minus luck-only bar): {chart['gap']:+.3f} {chart['unit']}")


def render_pbo_tab(report: dict) -> None:
    """PBO tab. Warnings and verdict are shown exactly as the report wrote them."""
    m = report["metrics"]["pbo"]
    d = m.get("details") or {}
    for w in m.get("warnings", []):
        st.warning(w, icon="⚠️")  # raw text: the alignment note is the only source of the weeks used
    st.markdown(f"**{m.get('verdict', '')}**")
    dx = m.get("diagnosis")
    st.markdown(f"Diagnosis: `{dx}`")
    if dx == "no_differentiation":
        st.info(NO_DIFF_EXPLAINED)

    reason = card_model("pbo", m)["reason"]  # "Needs at least 2 strategies." etc.
    if reason:
        st.warning(reason)
        return
    sentence = pbo_worse_sentence(d)
    if sentence:
        st.markdown(sentence)
    bins = lambda_bins(d.get("lambdas") or [])
    if not bins:
        st.info("No lambda values in the report.")
        return
    df = pd.DataFrame(bins)
    df["side"] = df["worse"].map({True: "winner below median OOS", False: "winner at/above median OOS"})
    bars = alt.Chart(df).mark_bar().encode(
        x=alt.X("start:Q", bin="binned", title="λ (logit of the in-sample winner's out-of-sample rank)"),
        x2="end:Q",
        y=alt.Y("count:Q", title="splits"),
        color=alt.Color("side:N", title=None, scale=alt.Scale(
            domain=["winner below median OOS", "winner at/above median OOS"],
            range=[grade_color("red"), grade_color("unknown")])),
    )
    zero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color="black", strokeWidth=2).encode(x="x:Q")
    st.altair_chart(bars + zero, width="stretch")
    bound = lambda_bound_caption(d.get("num_strategies"))
    if bound:
        st.caption(bound)


def render_walk_forward_tab(report: dict) -> None:
    """Walk-forward tab: the decay ratio first, then folds, then IS vs OOS per fold."""
    m = report["metrics"]["decay_ratio"]
    d = m.get("details") or {}
    c = card_model("decay_ratio", m)
    st.metric("Decay ratio (mean OOS Sharpe ÷ mean IS Sharpe)", c["value_text"])
    st.markdown(f"{c['icon']} **{c['word']}**: {m.get('verdict', '')}")
    st.caption(c["sub_line"])  # num_folds, never the duplicate n_folds
    if c["low_evidence"]:
        st.warning("Low evidence: fewer than 5 folds.")
    if c["reason"]:
        st.info(c["reason"])
    for w in m.get("warnings", []):
        st.warning(w)
    st.info(FOLD_SWING_NOTE)

    folds = d.get("folds") or []
    if not folds:
        st.info("No folds in the report.")
        return
    st.subheader("Folds")
    sharpe_fmt = st.column_config.NumberColumn(format="%.2f")
    dd_fmt = st.column_config.NumberColumn(format="%.3f")
    st.dataframe(
        pd.DataFrame(fold_table(folds)), hide_index=True, width="stretch",
        column_config={
            f"IS Sharpe ({FOLD_SHARPE_UNIT})": sharpe_fmt, f"OOS Sharpe ({FOLD_SHARPE_UNIT})": sharpe_fmt,
            "IS max drawdown": dd_fmt, "OOS max drawdown": dd_fmt,
        },
    )

    rows = fold_chart_rows(folds)
    if rows:
        st.subheader(f"In-sample vs out-of-sample Sharpe per fold ({FOLD_SHARPE_UNIT})")
        bars = alt.Chart(pd.DataFrame(rows)).mark_bar().encode(
            x=alt.X("fold:O", title="Fold"),
            xOffset="window:N",
            y=alt.Y("sharpe:Q", title=f"Sharpe ({FOLD_SHARPE_UNIT})"),
            color=alt.Color("window:N", title=None),
        )
        st.altair_chart(bars, width="stretch")
