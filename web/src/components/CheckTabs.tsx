/** One tab per check: the details behind each card. */

import type { Card, DsrDetails, PboDetails, WalkForwardDetails } from '../api'
import { CHART_HELP } from '../content'
import { DsrChart, FoldChart, LambdaChart } from './charts'
import { BinTable, fixed, HowToRead, Icon, Note } from './ui'

export function DsrTab({ dsr }: { dsr: DsrDetails }) {
  const { chart } = dsr
  return (
    <>
      {dsr.why && <p className="lead">{dsr.why}</p>}

      <h3>Both trial counts, side by side</h3>
      <ul>
        {dsr.lines.map((line) => (
          <li key={line.text}>
            {line.text}
            {line.headline && <strong> ← headline (num_trials_mode)</strong>}
          </li>
        ))}
      </ul>
      {dsr.effective_n_caption && <p className="fine">{dsr.effective_n_caption}</p>}

      <h3>Winner’s Sharpe vs the luck-only bar ({chart.unit})</h3>
      {chart.note && <Note tone="info">{chart.note}</Note>}
      {chart.rows.length > 0 && (
        <>
          <HowToRead>{CHART_HELP.dsr}</HowToRead>
          <DsrChart rows={chart.rows} unit={chart.unit} />
        </>
      )}
      {dsr.gap_text && <p className="fine">{dsr.gap_text}</p>}
    </>
  )
}

export function PboTab({ pbo, card }: { pbo: PboDetails; card: Card }) {
  return (
    <>
      <CardLines card={card} />
      <p>
        Diagnosis: <code>{pbo.diagnosis ?? 'none'}</code>
      </p>
      {pbo.no_diff_text && <Note tone="info">{pbo.no_diff_text}</Note>}
      {pbo.sentence && <p>{pbo.sentence}</p>}
      {!card.reason && (
        <>
          <h3>Where the winner landed on unseen data</h3>
          {pbo.bins.length > 0 ? (
            <>
              <p className="fine">
                λ (lambda) is the winner’s rank on unseen data, turned into one number for each split.
              </p>
              <HowToRead>{CHART_HELP.pbo}</HowToRead>
              <LambdaChart bins={pbo.bins} />
            </>
          ) : (
            <p>No lambda values in the report.</p>
          )}
          {pbo.bound_caption && <p className="fine">{pbo.bound_caption}</p>}
          {pbo.bins.length > 0 && (
            <BinTable
              label="Number of splits per lambda range"
              axis="λ"
              counted="Splits"
              bins={pbo.bins}
              last="Winner on unseen data"
              describe={(bin) => (bin.worse ? 'below the median' : 'at or above the median')}
            />
          )}
        </>
      )}
    </>
  )
}

export function WalkForwardTab({ walk, card }: { walk: WalkForwardDetails; card: Card }) {
  const columns = Object.keys(walk.folds[0] ?? {})
  return (
    <>
      <p className="lead">Decay ratio (mean OOS Sharpe ÷ mean IS Sharpe): {card.value_text}</p>
      <CardLines card={card} />
      <p className="fine">{card.sub_line}</p>
      {card.low_evidence_note && <Note>{card.low_evidence_note}</Note>}
      <Note tone="info">{walk.swing_note}</Note>

      <h3>Folds</h3>
      {walk.folds.length > 0 ? (
        <>
          <p className="fine">
            IS = in-sample, one stretch of time. OOS = out-of-sample, the test window right after it.
          </p>
          <div className="scroll" role="region" aria-label="Folds" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  {columns.map((name) => (
                    <th key={name} scope="col">
                      {name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {walk.folds.map((fold) => (
                  <tr key={fold.Fold}>
                    {columns.map((name) => (
                      <td key={name}>{foldCell(name, fold[name])}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <p>No folds in the report.</p>
      )}

      {walk.chart.length > 0 && (
        <>
          <h3>In-sample vs out-of-sample Sharpe per fold ({walk.sharpe_unit})</h3>
          <HowToRead>{CHART_HELP.walk}</HowToRead>
          <FoldChart rows={walk.chart} unit={walk.sharpe_unit} />
        </>
      )}
    </>
  )
}

/** The card's grade, words and warnings again, so a tab can be read on its own. */
function CardLines({ card }: { card: Card }) {
  return (
    <>
      <p className={`grade ${card.style}`}>
        <Icon name={card.style} />
        {card.word}
      </p>
      <p>{card.verdict}</p>
      {card.reason && <Note>{card.reason}</Note>}
      {card.warnings.map((warning) => (
        <Note key={warning}>
          <p>
            <strong>Warning:</strong> {warning}
          </p>
        </Note>
      ))}
    </>
  )
}

function foldCell(column: string, value: string | number | null): string | number {
  if (value === null) return 'n/a'
  if (typeof value === 'string' || column === 'Fold') return value
  return fixed(value, column.includes('drawdown') ? 3 : 2)
}
