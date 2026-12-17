// The kit's Button, as Direction A draws it: the variants and sizes the
// boards draw and no other, 44 points at the least, a held button dashed
// with grey words and never faded, and a caller's class taking the place
// of the part's own.

import { h } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import { Button, buttonVariants } from '../../src/components/ui/button'
import { classes, mount } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

async function button(props: Record<string, unknown> = {}) {
  made = await mount(() => h(Button, props, () => 'Continue'))
  return made.root.querySelector('button') as HTMLButtonElement
}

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

  it('draws the three variants the boards draw: the green pill, the plain one on the surface and the quiet one', async () => {
    const drawn = Object.fromEntries(['default', 'outline', 'ghost'].map((variant) => [variant, buttonVariants({ variant: variant as 'default' }).split(' ')]))
    expect(drawn.default).toEqual(expect.arrayContaining(['bg-primary', 'text-primary-foreground', 'border-primary-edge']))
    expect(drawn.outline).toEqual(expect.arrayContaining(['bg-card', 'border-input', 'hover:bg-muted']))
    expect(drawn.outline).not.toContain('bg-input/30')
    expect(drawn.ghost).toEqual(expect.arrayContaining(['border-transparent', 'hover:bg-accent']))
  })

  it('has two sizes: 44 points and the pill, and the round face of 36 in a target of 44', async () => {
    const round = classes(await button({ size: 'round' }))
    expect(round).toEqual(expect.arrayContaining(['size-target', 'border-0', 'before:inset-1', 'before:bg-primary']))
    expect(round).not.toContain('border')
    expect(round).not.toContain('min-h-target')
    const plainRound = buttonVariants({ variant: 'outline', size: 'round' }).split(' ')
    expect(plainRound).toEqual(expect.arrayContaining(['bg-transparent', 'before:bg-card', 'before:border-border', 'before:shadow-control', 'aria-disabled:before:border-dashed']))
  })

  it('draws a held button dashed, with grey words, and never by a fade', async () => {
    const found = await button({ disabled: true, variant: 'outline' })
    expect(found.disabled).toBe(true)
    const drawn = classes(found)
    expect(drawn).toEqual(expect.arrayContaining(['disabled:border-dashed', 'disabled:border-input', 'disabled:bg-transparent', 'disabled:text-muted-foreground', 'aria-disabled:border-dashed']))
    expect(drawn.filter((name) => name.includes('opacity'))).toEqual([])
  })

  it('shows the theme’s focus ring, with no outline of its own taken away', async () => {
    const drawn = classes(await button())
    expect(drawn.filter((name) => name.includes('outline'))).toEqual([])
  })

  it('takes a caller’s class in place of its own of the same kind', async () => {
    const drawn = classes(await button({ class: 'px-3 bg-muted min-w-0' }))
    expect(drawn).toEqual(expect.arrayContaining(['px-3', 'bg-muted', 'min-w-0']))
    expect(drawn).not.toContain('px-5')
    expect(drawn).not.toContain('bg-primary')
    expect(drawn).not.toContain('min-w-target')
  })
})
