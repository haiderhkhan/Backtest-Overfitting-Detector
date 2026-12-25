/** The Python API: the shape of its answers, and how the page asks for them.
 *
 *  The types mirror api/schemas.py. They cannot drift: src/test/api_examples.json
 *  holds real answers, and the build fails if those do not fit these types. */

import { useEffect, useState } from 'react'

export interface Choice {
  source: string // 'live' or 'saved'
  tag: string | null
}

export interface TagInfo {
  tag: string
  trials: number
  newest: string
}

export interface Sources {
  db_readable: boolean
  live_problem: string | null
  tags: TagInfo[]
  hidden_tags_line: string | null
  default: Choice
}

export interface Verdict {
  grade: string
  label: string
  driven_by: string
  driven_by_title: string
  text: string
}

export interface Card {
  name: string
  title: string
  grade: string
  style: string // colour and icon to use: green, yellow, red or unknown
  word: string
  icon: string
  color: string
  value_text: string
  verdict: string
  warnings: string[]
  sub_line: string
  is_driver: boolean
  reason: string | null
  low_evidence: boolean
  low_evidence_note: string | null
  cutoffs: string
}

/** One block of sliders. In a report: its own cutoffs. From /api/what-if: the reader's. */
export interface WhatIfBlock {
  name: string
  title: string
  reason: string | null // why there is nothing to compare, if so
  caution: string | null // always shown, whatever the cutoffs say
  value_text: string
  marker: number | null // where the number sits on the 0 to 1 strip
  zones: { grade: string; word: string }[] // from left to right
  low: number // the two cutoffs, lowest first
  high: number
  low_label: string
  high_label: string
  caption: string
  line: string | null // what these cutoffs would say; null = nothing moved
}

export interface Overview {
  explainers: { title: string; text: string }[]
  history_note: string
  warnings_heading: string | null
  warnings: { source: string; text: string }[]
  no_warnings_text: string | null
}

export interface DsrDetails {
  why: string | null
  lines: { text: string; headline: boolean }[]
  effective_n_caption: string | null
  chart: { rows: { bar: string; sharpe: number }[]; unit: string; gap: number | null; note: string | null }
  gap_text: string | null
}

export interface LambdaBin {
  start: number
  end: number
  count: number
  worse: boolean
}

export interface PboDetails {
  diagnosis: string | null
  no_diff_text: string | null
  sentence: string | null
  bins: LambdaBin[]
  bound_caption: string | null
}

export interface FoldBar {
  fold: number | null
  window: string
  sharpe: number
}

export interface WalkForwardDetails {
  swing_note: string
  sharpe_unit: string
  folds: Record<string, string | number | null>[]
  chart: FoldBar[]
}

export interface LedgerLink {
  tag: string | null
  message: string | null
  choices: { tag: string; trials: number; banner: string | null }[]
}

export interface View {
  verdict: Verdict
  alerts: string[]
  cards: Card[]
  live_notes: string[]
  what_if: WhatIfBlock[]
  context: { label: string; value: string }[]
  overview: Overview
  dsr: DsrDetails
  pbo: PboDetails
  walk_forward: WalkForwardDetails
  ledger: LedgerLink
  footer: string
}

export interface Report {
  source: string
  tag: string | null
  computed_at: string | null
  notice: string | null
  report: { winner_params?: Record<string, unknown>; [key: string]: unknown }
  view: View
}

export interface Trial {
  trial_id: string
  created_at: string
  params: string
  sharpe_ratio: number | null
  sharpe_basis: string
  annualized_return: number | null
  volatility: number | null
  max_drawdown: number | null
  num_observations: number
  start_date: string
  end_date: string
  proxy: string
  params_error: string | null
}

export interface SharpeBin {
  start: number
  end: number
  count: number
  best: boolean
}

export interface SharpeHistogram {
  unit: string | null
  bins: SharpeBin[]
  best: number | null
  best_text: string | null
  missing_text: string | null
  message: string | null // why there is no chart, if so
}

export interface Ledger {
  tag: string
  trials_per_tag: { tag: string | null; trials: number }[]
  notes: string[]
  histogram: SharpeHistogram
  trials: Trial[]
}

export function reportUrl(choice: Choice, refresh: boolean): string {
  const query = new URLSearchParams({ source: choice.source })
  if (choice.tag) query.set('tag', choice.tag)
  if (refresh) query.set('refresh', 'true')
  return `/api/report?${query}`
}

export function whatIfUrl(report: Report, check: string, low: number, high: number): string {
  const query = new URLSearchParams({ source: report.source, check, low: String(low), high: String(high) })
  if (report.source === 'live' && report.tag) query.set('tag', report.tag)
  return `/api/what-if?${query}`
}

const NO_ANSWER =
  'The Python server does not answer. Start it in the project folder with: ' +
  'uvicorn api.main:app --host 127.0.0.1 --port 8000'

async function getJson<T>(url: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(url, { signal, cache: 'no-store' }).catch(() => null)
  const body: (T & { detail?: string }) | null | undefined = await response?.json().catch(() => null)
  // The server explains every error in `detail`. No such text means it is not our server, or none at all.
  if (!response?.ok || !body) throw new Error(body?.detail ?? NO_ANSWER)
  return body
}

export interface Loaded<T> {
  data: T | null
  error: string | null
  isLoading: boolean
  last: T | null // the last good answer, also while a new one is on its way or has failed
}

/** Loads `url`, and loads it again when `version` changes. If the page moves on
 *  before the answer is there, that answer is thrown away. */
export function useJson<T>(url: string | null, version: number | string): Loaded<T> {
  const key = `${version} ${url}`
  const [answer, setAnswer] = useState<{ key: string; error: string | null; good: T | null } | null>(null)

  useEffect(() => {
    if (url === null) return
    const request = new AbortController()
    const settle = (data: T | null, error: string | null) => {
      if (!request.signal.aborted) setAnswer((before) => ({ key, error, good: data ?? before?.good ?? null }))
    }
    getJson<T>(url, request.signal).then(
      (data) => settle(data, null),
      (error: Error) => settle(null, error.message),
    )
    return () => request.abort()
  }, [url, key])

  const current = answer?.key === key ? answer : null
  return {
    data: current?.error === null ? current.good : null,
    error: current?.error ?? null,
    isLoading: url !== null && current === null,
    last: answer?.good ?? null,
  }
}
