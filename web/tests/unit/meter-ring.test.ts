// MeterRing: a share as a small ring, then its label and its percentage,
// a meter named by its label, or by the name its label is short for, as
// the box draws the context and the week's usage; and with no value, no
// meter, its label or its name heard before its words.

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
  it('is a meter at 0, between and full, its fill’s dasharray its share', () => {
    expect(drawn({ value: 0, says: '0%' })).toMatchObject({ meter: { named: true, min: '0', max: '100', now: '0', text: '0%' }, fill: null, heard: false })
    expect(drawn({ value: 50, says: '50%', warn: true })).toMatchObject({ warn: true, meter: { now: '50', text: '50%' }, fill: '50 100' })
    expect(drawn({ value: 100, says: '100%' })).toMatchObject({ warn: false, meter: { now: '100' }, fill: '100 100' })
  })

  it('with no value is no meter, and its words are for screen readers alone', () => {
    expect(drawn({ value: null, says: 'No data yet' })).toMatchObject({ meter: null, fill: null, heard: true })
  })

  it('with a name its label is short for, is a meter of that name, and its drawn label is hidden from screen readers', () => {
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp(MeterRing, { label: 'Week', name: 'Weekly usage', value: 24, says: '24%' })
    app.mount(root)
    const meter = root.querySelector('[role=meter]')!
    const label = root.querySelector('[data-testid=meter-ring-label]')!
    const seen = { name: meter.getAttribute('aria-label'), labelledBy: meter.getAttribute('aria-labelledby'), drawn: label.textContent, labelHidden: label.getAttribute('aria-hidden') }
    app.unmount()
    root.remove()
    expect(seen).toEqual({ name: 'Weekly usage', labelledBy: null, drawn: 'Week', labelHidden: 'true' })
  })

  it('with a name and no value, is no meter, and screen readers hear the name in its label’s place, then its words', () => {
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp(MeterRing, { label: 'Week', name: 'Weekly usage', value: null, says: 'Not reported yet' })
    app.mount(root)
    const heard = [...root.querySelectorAll('[data-testid^=meter-ring-]')].filter((part) => !part.closest('[aria-hidden=true]')).map((part) => part.textContent)
    const seen = { heard, meter: root.querySelector('[role=meter]'), fill: root.querySelector('circle[stroke-dasharray]'), label: root.querySelector('[data-testid=meter-ring-label]')!.textContent }
    app.unmount()
    root.remove()
    expect(seen).toEqual({ heard: ['Weekly usage', 'Not reported yet'], meter: null, fill: null, label: 'Week' })
  })

  it('without a name, is named by its drawn label, which screen readers read', () => {
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp(MeterRing, { label: 'Context', value: 18, says: '18%' })
    app.mount(root)
    const meter = root.querySelector('[role=meter]')!
    const label = root.querySelector('[data-testid=meter-ring-label]')!
    const seen = { name: meter.getAttribute('aria-label'), labelledBy: meter.getAttribute('aria-labelledby') === label.id, labelHidden: label.getAttribute('aria-hidden') }
    app.unmount()
    root.remove()
    expect(seen).toEqual({ name: null, labelledBy: true, labelHidden: null })
  })
})
