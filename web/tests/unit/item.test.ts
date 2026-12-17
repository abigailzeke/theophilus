// The kit's Item, as Direction A draws it: a list of rows split by
// hairlines, each what it is, then its actions at its end.

import { createApp, h } from 'vue'
import { describe, expect, it } from 'vitest'
import { Item, ItemActions, ItemContent, ItemDescription, ItemGroup, ItemTitle } from '../../src/components/ui/item'

function drawn(item: { class?: string } = {}, as?: 'ul' | 'ol') {
  const root = document.createElement('div')
  document.body.append(root)
  const row = (name: string) =>
    h(Item, item, () => [
      h(ItemContent, null, () => [h(ItemTitle, null, () => name), h(ItemDescription, null, () => 'Local program · npx, 2 arguments')]),
      h(ItemActions, null, () => h('button', 'Remove')),
    ])
  const app = createApp({ render: () => h(ItemGroup, as ? { as } : null, () => [row('calendar'), row('fares')]) })
  app.mount(root)
  const part = (slot: string) => root.querySelector(`[data-slot=${slot}]`) as HTMLElement
  const classes = (slot: string) => part(slot).className.split(/\s+/)
  const seen = {
    group: [part('item-group').localName, part('item-group').getAttribute('role'), classes('item-group')],
    items: [...part('item-group').children].map((each) => [each.localName, each.getAttribute('data-slot')]),
    item: classes('item'),
    sized: part('item').hasAttribute('data-size') || part('item').hasAttribute('data-variant'),
    content: classes('item-content'),
    title: [part('item-title').textContent, classes('item-title')],
    description: classes('item-description'),
    actions: [part('item-actions').textContent, classes('item-actions')],
  }
  app.unmount()
  return seen
}

describe('the item', () => {
  it('draws a list of rows split by hairlines, each what it is, then its actions at its end', () => {
    const seen = drawn()
    expect(seen.group).toEqual(['ul', 'list', expect.arrayContaining(['flex', 'flex-col', 'divide-y', 'divide-border-subtle', 'first:*:first:pt-0'])])
    expect(seen.items).toEqual([
      ['li', 'item'],
      ['li', 'item'],
    ])
    expect(seen.item).toEqual(expect.arrayContaining(['flex', 'flex-wrap', 'items-start', 'gap-x-3', 'py-3']))
    // The row sets no size of words of its own: words placed straight in it
    // take its list's.
    expect(seen.item.filter((name) => name.startsWith('text-'))).toEqual([])
    // No edge, corner or ring of the kit's, and one item, since A draws one.
    expect(seen.item.filter((name) => /^(border|rounded|outline|focus-visible:|px-)/.test(name))).toEqual([])
    expect(seen.sized).toBe(false)
    expect(seen.content).toEqual(expect.arrayContaining(['flex', 'flex-1', 'min-w-0', 'flex-col', 'items-start', 'gap-1']))
    expect(seen.title).toEqual(['calendar', expect.arrayContaining(['text-base', 'leading-5', 'font-semibold', 'font-heading', 'wrap-anywhere'])])
    expect(seen.title[1]).not.toContain('line-clamp-1')
    // A description is shown whole, in grey.
    expect(seen.description).toEqual(expect.arrayContaining(['text-sm', 'text-muted-foreground', 'wrap-anywhere']))
    expect(seen.description).not.toContain('line-clamp-2')
    expect(seen.actions).toEqual(['Remove', expect.arrayContaining(['flex', 'gap-2'])])
  })

  it('draws its group as an ol when asked, its items still its rows', () => {
    const seen = drawn({}, 'ol')
    expect(seen.group).toEqual(['ol', 'list', expect.anything()])
    expect(seen.items).toEqual([
      ['li', 'item'],
      ['li', 'item'],
    ])
  })

  it('lets a caller’s class win over the part’s own, as a row of one line sits level', () => {
    const seen = drawn({ class: 'items-center py-2' })
    expect(seen.item).toEqual(expect.arrayContaining(['items-center', 'py-2']))
    expect(seen.item).not.toContain('items-start')
    expect(seen.item).not.toContain('py-3')
  })
})
