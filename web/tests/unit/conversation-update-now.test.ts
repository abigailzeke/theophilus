// Where the conversation stands after Update now, on the device that pressed
// it: its messages leave the page until they are read again, now as earlier
// ones, and of those the newest page alone is there. A user at the end is at
// the end; one who had scrolled up reads what they read where it stood, and is
// offered the way to the latest; and one whose message is not among them has
// nothing left to stay with, and is at the end. So it is however soon they are
// back: before the page is next drawn, or frames later. As jsdom draws it, over
// a page that lays itself out as a browser does.

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { EarlierMessage } from '../../src/lib/api'
import { settle } from './fake'
import { named } from './named'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

let notices: Array<() => void> = []
beforeEach(() => {
  vi.useFakeTimers({ toFake: ['requestAnimationFrame', 'cancelAnimationFrame', 'performance'] })
  notices = []
  vi.stubGlobal(
    'ResizeObserver',
    class {
      constructor(notice: () => void) {
        notices.push(notice)
      }
      observe() {}
      disconnect() {}
    },
  )
})
afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  vi.useRealTimers()
  document.body.innerHTML = ''
})

// The messages of a session, a minute apart.
const said = (session: string, count: number, from: number): EarlierMessage[] =>
  Array.from({ length: count }, (_, at) => ({
    ...(at % 2 ? {} : { id: `${session}/m-${at}` }),
    session,
    sender: at % 2 ? 'agent' : 'user',
    text: `Message ${at + 1} of ${session}.`,
    time: new Date(Date.UTC(2026, 11, 22, 9, from + at)).toISOString(),
  }))
const BEFORE = said('yesterday', 30, 0)
const OPEN = said('today', 6, 60)

// The conversation of today's six messages after yesterday's thirty, in a view
// 600 high below the App's top. An earlier message is 60 high, an open
// session's 72 and a note 40. The view's place is clamped whenever the page is
// laid out: on each frame, and wherever a size or a place is asked for.
const UNDER = 61
async function conversation() {
  await import('../../src/app')
  const { store, world } = held.fake!
  // The server gives the newest thirty of the earlier messages, and names no
  // open session once that has ended.
  const holds = (open: EarlierMessage[], earlier: EarlierMessage[]) => {
    world.messages = {
      session: open.length ? 'today' : null,
      messages: open.map(({ id, sender, text, time }) => ({ id: id ?? null, sender, text, time })).reverse(),
      earlier: { messages: earlier.slice(-30).reverse(), sessions: { today: { consolidation: 'pending', wrapped_up_at: null } }, before: null },
    }
  }
  Object.assign(store.state, { names: named(), pending: [], streaming: false, earlier: null })
  holds(OPEN, BEFORE)
  await store.readMessages()

  const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
  const root = document.body.appendChild(document.createElement('div'))
  const app = createApp(ConversationView)
  app.mount(root)
  await nextTick()
  const scroller = root.querySelector<HTMLElement>('[data-testid=conversation-view]')!
  const column = scroller.firstElementChild as HTMLElement
  scroller.style.paddingTop = `${UNDER}px`
  let room = 600
  let place = 0
  const parts = () => [...scroller.querySelectorAll<HTMLElement>('[data-place]')]
  const high = (part: Element) => (!part.matches('[data-testid$=-message]') ? 40 : part.closest('[data-testid=earlier]') ? 60 : 72)
  const heightOf = (some: Element[]) => some.reduce((sum, part) => sum + high(part), 0)
  const layOut = () => {
    const tall = heightOf(parts())
    place = Math.max(0, Math.min(tall - room, place))
    return tall
  }
  const below = () => layOut() - room - place
  const rect = (top: number, height: number) => ({ top, bottom: top + height }) as DOMRect
  vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    const tall = layOut()
    if (this === scroller) return rect(0, room + UNDER)
    const all = parts()
    const above = this === column ? 0 : heightOf(all.slice(0, all.indexOf(this)))
    return rect(UNDER + above - place, this === column ? tall : high(this))
  })
  Object.defineProperties(scroller, {
    clientHeight: { get: () => (layOut(), room + UNDER) },
    scrollHeight: { get: () => Math.max(layOut(), room) + UNDER },
    scrollTop: { get: () => (layOut(), place), set: (to: number) => ((place = to), layOut()) },
  })
  Object.defineProperty(column, 'clientHeight', { get: layOut })
  const frame = async () => {
    layOut()
    for (const notice of notices) notice()
    vi.advanceTimersToNextFrame()
    await nextTick()
  }
  await frame()
  await frame()

  return {
    store,
    app,
    // Where the message that says so stands in the window, if it is there.
    standing: (words: string) => parts().find((part) => part.textContent!.includes(words))?.getBoundingClientRect().top,
    scrollUp: async (by: number) => {
      scroller.scrollTop -= by
      scroller.dispatchEvent(new Event('scroll'))
      await frame()
      await frame()
    },
    // Update now, whose question has the view 100 less high until it is
    // confirmed, and whose messages are back `frames` after they have left the
    // page; and what befalls `meanwhile`.
    updateNow: async (frames: number, meanwhile = () => {}) => {
      room = 500
      await frame()
      holds([], [...BEFORE, ...OPEN])
      let give: () => void = () => {}
      world.messagesGate = new Promise<void>((resolve) => (give = resolve))
      const pressed = store.newSession()
      room = 600
      await settle()
      const gone = !parts().length
      for (let each = 0; each < frames; each += 1) await frame()
      meanwhile()
      await nextTick()
      give()
      world.messagesGate = null
      await pressed
      await settle()
      // As they are first drawn, before the browser tells of any size.
      const first = below()
      // The next frames, on which the way back is read, and leaves.
      for (let each = 0; each < 4; each += 1) await frame()
      return { gone, first, below: below(), shown: root.querySelector('[data-testid=jump-to-latest-button]') !== null }
    },
  }
}

const WHEN = [{ when: 'before the page is next drawn', frames: 0 }, { when: 'three frames later', frames: 3 }]

describe('Update now, on the device that pressed it', () => {
  it.each(WHEN)('leaves what a user who had scrolled up reads where it stood, and offers them the way to the latest, with the messages back $when', async ({ frames }) => {
    const { app, standing, scrollUp, updateNow } = await conversation()
    await scrollUp(700)
    const stood = standing('Message 20 of yesterday.')
    const { gone, shown } = await updateNow(frames)
    const stands = standing('Message 20 of yesterday.')
    app.unmount()
    expect(stood).toBeGreaterThan(UNDER)
    expect({ gone, stands, shown }).toEqual({ gone: true, stands: stood, shown: true })
  })

  it.each(WHEN)('leaves a user who was at the end at the end, with the messages back $when', async ({ frames }) => {
    const { app, updateNow } = await conversation()
    const seen = await updateNow(frames)
    app.unmount()
    expect(seen).toEqual({ gone: true, first: 0, below: 0, shown: false })
  })

  it.each(WHEN)('shows the end to a user whose message is none of those that are back, $when', async ({ frames }) => {
    const { app, standing, scrollUp, updateNow } = await conversation()
    await scrollUp(5000)
    const stood = standing('Message 1 of yesterday.')
    const seen = await updateNow(frames)
    const stands = standing('Message 1 of yesterday.')
    app.unmount()
    expect({ stood, stands }).toEqual({ stood: UNDER, stands: undefined })
    expect(seen).toEqual({ gone: true, first: 0, below: 0, shown: false })
  })

  it('shows the end to a user who had scrolled up and has sent a message before they are back', async () => {
    const { store, app, scrollUp, updateNow } = await conversation()
    await scrollUp(700)
    const { below, shown } = await updateNow(3, () =>
      store.state.pending.push({ key: 'k', id: 'next', text: 'And Siena?', status: 'sending', reply: '', failure: null, afterWrapUp: false, waits: 0 }))
    app.unmount()
    expect({ below, shown }).toEqual({ below: 0, shown: false })
  })
})
