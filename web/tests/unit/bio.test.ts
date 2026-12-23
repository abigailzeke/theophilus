// The agent's bio, as lib/bio.ts reads it: the memory's profile drawn as
// its text, none where the memory keeps none, and a failure by why, for
// every answer the route can give and for a body not of its shape; and one
// reading of it, which says that it reads until its answer comes, each
// time it is asked.

import { describe, expect, it } from 'vitest'
import type { Result } from '../../src/lib/api'
import { bioOf, createBio } from '../../src/lib/bio'

const PROFILE = '## Facts\n\n- Rowan keeps Ines’s diary.'
const refused = (status: number, error: string): Result<unknown> => ({ ok: false, kind: 'refused', status, error, message: '' })

describe('an answer of the agent’s profile', () => {
  it('is drawn as its text, as the memory keeps it', () => {
    expect(bioOf({ ok: true, data: { profile: PROFILE } })).toEqual({ state: 'drawn', text: PROFILE })
  })

  it('is none where the memory keeps none, or nothing but white space', () => {
    for (const profile of [null, '', ' \n']) expect(bioOf({ ok: true, data: { profile } })).toEqual({ state: 'none' })
  })

  it('is a failure by why: the memory, no answer, or anything else, a body not of its shape among them', () => {
    expect(bioOf(refused(503, 'memory_unavailable'))).toEqual({ state: 'failed', why: 'memory' })
    expect(bioOf({ ok: false, kind: 'unreachable' })).toEqual({ state: 'failed', why: 'unreachable' })
    expect(bioOf(refused(500, 'failed'))).toEqual({ state: 'failed', why: 'failed' })
    for (const data of [null, 'words', [], {}, { profile: 7 }, { profile: { text: PROFILE } }]) expect(bioOf({ ok: true, data })).toEqual({ state: 'failed', why: 'failed' })
  })
})

describe('a reading of the bio', () => {
  it('says that it reads until its answer comes, at the first and at each after', async () => {
    const answers: Array<(result: Result<unknown>) => void> = []
    const { bio, read } = createBio(() => new Promise((resolve) => answers.push(resolve)))
    const states = [bio.value.state]
    for (const result of [refused(500, 'failed'), { ok: true, data: { profile: PROFILE } }] as Array<Result<unknown>>) {
      const reading = read()
      states.push(bio.value.state)
      answers.shift()!(result)
      await reading
      states.push(bio.value.state)
    }
    expect(states).toEqual(['reading', 'reading', 'failed', 'reading', 'drawn'])
  })
})
