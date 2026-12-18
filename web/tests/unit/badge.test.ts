// The kit's Badge, as jsdom sees it: a span by default, its variant named
// in data-variant, and the classes each of A's four variants carries.

import { createApp, h } from 'vue'
import { describe, expect, it } from 'vitest'
import { Badge } from '../../src/components/ui/badge'

function drawn(props: Record<string, unknown>, text = 'Connected') {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp({ render: () => h(Badge, props, () => text) })
  app.mount(root)
  const badge = root.querySelector('[data-slot=badge]') as HTMLElement
  const seen = { tag: badge.localName, variant: badge.getAttribute('data-variant'), classes: badge.className.split(/\s+/), text: badge.textContent }
  app.unmount()
  return seen
}

describe('the badge', () => {
  it('renders a span with its words, carrying a’s classes and the default variant’s', () => {
    const seen = drawn({})
    expect(seen.tag).toBe('span')
    expect(seen.text).toBe('Connected')
    expect(seen.classes).toEqual(expect.arrayContaining(['inline-flex', 'h-5', 'rounded-full', 'px-2', 'py-0.5', 'text-xs', 'font-semibold', 'whitespace-nowrap', 'bg-primary-subtle', 'text-primary-text']))
    // No edge, hover or ring of the kit's: a's badge is never a control.
    expect(seen.classes.filter((name) => /^(border|rounded-4xl|focus-visible:|aria-invalid:|transition)/.test(name))).toEqual([])
  })

  it('names each variant the boards draw and carries its classes alone', () => {
    expect(drawn({ variant: 'warning' }, 'Needs sign-in')).toMatchObject({ variant: 'warning', classes: expect.arrayContaining(['bg-warning-subtle', 'text-warning']) })
    expect(drawn({ variant: 'destructive' }, 'Error')).toMatchObject({ variant: 'destructive', classes: expect.arrayContaining(['bg-destructive-subtle', 'text-destructive']) })
    expect(drawn({ variant: 'warning' }).classes).not.toContain('bg-primary-subtle')
  })

  it('names the quiet variant, for a state neither well, wanting nor failed, and carries its classes alone', () => {
    expect(drawn({ variant: 'quiet' }, 'Still connecting')).toMatchObject({ variant: 'quiet', classes: expect.arrayContaining(['bg-muted', 'text-muted-foreground']) })
    expect(drawn({ variant: 'quiet' }).classes).not.toContain('bg-primary-subtle')
  })

  it('renders another element when asked', () => {
    expect(drawn({ as: 'li' }).tag).toBe('li')
  })

  it('lets a caller’s class win over the part’s own', () => {
    const seen = drawn({ variant: 'warning', class: 'rounded-xs text-xs bg-card' })
    expect(seen.classes).toEqual(expect.arrayContaining(['rounded-xs', 'bg-card']))
    expect(seen.classes).not.toContain('rounded-full')
    expect(seen.classes).not.toContain('bg-warning-subtle')
  })
})
