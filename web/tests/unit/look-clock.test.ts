// @ts-nocheck: the look tool is plain JavaScript run by Node, with no types.
// @vitest-environment node
//
// The clocks a capture holds still: a held Date answers as the real one
// does, with new and without, and Node's real clock comes back when it is
// released.

import { afterEach, describe, expect, it } from 'vitest'
import { heldDate, holdClock } from '../../e2e/look-clock.mjs'

const HELD = Date.parse('2026-12-09T12:00:00Z')
const Real = Date

describe('a held Date', () => {
  const Held = heldDate(Real, HELD, false)

  it('makes every date with no time given at the instant held', () => {
    expect(new Held().getTime()).toBe(HELD)
    expect(Held.now()).toBe(HELD)
  })

  it('answers a call without new, as the real one does, with the instant held', () => {
    expect(Held()).toBe(new Real(HELD).toString())
    expect(Held(2020, 0, 1)).toBe(new Real(HELD).toString())
  })

  it('makes a date with a time given as the real one does', () => {
    expect(new Held(0).getTime()).toBe(0)
    expect(new Held('2027-05-15T08:30:00Z').toISOString()).toBe('2027-05-15T08:30:00.000Z')
    expect(new Held(2027, 4, 15).getTime()).toBe(new Real(2027, 4, 15).getTime())
    expect(Number.isNaN(new Held(undefined).getTime())).toBe(true)
  })

  it('makes real dates, and keeps the real one’s other functions', () => {
    expect(new Held()).toBeInstanceOf(Real)
    expect(new Held()).toBeInstanceOf(Held)
    expect(new Real()).toBeInstanceOf(Held)
    expect(Held.parse('2026-12-09T12:00:00Z')).toBe(HELD)
    expect(Held.UTC(2026, 11, 9, 12)).toBe(HELD)
  })

  it('makes dates whose constructor is the held Date', () => {
    expect(new Held().constructor).toBe(Held)
    expect(new Held(0).constructor).toBe(Held)
  })

  it('runs on from the instant held, where it is asked to', () => {
    const running = heldDate(Real, HELD, true)
    const first = running.now()
    expect(first).toBeGreaterThanOrEqual(HELD)
    expect(first).toBeLessThan(HELD + 1000)
    expect(new running().getTime()).toBe(HELD)
  })
})

describe('Node’s clock', () => {
  afterEach(() => {
    globalThis.Date = Real
  })

  it('is held until released, and then the real one again', () => {
    const release = holdClock(HELD)
    expect(Date.now()).toBe(HELD)
    expect(new Date().getTime()).toBe(HELD)
    release()
    expect(globalThis.Date).toBe(Real)
  })
})
