// The kit's Switch, as a screen reader meets it: its name is its words, and
// its state is said once, by aria-checked. The state word drawn in the row
// is for the eye: inside the name it is said a second time, and the name
// itself changes with every press.

import { h, ref } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import { Switch } from '../../src/components/ui/switch'
import { mount, settle } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

// The name a button takes from its content: its text, less what is hidden
// from the accessibility tree.
function nameOf(control: Element) {
  const copy = control.cloneNode(true) as Element
  for (const hidden of copy.querySelectorAll('[aria-hidden=true]')) hidden.remove()
  return copy.textContent?.replace(/\s+/g, ' ').trim()
}

describe('the kit’s switch, by its name', () => {
  it('is named by its words alone, on and off', async () => {
    const on = ref(false)
    made = await mount(() =>
      h(Switch, { modelValue: on.value, 'onUpdate:modelValue': (value: boolean) => (on.value = value) }, {
        default: () => 'Allow it',
        state: () => (on.value ? 'On' : 'Off'),
      }),
    )
    const control = made.root.querySelector('[role=switch]') as HTMLButtonElement
    const off = nameOf(control)
    control.click()
    await settle()
    expect({ off, on: nameOf(control), checked: control.getAttribute('aria-checked') }).toEqual({ off: 'Allow it', on: 'Allow it', checked: 'true' })
  })
})
