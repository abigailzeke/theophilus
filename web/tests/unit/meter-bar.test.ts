// MeterBar: a share from 0 to 1 as a labelled bar, a meter named by its
// label whose values are the share's, as Settings › Session draws the
// context and the week's usage.

import { createApp } from 'vue'
import { describe, expect, it } from 'vitest'
import MeterBar from '../../src/components/MeterBar.vue'

function drawn(share: number | null, says: string) {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(MeterBar, { label: 'Context usage', share, says })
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
  }
  app.unmount()
  return seen
}

describe('the meter bar', () => {
  it('reads an empty share as a meter at 0, with its track and no width filled', () => {
    expect(drawn(0, '0%')).toEqual({
      label: 'Context usage',
      says: '0%',
      saysHidden: 'true',
      saysClasses: expect.not.arrayContaining(['sr-only']),
      meter: { named: true, min: '0', max: '1', now: '0', text: '0%' },
      svgHidden: null,
      track: '100',
      fill: '0',
    })
  })

  it('reads a share between as itself, filled to its width', () => {
    expect(drawn(0.5, '50%')).toMatchObject({ meter: { named: true, min: '0', max: '1', now: '0.5', text: '50%' }, fill: '50' })
    expect(drawn(0.25, '25%')).toMatchObject({ meter: { now: '0.25', text: '25%' }, fill: '25' })
  })

  it('reads a full share as a meter at 1, filled whole', () => {
    expect(drawn(1, '100%')).toMatchObject({ meter: { named: true, min: '0', max: '1', now: '1', text: '100%' }, track: '100', fill: '100' })
  })

  it('with no share is no meter: an empty track, and its words for screen readers alone', () => {
    expect(drawn(null, 'No data yet')).toEqual({
      label: 'Context usage',
      says: 'No data yet',
      saysHidden: null,
      saysClasses: expect.arrayContaining(['sr-only']),
      meter: null,
      svgHidden: 'true',
      track: '100',
      fill: null,
    })
  })
})
