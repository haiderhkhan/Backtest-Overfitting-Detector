import type { KeyboardEvent, ReactNode } from 'react'

interface TabsProps {
  tabs: { id: string; label: string; content: ReactNode }[]
  active: string
  onChange: (id: string) => void
}

/** Click a tab, or move with the arrow, Home and End keys (the usual keyboard rules for tabs). */
export function Tabs({ tabs, active, onChange }: TabsProps) {
  const here = tabs.findIndex((t) => t.id === active)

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
      <div className="tabs" role="tablist" aria-labelledby="dig-deeper" onKeyDown={onKeyDown}>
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
