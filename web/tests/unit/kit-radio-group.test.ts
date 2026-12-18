// The kit's RadioGroup, A's segments, as jsdom sees it: radios that carry
// their words; the chosen one, by the state the theme's data-checked reads;
// what a press and a hold do; and the classes each state carries. How they
// look is e2e/kit.mjs's to hold.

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
    expect(classes(group)).toEqual(expect.arrayContaining(['inline-flex', 'rounded-segments', 'border', 'border-input', 'bg-card']))
    expect(classes(radios[0])).toEqual(expect.arrayContaining(['min-h-target', 'min-w-target', 'text-control']))
  })

  it('take another choice by a press', async () => {
    const { chosen, radios } = await segments()
    radios[2].click()
    await settle()
    expect({ chosen: chosen.value, radios: said(radios) }).toEqual({ chosen: 'Dark', radios: ['System false unchecked', 'Light false unchecked', 'Dark true checked'] })
  })

  it('take the last by End and the first by Home, the focus going with the choice', async () => {
    const { chosen, radios } = await segments({ modelValue: 'Light' })
    const press = async (key: string) => {
      ;(document.activeElement as HTMLElement).dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }))
      await settle()
      return [chosen.value, (document.activeElement as HTMLElement).textContent?.trim()]
    }
    radios[1].focus()
    const atEnd = await press('End')
    const atHome = await press('Home')
    expect([atEnd, atHome]).toEqual([
      ['Dark', 'Dark'],
      ['System', 'System'],
    ])
  })

  it('leave End and Home alone with Ctrl or Shift held: nothing is chosen and the focus stays', async () => {
    const { chosen, radios } = await segments({ modelValue: 'Light' })
    radios[1].focus()
    for (const held of [{ key: 'End', ctrlKey: true }, { key: 'Home', shiftKey: true }]) {
      radios[1].dispatchEvent(new KeyboardEvent('keydown', { ...held, bubbles: true, cancelable: true }))
      await settle()
    }
    expect([chosen.value, (document.activeElement as HTMLElement).textContent?.trim()]).toEqual(['Light', 'Light'])
  })

  it('say which one is chosen by data-state, the state the theme’s data-checked reads, and each carries that variant’s fill', async () => {
    const { radios } = await segments({ modelValue: 'Light' })
    expect(radios.map((radio) => radio.dataset.state)).toEqual(['unchecked', 'checked', 'unchecked'])
    for (const radio of radios) expect(classes(radio)).toEqual(expect.arrayContaining(['data-checked:bg-primary', 'data-checked:text-primary-foreground', 'data-checked:border-primary-edge']))
  })

  it('held, take no press, say so, and carry the held classes: the pill dashed, grey words, the chosen one filled with no edge of its own, and no opacity class', async () => {
    const { chosen, group, radios } = await segments({ disabled: true, modelValue: 'Light' })
    radios[0].click()
    await settle()
    expect({ chosen: chosen.value, disabled: radios.map((radio) => radio.disabled), marked: group.hasAttribute('data-disabled') }).toEqual({ chosen: 'Light', disabled: [true, true, true], marked: true })
    expect(classes(group)).toContain('data-disabled:border-dashed')
    expect(classes(radios[1])).toEqual(expect.arrayContaining(['data-disabled:text-muted-foreground', 'data-disabled:bg-transparent', 'data-disabled:data-checked:bg-muted', 'data-disabled:data-checked:border-transparent']))
    expect(radios.flatMap(classes).filter((name) => name.endsWith('border-dashed'))).toEqual([])
    expect([group, ...radios].flatMap(classes).filter((name) => name.includes('opacity'))).toEqual([])
  })

  it('wrap onto a second row of their pill, and a segment’s words inside it, by their classes', async () => {
    const { group, radios } = await segments()
    expect(classes(group)).toEqual(expect.arrayContaining(['flex-wrap', 'max-w-full']))
    expect(classes(radios[0])).toEqual(expect.arrayContaining(['max-w-full', 'wrap-break-word']))
    expect(classes(radios[0])).not.toContain('whitespace-nowrap')
  })

  it('take a caller’s class in place of their own of the same kind', async () => {
    const { group, radios } = await segments({ class: 'self-stretch rounded-md' }, 'px-6')
    expect(classes(group)).toEqual(expect.arrayContaining(['self-stretch', 'rounded-md']))
    expect(classes(group)).not.toContain('self-start')
    expect(classes(group)).not.toContain('rounded-segments')
    expect(classes(radios[0])).toContain('px-6')
    expect(classes(radios[0])).not.toContain('px-4')
  })
})
