/** "What if the cutoffs were different?" The reader moves the cutoffs and the server says what
 *  each check would then read. Nothing here goes back into the report, the verdict or the cards. */

import { useEffect, useState } from 'react'
import { useJson, whatIfUrl, type Report, type WhatIfBlock } from '../api'
import { fullTitle } from './Summary'
import { Note } from './ui'

const PAUSE = 200 // ms without movement before the server is asked, so a drag is one request

export function WhatIf({ report }: { report: Report }) {
  const [round, setRound] = useState(0) // one more for every reset: the blocks start again
  return (
    <section aria-labelledby="what-if">
      <h2 id="what-if">What if the cutoffs were different?</h2>
      <Note tone="info">
        <p>
          <strong>What-if only. The verdict above does not change.</strong> The cutoffs are habits, not laws of
          nature. Move them to see how much each result depends on them.
        </p>
      </Note>
      <div className="what-if">
        {report.view.what_if.map((start) => (
          <Block key={`${round} ${start.name}`} start={start} report={report} />
        ))}
      </div>
      <button type="button" onClick={() => setRound((r) => r + 1)}>
        Reset to the report’s cutoffs
      </button>
    </section>
  )
}

function Block({ start, report }: { start: WhatIfBlock; report: Report }) {
  const [low, setLow] = useState(start.low)
  const [high, setHigh] = useState(start.high)
  const hasMoved = low !== start.low || high !== start.high
  const url = hasMoved ? whatIfUrl(report, start.name, low, high) : null
  const settled = useSettled(url)
  // A new build of the same report has a new time, and may have a new value: ask again.
  const { data, error, last } = useJson<WhatIfBlock>(settled, report.computed_at ?? '')
  const answer = url === settled ? data : null
  const problem = url === settled ? error : null
  // Until the answer is there, the old words stay, greyed out. So nothing jumps.
  const shown = hasMoved ? (answer ?? last ?? start) : start
  const id = `what-if-${start.name}`

  return (
    <article aria-labelledby={id}>
      <h3 id={id}>{fullTitle(start.name, start.title)}</h3>
      {start.reason ? (
        <Note>{start.reason}</Note>
      ) : (
        <>
          <p>
            The report’s number: <strong>{start.value_text}</strong>
          </p>
          <Slider label={start.low_label} value={low} onChange={(value) => setLow(Math.min(value, high))} />
          <Slider label={start.high_label} value={high} onChange={(value) => setHigh(Math.max(value, low))} />
          <output className="answer" aria-busy={hasMoved && !answer && !problem}>
            {problem ? (
              <span className="problem">{problem}</span>
            ) : (
              <>
                <strong>{shown.line ?? 'These are the report’s own cutoffs.'}</strong>
                <span className="fine">{shown.caption}</span>
              </>
            )}
          </output>
        </>
      )}
    </article>
  )
}

function Slider({ label, value, onChange }: { label: string; value: number; onChange: (value: number) => void }) {
  return (
    <label className="slider">
      <span>{label}</span>
      <b>{value.toFixed(2)}</b>
      <input
        type="range"
        min={0}
        max={1}
        step={0.01}
        value={value}
        aria-valuetext={value.toFixed(2)}
        onChange={(e) => onChange(Number(e.target.value))}
      />
    </label>
  )
}

/** `value`, but only once it has stopped changing for a moment. */
function useSettled<T>(value: T): T {
  const [settled, setSettled] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), PAUSE)
    return () => clearTimeout(timer)
  }, [value])
  return settled
}
