// The conversation brought back to a message from its log, as jsdom sees
// it, over a scroller whose heights the test sets: where the conversation
// is short enough to show whole, so that nothing scrolls and no scroll is
// heard, it still follows a reply that arrives afterwards and grows past
// what it shows, as it did before the way back placed the message; far from
// its end, it stays at the message as a reply arrives; the message is found
// by what it is before its control's id, which may be gone or have come to
// name another message; and where the message has left the page, the view
// stays and the focus goes to the conversation itself, which can take it
// back from a request's dialog or another window until the focus moves on in
// the page.

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Pending } from '../../src/lib/store'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['requestAnimationFrame', 'cancelAnimationFrame', 'performance'] })
  // jsdom has no scrollIntoView; a conversation shown whole cannot move.
  Element.prototype.scrollIntoView = () => {}
})
afterEach(() => {
  vi.useRealTimers()
  document.body.innerHTML = ''
})

const pending = (reply: string): Pending => ({
  key: 'k-p1',
  id: 'p1',
  text: 'Write out the whole day.',
  status: 'answered',
  reply,
  failure: null,
  afterWrapUp: false,
  waits: 0,
})

describe('the conversation brought back to a message from its log', () => {
  it('follows a reply that arrives afterwards, where the conversation was shown whole', async () => {
    await import('../../src/app')
    const fake = held.fake!
    fake.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }
    fake.store.state.pending = [pending('The morning.\n\n')]
    const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp(ConversationView)
    const view = app.mount(root) as unknown as { backTo: (id: string) => void }
    await nextTick()
    const scroller = root.querySelector<HTMLElement>('[data-testid=conversation-view]')!
    let place = 0
    let tall = 600
    Object.defineProperties(scroller, {
      clientHeight: { get: () => 600 },
      scrollHeight: { get: () => tall },
      scrollTop: { get: () => place, set: (value: number) => (place = Math.max(0, Math.min(tall - 600, value))) },
    })
    // The message's control, as the App names it by its id.
    root.querySelector('[data-place] [data-testid=message-text]')!.id = 'more-k-p1'
    view.backTo('more-k-p1')
    await nextTick()
    await nextTick()
    vi.advanceTimersToNextFrame()
    tall += 400
    fake.store.state.pending = [pending('The morning.\n\nThe afternoon.\n\n')]
    await nextTick()
    await nextTick()
    vi.advanceTimersToNextFrame()
    await nextTick()
    const below = scroller.scrollHeight - scroller.scrollTop - 600
    app.unmount()
    fake.store.state.pending = []
    expect(below).toBe(0)
  })
})

describe('the way back to a message, its control there or gone', () => {
  async function shown() {
    await import('../../src/app')
    const fake = held.fake!
    fake.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }
    fake.store.state.pending = [pending('The morning.\n\n')]
    const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp(ConversationView)
    const view = app.mount(root) as unknown as { backTo: (control: string, options?: { message?: { about: string; reply: boolean } }) => void }
    await nextTick()
    const scroller = root.querySelector<HTMLElement>('[data-testid=conversation-view]')!
    let place = 0
    Object.defineProperties(scroller, {
      clientHeight: { get: () => 600 },
      scrollHeight: { get: () => 1600 },
      scrollTop: { get: () => place, set: (value: number) => (place = Math.max(0, Math.min(1000, value))) },
    })
    place = 1000
    return { fake, root, app, view, scroller, place: () => place }
  }

  it('leaves the conversation at the message as a reply arrives, whatever size the view has come to have since it mounted', async () => {
    const { fake, root, app, view, scroller, place } = await shown()
    scroller.scrollTop = 0
    root.querySelector('[data-place] [data-testid=message-text]')!.id = 'more-k-p1'
    view.backTo('more-k-p1')
    await nextTick()
    await nextTick()
    fake.store.state.pending = [pending('The morning.\n\nThe afternoon.\n\n')]
    await nextTick()
    await nextTick()
    const after = place()
    app.unmount()
    fake.store.state.pending = []
    expect(after).toBe(0)
  })

  it('takes no focus at rest, and where the message has left the page leaves the view where it is and gives the focus to the conversation itself, for that moment alone', async () => {
    const { fake, app, view, scroller, place } = await shown()
    const rest = scroller.getAttribute('tabindex')
    view.backTo('more-gone', { message: { about: 'gone', reply: false } })
    await nextTick()
    await nextTick()
    await nextTick()
    const held = { focus: document.activeElement === scroller, tabindex: scroller.getAttribute('tabindex'), place: place() }
    scroller.blur()
    await nextTick()
    const after = scroller.getAttribute('tabindex')
    app.unmount()
    fake.store.state.pending = []
    expect({ rest, held, after }).toEqual({ rest: null, held: { focus: true, tabindex: '-1', place: 1000 }, after: null })
  })

  it('holds the focus’s place through a request’s dialog and another window taking the focus, and lets it go once the focus moves on in the page', async () => {
    const { fake, app, view, scroller } = await shown()
    view.backTo('more-gone', { message: { about: 'gone', reply: false } })
    await nextTick()
    await nextTick()
    await nextTick()
    // A request arrives: its dialog takes the focus, and closing gives it
    // back, as the browser and PermissionDialog's own account both do.
    const dialog = document.createElement('dialog')
    dialog.tabIndex = -1
    document.body.append(dialog)
    dialog.focus()
    await nextTick()
    dialog.remove()
    scroller.focus()
    const afterRequest = { focus: document.activeElement === scroller, tabindex: scroller.getAttribute('tabindex') }
    // Another window takes the focus: the conversation is blurred, and the
    // page still names it as its focus.
    scroller.dispatchEvent(new FocusEvent('blur', { relatedTarget: null }))
    await nextTick()
    const afterWindow = { focus: document.activeElement === scroller, tabindex: scroller.getAttribute('tabindex') }
    // The focus moves on, to a control of the page.
    const control = document.createElement('button')
    document.body.append(control)
    control.focus()
    await nextTick()
    const movedOn = scroller.getAttribute('tabindex')
    app.unmount()
    fake.store.state.pending = []
    expect({ afterRequest, afterWindow, movedOn }).toEqual({
      afterRequest: { focus: true, tabindex: '-1' },
      afterWindow: { focus: true, tabindex: '-1' },
      movedOn: null,
    })
  })

  it('lets the focus go when it moves to another element of the page, though the page still names the conversation as its focus', async () => {
    const { fake, app, view, scroller } = await shown()
    view.backTo('more-gone', { message: { about: 'gone', reply: false } })
    await nextTick()
    await nextTick()
    await nextTick()
    const held = { focus: document.activeElement === scroller, tabindex: scroller.getAttribute('tabindex') }
    // A blur toward a control of the page, dispatched while the
    // conversation still holds the focus, as a browser that names it
    // during the blur would report it.
    const control = document.createElement('button')
    document.body.append(control)
    scroller.dispatchEvent(new FocusEvent('blur', { relatedTarget: control }))
    const named = document.activeElement === scroller
    await nextTick()
    const after = scroller.getAttribute('tabindex')
    app.unmount()
    fake.store.state.pending = []
    expect({ held, named, after }).toEqual({ held: { focus: true, tabindex: '-1' }, named: true, after: null })
  })

  it('finds a message sent on this device by its id and its side, once it has taken the server’s key', async () => {
    const { fake, root, app, view } = await shown()
    const sent = root.querySelector('[data-testid=user-message] [data-testid=message-more]')?.id
    fake.store.state.server = [{ id: 'p1', sender: 'user', text: 'Write out the whole day.', time: new Date().toISOString() }]
    await nextTick()
    const now = root.querySelector('[data-testid=user-message] [data-testid=message-more]')?.id
    view.backTo(sent!, { message: { about: 'p1', reply: false } })
    await nextTick()
    await nextTick()
    const focused = document.activeElement?.id
    app.unmount()
    fake.store.state.pending = []
    fake.store.state.server = []
    expect({ sent, now, focused }).toEqual({ sent: 'more-k-p1', now: 'more-s0', focused: 'more-s0' })
  })

  it('finds a reply by its message before its id, where the id has come to name another message’s reply', async () => {
    const { fake, app, view } = await shown()
    fake.store.state.pending = []
    // Her first message's reply was being answered on another device as
    // she opened its log, under the control `more-answering`. Now the
    // server holds that reply, and her next message is being answered.
    const time = new Date().toISOString()
    fake.store.state.server = [
      { id: 'm1', sender: 'user', text: 'Book the train.', time },
      { id: null, sender: 'agent', text: 'Booked.', time },
      { id: 'm2', sender: 'user', text: 'And a seat.', time },
    ]
    fake.store.state.answering = 'm2'
    await nextTick()
    const answering = document.getElementById('more-answering')?.getAttribute('aria-label')
    view.backTo('more-answering', { message: { about: 'm1', reply: true } })
    await nextTick()
    await nextTick()
    const focused = document.activeElement?.id
    app.unmount()
    fake.store.state.server = []
    fake.store.state.answering = null
    expect({ answering: answering?.includes('And a seat.'), focused }).toEqual({ answering: true, focused: 'more-s1' })
  })
})
