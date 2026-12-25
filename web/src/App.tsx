import { useState } from 'react'
import { reportUrl, useJson, type Choice, type Report, type Sources } from './api'
import { DsrTab, PboTab, WalkForwardTab } from './components/CheckTabs'
import { Glossary, HowItWorks, ReadThisFirst } from './components/Explainers'
import { LedgerTab, type LedgerView } from './components/LedgerTab'
import { OverviewTab } from './components/OverviewTab'
import { SourceBar } from './components/SourceBar'
import { Summary } from './components/Summary'
import { goToTab, Tabs, useHashTab } from './components/Tabs'
import { Note, WithLink } from './components/ui'
import { WhatIf } from './components/WhatIf'
import { INTRO, PROJECT, QUESTION } from './content'

const TABS = ['overview', 'dsr', 'pbo', 'walk-forward', 'ledger']

export default function App() {
  const [picked, setPicked] = useState<Choice | null>(null) // null = whatever the server opens first
  const [version, setVersion] = useState(0) // one more for every refresh
  const [refresh, setRefresh] = useState(false) // true = the report on its way was asked for with Refresh
  const [tab, setTab] = useHashTab(TABS)

  const sources = useJson<Sources>('/api/sources', version)
  const known = sources.last
  const choice = picked ?? known?.default ?? null
  const report = useJson<Report>(choice && reportUrl(choice, refresh), version)
  const error = report.error ?? (known ? null : sources.error)
  // A refresh keeps the old report on screen until the new one is there. A new tag does not.
  const shown = report.data ?? (refresh && report.isLoading && isFor(choice, report.last) ? report.last : null)

  function pick(next: Choice) {
    setPicked(next)
    setRefresh(false)
  }

  function showDetails(id: string) {
    setTab(id)
    goToTab(id)
  }

  function reload() {
    setPicked(choice) // stay here, even if a newer tag was finished in the meantime
    setRefresh(true)
    setVersion((v) => v + 1)
  }

  return (
    <>
      <header className="masthead">
        <h1>{PROJECT}</h1>
        <p className="question">{QUESTION}</p>
        <p className="intro">{INTRO}</p>
      </header>

      <main>
        {known && choice && (
          <SourceBar
            sources={known}
            choice={choice}
            report={shown}
            isBusy={sources.isLoading || report.isLoading}
            onPick={pick}
            onRefresh={reload}
          />
        )}
        {known && sources.error && !error && (
          <Note>The list of test runs may be old, because it could not be loaded again. {sources.error}</Note>
        )}
        {error ? (
          <Problem text={error} onRetry={reload} />
        ) : shown ? (
          <>
            <Summary report={shown} onDetails={showDetails} />
            <WhatIf key={`${shown.source} ${shown.tag}`} report={shown} />
          </>
        ) : (
          <Loading isLive={choice?.source === 'live'} />
        )}

        <HowItWorks />
        {!error && shown && (
          <DigDeeper key={`${shown.source} ${shown.tag}`} report={shown} version={version} tab={tab} onTab={setTab} />
        )}
        <ReadThisFirst />
        <Glossary />
      </main>

      {!error && shown && (
        <footer>
          <WithLink text={shown.view.footer} />
        </footer>
      )}
    </>
  )
}

/** The saved example has a tag of its own, so there the source is enough. */
function isFor(choice: Choice | null, report: Report | null): boolean {
  return report?.source === choice?.source && (choice?.source === 'saved' || report?.tag === choice?.tag)
}

interface DigDeeperProps {
  report: Report
  version: number
  tab: string
  onTab: (id: string) => void
}

function DigDeeper({ report, version, tab, onTab }: DigDeeperProps) {
  const { view } = report
  // Kept here, so the ledger looks the same after a visit to another tab.
  const [ledger, setLedger] = useState<LedgerView>({ picked: null, sort: { key: 'sharpe_ratio', down: true } })
  const tabs = [
    { id: 'overview', label: 'Overview', content: <OverviewTab report={report} /> },
    { id: 'dsr', label: 'DSR', content: <DsrTab dsr={view.dsr} /> },
    { id: 'pbo', label: 'PBO', content: <PboTab pbo={view.pbo} card={view.cards.find((c) => c.name === 'pbo')!} /> },
    {
      id: 'walk-forward',
      label: 'Walk-forward',
      content: <WalkForwardTab walk={view.walk_forward} card={view.cards.find((c) => c.name === 'decay_ratio')!} />,
    },
    {
      id: 'ledger',
      label: 'Trial ledger',
      content: <LedgerTab link={view.ledger} version={version} view={ledger} onView={setLedger} />,
    },
  ]
  return (
    <section aria-labelledby="dig-deeper">
      <h2 id="dig-deeper">Dig deeper</h2>
      <Tabs tabs={tabs} active={tab} onChange={onTab} />
    </section>
  )
}

function Loading({ isLive }: { isLive: boolean }) {
  return (
    <div className="loading" role="status">
      <p>
        {isLive
          ? 'Building the report from the trial log. This takes about 30 seconds the first time. After that it is kept ready.'
          : 'Loading…'}
      </p>
      <div className="progress" aria-hidden="true" />
    </div>
  )
}

function Problem({ text, onRetry }: { text: string; onRetry: () => void }) {
  return (
    <div role="alert">
      <Note tone="red">
        <h2>The report could not be loaded</h2>
        <p>{text}</p>
        <button type="button" onClick={onRetry}>
          Try again
        </button>
      </Note>
    </div>
  )
}
