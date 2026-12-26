// Where the conversation stands after Update now, on the device that pressed
// it: its messages leave the page until they are read again, now as earlier
// ones, and of those the newest page alone is there. A user at the end is at
// the end; one who had scrolled up reads what they read where it stood, and is
// offered the way to the latest; and one whose message is not among them has
// nothing left to stay with, and is at the end. So it is however soon they are
// back, before the page is next drawn or frames later, and whenever another of
// the App's views stands in front, over a conversation that has no size then. As
// jsdom draws it, over a page that lays itself out as a browser does.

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
const NEXT = said('next', 1, 120)

// The conversation of today's six messages after yesterday's thirty, in a view
// 600 high below the App's top. An earlier message is 60 high, an open
// session's 72 and a note 40. The view's place is clamped whenever the page is
// laid out: on each frame, and wherever a size or a place is asked for.
const UNDER = 61
// When another view is put in front, and when it goes: before the server has
// answered Update now, while the messages are away, and once they are back.
type Moment = 'before the answer' | 'while they are away' | 'once they are back'
async function conversation(open = OPEN) {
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
  holds(open, BEFORE)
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
  let behind = false
  const parts = () => [...scroller.querySelectorAll<HTMLElement>('[data-place]')]
  const high = (part: Element) => (!part.matches('[data-testid$=-message]') ? 40 : part.closest('[data-testid=earlier]') ? 60 : 72)
  const heightOf = (some: Element[]) => some.reduce((sum, part) => sum + high(part), 0)
  const layOut = () => {
    const tall = heightOf(parts())
    if (behind) return 0
    place = Math.max(0, Math.min(tall - room, place))
    return tall
  }
  const below = () => layOut() - room - place
  const rect = (top: number, height: number) => ({ top, bottom: top + height }) as DOMRect
  vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    const tall = layOut()
    if (behind) return rect(0, 0)
    if (this === scroller) return rect(0, room + UNDER)
    const all = parts()
    const above = this === column ? 0 : heightOf(all.slice(0, all.indexOf(this)))
    return rect(UNDER + above - place, this === column ? tall : high(this))
  })
  Object.defineProperties(scroller, {
    clientHeight: { get: () => (layOut(), behind ? 0 : room + UNDER) },
    scrollHeight: { get: () => (behind ? 0 : Math.max(layOut(), room) + UNDER) },
    scrollTop: { get: () => (layOut(), behind ? 0 : place), set: (to: number) => (behind ? 0 : ((place = to), layOut())) },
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
    // page; and what befalls `meanwhile`, with another view in front from when it
    // is `opened` until it is `left`.
    updateNow: async (frames: number, { meanwhile = () => {}, opened, left }: { meanwhile?: () => void; opened?: Moment; left?: Moment } = {}) => {
      const inFront = async (now: Moment) => {
        for (const [when, isBehind] of [[opened, true], [left, false]] as const) {
          if (when !== now) continue
          behind = isBehind
          await frame()
          await frame()
        }
      }
      room = 500
      await frame()
      holds([], [...BEFORE, ...open])
      let give: () => void = () => {}
      world.messagesGate = new Promise<void>((resolve) => (give = resolve))
      let answer: () => void = () => {}
      const answered = new Promise<void>((resolve) => (answer = resolve))
      const asked = vi.spyOn(held.fake!.api, 'newSession').mockImplementation(() => answered.then(() => ({ ok: true, data: { wrapped_up: 'today' } })))
      const pressed = store.newSession()
      room = 600
      await inFront('before the answer')
      answer()
      await settle()
      asked.mockRestore()
      const gone = !parts().length
      for (let each = 0; each < frames; each += 1) await frame()
      await inFront('while they are away')
      meanwhile()
      await nextTick()
      give()
      world.messagesGate = null
      await pressed
      await settle()
      // As they are first drawn, before the browser tells of any size.
      const first = below()
      await inFront('once they are back')
      // The next frames, on which the way back is read, and leaves.
      for (let each = 0; each < 4; each += 1) await frame()
      return { gone, first, below: below(), shown: root.querySelector('[data-testid=jump-to-latest-button]') !== null }
    },
    // What the server holds, read again, by then with the next session's first
    // message or without; and how far above the end the view is after it.
    readAgain: async (next: EarlierMessage[] = []) => {
      holds(next, [...BEFORE, ...open])
      await store.readMessages()
      for (let each = 0; each < 4; each += 1) await frame()
      return below()
    },
    frame,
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
    const { below, shown } = await updateNow(3, {
      meanwhile: () => store.state.pending.push({ key: 'k', id: 'next', text: 'And Siena?', status: 'sending', reply: '', failure: null, afterWrapUp: false, waits: 0 }),
    })
    app.unmount()
    expect({ below, shown }).toEqual({ below: 0, shown: false })
  })

  // Another view in front, in every order.
  const ORDERS: Array<{ opened: Moment; left: Moment }> = [
    { opened: 'before the answer', left: 'before the answer' },
    { opened: 'before the answer', left: 'while they are away' },
    { opened: 'before the answer', left: 'once they are back' },
    { opened: 'while they are away', left: 'while they are away' },
    { opened: 'while they are away', left: 'once they are back' },
    { opened: 'once they are back', left: 'once they are back' },
  ]
  it.each(ORDERS)('leaves what a user reads where it stood, and offers them the way to the latest, with another view put in front $opened and gone $left', async (front) => {
    const { app, standing, scrollUp, updateNow } = await conversation()
    await scrollUp(700)
    const stood = standing('Message 20 of yesterday.')
    const { shown } = await updateNow(3, front)
    const stands = standing('Message 20 of yesterday.')
    app.unmount()
    expect({ stands, shown }).toEqual({ stands: stood, shown: true })
  })

  it.each(ORDERS.flatMap((front) => [{ ...front, who: 'who was at the end', by: 0 }, { ...front, who: 'whose message is none of those that are back', by: 5000 }]))('has a user $who at the end, offers them nothing and takes them along from there, with another view put in front $opened and gone $left', async ({ by, ...front }) => {
    const { app, scrollUp, updateNow, readAgain } = await conversation()
    if (by) await scrollUp(by)
    const { below, shown } = await updateNow(3, front)
    const next = await readAgain(NEXT)
    app.unmount()
    expect({ below, shown, next }).toEqual({ below: 0, shown: false, next: 0 })
  })

  it('leaves a user who was at the end at the end, where what comes with the end of the session is higher than what its messages lose', async () => {
    const { app, updateNow } = await conversation(said('today', 2, 60))
    const seen = await updateNow(3)
    app.unmount()
    expect(seen).toEqual({ gone: true, first: 0, below: 0, shown: false })
  })

  it('leaves what a user reads where it stood as soon as the messages are back, though what is read beside them is not', async () => {
    const { app, standing, scrollUp, updateNow, frame } = await conversation()
    await scrollUp(700)
    const stood = standing('Message 20 of yesterday.')
    let answer: () => void = () => {}
    const answered = new Promise<void>((resolve) => (answer = resolve))
    const { memory } = held.fake!.api
    vi.spyOn(held.fake!.api, 'memory').mockImplementation(() => answered.then(memory))
    const updated = updateNow(3)
    for (let each = 0; each < 3; each += 1) {
      await settle()
      await frame()
    }
    const stands = standing('Message 20 of yesterday.')
    answer()
    await updated
    app.unmount()
    expect(stands).toBe(stood)
  })

  // Nothing is awaited then: what was read is taken to have left the page.
  it('shows the end to a user whose messages could not be read again, once they are, and takes them along from there', async () => {
    const { app, scrollUp, updateNow, readAgain } = await conversation()
    await scrollUp(700)
    const failed = vi.spyOn(held.fake!.api, 'messages').mockImplementation(async () => ({ ok: false, kind: 'unreachable' }))
    await updateNow(3)
    failed.mockRestore()
    const below = [await readAgain(), await readAgain(NEXT)]
    app.unmount()
    expect(below).toEqual([0, 0])
  })
})
