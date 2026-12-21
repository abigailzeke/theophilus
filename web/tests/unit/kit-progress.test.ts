// The kit's Progress, as jsdom sees it: a progress bar of 0 to 100, named
// by its caller, at its value in whole percent, held within 0 and 100,
// its ring hidden from a screen reader and its fill's dash at its value,
// with no circle of fill at none. How it looks is e2e/kit.mjs's to hold.

import { h } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import { Progress } from '../../src/components/ui/progress'
import { mount } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

async function seen(value: number) {
  made?.unmount()
  made = await mount(() => h(Progress, { modelValue: value, label: 'Uploading' }))
  const bar = made.root.querySelector('[data-slot=progress]') as HTMLElement
  return {
    role: bar.getAttribute('role'),
    name: bar.getAttribute('aria-label'),
    values: ['aria-valuemin', 'aria-valuemax', 'aria-valuenow'].map((name) => bar.getAttribute(name)),
    ring: bar.querySelector('svg')?.getAttribute('aria-hidden'),
    fill: bar.querySelector('[data-slot=progress-indicator]')?.getAttribute('stroke-dasharray') ?? null,
  }
}

describe('the kit’s progress', () => {
  it('is a progress bar named by its caller, at its value, its ring\'s dash at that value and its ring hidden from a screen reader', async () => {
    expect(await seen(42.4)).toEqual({ role: 'progressbar', name: 'Uploading', values: ['0', '100', '42'], ring: 'true', fill: '42 100' })
  })

  it('has no circle of fill at none, and holds its value within 0 and 100', async () => {
    expect((await seen(0)).fill).toBeNull()
    expect((await seen(-5)).values).toEqual(['0', '100', '0'])
    expect((await seen(130)).values).toEqual(['0', '100', '100'])
  })
})
