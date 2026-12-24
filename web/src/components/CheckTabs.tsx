/** One tab per check: the details behind each card. */

import type { Card, DsrDetails, LambdaBin, PboDetails, WalkForwardDetails } from '../api'
import { DsrChart, FoldChart, LambdaChart } from './charts'
import { fixed, Icon, Note } from './ui'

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
      {chart.rows.length > 0 && <DsrChart rows={chart.rows} unit={chart.unit} />}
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
                λ (lambda) is the winner’s rank on unseen data, turned into one number for each split. Below 0, the
                winner did worse than the middle strategy.
              </p>
              <LambdaChart bins={pbo.bins} />
            </>
          ) : (
            <p>No lambda values in the report.</p>
          )}
          {pbo.bound_caption && <p className="fine">{pbo.bound_caption}</p>}
          {pbo.bins.length > 0 && <LambdaTable bins={pbo.bins} />}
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
            IS = in-sample, the stretch of time the winner is judged on. OOS = out-of-sample, the stretch right after it.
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

/** The chart in numbers, for anyone who cannot see it or wants to check it. */
function LambdaTable({ bins }: { bins: LambdaBin[] }) {
  return (
    <details>
      <summary>The same chart as a table</summary>
      <div className="scroll" role="region" aria-label="Number of splits per lambda range" tabIndex={0}>
        <table>
          <thead>
            <tr>
              <th scope="col">λ from</th>
              <th scope="col">λ to</th>
              <th scope="col">Splits</th>
              <th scope="col">Winner on unseen data</th>
            </tr>
          </thead>
          <tbody>
            {bins.map((bin) => (
              <tr key={bin.start}>
                <td>{bin.start}</td>
                <td>{bin.end}</td>
                <td>{bin.count}</td>
                <td>{bin.worse ? 'below the median' : 'at or above the median'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}
