import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

Element.prototype.scrollIntoView = () => {} // jsdom has no layout, so nothing to scroll

afterEach(() => {
  cleanup()
  window.history.replaceState(null, '', '/') // the open tab lives in the address
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})
