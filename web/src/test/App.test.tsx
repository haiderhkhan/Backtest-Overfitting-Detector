/** The whole page against real API answers (api_examples.json, made by
 *  api/tests/test_web_examples.py). Expected values come from the saved report
 *  file itself, so a wrong number on the page cannot hide behind a wrong answer. */

import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test, vi } from 'vitest'
import savedFile from '../../../dashboard/tests/fixtures/v5_report_16.json'
import type { Ledger, Report, Sources } from '../api'
import App from '../App'
import { CrashNote } from '../components/ui'
import examples from './api_examples.json'

// These lines are a test too: the build stops if a real answer does not fit the page's types.
const sources: Sources = examples.sources
const sourcesNoDb: Sources = examples.sources_no_db
const live: Report = examples.live
const missingValue: Report = examples.missing_value
const saved: Report = examples.saved
const savedNoDb: Report = examples.saved_no_db
const ledger: Ledger = examples.ledger

const NEWEST = sources.tags[0].tag
const OLDER = sources.tags[1].tag

/** Plays the Python server: the first address that matches answers. Anything else is a
 *  dead connection. Returns the list of addresses the page asked for. */
function serve(answers: [address: string, answer: unknown][]): string[] {
  const asked: string[] = []
  vi.stubGlobal('fetch', async (url: string) => {
    asked.push(url)
    const match = answers.find(([address]) => url.startsWith(address))
    if (!match) throw new TypeError('Failed to fetch')
    const answer = await match[1]
    return answer instanceof Response ? answer.clone() : Response.json(answer)
  })
  return asked
}

const LIVE: [string, unknown][] = [
  ['/api/sources', sources],
  ['/api/report?source=saved', saved],
  [`/api/report?source=live&tag=${OLDER}`, missingValue],
  ['/api/report?source=live', live],
  ['/api/ledger', ledger],
]
const NO_DB: [string, unknown][] = [
  ['/api/sources', sourcesNoDb],
  ['/api/report', savedNoDb],
]

const card = (name: RegExp) => screen.findByRole('article', { name })
const openTab = async (name: string) => {
  await userEvent.click(await screen.findByRole('tab', { name }))
  return screen.getByRole('tabpanel', { name })
}

// --- live, saved, and the difference between them ---

test('opens the newest complete tag as a live report', async () => {
  const asked = serve(LIVE)
  render(<App />)
  expect(await screen.findByText(/^Computed .*2026/)).toHaveTextContent(NEWEST) // the full tag, never cut off
  expect(asked).toEqual(['/api/sources', `/api/report?source=live&tag=${NEWEST}`])
  expect(screen.getByRole('radio', { name: 'Live' })).toBeChecked()
  expect(screen.getByRole('combobox')).toHaveValue(NEWEST)
  expect(screen.getByText(sources.hidden_tags_line!)).toBeVisible()
  expect(screen.queryByText(/saved example, not a live report/)).not.toBeInTheDocument()
  for (const note of live.view.live_notes) expect(screen.getByText(note)).toBeVisible()
})

test('without a database it falls back to the saved example and says so', async () => {
  serve(NO_DB)
  render(<App />)
  const notice = await screen.findByText(/This is a saved example, not a live report/)
  expect(notice).toHaveTextContent('There is no live report right now: No trial database was found')
  expect(screen.getByRole('radio', { name: 'Saved example' })).toBeChecked()
  expect(screen.getByRole('radio', { name: 'Live' })).toBeDisabled()
  expect(screen.getByText(/Compute time not recorded/)).toBeVisible()
  expect(screen.queryByText('About this live report')).not.toBeInTheDocument()
})

test('switching to the saved example says so too', async () => {
  serve(LIVE)
  render(<App />)
  await userEvent.click(await screen.findByRole('radio', { name: 'Saved example' }))
  expect(await screen.findByText(/This is a saved example, not a live report/)).toBeVisible()
})

test('picking another tag loads that tag', async () => {
  const asked = serve(LIVE)
  render(<App />)
  await userEvent.selectOptions(await screen.findByRole('combobox'), OLDER)
  await waitFor(() => expect(screen.getByText(/^Computed/)).toHaveTextContent(OLDER))
  expect(asked.at(-1)).toBe(`/api/report?source=live&tag=${OLDER}`)
})

test('the old numbers leave the screen as soon as another tag is picked', async () => {
  serve([[`/api/report?source=live&tag=${OLDER}`, new Promise(() => {})], ...LIVE])
  render(<App />)
  await screen.findByRole('region', { name: 'FAIL' })
  await userEvent.selectOptions(screen.getByRole('combobox'), OLDER)
  expect(screen.queryByText('The verdict')).not.toBeInTheDocument()
  expect(screen.getByText(/This takes about 30 seconds/)).toBeVisible()
})

test('a late answer for a tag that is no longer picked is thrown away', async () => {
  let finish = (_: Report) => {}
  serve([[`/api/report?source=live&tag=${OLDER}`, new Promise<Report>((r) => (finish = r))], ...LIVE])
  render(<App />)
  await userEvent.selectOptions(await screen.findByRole('combobox'), OLDER)
  await userEvent.selectOptions(screen.getByRole('combobox'), NEWEST)
  await waitFor(() => expect(screen.getByText(/^Computed/)).toHaveTextContent(NEWEST))
  await act(async () => finish(missingValue))
  expect(screen.getByText(/^Computed/)).toHaveTextContent(NEWEST)
})

// --- the summary ---

test('the banner shows the verdict of the saved file', async () => {
  serve(NO_DB)
  render(<App />)
  const banner = await screen.findByRole('region', { name: savedFile.overall.label })
  expect(savedFile.overall.label).toBe('FAIL')
  expect(banner).toHaveTextContent('Decided by: Deflated Sharpe Ratio')
  expect(banner).toHaveTextContent('Do not trust this result yet')
  expect(within(banner).getByText(savedFile.overall.verdict)).toBeVisible()
})

test('the cards show the numbers of the saved file', async () => {
  serve(NO_DB)
  render(<App />)
  const { dsr, pbo, decay_ratio } = savedFile.metrics
  const cards = [
    { box: await card(/better than luck/), metric: dsr, word: 'FAIL', cutoffs: 'green > 0.95' },
    { box: await card(/real winner/), metric: pbo, word: 'Strategies indistinguishable', cutoffs: 'green < 0.20' },
    { box: await card(/stay consistent/), metric: decay_ratio, word: 'WARN', cutoffs: 'green > 0.70' },
  ]
  for (const { box, metric, word, cutoffs } of cards) {
    expect(within(box).getByText(metric.value.toFixed(2))).toBeVisible()
    expect(within(box).getByText(word)).toBeVisible()
    expect(within(box).getByText(metric.verdict)).toBeVisible()
    expect(within(box).getByText('What does this mean?')).toBeVisible()
    expect(box).toHaveTextContent(`Cutoffs: ${cutoffs}`)
  }
  expect(cards[0].box).toHaveTextContent('Deflated Sharpe Ratio (DSR)') // the short name the texts and tabs use
  expect(cards[1].box).toHaveTextContent('Probability of Backtest Overfitting (PBO)')
  expect(cards[2].box).toHaveTextContent('not a test on new data') // the winner was picked on the full history
  // only the check that drove the verdict is marked
  expect(cards.map(({ box }) => within(box).queryByText('This check decided the verdict') !== null)).toEqual([
    true,
    false,
    false,
  ])
})

test('strategies that are too alike get a neutral card, never a pass or a fail', async () => {
  serve(NO_DB)
  render(<App />)
  const box = await card(/real winner/)
  expect(box).toHaveClass('unknown')
  expect(within(box).queryByText(/^(PASS|FAIL)$/)).not.toBeInTheDocument()
  expect(await openTab('PBO')).toHaveTextContent('Treat this as no evidence, not as safe.')
})

test('a missing number is "n/a" with the reason, never 0', async () => {
  serve(LIVE)
  render(<App />)
  await userEvent.selectOptions(await screen.findByRole('combobox'), OLDER)
  await waitFor(() => expect(screen.getByText(/^Computed/)).toHaveTextContent(OLDER))
  const box = await card(/stay consistent/)
  expect(box).toHaveClass('unknown')
  expect(within(box).getByText('n/a')).toBeVisible()
  expect(within(box).getByText('N/A')).toBeVisible()
  expect(within(box).getByText(/No number in the report/)).toBeVisible()
  expect(within(box).getByText(/Low evidence: fewer than 5 folds/)).toBeVisible()
  expect(screen.getByText('DSR trial count (256) and ledger count (96) disagree.')).toBeVisible()
})

test('every warning is on screen without a click', async () => {
  serve(NO_DB)
  render(<App />)
  const all = [...savedFile.metrics.dsr.warnings, ...savedFile.metrics.pbo.warnings, ...savedFile.data_warnings]
  expect(all).toHaveLength(6)
  await screen.findByRole('heading', { name: 'Warnings — read the verdict with care. (6)' })
  for (const warning of all) {
    const found = screen.getAllByText((_, node) => node?.tagName === 'LI' && node.textContent!.includes(warning))
    expect(found[0]).toBeVisible()
    expect(found[0].closest('details')).toBeNull() // not inside anything that can be folded away
  }
  expect(within(await card(/better than luck/)).getByText(savedFile.metrics.dsr.warnings[0], { exact: false })).toBeVisible()
  expect(within(await card(/real winner/)).getByText(savedFile.metrics.pbo.warnings[0], { exact: false })).toBeVisible()
})

// --- waiting and errors ---

test('says how long a live report takes, with something to read meanwhile', async () => {
  serve([['/api/sources', sources], ['/api/report', new Promise(() => {})]])
  render(<App />)
  expect(await screen.findByText(/This takes about 30 seconds/)).toBeVisible()
  expect(screen.getByRole('heading', { name: 'How it works' })).toBeVisible()
  expect(screen.getByRole('radio', { name: 'Saved example' })).toBeEnabled() // nobody has to wait
})

test('shows the reason the server gives, and tries again when asked', async () => {
  const reason = 'Could not build the live report: DSR has nothing to work with'
  const answers: [string, unknown][] = [
    ['/api/sources', sources],
    ['/api/report', Response.json({ detail: reason }, { status: 422 })],
  ]
  serve(answers)
  render(<App />)
  expect(await screen.findByRole('alert')).toHaveTextContent(reason)
  expect(screen.queryByText('The verdict')).not.toBeInTheDocument()

  answers[1] = ['/api/report', live]
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
  expect(await screen.findByRole('region', { name: 'FAIL' })).toBeVisible()
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
})

test('"Try again" for one tag never brings back the report of another', async () => {
  const answers = [...LIVE]
  answers.unshift([`/api/report?source=live&tag=${OLDER}`, Response.json({ detail: 'no luck' }, { status: 422 })])
  serve(answers)
  render(<App />)
  await screen.findByRole('region', { name: 'FAIL' })
  await userEvent.selectOptions(screen.getByRole('combobox'), OLDER)
  expect(await screen.findByRole('alert')).toHaveTextContent('no luck')

  answers[0] = [`/api/report?source=live&tag=${OLDER}`, new Promise(() => {})]
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
  expect(screen.getByText(/This takes about 30 seconds/)).toBeVisible()
  expect(screen.queryByText('The verdict')).not.toBeInTheDocument()
})

test('a failed refresh leaves a way out, and a good report stays if only the list of tags failed', async () => {
  const answers = [...LIVE]
  serve(answers)
  render(<App />)
  await screen.findByRole('region', { name: 'FAIL' })

  answers.unshift(['/api/sources', Response.json({ detail: 'The disk is busy.' }, { status: 503 })])
  await userEvent.click(screen.getByRole('button', { name: 'Refresh' }))
  expect(await screen.findByText(/list of test runs may be old/)).toHaveTextContent('The disk is busy.')
  expect(screen.getByRole('region', { name: 'FAIL' })).toBeVisible()
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()

  answers.length = 0 // now the server is gone
  await userEvent.click(screen.getByRole('button', { name: 'Refresh' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('The Python server does not answer')
  expect(screen.getByRole('radio', { name: 'Saved example' })).toBeEnabled()
  expect(screen.getByRole('combobox')).toHaveValue(NEWEST)
})

test('says how to start the server when nobody answers', async () => {
  serve([])
  render(<App />)
  expect(await screen.findByRole('alert')).toHaveTextContent('uvicorn api.main:app --host 127.0.0.1 --port 8000')
})

test('a report the page cannot draw gives a message, never a blank page', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {}) // React prints the crash there as well
  serve([['/api/sources', sources], ['/api/report', { ...live, view: {} }]])
  render(
    <CrashNote>
      <App />
    </CrashNote>,
  )
  expect(await screen.findByRole('alert')).toHaveTextContent('npm run build')
})

test('refresh builds again once, and the old report stays until the new one is there', async () => {
  let finish = (_: Report) => {}
  const answers = [...LIVE]
  const asked = serve(answers)
  render(<App />)
  await screen.findByRole('region', { name: 'FAIL' })

  answers.unshift([`/api/report?source=live&tag=${NEWEST}&refresh=true`, new Promise<Report>((r) => (finish = r))])
  await userEvent.click(screen.getByRole('button', { name: 'Refresh' }))
  const busy = screen.getByRole('button', { name: 'Working…' })
  expect(busy).toHaveAttribute('aria-disabled', 'true')
  expect(busy).toHaveFocus() // a button that is really switched off would drop the keyboard focus
  await userEvent.click(busy)
  expect(screen.getByText(/Until then you see the old one/)).toBeVisible()
  expect(screen.getByRole('region', { name: 'FAIL' })).toBeVisible()

  finish({ ...live, view: { ...live.view, verdict: { ...live.view.verdict, label: 'PASS', grade: 'green' } } })
  expect(await screen.findByRole('region', { name: 'PASS' })).toBeVisible()
  expect(asked.filter((url) => url.includes('refresh=true'))).toHaveLength(1)
})

// --- tabs ---

test('tabs work with the mouse and with the arrow keys', async () => {
  serve(LIVE)
  render(<App />)
  expect(await openTab('Walk-forward')).toHaveTextContent('Decay ratio')
  await userEvent.keyboard('{ArrowLeft}')
  expect(screen.getByRole('tab', { name: 'PBO' })).toHaveFocus()
  expect(screen.getByRole('tab', { name: 'PBO' })).toHaveAttribute('aria-selected', 'true')
  await userEvent.keyboard('{End}{ArrowRight}')
  expect(screen.getByRole('tab', { name: 'Overview' })).toHaveAttribute('aria-selected', 'true')
})

test('the check tabs show their numbers, and every Sharpe has its unit', async () => {
  serve(NO_DB)
  render(<App />)
  const details = savedFile.metrics.dsr.details

  const dsr = await openTab('DSR')
  expect(dsr).toHaveTextContent('Winner’s Sharpe vs the luck-only bar (annualized)')
  expect(dsr).toHaveTextContent(`(${details.raw_sharpe_annualized.toFixed(2)} annualized)`)
  expect(dsr).toHaveTextContent('Raw N (256): DSR = 0.011 ← headline')
  expect(dsr).toHaveTextContent('Effective N (14): DSR = 0.283')
  expect(dsr).toHaveTextContent('Gap (winner minus luck-only bar): -0.830 annualized')

  const pbo = await openTab('PBO')
  expect(pbo).toHaveTextContent('Diagnosis: no_differentiation')
  expect(pbo).toHaveTextContent('In 6341 of 12870 splits')

  const walk = await openTab('Walk-forward')
  const [, first] = within(walk).getAllByRole('row')
  const fold = savedFile.metrics.decay_ratio.details.folds[0]
  expect(within(walk).getByRole('columnheader', { name: 'OOS Sharpe (annualized)' })).toBeVisible()
  expect(first).toHaveTextContent(fold.oos_sharpe.toFixed(2))
  expect(first).toHaveTextContent(fold.oos_max_drawdown.toFixed(3))
  expect(within(walk).getAllByRole('row')).toHaveLength(1 + 7)
})

test('the charts draw the numbers of the saved file', async () => {
  vi.stubGlobal('matchMedia', () => ({ matches: true, addEventListener() {}, removeEventListener() {} })) // no animation
  serve(NO_DB)
  render(<App />)
  const { dsr, decay_ratio } = savedFile.metrics
  const winner = dsr.details.raw_sharpe_annualized.toFixed(2)
  const bar = dsr.details.expected_max_sr_annualized.toFixed(2)
  const chart = (name: RegExp) => screen.getByRole('application', { name })
  const drawn = (name: RegExp) => chart(name).querySelectorAll('.recharts-bar-rectangle path').length

  await openTab('DSR') // a screen reader gets the two numbers in the name of the chart
  const twoBars = chart(new RegExp(`Winner's Sharpe ${winner}, Luck-only bar .* ${bar}, annualized`))
  expect(within(twoBars).getByText(winner)).toBeInTheDocument()
  expect(within(twoBars).getByText(bar)).toBeInTheDocument()

  await openTab('PBO')
  expect(drawn(/lambda/)).toBe(savedNoDb.view.pbo.bins.filter((bin) => bin.count > 0).length)

  await openTab('Walk-forward')
  const { folds } = decay_ratio.details
  expect(folds.every((fold) => fold.is_sharpe !== null && fold.oos_sharpe !== null)).toBe(true)
  expect(drawn(/each fold/)).toBe(2 * folds.length)
})

// --- trial ledger ---

const sharpes = () =>
  within(screen.getByRole('region', { name: 'All trials under this tag' }))
    .getAllByRole('row')
    .slice(1)
    .map((row) => within(row).getAllByRole('cell')[0].textContent)

test('the ledger starts with the best Sharpe, sorts on a click, and keeps missing values last', async () => {
  const extra = [9, 10].map((sharpe_ratio) => ({ ...ledger.trials[0], trial_id: `z-${sharpe_ratio}`, sharpe_ratio }))
  const mixedUp = [...ledger.trials, ...extra].toSorted((a, b) => a.trial_id.localeCompare(b.trial_id))
  expect(mixedUp.map((t) => t.sharpe_ratio)).toEqual([0.41, 1.23, null, -0.87, 0.9, 10, 9])
  const asked = serve([['/api/ledger', { ...ledger, trials: mixedUp }], ...LIVE])
  render(<App />)
  await openTab('Trial ledger')
  await screen.findByRole('region', { name: 'All trials under this tag' })
  expect(asked.at(-1)).toBe(`/api/ledger?tag=${NEWEST}`) // the ledger follows the report

  expect(screen.getByRole('heading', { name: `${ledger.tag}: 7 trials` })).toBeVisible() // still true after a sort

  const best = ['10.00 annualized', '9.00 annualized', '1.23 annualized', '0.90 annualized', '0.41 annualized', '-0.87 annualized']
  expect(sharpes()).toEqual([...best, 'n/a annualized'])
  await userEvent.click(screen.getByRole('button', { name: 'Sharpe' }))
  expect(sharpes()).toEqual([...best.toReversed(), 'n/a annualized'])
  expect(screen.getByRole('columnheader', { name: 'Sharpe' })).toHaveAttribute('aria-sort', 'ascending')

  for (const note of ledger.notes) expect(screen.getByText(note)).toBeVisible()
  expect(screen.getByRole('cell', { name: 'price-reversal proxy' })).toBeVisible()
})

test('next to a saved report, the ledger of another tag comes with a warning', async () => {
  const asked = serve([['/api/sources', { ...sources, default: { source: 'saved', tag: null } }], ...LIVE.slice(1)])
  render(<App />)
  const panel = await openTab('Trial ledger')
  expect(within(panel).queryByText(/You are viewing tag/)).not.toBeInTheDocument() // its own tag first
  await userEvent.selectOptions(within(panel).getByRole('combobox'), ledger.tag)
  expect(await within(panel).findByText(/You are viewing tag/)).toHaveTextContent(ledger.tag)
  expect(asked.at(-1)).toBe(`/api/ledger?tag=${ledger.tag}`)
})

test('the ledger remembers its tag and its order, after a look at another tab and after a refresh', async () => {
  serve([['/api/sources', { ...sources, default: { source: 'saved', tag: null } }], ...LIVE.slice(1)])
  render(<App />)
  const panel = await openTab('Trial ledger')
  await userEvent.selectOptions(within(panel).getByRole('combobox'), ledger.tag)
  await userEvent.click(await within(panel).findByRole('button', { name: 'Sharpe' })) // now the worst first

  const isAsLeft = async () => {
    expect(await screen.findByRole('columnheader', { name: 'Sharpe' })).toHaveAttribute('aria-sort', 'ascending')
    expect(screen.getByRole('combobox', { name: /Ledger tag/ })).toHaveValue(ledger.tag)
  }
  await openTab('Overview')
  await openTab('Trial ledger')
  await isAsLeft()
  await userEvent.click(screen.getByRole('button', { name: 'Refresh' }))
  await screen.findByRole('button', { name: 'Refresh' }) // ready again
  await isAsLeft()
})

test('without a database the ledger tab says why it is empty, and fills once there is one', async () => {
  const answers = [...NO_DB]
  serve(answers)
  render(<App />)
  expect(await openTab('Trial ledger')).toHaveTextContent('No trial database to show.')

  answers.splice(0, answers.length, ...LIVE)
  await userEvent.click(screen.getByRole('button', { name: 'Refresh' }))
  expect(await screen.findByRole('region', { name: 'All trials under this tag' })).toBeVisible()
})

// --- the fixed texts ---

test('the limits and the glossary are always there, with the full list one click away', async () => {
  serve(NO_DB)
  render(<App />)
  const doubts = screen.getByRole('region', { name: 'Read this before believing it' })
  for (const words of ['stand-in', 'survivorship bias', 'costs are rough', 'upper bound'])
    expect(doubts).toHaveTextContent(words)
  expect(within(doubts).getByRole('link')).toHaveAttribute('href', expect.stringMatching(/docs\/LIMITATIONS\.md$/))
  for (const term of ['Overfitting', 'Sharpe ratio', /DSR/, /PBO/, 'Walk-forward', 'Survivorship bias'])
    expect(screen.getAllByText(term).length).toBeGreaterThan(0)
  expect(await screen.findByRole('contentinfo')).toHaveTextContent('These numbers are upper bounds. See docs/LIMITATIONS.md.')
})
