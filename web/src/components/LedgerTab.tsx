import { useJson, type Ledger, type LedgerLink, type SharpeHistogram, type Trial } from '../api'
import { CHART_HELP, LUCK_LINE } from '../content'
import { SharpeChart } from './charts'
import { BinTable, fixed, HowToRead, Note } from './ui'

interface Column {
  key: keyof Trial
  label: string
  decimals?: number // set for columns of numbers
}

// Returns, volatility and drawdown stay fractions, exactly as logged: 0.08 is 8%.
const COLUMNS: Column[] = [
  { key: 'sharpe_ratio', label: 'Sharpe', decimals: 2 },
  { key: 'params', label: 'Settings (params)' },
  { key: 'proxy', label: 'Proxy' },
  { key: 'annualized_return', label: 'Return (annualized)', decimals: 3 },
  { key: 'volatility', label: 'Volatility (annualized)', decimals: 3 },
  { key: 'max_drawdown', label: 'Max drawdown', decimals: 3 },
  { key: 'num_observations', label: 'Weeks of data', decimals: 0 },
  { key: 'created_at', label: 'Logged at' },
  { key: 'trial_id', label: 'Trial id' },
  { key: 'params_error', label: 'Params error' },
]

interface Sort {
  key: keyof Trial
  down: boolean
}

/** What the reader chose to see. It lives in App, because this tab is gone while another one is open. */
export interface LedgerView {
  picked: string | null // null = the tag that goes with the report
  sort: Sort
}

interface LedgerTabProps {
  link: LedgerLink
  version: number
  view: LedgerView
  onView: (view: LedgerView) => void
}

export function LedgerTab({ link, version, view, onView }: LedgerTabProps) {
  const tag = view.picked ?? link.tag
  const { data, error } = useJson<Ledger>(tag && `/api/ledger?${new URLSearchParams({ tag })}`, version)
  const banner = link.choices.find((c) => c.tag === tag)?.banner

  if (link.message) return <Note tone="info">{link.message}</Note>
  return (
    <>
      {link.choices.length > 0 && tag && (
        <label className="picker">
          <span>Ledger tag (changes this table only)</span>
          <select name="ledger-tag" value={tag} onChange={(e) => onView({ ...view, picked: e.target.value })}>
            {link.choices.map((c) => (
              <option key={c.tag} value={c.tag}>
                {c.tag} ({c.trials} trials)
              </option>
            ))}
          </select>
        </label>
      )}
      {banner && <Note>{banner}</Note>}
      {error && <Note tone="red">{error}</Note>}
      {!error && !data && <p role="status">Loading the trials…</p>}
      {data && <LedgerTables ledger={data} sort={view.sort} onSort={(sort) => onView({ ...view, sort })} />}
    </>
  )
}

interface SortProps {
  sort: Sort
  onSort: (sort: Sort) => void
}

function LedgerTables({ ledger, sort, onSort }: { ledger: Ledger } & SortProps) {
  return (
    <>
      <h3>
        <span className="tag">{ledger.tag}</span>: {ledger.trials.length} trials
      </h3>
      {ledger.notes.map((note) => (
        <Note key={note}>{note}</Note>
      ))}
      <SharpeSpread histogram={ledger.histogram} />

      <h3>Every trial</h3>
      {ledger.trials.length > 0 ? (
        <TrialTable trials={ledger.trials} sort={sort} onSort={onSort} />
      ) : (
        <p>No trials under this tag.</p>
      )}

      <h3>Trials per tag</h3>
      <p className="fine">A partial or doubled tag shows up here.</p>
      <div className="scroll" role="region" aria-label="Trials per tag" tabIndex={0}>
        <table>
          <thead>
            <tr>
              <th scope="col">Tag</th>
              <th scope="col">Trials</th>
            </tr>
          </thead>
          <tbody>
            {ledger.trials_per_tag.map(({ tag, trials }) => (
              <tr key={tag}>
                <td className="tag">{tag ?? '(no tag)'}</td>
                <td>{trials}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}

/** How all the tries did, not only the winner. */
function SharpeSpread({ histogram }: { histogram: SharpeHistogram }) {
  const { unit, bins, best_text, missing_text, message } = histogram
  return (
    <>
      <h3>The Sharpe of every trial{unit && ` (${unit})`}</h3>
      <p className="lead">{LUCK_LINE}</p>
      {message ? (
        <Note tone="info">{message}</Note>
      ) : (
        <>
          <HowToRead>{CHART_HELP.ledger}</HowToRead>
          <p>
            <strong>{best_text}</strong>
          </p>
          <SharpeChart histogram={histogram} />
        </>
      )}
      {missing_text && <p className="fine">{missing_text}</p>}
      {!message && (
        <BinTable
          label="Number of trials per Sharpe range"
          axis="Sharpe"
          counted="Trials"
          bins={bins}
          last="Note"
          describe={(bin) => (bin.best ? 'holds the highest Sharpe' : '')}
        />
      )}
    </>
  )
}

function TrialTable({ trials, sort, onSort }: { trials: Trial[] } & SortProps) {
  // A new column of numbers starts with the highest, a column of words with A. The same column again turns around.
  const sortBy = ({ key, decimals }: Column) =>
    onSort({ key, down: key === sort.key ? !sort.down : decimals !== undefined })

  return (
    <>
      <p className="fine">
        Starts with the best Sharpe. Click a heading to sort. Returns and drawdowns are fractions: 0.08 means 8%.
      </p>
      <div className="scroll tall" role="region" aria-label="All trials under this tag" tabIndex={0}>
        <table>
          <thead>
            <tr>
              {COLUMNS.map((column) => (
                <th
                  key={column.key}
                  scope="col"
                  aria-sort={column.key === sort.key ? (sort.down ? 'descending' : 'ascending') : undefined}
                >
                  <button type="button" onClick={() => sortBy(column)}>
                    {column.label}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {sorted(trials, sort).map((trial) => (
              <tr key={trial.trial_id}>
                {COLUMNS.map((column) => (
                  <td key={column.key} className={column.key}>
                    {cell(trial, column)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}

/** Missing values go last, whichever way the column is sorted. */
function sorted(trials: Trial[], { key, down }: Sort): Trial[] {
  return trials.toSorted((a, b) => {
    const [x, y] = [a[key], b[key]]
    if (x === y) return 0
    if (x === null) return 1
    if (y === null) return -1
    return x < y === down ? 1 : -1
  })
}

function cell(trial: Trial, { key, decimals }: Column): string {
  const value = trial[key]
  const text = decimals === undefined ? String(value ?? '') : fixed(value as number | null, decimals)
  return key === 'sharpe_ratio' ? `${text} ${trial.sharpe_basis}` : text // never a Sharpe without its unit
}
