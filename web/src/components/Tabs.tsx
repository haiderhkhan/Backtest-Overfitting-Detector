import { useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from 'react'

interface TabsProps {
  tabs: { id: string; label: string; content: ReactNode }[]
  active: string
  onChange: (id: string) => void
}

/** The open tab lives in the address (#pbo), so a reload keeps it and a link can point to it.
 *  An address without a tab we know opens the first one. */
export function useHashTab(ids: string[]): [string, (id: string) => void] {
  const fromAddress = () => ids.find((id) => `#${id}` === window.location.hash) ?? ids[0]
  const [tab, setTab] = useState(fromAddress)

  useEffect(() => {
    const follow = () => setTab(fromAddress()) // someone edits the address, or opens a link in this window
    window.addEventListener('hashchange', follow)
    return () => window.removeEventListener('hashchange', follow)
  }, [])

  function open(id: string) {
    window.history.replaceState(null, '', `#${id}`) // no scroll jump, and Back still leaves the page
    setTab(id)
  }
  return [tab, open]
}

/** Scrolls to the tabs and puts the keyboard on one of them. */
export function goToTab(id: string) {
  const button = document.getElementById(`tab-${id}`)
  button?.focus({ preventScroll: true })
  button?.scrollIntoView({ block: 'start', inline: 'nearest' })
}

/** Click a tab, or move with the arrow, Home and End keys (the usual keyboard rules for tabs). */
export function Tabs({ tabs, active, onChange }: TabsProps) {
  const here = tabs.findIndex((t) => t.id === active)
  const row = useRef<HTMLDivElement>(null)

  // On a phone the row scrolls sideways: keep the open tab in sight, with a bit of the next ones.
  useEffect(() => {
    const button = document.getElementById(`tab-${active}`)
    if (row.current && button) row.current.scrollLeft = button.offsetLeft - (row.current.clientWidth - button.offsetWidth) / 2
  }, [active])

  function onKeyDown(event: KeyboardEvent) {
    const last = tabs.length - 1
    const goTo: Record<string, number> = {
      ArrowRight: here === last ? 0 : here + 1,
      ArrowLeft: here === 0 ? last : here - 1,
      Home: 0,
      End: last,
    }
    const next = tabs[goTo[event.key]]
    if (!next) return
    event.preventDefault()
    onChange(next.id)
    document.getElementById(`tab-${next.id}`)?.focus()
  }

  return (
    <>
      <div ref={row} className="tabs" role="tablist" aria-labelledby="dig-deeper" onKeyDown={onKeyDown}>
        {tabs.map((t) => (
          <button
            key={t.id}
            type="button"
            role="tab"
            id={`tab-${t.id}`}
            aria-selected={t.id === active}
            aria-controls="tab-panel"
            tabIndex={t.id === active ? 0 : -1}
            onClick={() => onChange(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>
      <div className="tab-panel" role="tabpanel" id="tab-panel" aria-labelledby={`tab-${active}`} tabIndex={0}>
        {tabs[here].content}
      </div>
    </>
  )
}
