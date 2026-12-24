import type { Choice, Report, Sources } from '../api'
import { Icon, Note } from './ui'

interface SourceBarProps {
  sources: Sources
  choice: Choice
  report: Report | null // the one on screen, if any
  isBusy: boolean
  onPick: (choice: Choice) => void
  onRefresh: () => void
}

export function SourceBar({ sources, choice, report, isBusy, onPick, onRefresh }: SourceBarProps) {
  const isLive = choice.source === 'live'
  const newest = sources.tags[0]?.tag

  return (
    <section className="source" aria-label="Where this report comes from">
      <div className="source-row">
        <fieldset className="switch">
          <legend>Report source</legend>
          <label>
            <input
              type="radio"
              name="source"
              checked={isLive}
              disabled={!newest}
              onChange={() => onPick({ source: 'live', tag: newest })}
            />
            <span>Live</span>
          </label>
          <label>
            <input
              type="radio"
              name="source"
              checked={!isLive}
              onChange={() => onPick({ source: 'saved', tag: null })}
            />
            <span>Saved example</span>
          </label>
        </fieldset>
        {isLive && choice.tag && (
          <TagPicker sources={sources} tag={choice.tag} onPick={(tag) => onPick({ source: 'live', tag })} />
        )}
        {/* aria-disabled, not disabled: that would take the keyboard focus away */}
        <button type="button" onClick={isBusy ? undefined : onRefresh} aria-disabled={isBusy}>
          {isBusy ? 'Working…' : 'Refresh'}
        </button>
      </div>

      {isLive && (
        <p className="fine">Live means built from the log of trials on this computer. No prices are downloaded.</p>
      )}
      {report && (
        <p className="fine">
          {report.computed_at
            ? `Computed ${new Date(report.computed_at).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' })}`
            : 'Compute time not recorded'}
          {report.tag && (
            <>
              {' · Tag: '}
              <code>{report.tag}</code>
            </>
          )}
        </p>
      )}
      {sources.hidden_tags_line && (
        <p className="fine with-icon">
          <Icon name="info" /> {sources.hidden_tags_line}
        </p>
      )}
      {isBusy && report && (
        <p className="fine" role="status">
          Building the report again. This takes about 30 seconds. Until then you see the old one.
        </p>
      )}
      {report?.notice && <Note>{report.notice}</Note>}
    </section>
  )
}

interface TagPickerProps {
  sources: Sources
  tag: string
  onPick: (tag: string) => void
}

function TagPicker({ sources, tag, onPick }: TagPickerProps) {
  const isListed = sources.tags.some((t) => t.tag === tag)
  return (
    <label className="picker">
      <span>Test run (tag)</span>
      <select name="tag" value={tag} onChange={(e) => onPick(e.target.value)}>
        {!isListed && <option value={tag}>{tag} (no longer listed)</option>}
        {sources.tags.map((t) => (
          <option key={t.tag} value={t.tag}>
            {t.tag} ({t.trials} trials)
          </option>
        ))}
      </select>
    </label>
  )
}
