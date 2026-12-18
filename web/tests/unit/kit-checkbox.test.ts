// The kit's Checkbox, as jsdom sees it: a button that is a checkbox, in a
// label with its words; what a press on it and on its words, and a hold,
// do; and the state the theme's data-checked variant reads, with the
// classes that read it. How it looks is e2e/kit.mjs's to hold.

import { h, ref } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import { Checkbox } from '../../src/components/ui/checkbox'
import { classes, mount, settle } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

async function row(props: Record<string, unknown> = {}) {
  const on = ref(Boolean(props.modelValue))
  made = await mount(() =>
    h('label', [h(Checkbox, { ...props, modelValue: on.value, 'onUpdate:modelValue': (value: boolean | string) => (on.value = value === true) }), h('span', 'A choice')]),
  )
  const control = made.root.querySelector('[role=checkbox]') as HTMLButtonElement
  const words = made.root.querySelector('span') as HTMLSpanElement
  return { on, control, words }
}

describe('the kit’s checkbox', () => {
  it('is a button that is a checkbox, unchecked, with nothing drawn in it and no field of a form of its own', async () => {
    const { control } = await row()
    expect({
      tag: control.tagName,
      type: control.type,
      checked: control.getAttribute('aria-checked'),
      state: control.dataset.state,
      drawn: control.querySelector('svg'),
      inputs: made!.root.querySelectorAll('input').length,
    }).toEqual({ tag: 'BUTTON', type: 'button', checked: 'false', state: 'unchecked', drawn: null, inputs: 0 })
  })

  it('checks and unchecks by a press on it and on its words, and says so', async () => {
    const { on, control, words } = await row()
    control.click()
    await settle()
    const first = { on: on.value, checked: control.getAttribute('aria-checked'), state: control.dataset.state, check: control.querySelector('svg') !== null }
    words.click()
    await settle()
    expect([first, { on: on.value, checked: control.getAttribute('aria-checked'), state: control.dataset.state, check: control.querySelector('svg') !== null }]).toEqual([
      { on: true, checked: 'true', state: 'checked', check: true },
      { on: false, checked: 'false', state: 'unchecked', check: false },
    ])
  })

  it('held by disabled, is a disabled button that a press neither checks nor unchecks', async () => {
    const { on, control } = await row({ modelValue: true, disabled: true })
    control.click()
    await settle()
    expect({ on: on.value, disabled: control.disabled, checked: control.getAttribute('aria-checked') }).toEqual({ on: true, disabled: true, checked: 'true' })
  })

  it('carries A’s classes: size-5, rounded-xs, the control’s edge and the card’s fill, her green on data-checked and a dashed edge on disabled, and not outline-none', async () => {
    const { control } = await row()
    expect(classes(control)).toEqual(
      expect.arrayContaining(['size-5', 'rounded-xs', 'border', 'border-input', 'bg-card', 'data-checked:bg-primary', 'data-checked:border-primary-edge', 'disabled:border-dashed', 'disabled:bg-transparent']),
    )
    expect(classes(control)).not.toEqual(expect.arrayContaining(['outline-none']))
  })
})
