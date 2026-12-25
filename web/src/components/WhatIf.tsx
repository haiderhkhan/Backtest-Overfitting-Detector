/** "What if the cutoffs were different?" The reader moves the cutoffs and the server says what
 *  each check would then read. Nothing here goes back into the report, the verdict or the cards. */

import { useEffect, useState, type CSSProperties } from 'react'
import { useJson, whatIfUrl, type Report, type WhatIfBlock } from '../api'
import { fullTitle } from './Summary'
import { Icon, Note } from './ui'

const PAUSE = 200 // ms without movement before the server is asked, so a drag is one request

const REBUILT = 'This report was built again after you opened it. Press Refresh to see the new one.'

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
  const isRebuilt = answer !== null && answer.value_text !== start.value_text // another window refreshed this report
  const problem = isRebuilt ? REBUILT : url === settled ? error : null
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
          {start.caution && <Note>{start.caution}</Note>}
          <Strip block={start} low={low} high={high} />
          <Slider about={id} label={start.low_label} value={low} onChange={(value) => setLow(Math.min(value, high))} />
          <Slider about={id} label={start.high_label} value={high} onChange={(value) => setHigh(Math.max(value, low))} />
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

/** The three zones between 0 and 1, and where the report's number sits. The zones only follow
 *  the sliders: which word applies is for the server to say. */
function Strip({ block, low, high }: { block: WhatIfBlock; low: number; high: number }) {
  const sizes = [low, high - low, 1 - high]
  const ranges = [`below ${low.toFixed(2)}`, `${low.toFixed(2)} to ${high.toFixed(2)}`, `above ${high.toFixed(2)}`]
  return (
    <figure className="strip" style={{ '--at': block.marker } as CSSProperties}>
      <p className="marker-text">
        This report: <strong>{block.value_text}</strong>
      </p>
      <div className="zones" aria-hidden="true">
        {block.zones.map((zone, i) => (
          <span key={zone.grade} className={zone.grade} style={{ width: `${sizes[i] * 100}%` }}>
            <i>{zone.word}</i>
          </span>
        ))}
        <b className="marker" />
      </div>
      <ul className="zone-key">
        {block.zones.map((zone, i) => (
          <li key={zone.grade} className={zone.grade}>
            <Icon name={zone.grade} />
            <span>
              <strong>{zone.word}</strong> {ranges[i]}
            </span>
          </li>
        ))}
      </ul>
    </figure>
  )
}

interface SliderProps {
  about: string // id of the heading that says which check this is
  label: string
  value: number
  onChange: (value: number) => void
}

function Slider({ about, label, value, onChange }: SliderProps) {
  return (
    <label className="slider">
      <span>{label}</span>
      <b aria-hidden="true">{value.toFixed(2)}</b>
      <input
        type="range"
        min={0}
        max={1}
        step={0.01}
        value={value}
        aria-valuetext={value.toFixed(2)}
        aria-describedby={about}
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
