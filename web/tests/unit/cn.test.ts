// cn, told Direction A's own names in theme.css: each merges with a class
// of its kind as Tailwind's own do, whichever comes last, and A's sizes of
// text and its shadows are never taken for colours.

import { describe, expect, it } from 'vitest'
import { cn } from '../../src/lib/utils'

const SPACING = ['target', 'face', 'mark', 'field', 'icon', 'icon-sm', 'portrait-top', 'portrait-message', 'portrait-opening', 'portrait-names']

// Each group cn is told: a class of the group that Tailwind's own scale
// gives, the prefix of A's, and A's names in it.
interface Group {
  group: string
  own: string
  prefix: string
  names: string[]
}
const GROUPS: Group[] = [
  { group: 'font size', own: 'text-sm', prefix: 'text', names: ['control', 'label', 'figure', 'lead'] },
  { group: 'letter spacing', own: 'tracking-tight', prefix: 'tracking', names: ['label'] },
  { group: 'size', own: 'size-9', prefix: 'size', names: SPACING },
  { group: 'height', own: 'h-9', prefix: 'h', names: SPACING },
  { group: 'padding', own: 'p-2', prefix: 'p', names: SPACING },
  { group: 'maximum width', own: 'max-w-md', prefix: 'max-w', names: ['column', 'column-form', 'dialog', 'panel'] },
  { group: 'aspect ratio', own: 'aspect-square', prefix: 'aspect', names: ['portrait'] },
  { group: 'radius', own: 'rounded-md', prefix: 'rounded', names: ['control', 'field', 'tile', 'tile-tail', 'card', 'composer', 'dialog', 'notice', 'well', 'portrait', 'panel'] },
  { group: 'shadow', own: 'shadow-sm', prefix: 'shadow', names: ['control', 'glass', 'composer', 'card', 'menu', 'dialog', 'focus-within'] },
  { group: 'easing', own: 'ease-linear', prefix: 'ease', names: ['standard', 'enter', 'exit'] },
  { group: 'duration', own: 'duration-180', prefix: 'duration', names: ['fast', 'base', 'slow'] },
  { group: 'gap', own: 'gap-3', prefix: 'gap', names: ['panel'] },
  { group: 'layer', own: 'z-50', prefix: 'z', names: ['top', 'menu', 'dialog'] },
]

describe('cn, with A’s names', () => {
  it.each(GROUPS)('merges A’s $group with Tailwind’s own, the last one kept', ({ own, prefix, names }) => {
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
