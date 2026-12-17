// The kit's RadioGroup, as Direction A draws it, as segments: radios that
// carry their words, the chosen one filled through the theme's
// data-checked; held, dashed with grey words and never faded; and a
// caller's class taking the place of the part's own.

import type { AcceptableValue } from 'reka-ui'
import { h, ref } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import { RadioGroup, RadioGroupItem } from '../../src/components/ui/radio-group'
import { classes, mount, settle } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

async function segments(props: Record<string, unknown> = {}, itemClass?: string) {
  const chosen = ref<AcceptableValue>((props.modelValue as AcceptableValue) ?? 'System')
  made = await mount(() =>
    h(RadioGroup, { 'aria-label': 'Appearance', ...props, modelValue: chosen.value, 'onUpdate:modelValue': (value: AcceptableValue) => (chosen.value = value) }, () =>
      ['System', 'Light', 'Dark'].map((choice) => h(RadioGroupItem, { key: choice, value: choice, class: itemClass }, () => choice)),
    ),
  )
  const group = made.root.querySelector('[role=radiogroup]') as HTMLElement
  const radios = [...made.root.querySelectorAll('[role=radio]')] as HTMLButtonElement[]
  return { chosen, group, radios }
}

const said = (radios: HTMLButtonElement[]) => radios.map((radio) => `${radio.textContent?.trim()} ${radio.getAttribute('aria-checked')} ${radio.dataset.state}`)

describe('the kit’s segments', () => {
  it('render a named radio group of radios that carry their words, one of them chosen', async () => {
    const { group, radios } = await segments()
    expect({ name: group.getAttribute('aria-label'), slot: group.dataset.slot, radios: said(radios) }).toEqual({
      name: 'Appearance',
      slot: 'radio-group',
      radios: ['System true checked', 'Light false unchecked', 'Dark false unchecked'],
    })
    expect(radios.every((radio) => radio.querySelector('svg') === null)).toBe(true)
    expect(classes(group)).toEqual(expect.arrayContaining(['inline-flex', 'rounded-full', 'border', 'border-input', 'bg-card']))
    expect(classes(radios[0])).toEqual(expect.arrayContaining(['min-h-target', 'min-w-target', 'text-control']))
  })

  it('take another choice by a press', async () => {
    const { chosen, radios } = await segments()
    radios[2].click()
    await settle()
    expect({ chosen: chosen.value, radios: said(radios) }).toEqual({ chosen: 'Dark', radios: ['System false unchecked', 'Light false unchecked', 'Dark true checked'] })
  })

  it('draw the chosen one filled with the green, through the theme’s data-checked', async () => {
    const { radios } = await segments()
    expect(classes(radios[0])).toEqual(expect.arrayContaining(['data-checked:bg-primary', 'data-checked:text-primary-foreground', 'data-checked:border-primary-edge']))
  })

  it('held, take no press, and are drawn dashed with grey words, never faded', async () => {
    const { chosen, group, radios } = await segments({ disabled: true, modelValue: 'Light' })
    radios[0].click()
    await settle()
    expect({ chosen: chosen.value, disabled: radios.map((radio) => radio.disabled), marked: group.hasAttribute('data-disabled') }).toEqual({ chosen: 'Light', disabled: [true, true, true], marked: true })
    expect(classes(group)).toContain('data-disabled:border-dashed')
    expect(classes(radios[1])).toEqual(expect.arrayContaining(['data-disabled:text-muted-foreground', 'data-disabled:bg-transparent', 'data-disabled:data-checked:border-input']))
    expect([group, ...radios].flatMap(classes).filter((name) => name.includes('opacity'))).toEqual([])
  })

  it('take a caller’s class in place of their own of the same kind', async () => {
    const { group, radios } = await segments({ class: 'self-stretch' }, 'px-6')
    expect(classes(group)).toContain('self-stretch')
    expect(classes(group)).not.toContain('self-start')
    expect(classes(radios[0])).toContain('px-6')
    expect(classes(radios[0])).not.toContain('px-4')
  })
})
