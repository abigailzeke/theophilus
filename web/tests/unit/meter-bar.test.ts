// MeterBar: a share as a labelled bar, on a scale of 0 to 100: a meter named
// by its label, its values in percent, its fill drawn from `filled` where
// given, and no meter with no value.

import { createApp } from 'vue'
import { describe, expect, it } from 'vitest'
import MeterBar from '../../src/components/MeterBar.vue'

function drawn(props: { value: number | null; says: string; filled?: number; warn?: boolean }) {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(MeterBar, { label: 'Context usage', ...props })
  app.mount(root)
  const at = (testid: string) => root.querySelector(`[data-testid=${testid}]`)
  const meter = root.querySelector('[role=meter]')
  const svg = root.querySelector('svg')!
  const seen = {
    label: at('meter-bar-label')?.textContent,
    says: at('meter-bar-says')?.textContent,
    saysHidden: at('meter-bar-says')?.getAttribute('aria-hidden') ?? null,
    saysClasses: at('meter-bar-says')?.className.split(/\s+/) ?? [],
    meter: meter && {
      named: meter.getAttribute('aria-labelledby') === at('meter-bar-label')?.id,
      min: meter.getAttribute('aria-valuemin'),
      max: meter.getAttribute('aria-valuemax'),
      now: meter.getAttribute('aria-valuenow'),
      text: meter.getAttribute('aria-valuetext'),
    },
    svgHidden: svg.getAttribute('aria-hidden'),
    track: svg.querySelector('rect')?.getAttribute('width'),
    fill: at('meter-bar-fill')?.getAttribute('width') ?? null,
    warn: at('meter-bar')?.hasAttribute('data-warn'),
  }
  app.unmount()
  return seen
}

describe('the meter bar', () => {
  it('is a meter at 0 for a value of 0, with its track and no fill', () => {
    expect(drawn({ value: 0, says: '0%' }).saysClasses).not.toContain('sr-only')
    expect(drawn({ value: 0, says: '0%' })).toEqual({
      label: 'Context usage',
      says: '0%',
      saysHidden: 'true',
      saysClasses: expect.arrayContaining(['text-sm', 'leading-6']),
      meter: { named: true, min: '0', max: '100', now: '0', text: '0%' },
      svgHidden: null,
      track: '100',
      fill: null,
      warn: false,
    })
  })

  it('is a meter at its value between, its fill as wide', () => {
    expect(drawn({ value: 50, says: '50%' })).toMatchObject({ meter: { named: true, min: '0', max: '100', now: '50', text: '50%' }, fill: '50' })
    expect(drawn({ value: 94, says: '94%' })).toMatchObject({ meter: { now: '94', text: '94%' }, fill: '94' })
  })

  it('is a meter at 100 for a full share, its fill the whole track', () => {
    expect(drawn({ value: 100, says: '100%' })).toMatchObject({ meter: { named: true, min: '0', max: '100', now: '100', text: '100%' }, track: '100', fill: '100' })
  })

  it('takes its fill’s width from filled where given: a share under 1% is a meter at 0 with a fill of 1', () => {
    expect(drawn({ value: 0, filled: 1, says: 'Under 1%' })).toMatchObject({ meter: { now: '0', text: 'Under 1%' }, fill: '1' })
  })

  it('with no value is no meter: an empty track, and its words for screen readers alone', () => {
    expect(drawn({ value: null, says: 'No data yet' })).toEqual({
      label: 'Context usage',
      says: 'No data yet',
      saysHidden: null,
      saysClasses: expect.arrayContaining(['sr-only']),
      meter: null,
      svgHidden: 'true',
      track: '100',
      fill: null,
      warn: false,
    })
  })

  it('is marked to warn when told to, as the ring is, and not otherwise', () => {
    expect([drawn({ value: 50, says: '50%', warn: true }).warn, drawn({ value: 50, says: '50%' }).warn]).toEqual([true, false])
  })
})
