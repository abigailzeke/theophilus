// The kit's Card, as jsdom sees it: the parts it renders, their slots, and
// the classes each carries, Direction A's, for its groups (CardContent),
// a group's title and line (CardHeader) and its actions (CardFooter). How
// they look is the kit page's drive's to hold.

import { createApp, h, type Component } from 'vue'
import { describe, expect, it } from 'vitest'
import { Card, CardAction, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '../../src/components/ui/card'

function drawn(render: () => ReturnType<typeof h>) {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp({ render })
  app.mount(root)
  return { root, app }
}

const part = (root: Element, slot: string) => root.querySelector(`[data-slot=${slot}]`) as HTMLElement
const classes = (element: Element) => element.className.split(/\s+/)
const holding = (component: Component, props: Record<string, unknown>, text: string) => h(component, props, () => text)

describe('the card', () => {
  it('renders its groups as its children, each part carrying a’s classes, and no size', () => {
    const { root, app } = drawn(() =>
      h(Card, null, () => [
        h(CardContent, null, () => [h(CardHeader, null, () => [holding(CardTitle, {}, 'Models'), holding(CardDescription, {}, 'What runs.'), holding(CardAction, {}, 'More')]), 'body', holding(CardFooter, {}, 'Add')]),
        holding(CardContent, {}, 'second'),
      ]),
    )
    const card = part(root, 'card')
    const looks = {
      card: classes(card),
      groups: [...card.children].map((group) => group.getAttribute('data-slot')),
      content: classes(part(root, 'card-content')),
      header: classes(part(root, 'card-header')),
      title: [part(root, 'card-title').textContent, classes(part(root, 'card-title'))],
      description: [part(root, 'card-description').textContent, classes(part(root, 'card-description'))],
      action: classes(part(root, 'card-action')),
      footer: classes(part(root, 'card-footer')),
      size: card.hasAttribute('data-size'),
    }
    app.unmount()
    expect(looks.card).toEqual(expect.arrayContaining(['bg-card', 'text-card-foreground', 'rounded-card', 'border', 'border-border-subtle', 'divide-y', 'divide-border-subtle', 'flex', 'flex-col']))
    expect(looks.card).not.toContain('overflow-hidden')
    expect(looks.groups).toEqual(['card-content', 'card-content'])
    expect(looks.content).toEqual(expect.arrayContaining(['flex', 'flex-col', 'gap-4', 'px-4', 'py-5', 'md:px-6', 'md:pointer-fine:py-6']))
    expect(looks.header).toEqual(expect.arrayContaining(['grid', 'gap-1', 'has-data-[slot=card-action]:grid-cols-[1fr_auto]']))
    expect(looks.header).not.toContain('px-6')
    expect(looks.title).toEqual(['Models', expect.arrayContaining(['text-base', 'font-semibold', 'font-heading'])])
    expect(looks.description).toEqual(['What runs.', expect.arrayContaining(['text-sm', 'text-muted-foreground'])])
    expect(looks.action).toEqual(expect.arrayContaining(['col-start-2', 'row-span-2', 'justify-self-end']))
    expect(looks.footer).toEqual(expect.arrayContaining(['flex', 'flex-wrap', 'items-center', 'gap-2']))
    // One size, since A draws one.
    expect(looks.size).toBe(false)
  })

  it('draws a group, its title and its line as the elements they are given, a section named by its heading, each with its classes', () => {
    const { root, app } = drawn(() =>
      h(Card, null, () => [
        h(CardContent, { as: 'section', 'aria-labelledby': 'models' }, () => [
          h(CardHeader, null, () => [h(CardTitle, { as: 'h3', id: 'models' }, () => 'Models'), h(CardDescription, { as: 'p' }, () => 'What runs.')]),
        ]),
      ]),
    )
    const tagged = (slot: string) => [part(root, slot).tagName, classes(part(root, slot))]
    const seen = { group: tagged('card-content'), named: part(root, 'card-content').getAttribute('aria-labelledby'), title: tagged('card-title'), line: tagged('card-description') }
    app.unmount()
    expect(seen).toEqual({
      group: ['SECTION', expect.arrayContaining(['flex', 'flex-col', 'gap-4', 'px-4', 'py-5'])],
      named: 'models',
      title: ['H3', expect.arrayContaining(['text-base', 'font-semibold', 'font-heading'])],
      line: ['P', expect.arrayContaining(['text-sm', 'text-muted-foreground'])],
    })
  })

  it('lets a caller’s class win over the part’s own', () => {
    const { root, app } = drawn(() => h(Card, { class: 'rounded-none border-border' }, () => [holding(CardContent, { class: 'p-0' }, 'x')]))
    const card = classes(part(root, 'card'))
    const content = classes(part(root, 'card-content'))
    app.unmount()
    expect(card).toEqual(expect.arrayContaining(['rounded-none', 'border-border']))
    expect(card).not.toContain('rounded-card')
    expect(card).not.toContain('border-border-subtle')
    expect(content).toContain('p-0')
    expect(content).not.toContain('px-4')
    expect(content).not.toContain('py-5')
  })
})
