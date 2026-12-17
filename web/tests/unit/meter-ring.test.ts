// MeterRing: a share as a small ring, then its label and its percentage,
// a meter named by its label, as the box draws the context and the week's
// usage.

import { createApp } from 'vue'
import { describe, expect, it } from 'vitest'
import MeterRing from '../../src/components/MeterRing.vue'

function drawn(props: Record<string, unknown>) {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(MeterRing, { label: 'Context', ...props })
  app.mount(root)
  const ring = root.querySelector('[data-testid=meter-ring]')!
  const meter = root.querySelector('[role=meter]')
  const seen = {
    gap: ring.className.split(/\s+/).filter((name) => name.startsWith('gap-')),
    warn: ring.hasAttribute('data-warn'),
    meter: meter && {
      named: meter.getAttribute('aria-labelledby') === root.querySelector('[data-testid=meter-ring-label]')?.id,
      min: meter.getAttribute('aria-valuemin'),
      max: meter.getAttribute('aria-valuemax'),
      now: meter.getAttribute('aria-valuenow'),
      text: meter.getAttribute('aria-valuetext'),
    },
    fill: root.querySelector('circle[stroke-dasharray]')?.getAttribute('stroke-dasharray') ?? null,
    heard: !root.querySelector('[data-testid=meter-ring-says]')?.hasAttribute('aria-hidden'),
  }
  app.unmount()
  return seen
}

describe('the meter ring', () => {
  it('sets its words four from the ring, as the boards do', () => {
    expect(drawn({ value: 24, says: '24%' }).gap).toEqual(['gap-1'])
  })

  it('reads 0, a share between and a full one as a meter, filled to its share', () => {
    expect(drawn({ value: 0, says: '0%' })).toMatchObject({ meter: { named: true, min: '0', max: '100', now: '0', text: '0%' }, fill: null, heard: false })
    expect(drawn({ value: 50, says: '50%', warn: true })).toMatchObject({ warn: true, meter: { now: '50', text: '50%' }, fill: '50 100' })
    expect(drawn({ value: 100, says: '100%' })).toMatchObject({ warn: false, meter: { now: '100' }, fill: '100 100' })
  })

  it('with no value is no meter, and its words are for screen readers alone', () => {
    expect(drawn({ value: null, says: 'No data yet' })).toMatchObject({ meter: null, fill: null, heard: true })
  })
})
