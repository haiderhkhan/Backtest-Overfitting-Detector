import { useState } from 'react'
import type { Report } from '../api'
import { Note } from './ui'

export function OverviewTab({ report }: { report: Report }) {
  const { overview, context } = report.view
  const settings = Object.entries(report.report.winner_params ?? {})
  return (
    <>
      {overview.warnings_heading ? (
        <Note>
          <h3>{overview.warnings_heading}</h3>
          <ul>
            {overview.warnings.map((w) => (
              <li key={w.text}>
                <strong>{w.source}:</strong> {w.text}
              </li>
            ))}
          </ul>
        </Note>
      ) : (
        <Note tone="info">{overview.no_warnings_text}</Note>
      )}

      <h3>What was counted</h3>
      <dl className="facts">
        {context.map(({ label, value }) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>

      <h3>What each check asks</h3>
      <dl className="explainers">
        {overview.explainers.map(({ title, text }) => (
          <div key={title}>
            <dt>{title}</dt>
            <dd>{text}</dd>
          </div>
        ))}
      </dl>
      <Note tone="info">{overview.history_note}</Note>

      {settings.length > 0 && (
        <>
          <h3>Settings of the winner</h3>
          <dl className="facts">
            {settings.map(([name, value]) => (
              <div key={name}>
                <dt>{name}</dt>
                <dd>{String(value)}</dd>
              </div>
            ))}
          </dl>
        </>
      )}
      <RawReport report={report.report} />
    </>
  )
}

/** Thousands of lines, so they are only written once someone opens the box. */
function RawReport({ report }: { report: Report['report'] }) {
  const [open, setOpen] = useState(false)
  return (
    <details onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>Raw report (JSON)</summary>
      {open && <pre tabIndex={0}>{JSON.stringify(report, null, 2)}</pre>}
    </details>
  )
}
