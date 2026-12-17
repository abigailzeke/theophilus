// The device's clock, as the top and the box's facts read it: one time for
// every reader, from one interval that starts with the first reader and
// stops with the last.

import { effectScope } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useNow } from '../../src/lib/clock'

afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
})

describe('the clock', () => {
  it('gives two readers one time, from one interval, stopped with the last reader', () => {
    vi.useFakeTimers({ now: new Date('2026-12-18T09:00:00Z') })
    const started = vi.spyOn(window, 'setInterval')
    const stopped = vi.spyOn(window, 'clearInterval')
    const first = effectScope()
    const second = effectScope()
    const a = first.run(() => useNow())!
    const b = second.run(() => useNow())!
    vi.advanceTimersByTime(30000)
    const read = [a.value.toISOString(), b.value.toISOString()]
    first.stop()
    const afterFirst = stopped.mock.calls.length
    second.stop()
    expect(started).toHaveBeenCalledTimes(1)
    expect(read).toEqual(['2026-12-18T09:00:30.000Z', '2026-12-18T09:00:30.000Z'])
    expect([afterFirst, stopped.mock.calls.length]).toEqual([0, 1])
  })
})
