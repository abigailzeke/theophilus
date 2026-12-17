// The kit's Switch, as jsdom sees it: one row that is the switch, with its
// words, its state word for the eye alone and its track; what a press, a
// key and a hold do; the state the theme's data-checked and data-disabled
// variants read, and the classes that read them. How it looks is
// e2e/kit.mjs's to hold.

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
  it('is one row, the switch itself: its words, its state in a word for the eye alone, and its track', async () => {
    const { control, part } = await row()
    expect({
      tag: control.tagName,
      type: control.type,
      checked: control.getAttribute('aria-checked'),
      label: part('switch-label')?.textContent?.trim(),
      state: part('switch-state')?.textContent?.trim(),
      stateHidden: part('switch-state')?.getAttribute('aria-hidden'),
      trackHidden: part('switch-track')?.getAttribute('aria-hidden'),
      thumbInTrack: part('switch-track')?.contains(part('switch-thumb')),
    }).toEqual({ tag: 'BUTTON', type: 'button', checked: 'false', label: 'Allow it', state: 'Off', stateHidden: 'true', trackHidden: 'true', thumbInTrack: true })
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

  it('when on, says checked on its row and its thumb, which its track and thumb read by the theme’s data-checked', async () => {
    const { control, part } = await row({ modelValue: true })
    expect({ row: control.dataset.state, thumb: part('switch-thumb')?.getAttribute('data-state') }).toEqual({ row: 'checked', thumb: 'checked' })
    expect(classes(part('switch-track'))).toEqual(expect.arrayContaining(['group-data-checked/switch:bg-primary', 'group-data-checked/switch:border-primary-edge']))
    expect(classes(part('switch-thumb'))).toEqual(expect.arrayContaining(['data-checked:ms-auto', 'data-checked:bg-primary-foreground']))
  })

  it('held by disabled, takes no press, is marked held for the theme’s data-disabled, and carries the held classes and no opacity class', async () => {
    const { on, control, part } = await row({ disabled: true })
    control.click()
    await settle()
    expect({ on: on.value, disabled: control.disabled, row: control.hasAttribute('data-disabled'), thumb: part('switch-thumb')?.hasAttribute('data-disabled') }).toEqual({ on: false, disabled: true, row: true, thumb: true })
    expect(classes(part('switch-track'))).toEqual(expect.arrayContaining(['group-data-disabled/switch:border-dashed', 'group-data-disabled/switch:bg-transparent']))
    expect(classes(part('switch-label'))).toContain('group-data-disabled/switch:text-muted-foreground')
    expect(classes(part('switch-thumb'))).toContain('data-disabled:bg-input')
    const every = [control, part('switch-label'), part('switch-state'), part('switch-track'), part('switch-thumb')].flatMap(classes)
    expect(every.filter((name) => name.includes('opacity'))).toEqual([])
  })

  it('held by aria-disabled, takes no press and no Enter, keeps its focus, and is marked held as by disabled', async () => {
    const { on, control, part } = await row({ 'aria-disabled': 'true' })
    control.focus()
    control.click()
    control.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }))
    await settle()
    expect({
      on: on.value,
      focused: document.activeElement === control,
      disabled: control.disabled,
      row: control.hasAttribute('data-disabled'),
      thumb: part('switch-thumb')?.hasAttribute('data-disabled'),
    }).toEqual({ on: false, focused: true, disabled: false, row: true, thumb: true })
  })

  it('takes a caller’s class in place of its own of the same kind', async () => {
    const { control } = await row({ class: 'gap-4 min-h-12' })
    expect(classes(control)).toEqual(expect.arrayContaining(['gap-4', 'min-h-12']))
    expect(classes(control)).not.toContain('gap-3')
    expect(classes(control)).not.toContain('min-h-target')
  })
})
