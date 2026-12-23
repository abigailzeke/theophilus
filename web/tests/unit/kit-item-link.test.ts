// The kit's ItemLink, as jsdom sees it: a row's own link, an `a` of the
// item's slot, which writes nothing of where it leads or how it opens: its
// attributes and its handlers are its caller's, and what it holds is what
// it is given. How it looks is e2e/kit.mjs's to hold.

import { h } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import { Item, ItemLink } from '../../src/components/ui/item'
import { mount } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

describe('a row’s own link', () => {
  it('is a link of the item’s slot, with its caller’s attributes, handlers and words, and nothing of its own of where it leads', async () => {
    const pressed: string[] = []
    made = await mount(() =>
      h('ul', [h(Item, () => [h(ItemLink, { href: '/api/files/a1b2c3d4e5f60718', target: '_blank', rel: 'noopener noreferrer', 'data-output': 'a1b2c3d4e5f60718', onClick: (event: MouseEvent) => (event.preventDefault(), pressed.push('pressed')) }, () => 'plan.md')])]),
    )
    const link = made.root.querySelector('[data-slot=item-link]') as HTMLAnchorElement
    link.click()
    expect({
      tag: link.localName,
      parent: link.parentElement?.dataset.slot,
      attributes: ['href', 'target', 'rel', 'data-output', 'role', 'tabindex'].map((name) => link.getAttribute(name)),
      words: link.textContent,
      pressed,
    }).toEqual({
      tag: 'a',
      parent: 'item',
      attributes: ['/api/files/a1b2c3d4e5f60718', '_blank', 'noopener noreferrer', 'a1b2c3d4e5f60718', null, null],
      words: 'plan.md',
      pressed: ['pressed'],
    })
  })

  it('is a div in the same place, with the same classes, where its row leads nowhere', async () => {
    made = await mount(() => h('ul', [h(Item, () => [h(ItemLink, { href: '#there', class: 'py-3' }, () => 'plan.md'), h(ItemLink, { as: 'div', class: 'py-3' }, () => 'itinerary.docx')])]))
    const [link, none] = [...made.root.querySelectorAll('[data-slot=item-link]')]
    expect({ tags: [link.localName, none.localName], alike: none.className === link.className, words: none.textContent, tabindex: none.getAttribute('tabindex') }).toEqual({ tags: ['a', 'div'], alike: true, words: 'itinerary.docx', tabindex: null })
  })
})
