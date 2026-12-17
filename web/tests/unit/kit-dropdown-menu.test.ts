// The kit's DropdownMenu, the proof's, with one change of K1's, as jsdom
// sees it: opened, a menu of its choices whose content carries A's layer
// for menus, z-menu, and not z-50; and a caller's class taking the place
// of the part's own. That it is drawn on top is e2e/kit.mjs's to hold.

import { h } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from '../../src/components/ui/dropdown-menu'
import { classes, mount, settle } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

async function opened(contentClass?: string) {
  made = await mount(() =>
    h(DropdownMenu, { open: true }, () => [
      h(DropdownMenuTrigger, null, () => 'Model'),
      h(DropdownMenuContent, { class: contentClass }, () =>
        h(DropdownMenuRadioGroup, { modelValue: 'opus' }, () => ['opus', 'haiku'].map((choice) => h(DropdownMenuRadioItem, { key: choice, value: choice }, () => choice))),
      ),
    ]),
  )
  await settle()
  return document.querySelector('[data-slot=dropdown-menu-content]') as HTMLElement
}

describe('the kit’s menu', () => {
  it('opens a menu of its choices, the chosen one checked, carrying A’s layer for menus', async () => {
    const menu = await opened()
    expect({
      role: menu.getAttribute('role'),
      items: [...menu.querySelectorAll('[role=menuitemradio]')].map((item) => `${item.textContent?.trim()} ${item.getAttribute('aria-checked')}`),
    }).toEqual({ role: 'menu', items: ['opus true', 'haiku false'] })
    expect(classes(menu)).toContain('z-menu')
    expect(classes(menu)).not.toContain('z-50')
  })

  it('takes a caller’s class in place of its own of the same kind', async () => {
    const menu = await opened('w-70 z-dialog')
    expect(classes(menu)).toEqual(expect.arrayContaining(['w-70', 'z-dialog']))
    expect(classes(menu)).not.toContain('z-menu')
  })
})
