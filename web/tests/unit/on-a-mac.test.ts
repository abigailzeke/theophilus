// @ts-nocheck: the drives' own module, which the App's types do not cover.
// @vitest-environment node

import { afterEach, describe, expect, it, vi } from 'vitest'
import { GPU, onAMac } from '../../e2e/on-a-mac.mjs'

afterEach(() => vi.unstubAllGlobals())

// What a check that fails records, and what is printed of it, on a system.
function asked(platform) {
  vi.stubGlobal('process', { ...process, platform })
  const printed = vi.spyOn(console, 'log').mockImplementation(() => {})
  const record = vi.fn()
  onAMac(record, GPU)('the ring', false, 'no ground')
  const lines = printed.mock.calls.flat()
  printed.mockRestore()
  return { recorded: record.mock.calls, lines }
}

describe('a check that only a Mac can be asked', () => {
  it('is recorded on a Mac', () => {
    expect(asked('darwin')).toEqual({ recorded: [['the ring', false, 'no ground']], lines: [] })
  })

  it('is skipped on Linux, and says why', () => {
    expect(asked('linux')).toEqual({ recorded: [], lines: [`skipped: the ring: ${GPU}`] })
  })
})
