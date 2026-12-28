// The kit's Badge, as jsdom sees it: a span by default, its variant named
// in data-variant, and the classes each of its five variants carries; and the
// count of what waits, CountBadge.

import { createApp, h } from 'vue'
import { describe, expect, it } from 'vitest'
import { Badge, CountBadge } from '../../src/components/ui/badge'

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

  it('names the variant of what is so at this minute, in the default’s colours, with a line round it in dark alone', () => {
    const seen = drawn({ variant: 'current' }, 'Now')
    expect(seen).toMatchObject({ variant: 'current', classes: expect.arrayContaining(['bg-primary-subtle', 'text-primary-text', 'dark:inset-ring', 'dark:inset-ring-primary-edge']) })
    expect([seen, drawn({})].map(({ classes }) => classes.filter((name) => name.startsWith('inset-ring') || name.startsWith('dark:')).length)).toEqual([2, 0])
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

describe('the count of what waits', () => {
  it('says the number to 99, and 99+ past it, for the eye alone, and a caller’s class wins over its own', () => {
    const seen = [1, 99, 100, 1200].map((count) => {
      const root = document.createElement('div')
      const app = createApp({ render: () => h(CountBadge, { count, class: 'min-w-4' }) })
      app.mount(root)
      const badge = root.querySelector('[data-slot=count-badge]')!
      const said = [badge.textContent, badge.getAttribute('aria-hidden'), badge.classList.contains('min-w-4'), badge.classList.contains('min-w-5')]
      app.unmount()
      return said
    })
    expect(seen).toEqual(['1', '99', '99+', '99+'].map((says) => [says, 'true', true, false]))
  })
})
