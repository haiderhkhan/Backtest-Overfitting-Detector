/** Small pieces used all over the page. */

import { Component, type ReactNode } from 'react'

// Every grade has its own shape, so it can be told apart without colour.
const SHAPES: Record<string, ReactNode> = {
  green: (
    <>
      <circle cx="12" cy="12" r="10" />
      <path d="m7.5 12.5 3 3 6-6.5" />
    </>
  ),
  yellow: (
    <>
      <path d="M12 2.5 22.5 21h-21Z" />
      <path d="M12 9.5v5M12 17.7v.01" />
    </>
  ),
  red: (
    <>
      <path d="M8 2h8l6 6v8l-6 6H8l-6-6V8Z" />
      <path d="m8.5 8.5 7 7m0-7-7 7" />
    </>
  ),
  unknown: (
    <>
      <circle cx="12" cy="12" r="10" strokeDasharray="4 3" />
      <path d="M9.3 9.3a2.8 2.8 0 1 1 3.9 2.6c-.8.4-1.2.9-1.2 1.8M12 17v.01" />
    </>
  ),
  info: (
    <>
      <circle cx="12" cy="12" r="10" />
      <path d="M12 11v6M12 7.3v.01" />
    </>
  ),
}

/** Always used next to a word that says the same thing, so screen readers skip it. */
export function Icon({ name }: { name: string }) {
  return (
    <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">
      {SHAPES[name] ?? SHAPES.unknown}
    </svg>
  )
}

interface NoteProps {
  tone?: 'yellow' | 'red' | 'info'
  children: ReactNode
}

/** A box for warnings and notes. It has no way to close, on purpose. */
export function Note({ tone = 'yellow', children }: NoteProps) {
  return (
    <div className={`note ${tone}`}>
      <Icon name={tone} />
      <div>{children}</div>
    </div>
  )
}

/** Catches a crash while drawing, so the page never goes blank without a word. */
export class CrashNote extends Component<{ children: ReactNode }> {
  static getDerivedStateFromError = () => ({ hasCrashed: true })
  state = { hasCrashed: false }

  render() {
    if (!this.state.hasCrashed) return this.props.children
    return (
      <div role="alert">
        <Note tone="red">
          <p>
            The page could not draw this report. If the code changed lately, run <code>npm run build</code> in the
            web folder. Then reload this page.
          </p>
        </Note>
      </div>
    )
  }
}

/** A link that opens in a new tab. */
export function Link({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  )
}

/** Text from the API that may hold one [label](https://...) link. */
export function WithLink({ text }: { text: string }) {
  const [before, label, href, after] = text.split(/\[(.+?)\]\((https:.+?)\)/)
  if (!href) return text
  return (
    <>
      {before}
      <Link href={href}>{label}</Link>
      {after}
    </>
  )
}

/** Fixed decimals for a table. A missing number is "n/a", never 0. */
export function fixed(value: number | null, decimals: number): string {
  return value === null ? 'n/a' : value.toFixed(decimals)
}

/** One line in everyday words, next to a chart. */
export function HowToRead({ children }: { children: string }) {
  return (
    <p>
      <strong>How to read this:</strong> {children}
    </p>
  )
}

interface BinTableProps<T> {
  label: string
  axis: string
  counted: string
  bins: T[]
  last: string // heading of the last column
  describe: (bin: T) => string
}

/** A histogram in numbers, for anyone who cannot see it or wants to check it. */
export function BinTable<T extends { start: number; end: number; count: number }>(props: BinTableProps<T>) {
  const { label, axis, counted, bins, last, describe } = props
  return (
    <details>
      <summary>The same chart as a table</summary>
      <div className="scroll" role="region" aria-label={label} tabIndex={0}>
        <table>
          <thead>
            <tr>
              <th scope="col">{axis} from</th>
              <th scope="col">{axis} to</th>
              <th scope="col">{counted}</th>
              <th scope="col">{last}</th>
            </tr>
          </thead>
          <tbody>
            {bins.map((bin) => (
              <tr key={bin.start}>
                <td>{bin.start}</td>
                <td>{bin.end}</td>
                <td>{bin.count}</td>
                <td>{describe(bin)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}
