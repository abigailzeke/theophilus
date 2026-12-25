// @ts-nocheck: the drives' own module, which the App's types do not cover.
// @vitest-environment node

import { afterEach, describe, expect, it, vi } from 'vitest'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.resetModules()
  vi.restoreAllMocks()
})

// What `ask` records, by the drives' module as a system loads it, and the
// lines that are printed.
async function asked(platform, ask) {
  vi.stubGlobal('process', { ...process, platform })
  const printed = vi.spyOn(console, 'log').mockImplementation(() => {})
  const record = vi.fn()
  ask(await import('../../e2e/on-linux.mjs'), record)
  return { recorded: record.mock.calls, lines: printed.mock.calls.flat() }
}

describe('a check that Linux cannot be asked', () => {
  const ask = ({ skippedOnLinux }, record) => skippedOnLinux(record, 'no GPU')('the ring', false, 'no ground')

  it('is recorded on a Mac', async () => {
    expect(await asked('darwin', ask)).toEqual({ recorded: [['the ring', false, 'no ground']], lines: [] })
  })

  it('is skipped on Linux, and says why', async () => {
    expect(await asked('linux', ask)).toEqual({ recorded: [], lines: ['skipped: the ring: no GPU'] })
  })
})

describe('a check that is known to fail on Linux', () => {
  const ask = ({ failsOnLinux }, record) => {
    const check = failsOnLinux(record, 'too faint', /^4\.4\d$/)
    check('the words', false, '4.47')
    check('the words', false, '3.10')
    check('the words', true, '')
  }

  it('is recorded on a Mac', async () => {
    expect((await asked('darwin', ask)).recorded).toEqual([['the words', false, '4.47'], ['the words', false, '3.10'], ['the words', true, '']])
  })

  it('is expected on Linux as it is known, and recorded where it fails otherwise or passes', async () => {
    expect(await asked('linux', ask)).toEqual({ recorded: [['the words', false, '3.10'], ['the words', true, '']], lines: ['xfailed: the words: too faint (4.47)'] })
  })
})
