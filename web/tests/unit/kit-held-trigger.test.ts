// The kit's Button held by aria-disabled, as a menu's trigger: it keeps its
// focus, and neither a press nor a key opens what it would open. The
// Button refuses a click; Reka's trigger opens on a key of its own.

import { h, ref } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import { Button } from '../../src/components/ui/button'
import { DropdownMenu, DropdownMenuContent, DropdownMenuTrigger } from '../../src/components/ui/dropdown-menu'
import { mount, settle } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

describe('the kit’s button held by aria-disabled, as a menu’s trigger', () => {
  it('opens nothing by Enter, Space or the arrow down', async () => {
    const open = ref(false)
    made = await mount(() =>
      h(DropdownMenu, { open: open.value, 'onUpdate:open': (value: boolean) => (open.value = value) }, () => [
        h(DropdownMenuTrigger, { asChild: true }, () => h(Button, { variant: 'ghost', 'aria-disabled': 'true' }, () => 'Model')),
        h(DropdownMenuContent, null, () => h('p', null, 'Opus')),
      ]),
    )
    const trigger = made.root.querySelector('button') as HTMLButtonElement
    trigger.focus()
    const opened: Record<string, boolean> = {}
    for (const key of ['Enter', ' ', 'ArrowDown']) {
      trigger.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }))
      await settle()
      opened[key] = open.value
      open.value = false
      await settle()
    }
    expect(opened).toEqual({ Enter: false, ' ': false, ArrowDown: false })
  })
})
