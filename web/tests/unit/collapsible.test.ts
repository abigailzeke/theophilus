// The kit's Collapsible, with Direction A's chevron on what opens (answer
// 13): the trigger's words, then a chevron down while closed, turned up
// while open.

import { createApp, h } from 'vue'
import { describe, expect, it } from 'vitest'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '../../src/components/ui/collapsible'

function drawn(trigger: Record<string, unknown> = {}, child = false) {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp({
    render: () =>
      h(Collapsible, null, () => [
        h(CollapsibleTrigger, trigger, () => (child ? h('button', { type: 'button', 'data-own': '' }, '2 tools') : '2 tools')),
        h(CollapsibleContent, null, () => h('ul', [h('li', 'list_events')])),
      ]),
  })
  app.mount(root)
  return { root, app }
}

const trigger = (root: Element) => root.querySelector('[data-slot=collapsible-trigger]') as HTMLElement

describe('the collapsible', () => {
  it('ends its trigger in a’s chevron, down while closed and up while open, and opens on a press', async () => {
    const { root, app } = drawn()
    const button = trigger(root)
    const chevron = button.lastElementChild as SVGElement
    const closed = {
      tag: button.localName,
      expanded: button.getAttribute('aria-expanded'),
      state: button.getAttribute('data-state'),
      words: button.textContent,
      chevron: [chevron.localName, chevron.getAttribute('aria-hidden'), chevron.getAttribute('class')],
      content: [root.querySelector('[data-slot=collapsible-content]')?.hasAttribute('hidden'), root.querySelector('[data-slot=collapsible-content]')?.textContent],
    }
    button.click()
    // Reka's Presence shows the content once the ticks after the root
    // opens have run.
    await new Promise((resolve) => setTimeout(resolve))
    const content = root.querySelector('[data-slot=collapsible-content]')
    const open = { expanded: button.getAttribute('aria-expanded'), state: button.getAttribute('data-state'), controls: button.getAttribute('aria-controls') === content?.id, content: [content?.hasAttribute('hidden'), content?.textContent] }
    app.unmount()
    expect(closed).toMatchObject({ tag: 'button', expanded: 'false', state: 'closed', words: '2 tools', content: [true, ''] })
    expect(closed.chevron[0]).toBe('svg')
    expect(closed.chevron[1]).toBe('true')
    expect(closed.chevron[2]).toContain('size-icon-sm')
    expect(closed.chevron[2]).toContain('group-data-[state=open]/collapsible-trigger:rotate-180')
    expect(closed.chevron[2]).toContain('motion-reduce:transition-none')
    expect(open).toEqual({ expanded: 'true', state: 'open', controls: true, content: [false, 'list_events'] })
  })

  it('leaves the chevron to a child that is the trigger itself', () => {
    const { root, app } = drawn({ asChild: true }, true)
    const button = trigger(root)
    const seen = { own: button.hasAttribute('data-own'), svg: root.querySelectorAll('svg').length, expanded: button.getAttribute('aria-expanded') }
    app.unmount()
    expect(seen).toEqual({ own: true, svg: 0, expanded: 'false' })
  })

  it('lets a caller’s class win over the trigger’s own', () => {
    const { root, app } = drawn({ class: 'grid gap-2' })
    const classes = trigger(root).className.split(/\s+/)
    app.unmount()
    expect(classes).toEqual(expect.arrayContaining(['grid', 'gap-2']))
    expect(classes).not.toContain('inline-flex')
    expect(classes).not.toContain('gap-1')
  })
})
