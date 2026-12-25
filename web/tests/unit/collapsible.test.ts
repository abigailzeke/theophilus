// The kit's Collapsible with Direction A's chevron (answer 13): the trigger
// carries the group its chevron turns by; drawn whole, it holds its words
// then a CollapsibleChevron, and carries the classes of the target's least
// height and width; given a child, it hands the child that group alone,
// and the child places its own chevron. And the CollapsibleSection made of
// them: a card named by its heading, whose button opens it.

import { createApp, h, nextTick, ref } from 'vue'
import { describe, expect, it } from 'vitest'
import { Collapsible, CollapsibleChevron, CollapsibleContent, CollapsibleSection, CollapsibleTrigger } from '../../src/components/ui/collapsible'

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

describe('a section that opens and closes', () => {
  function section(given: Record<string, unknown> = {}) {
    const root = document.createElement('div')
    document.body.append(root)
    const open = ref(false)
    const app = createApp({
      render: () =>
        h(CollapsibleSection, { 'data-own': '', 'open': open.value, 'onUpdate:open': (now: boolean) => (open.value = now), ...given }, {
          title: () => 'Agent',
          says: () => 'Who the agent is.',
          default: () => h('input'),
        }),
    })
    app.mount(root)
    return { root, app, open }
  }

  it('is a section named by its heading, whose button is described by the line under it and opens it', async () => {
    const { root, app, open } = section({ titleId: 'agent' })
    const card = root.querySelector('section') as HTMLElement
    const button = card.querySelector('h2 > button') as HTMLButtonElement
    const content = card.querySelector('[data-slot=collapsible-content]') as HTMLElement
    const seen = {
      own: card.hasAttribute('data-own'),
      named: [card.getAttribute('aria-labelledby'), button.id],
      words: button.textContent,
      described: document.getElementById(button.getAttribute('aria-describedby') ?? '')?.textContent,
      type: button.type,
      expanded: button.getAttribute('aria-expanded'),
      hidden: content.hasAttribute('hidden'),
    }
    button.click()
    await settle()
    const opened = [open.value, button.getAttribute('aria-expanded'), content.hasAttribute('hidden')]
    app.unmount()
    expect(seen).toEqual({ own: true, named: ['agent', 'agent'], words: 'Agent', described: 'Who the agent is.', type: 'button', expanded: 'false', hidden: true })
    expect(opened).toEqual([true, 'true', false])
  })

  it('takes its heading’s level, and keeps what it holds while it is closed', async () => {
    const { root, app, open } = section({ heading: 'h3' })
    const field = root.querySelector('input') as HTMLInputElement
    field.value = 'mine'
    const level = root.querySelector('button')?.parentElement?.localName
    open.value = true
    await nextTick()
    await settle()
    open.value = false
    await nextTick()
    await settle()
    const kept = root.querySelector('input')?.value
    app.unmount()
    expect(level).toBe('h3')
    expect(kept).toBe('mine')
  })

  it('has the focus on its head once a press has closed it, wherever the focus was, and takes none as it opens or as its page closes it', async () => {
    const { root, app, open } = section()
    const button = root.querySelector('button') as HTMLButtonElement
    const field = root.querySelector('input') as HTMLInputElement
    // A press that moves no focus, as Safari's is on a button.
    const press = async () => {
      button.click()
      await settle()
      return [open.value, document.activeElement === button]
    }
    const seen = [await press()]
    field.focus()
    seen.push(await press())
    button.blur()
    seen.push(await press(), await press())
    button.blur()
    open.value = true
    await settle()
    open.value = false
    await settle()
    seen.push([open.value, document.activeElement === button])
    app.unmount()
    expect(seen).toEqual([
      [true, false],
      [false, true],
      [true, false],
      [false, true],
      [false, false],
    ])
  })
})
