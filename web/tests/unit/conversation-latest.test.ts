// The conversation, its end and its way back to the latest message, as
// jsdom sees them, over a scroller whose heights the test sets: it opens at
// its end, whatever the view's size becomes meanwhile; scrolled far up, the
// way back is shown, and a reply arriving moves nothing; a press carries
// the conversation to its end on the frames that fake timers hold, the way
// back goes, and the conversation follows the reply arriving again.

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Pending } from '../../src/lib/store'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

// The notice a browser gives of the view's size, as it is observed and each
// time it changes.
let noticeSize = () => {}
beforeEach(() => {
  vi.useFakeTimers({ toFake: ['requestAnimationFrame', 'cancelAnimationFrame', 'performance'] })
  vi.stubGlobal('ResizeObserver', class {
    constructor(notice: () => void) {
      noticeSize = notice
    }
    observe() {}
    disconnect() {}
  })
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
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

// The conversation 600 tall over what it holds, `content`, which a reply
// arriving adds to, its place clamped as a browser clamps it.
async function conversation(content: number) {
  await import('../../src/app')
  const fake = held.fake!
  fake.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }
  fake.store.state.pending = [pending('The morning.\n\n')]
  const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(ConversationView)
  app.mount(root)
  // The view goes to its end once mounted, before the heights are set.
  await nextTick()
  const scroller = root.querySelector<HTMLElement>('[data-testid=conversation-view]')!
  let place = 0
  let tall = content
  let high = 600
  Object.defineProperties(scroller, {
    clientHeight: { get: () => high },
    scrollHeight: { get: () => tall },
    scrollTop: { get: () => place, set: (value: number) => (place = Math.max(0, Math.min(tall - high, value))) },
  })
  noticeSize()
  // The view made `less` shorter in the frame its last scroll is told in: a
  // browser tells the scroll first, and then the size.
  const shortened = (less: number) => {
    high -= less
    scroller.dispatchEvent(new Event('scroll'))
    noticeSize()
  }
  const below = () => tall - place - high
  // Each waits for the frame on which the way back reads the scroller.
  const scrollTo = async (top: number) => {
    scroller.scrollTop = top
    scroller.dispatchEvent(new Event('scroll'))
    vi.advanceTimersToNextFrame()
    await nextTick()
  }
  const arriving = async (reply: string, grows: number) => {
    tall += grows
    fake.store.state.pending = [pending(reply)]
    await nextTick()
    await nextTick()
    vi.advanceTimersToNextFrame()
    await nextTick()
  }
  return { fake, root, app, scroller, scrollTo, shortened, below, arriving, button: () => root.querySelector<HTMLButtonElement>('[data-testid=jump-to-latest-button]') }
}

describe('the conversation\'s end', () => {
  it('is where it opens, also when the view is given its size only once it has been laid out, and it follows the reply from there', async () => {
    const { fake, app, shortened, below, arriving } = await conversation(5000)
    // A phone's safe areas, over and under the App.
    shortened(62 + 34)
    const opened = below()
    await arriving('The morning.\n\nThe afternoon.\n\n', 800)
    const following = below()
    app.unmount()
    fake.store.state.pending = []
    expect({ opened, following }).toEqual({ opened: 0, following: 0 })
  })

  it('is left by a scroll of the user’s own, which a change of the view\'s size does not undo', async () => {
    const { fake, app, scroller, scrollTo, shortened } = await conversation(5000)
    await scrollTo(1000)
    shortened(96)
    const place = scroller.scrollTop
    app.unmount()
    fake.store.state.pending = []
    expect(place).toBe(1000)
  })
})

describe('the conversation\'s way back to the latest message', () => {
  it('is shown scrolled far up, where a reply arriving moves nothing; a press carries the conversation to its end, the way back goes, and the conversation follows the reply again', async () => {
    const { fake, app, scroller, scrollTo, arriving, button } = await conversation(5000)
    await scrollTo(0)
    const up = { shown: button() !== null, top: scroller.scrollTop }
    await arriving('The morning.\n\nThe afternoon.\n\n', 1000)
    const arrived = { shown: button() !== null, top: scroller.scrollTop }
    button()!.click()
    // The travel's frames, and the two its button's leaving waits.
    await nextTick()
    for (let frame = 0; frame < 120; frame += 1) vi.advanceTimersToNextFrame()
    await nextTick()
    const pressed = { shown: button() !== null, below: scroller.scrollHeight - scroller.scrollTop - 600 }
    await arriving('The morning.\n\nThe afternoon.\n\nThe evening.\n\n', 800)
    const following = { below: scroller.scrollHeight - scroller.scrollTop - 600 }
    app.unmount()
    fake.store.state.pending = []
    expect({ up, arrived, pressed, following }).toEqual({
      up: { shown: true, top: 0 },
      arrived: { shown: true, top: 0 },
      pressed: { shown: false, below: 0 },
      following: { below: 0 },
    })
  })

  it('is not shown within one screen of the end, nor at it', async () => {
    const { fake, app, scrollTo, button } = await conversation(5000)
    await scrollTo(5000 - 600 - 600)
    const within = button() !== null
    await scrollTo(5000)
    const atTheEnd = button() !== null
    app.unmount()
    fake.store.state.pending = []
    expect({ within, atTheEnd }).toEqual({ within: false, atTheEnd: false })
  })
})
