// cn, told Direction A's own names in theme.css: each merges with a class
// of its kind as Tailwind's own do, whichever comes last, and A's sizes of
// text and its shadows are never taken for colours.

import { describe, expect, it } from 'vitest'
import { cn } from '../../src/lib/utils'

const SPACING = ['target', 'face', 'field', 'icon', 'icon-sm', 'portrait-top', 'portrait-message', 'portrait-opening', 'portrait-names']

// Each group cn is told: a class of the group that Tailwind's own scale
// gives, the prefix of A's, and A's names in it.
const GROUPS: [string, string, string, string[]][] = [
  ['font size', 'text-sm', 'text', ['control', 'label']],
  ['letter spacing', 'tracking-tight', 'tracking', ['label']],
  ['size', 'size-9', 'size', SPACING],
  ['height', 'h-9', 'h', SPACING],
  ['padding', 'p-2', 'p', SPACING],
  ['maximum width', 'max-w-md', 'max-w', ['column', 'column-form', 'dialog', 'panel']],
  ['aspect ratio', 'aspect-square', 'aspect', ['portrait']],
  ['radius', 'rounded-md', 'rounded', ['control', 'field', 'tile', 'tile-tail', 'card', 'composer', 'dialog', 'notice', 'well', 'portrait']],
  ['shadow', 'shadow-sm', 'shadow', ['control', 'composer', 'card', 'menu', 'dialog']],
  ['easing', 'ease-linear', 'ease', ['standard', 'enter', 'exit']],
  ['duration', 'duration-180', 'duration', ['fast', 'base', 'slow']],
  ['layer', 'z-50', 'z', ['top', 'menu', 'dialog']],
]

describe('cn, with A’s names', () => {
  it.each(GROUPS)('merges A’s %s with Tailwind’s own, the last one kept', (_, own, prefix, names) => {
    for (const name of names) {
      const ours = `${prefix}-${name}`
      expect(cn(own, ours)).toBe(ours)
      expect(cn(ours, own)).toBe(own)
    }
  })

  it('keeps a colour beside a size of A’s text or a shadow of A’s', () => {
    expect(cn('text-muted-foreground', 'text-control')).toBe('text-muted-foreground text-control')
    expect(cn('text-control', 'text-destructive')).toBe('text-control text-destructive')
    expect(cn('shadow-card', 'shadow-primary')).toBe('shadow-card shadow-primary')
  })

  it('still merges A’s colours, which its defaults already take', () => {
    expect(cn('bg-card', 'bg-agent-tile')).toBe('bg-agent-tile')
    expect(cn('text-foreground', 'text-mark-foreground')).toBe('text-mark-foreground')
  })
})
