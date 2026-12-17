// AgentPortrait, as Direction A draws it: a circle at each size the App
// uses, its niche in A's green holding the initial at the same share of
// its width, and the photo over it, with a hairline over the photo's edge.

import { createApp } from 'vue'
import { describe, expect, it } from 'vitest'
import AgentPortrait from '../../src/components/AgentPortrait.vue'

function drawn(size: string, photo: string | null = null) {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(AgentPortrait, { name: 'Rowan', size, photo })
  app.mount(root)
  const at = (testid: string) => root.querySelector(`[data-testid=${testid}]`)
  const classes = (testid: string) => at(testid)?.className.split(/\s+/) ?? []
  const seen = {
    size: at('agent-portrait')?.getAttribute('data-size'),
    hidden: at('agent-portrait')?.getAttribute('aria-hidden'),
    frame: classes('agent-portrait'),
    niche: classes('portrait-fallback'),
    initial: at('portrait-initial')?.textContent,
    photo: classes('portrait-photo'),
  }
  app.unmount()
  return seen
}

describe('the portrait', () => {
  it('is a circle of a’s width for each place the App draws it', () => {
    const widths = Object.fromEntries(['top', 'message', 'settings', 'opening', 'names', 'request'].map((size) => [size, drawn(size).frame.filter((name) => name.startsWith('w-'))]))
    expect(widths).toEqual({
      top: ['w-portrait-top'],
      message: ['w-portrait-message'],
      settings: ['w-portrait-opening'],
      opening: ['w-portrait-opening'],
      names: ['w-portrait-names'],
      request: ['w-portrait-message'],
    })
    expect(drawn('top').frame).toEqual(expect.arrayContaining(['@container', 'relative', 'inline-block', 'shrink-0', 'aspect-portrait', 'overflow-hidden', 'rounded-portrait']))
  })

  it('holds the initial in a’s face on a’s green, at 0.42 of its width, for the eye alone', () => {
    const seen = drawn('names')
    expect(seen).toMatchObject({ size: 'names', hidden: 'true', initial: 'R' })
    expect(seen.niche).toEqual(expect.arrayContaining(['absolute', 'inset-0', 'grid', 'place-items-center', 'bg-linear-to-b', 'from-niche-top', 'to-niche-bottom', 'font-heading', 'font-medium', 'leading-none', 'text-[42cqw]', 'text-niche-foreground']))
  })

  it('lays the photo over the niche, whole, under a hairline drawn over its edge', () => {
    const seen = drawn('opening', 'f'.repeat(32))
    expect(seen.photo).toEqual(expect.arrayContaining(['absolute', 'inset-0', 'size-full', 'object-cover']))
    expect(seen.frame).toEqual(expect.arrayContaining(['after:absolute', 'after:inset-0', 'after:rounded-portrait', 'after:inset-ring', 'after:inset-ring-foreground/8', 'dark:after:inset-ring-background/8', 'after:pointer-events-none']))
  })
})
