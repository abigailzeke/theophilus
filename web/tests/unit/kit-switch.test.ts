// The kit's Switch, as Direction A draws it: the whole row, its words on
// the left and the track on the right, a switch that a press turns on and
// off; checked drawn through the theme's data-checked, held dashed with
// grey words and never faded, and a caller's class taking the place of
// the part's own.

import { h, ref } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import { Switch } from '../../src/components/ui/switch'
import { classes, mount, settle } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

async function row(props: Record<string, unknown> = {}) {
  const on = ref(Boolean(props.modelValue))
  made = await mount(() =>
    h(Switch, { ...props, modelValue: on.value, 'onUpdate:modelValue': (value: boolean) => (on.value = value) }, {
      default: () => 'Allow it',
      state: () => (on.value ? 'On' : 'Off'),
    }),
  )
  const control = made.root.querySelector('[role=switch]') as HTMLButtonElement
  const part = (slot: string) => made!.root.querySelector(`[data-slot=${slot}]`)
  return { on, control, part }
}

describe('the kit’s switch', () => {
  it('is one row, the switch itself: its words, its state in a word and its track', async () => {
    const { control, part } = await row()
    expect({
      tag: control.tagName,
      type: control.type,
      checked: control.getAttribute('aria-checked'),
      label: part('switch-label')?.textContent?.trim(),
      state: part('switch-state')?.textContent?.trim(),
      trackHidden: part('switch-track')?.getAttribute('aria-hidden'),
      thumbInTrack: part('switch-track')?.contains(part('switch-thumb')),
    }).toEqual({ tag: 'BUTTON', type: 'button', checked: 'false', label: 'Allow it', state: 'Off', trackHidden: 'true', thumbInTrack: true })
    expect(classes(control)).toEqual(expect.arrayContaining(['w-full', 'min-h-target', 'flex']))
  })

  it('turns on and off by a press, and says so', async () => {
    const { on, control } = await row()
    control.click()
    await settle()
    const first = { on: on.value, checked: control.getAttribute('aria-checked'), state: control.dataset.state }
    control.click()
    await settle()
    expect([first, { on: on.value, checked: control.getAttribute('aria-checked'), state: control.dataset.state }]).toEqual([
      { on: true, checked: 'true', state: 'checked' },
      { on: false, checked: 'false', state: 'unchecked' },
    ])
  })

  it('draws on through the theme’s data-checked: the green track and the thumb at its end', async () => {
    const { part } = await row({ modelValue: true })
    expect(part('switch-thumb')?.getAttribute('data-state')).toBe('checked')
    expect(classes(part('switch-track'))).toEqual(expect.arrayContaining(['group-data-checked/switch:bg-primary', 'group-data-checked/switch:border-primary-edge']))
    expect(classes(part('switch-thumb'))).toEqual(expect.arrayContaining(['data-checked:ms-auto', 'data-checked:bg-primary-foreground']))
  })

  it('held, takes no press, and is drawn dashed with grey words, never faded', async () => {
    const { on, control, part } = await row({ disabled: true })
    control.click()
    await settle()
    expect({ on: on.value, disabled: control.disabled, marked: control.hasAttribute('data-disabled') }).toEqual({ on: false, disabled: true, marked: true })
    expect(classes(part('switch-track'))).toEqual(expect.arrayContaining(['group-data-disabled/switch:border-dashed', 'group-data-disabled/switch:bg-transparent']))
    expect(classes(part('switch-label'))).toContain('group-data-disabled/switch:text-muted-foreground')
    const every = [control, part('switch-label'), part('switch-track'), part('switch-thumb')].flatMap(classes)
    expect(every.filter((name) => name.includes('opacity'))).toEqual([])
  })

  it('takes a caller’s class in place of its own of the same kind', async () => {
    const { control } = await row({ class: 'gap-4 min-h-12' })
    expect(classes(control)).toEqual(expect.arrayContaining(['gap-4', 'min-h-12']))
    expect(classes(control)).not.toContain('gap-3')
    expect(classes(control)).not.toContain('min-h-target')
  })
})
