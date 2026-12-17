// The kit's Collapsible with Direction A's chevron (answer 13): the trigger
// carries the group its chevron turns by; drawn whole, it holds its words
// then a CollapsibleChevron, and carries the classes of the target's least
// height and width; given a child, it hands the child that group alone,
// and the child places its own chevron.

import { createApp, h } from 'vue'
import { describe, expect, it } from 'vitest'
import { Collapsible, CollapsibleChevron, CollapsibleContent, CollapsibleTrigger } from '../../src/components/ui/collapsible'

const TURNS = 'group-data-[state=open]/collapsible-trigger:rotate-180'

function drawn(trigger: { class?: string; asChild?: boolean } = {}, child = false) {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp({
    render: () =>
      h(Collapsible, null, () => [
        h(CollapsibleTrigger, trigger, () =>
          child ? h('button', { type: 'button', 'data-own': '', class: 'flex w-full' }, ['A row', h(CollapsibleChevron, { class: 'ml-auto' })]) : '2 tools',
        ),
        h(CollapsibleContent, null, () => h('ul', [h('li', 'list_events')])),
      ]),
  })
  app.mount(root)
  return { root, app }
}

const trigger = (root: Element) => root.querySelector('[data-slot=collapsible-trigger]') as HTMLElement
const settle = () => new Promise((resolve) => setTimeout(resolve))

describe('the collapsible', () => {
  it('holds its words then a chevron, carries the group the chevron turns by, and opens on a press', async () => {
    const { root, app } = drawn()
    const button = trigger(root)
    const chevron = button.lastElementChild as SVGElement
    const closed = {
      tag: button.localName,
      classes: button.className.split(/\s+/),
      expanded: button.getAttribute('aria-expanded'),
      state: button.getAttribute('data-state'),
      words: button.textContent,
      chevron: [chevron.getAttribute('data-slot'), chevron.getAttribute('aria-hidden'), chevron.getAttribute('class')?.split(/\s+/)],
      content: [root.querySelector('[data-slot=collapsible-content]')?.hasAttribute('hidden'), root.querySelector('[data-slot=collapsible-content]')?.textContent],
    }
    button.click()
    // Reka's Presence shows the content once the ticks after the root
    // opens have run.
    await settle()
    const content = root.querySelector('[data-slot=collapsible-content]')
    const open = { expanded: button.getAttribute('aria-expanded'), state: button.getAttribute('data-state'), controls: button.getAttribute('aria-controls') === content?.id, content: [content?.hasAttribute('hidden'), content?.textContent] }
    app.unmount()
    expect(closed).toMatchObject({ tag: 'button', expanded: 'false', state: 'closed', words: '2 tools', content: [true, ''] })
    expect(closed.classes).toEqual(expect.arrayContaining(['group/collapsible-trigger', 'inline-flex', 'min-h-target', 'min-w-target', 'items-center', 'gap-2']))
    expect(closed.chevron).toEqual(['collapsible-chevron', 'true', expect.arrayContaining(['size-icon-sm', TURNS, 'motion-reduce:transition-none'])])
    expect(open).toEqual({ expanded: 'true', state: 'open', controls: true, content: [false, 'list_events'] })
  })

  it('hands a child given as the trigger only the group, and draws no chevron of its own beside it', async () => {
    const { root, app } = drawn({ asChild: true }, true)
    const button = trigger(root)
    const seen = {
      own: button.hasAttribute('data-own'),
      classes: button.className.split(/\s+/),
      chevrons: [...root.querySelectorAll('[data-slot=collapsible-chevron]')].map((chevron) => [chevron.parentElement === button, chevron.getAttribute('class')?.split(/\s+/)]),
    }
    button.click()
    await settle()
    const state = button.getAttribute('data-state')
    app.unmount()
    expect(seen.own).toBe(true)
    expect(seen.classes).toEqual(expect.arrayContaining(['flex', 'w-full', 'group/collapsible-trigger']))
    expect(seen.classes).not.toContain('inline-flex')
    expect(seen.classes).not.toContain('gap-2')
    // The child's own chevron, placed by the child, turns by the group it
    // was handed.
    expect(seen.chevrons).toEqual([[true, expect.arrayContaining([TURNS, 'ml-auto'])]])
    expect(state).toBe('open')
  })

  it('lets a caller’s class win over the trigger’s own', () => {
    const { root, app } = drawn({ class: 'grid gap-1' })
    const classes = trigger(root).className.split(/\s+/)
    app.unmount()
    expect(classes).toEqual(expect.arrayContaining(['grid', 'gap-1', 'group/collapsible-trigger']))
    expect(classes).not.toContain('inline-flex')
    expect(classes).not.toContain('gap-2')
  })
})
