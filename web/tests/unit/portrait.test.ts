// AgentPortrait, as jsdom sees it: its size named in data-size and the
// width class of each, the initial and the photo it holds, out of the
// accessibility tree, and the classes A's frame, niche and hairline carry.
// That they make a circle of the right size is the drives' to hold.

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
  it('carries the width class of each size the App gives it', () => {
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

  it('holds the initial, hidden from screen readers, in a niche carrying a’s classes', () => {
    const seen = drawn('names')
    expect(seen).toMatchObject({ size: 'names', hidden: 'true', initial: 'R' })
    expect(seen.niche).toEqual(expect.arrayContaining(['absolute', 'inset-0', 'grid', 'place-items-center', 'bg-linear-to-b', 'from-niche-top', 'to-niche-bottom', 'font-heading', 'font-medium', 'leading-none', 'text-[42cqw]', 'text-niche-foreground']))
  })

  it('holds the photo given, with its classes, and the hairline’s classes on the frame', () => {
    const seen = drawn('opening', 'f'.repeat(32))
    expect(seen.photo).toEqual(expect.arrayContaining(['absolute', 'inset-0', 'size-full', 'object-cover']))
    expect(seen.frame).toEqual(expect.arrayContaining(['after:absolute', 'after:inset-0', 'after:rounded-portrait', 'after:inset-ring', 'after:inset-ring-[rgb(20_27_24/0.08)]', 'after:pointer-events-none']))
  })
})
