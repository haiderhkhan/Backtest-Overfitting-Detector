/** The part everyone reads: the verdict, what to watch out for, and the three checks. */

import type { Card, Report, Verdict } from '../api'
import { CARD_HELP, VERDICT_MEANING } from '../content'
import { Icon, Note } from './ui'

interface SummaryProps {
  report: Report
  onDetails: (tab: string) => void
}

export function Summary({ report, onDetails }: SummaryProps) {
  const { verdict, alerts, cards, live_notes } = report.view
  return (
    <>
      <VerdictBanner verdict={verdict} />
      {alerts.map((alert) => (
        <Note key={alert}>{alert}</Note>
      ))}
      <section aria-labelledby="checks">
        <h2 id="checks">The three checks</h2>
        <div className="cards">
          {cards.map((card) => (
            <CheckCard key={card.name} card={card} onDetails={onDetails} />
          ))}
        </div>
      </section>
      {live_notes.length > 0 && (
        <Note tone="info">
          <h3>About this live report</h3>
          <ul>
            {live_notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </Note>
      )}
    </>
  )
}

function VerdictBanner({ verdict }: { verdict: Verdict }) {
  return (
    <section className={`verdict ${verdict.grade}`} aria-labelledby="verdict">
      <p className="eyebrow">The verdict</p>
      <h2 id="verdict">
        <Icon name={verdict.grade} />
        {verdict.label}
      </h2>
      <p className="meaning">{VERDICT_MEANING[verdict.label]}</p>
      <p>
        Decided by: <strong>{fullTitle(verdict.driven_by, verdict.driven_by_title)}</strong>
      </p>
      <ReportWords text={verdict.text} />
    </section>
  )
}

function CheckCard({ card, onDetails }: { card: Card; onDetails: (tab: string) => void }) {
  const help = CARD_HELP[card.name]
  const id = `card-${card.name}`
  return (
    <article className={`card ${card.style} ${card.is_driver ? 'driver' : ''}`} aria-labelledby={id}>
      {card.is_driver && <p className="badge">This check decided the verdict</p>}
      <p className="eyebrow">{fullTitle(card.name, card.title)}</p>
      <h3 id={id}>{help.question}</h3>
      <p className="value">{card.value_text}</p>
      <p className="grade">
        <Icon name={card.style} />
        {card.word}
      </p>
      <p className="fine">{card.sub_line}</p>
      {card.reason && <p>{card.reason}</p>}
      {card.low_evidence_note && <Note>{card.low_evidence_note}</Note>}
      <h4>What does this mean?</h4>
      <p>{help.meaning}</p>
      <ReportWords text={card.verdict} />
      {card.warnings.map((warning) => (
        <Note key={warning}>
          <p>
            <strong>Warning:</strong> {warning}
          </p>
        </Note>
      ))}
      {/* the special spaces keep "red < 0.50" together on one line */}
      <p className="fine cutoffs">Cutoffs: {card.cutoffs.replace(/ ([<>≤≥]) /g, '\u00a0$1\u00a0')}</p>
      <button type="button" aria-label={`See details: ${help.question}`} onClick={() => onDetails(help.tab)}>
        See details
      </button>
    </article>
  )
}

function ReportWords({ text }: { text: string }) {
  return (
    <p>
      <span className="fine">In the report’s words:</span> <em className="quote">{text}</em>
    </p>
  )
}

/** "Deflated Sharpe Ratio (DSR)" */
export function fullTitle(name: string, title: string): string {
  const short = CARD_HELP[name]?.short
  return short ? `${title} (${short})` : title
}
