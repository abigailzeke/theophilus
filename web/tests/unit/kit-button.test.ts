// The kit's Button, as jsdom sees it: the element it renders, the classes
// each variant and size carries, held either way, and what a press does
// to a held one. How it looks is e2e/kit.mjs's to hold.

import { createApp, h, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Button, buttonVariants } from '../../src/components/ui/button'
import { classes, mount, settle } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

async function button(props: Record<string, unknown> = {}) {
  made = await mount(() => h(Button, props, () => 'Continue'))
  return made.root.querySelector('button') as HTMLButtonElement
}

const HELD = ['bg-transparent', 'text-muted-foreground']
const EDGE = ['border-dashed', 'border-input']

describe('the kit’s button', () => {
  it('renders a button, named by its words, with its variant and size', async () => {
    const found = await button()
    expect({ tag: found.tagName, words: found.textContent, slot: found.dataset.slot, variant: found.dataset.variant, size: found.dataset.size }).toEqual({
      tag: 'BUTTON',
      words: 'Continue',
      slot: 'button',
      variant: undefined,
      size: undefined,
    })
    expect(classes(found)).toEqual(expect.arrayContaining(['min-h-target', 'min-w-target', 'px-5', 'rounded-control', 'text-control', 'border', 'border-primary-edge', 'bg-primary']))
  })

  it('has the three variants the boards draw, each with its own classes, and none fills itself while what it opens is open', () => {
    const carried = Object.fromEntries(['default', 'outline', 'ghost'].map((variant) => [variant, buttonVariants({ variant: variant as 'default' }).split(' ')]))
    expect(carried.default).toEqual(expect.arrayContaining(['bg-primary', 'text-primary-foreground', 'border-primary-edge']))
    expect(carried.outline).toEqual(expect.arrayContaining(['bg-card', 'border-input', 'hover:bg-muted']))
    expect(carried.outline).not.toContain('bg-input/30')
    expect(carried.ghost).toEqual(expect.arrayContaining(['border-transparent', 'hover:bg-accent']))
    expect(Object.values(carried).flat().filter((name) => name.startsWith('aria-expanded:'))).toEqual([])
  })

  it('has three sizes: the 44-point pill, the tall one at a field’s height, and the round face in a 44-point target, with no edge to dash', async () => {
    const tall = classes(await button({ size: 'tall' }))
    expect(tall).toEqual(expect.arrayContaining(['h-field', 'min-h-target', 'px-5', ...EDGE.map((name) => `disabled:${name}`), ...EDGE.map((name) => `aria-disabled:${name}`)]))
    made?.unmount()
    const round = classes(await button({ size: 'round' }))
    expect(round).toEqual(expect.arrayContaining(['size-target', 'border-0', 'before:inset-1', 'before:bg-primary']))
    expect(round.filter((name) => name === 'border' || name.endsWith('border-dashed') && !name.includes('before:'))).toEqual([])
    const plainRound = buttonVariants({ variant: 'outline', size: 'round' }).split(' ')
    expect(plainRound).toEqual(expect.arrayContaining(['bg-transparent', 'before:bg-card', 'before:border-border', 'before:shadow-control', 'aria-disabled:before:border-dashed', 'disabled:before:border-dashed']))
  })

  // By tests/unit/setup.ts, which has every press of a test come so late. Without
  // it nearly none of these is heard.
  it('is heard at a press that a test makes as soon as it is drawn, as at one that a person makes later', async () => {
    const pressed = vi.fn()
    for (const press of [(it: HTMLElement) => it.click(), (it: HTMLElement) => it.dispatchEvent(new MouseEvent('click'))]) {
      for (let time = 0; time < 20; time += 1) {
        // Vue reads its clock once for all that it draws in one turn.
        await nextTick()
        const root = document.createElement('div')
        const app = createApp({ render: () => h(Button, { onClick: pressed }) })
        app.mount(root)
        press(root.querySelector('button')!)
        app.unmount()
      }
    }
    expect(pressed).toHaveBeenCalledTimes(40)
  })

  it.each(['default', 'outline', 'ghost'])('held, as %s, carries the held classes by disabled and by aria-disabled alike, and no opacity class', async (variant) => {
    const carried = classes(await button({ variant, disabled: true }))
    for (const way of ['disabled', 'aria-disabled']) expect(carried).toEqual(expect.arrayContaining([...HELD, ...EDGE].map((name) => `${way}:${name}`)))
    expect(carried.filter((name) => name.includes('opacity'))).toEqual([])
  })

  it('held, as the round green one, carries the muted face by disabled and by aria-disabled alike', async () => {
    const carried = classes(await button({ size: 'round', 'aria-disabled': 'true' }))
    for (const way of ['disabled', 'aria-disabled']) expect(carried).toEqual(expect.arrayContaining([`${way}:text-muted-foreground`, `${way}:before:bg-muted`, `${way}:before:border-transparent`]))
  })

  it('held by aria-disabled, lets no click reach what listens for it, and keeps its focus', async () => {
    const pressed = vi.fn()
    made = await mount(() => h('form', { onSubmit: (event: Event) => { event.preventDefault(); pressed() } }, [h(Button, { type: 'submit', 'aria-disabled': 'true', onClick: pressed }, () => 'Send')]))
    const found = made.root.querySelector('button') as HTMLButtonElement
    found.focus()
    found.click()
    await settle()
    expect({ pressed: pressed.mock.calls.length, focused: document.activeElement === found, disabled: found.disabled }).toEqual({ pressed: 0, focused: true, disabled: false })
  })

  it('carries no outline class of its own, so that the theme’s focus ring is the one shown', async () => {
    const carried = classes(await button())
    expect(carried.filter((name) => name.includes('outline'))).toEqual([])
  })

  it('takes a caller’s class in place of its own of the same kind', async () => {
    const carried = classes(await button({ class: 'px-3 bg-muted min-w-0' }))
    expect(carried).toEqual(expect.arrayContaining(['px-3', 'bg-muted', 'min-w-0']))
    expect(carried).not.toContain('px-5')
    expect(carried).not.toContain('bg-primary')
    expect(carried).not.toContain('min-w-target')
  })
})
