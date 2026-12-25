// The conversation, its end and its way back to the latest message, as
// jsdom sees them, over a scroller whose heights the test sets, padded by
// what lies under the App's top as the App pads it, and a ResizeObserver
// that hears of the messages' height on the frame after it changed, as a
// browser's does: it opens at its end, whatever the view's size becomes
// meanwhile; scrolled far up, the way back is shown, and a reply arriving
// moves nothing; a press carries the conversation to its end on the frames
// that fake timers hold, the way back goes, and the conversation follows the
// reply arriving again. Scrolled up by a little, or with the scroll not yet
// told, a reply moves nothing either, and the way back is shown once it has
// arrived. What grows with no word of it is followed too. A conversation that
// could not be read opens at its end once it can be, wherever the user had
// scrolled it and whatever was left of it meanwhile; Update now, which clears
// it for a moment too, does no such thing.

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Pending } from '../../src/lib/store'
import { named } from './named'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

let observers: Array<{ notice: () => void; watched: Element[] }> = []
beforeEach(() => {
  vi.useFakeTimers({ toFake: ['requestAnimationFrame', 'cancelAnimationFrame', 'performance'] })
  observers = []
  vi.stubGlobal(
    'ResizeObserver',
    class {
      own: { notice: () => void; watched: Element[] }
      constructor(notice: () => void) {
        this.own = { notice, watched: [] }
        observers.push(this.own)
      }
      observe(element: Element) {
        this.own.watched.push(element)
      }
      disconnect() {
        this.own.watched = []
      }
    },
  )
})
afterEach(() => {
  vi.unstubAllGlobals()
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

// The conversation 600 tall over what it holds, `content`, which a reply
// arriving adds to, its place clamped as a browser clamps it. Once it is at
// its end the App gives it its place under the top, which changes nothing it
// shows, and which no observer tells of.
const UNDER = 61
async function conversation(content: number, height = 600) {
  await import('../../src/app')
  const fake = held.fake!
  fake.store.state.names = named()
  fake.store.state.pending = [pending('The morning.\n\n')]
  const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(ConversationView)
  app.mount(root)
  // The view's sizes are watched from the tick after it is mounted.
  await nextTick()
  const scroller = root.querySelector<HTMLElement>('[data-testid=conversation-view]')!
  let place = 0
  let tall = content
  let high = height
  let under = 0
  const column = root.querySelector('[data-place]')!.parentElement!
  Object.defineProperties(scroller, {
    clientHeight: { get: () => high + under },
    scrollHeight: { get: () => Math.max(tall, high) + under },
    scrollTop: { get: () => place, set: (value: number) => (place = Math.max(0, Math.min(tall - high, value))) },
  })
  Object.defineProperty(column, 'clientHeight', { get: () => tall })
  // The notices of a part's size, as an observer gives them.
  const told = (part: Element) => {
    for (const { notice, watched } of observers) if (watched.includes(part)) notice()
  }
  // A frame's notices of the messages' height, where it has changed, and the
  // next frame, on which the way back reads the scroller.
  let drawn = 0
  const frame = async () => {
    if (tall !== drawn) told(column)
    drawn = tall
    vi.advanceTimersToNextFrame()
    await nextTick()
  }
  await frame()
  under = UNDER
  scroller.style.paddingTop = `${UNDER}px`
  // The view made `less` shorter in the frame its last scroll is told in: a
  // browser tells the scroll first, and then the size.
  const shortened = (less: number) => {
    high -= less
    scroller.dispatchEvent(new Event('scroll'))
    told(scroller)
  }
  const below = () => tall - place - high
  const scrollTo = async (top: number) => {
    scroller.scrollTop = top
    scroller.dispatchEvent(new Event('scroll'))
    await frame()
  }
  const arriving = async (reply: string, grows: number, more: Partial<Pending> = {}) => {
    tall += grows
    fake.store.state.pending = [{ ...pending(reply), ...more }]
    await nextTick()
    await nextTick()
    await frame()
  }
  // Laid out anew, `content` tall in a view of `height`, as a change of the
  // store's draws it: the browser clamps the view's place, and tells of that
  // and of both sizes.
  const laidOut = async (change: () => void, content: number, height: number) => {
    change()
    tall = content
    high = height
    scroller.scrollTop = place
    await nextTick()
    await nextTick()
    scroller.dispatchEvent(new Event('scroll'))
    told(scroller)
    await frame()
    await frame()
  }
  const growing = async (grows: number) => {
    tall += grows
    await frame()
  }
  return { fake, root, app, scroller, scrollTo, shortened, below, arriving, laidOut, growing, button: () => root.querySelector<HTMLButtonElement>('[data-testid=jump-to-latest-button]') }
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

// Each screen's height of the conversation; that height under the banner that
// says that it cannot be read; and how tall what is then left of it is, which
// is less than the view on some and more on others. As Chrome lays them out.
const SCREENS = [
  { screen: 'a phone', height: 677, shut: 507, left: 226 },
  { screen: 'a narrow phone', height: 385, shut: 219, left: 200 },
  { screen: 'a narrow phone with its keyboard up', height: 132, shut: 67, left: 200 },
  { screen: 'a phone on its side', height: 223, shut: 128, left: 192 },
  { screen: 'a desktop', height: 621, shut: 511, left: 210 },
  { screen: 'a phone, with a message that was refused', height: 677, shut: 507, left: 1144 },
]

describe('a conversation that can no longer be read', () => {
  it.each(SCREENS)('opens at its latest message once it can be again, for a user who had scrolled up in it, and is followed from there: $screen', async ({ height, shut, left }) => {
    const { fake, app, scrollTo, laidOut, arriving, below, button } = await conversation(8700, height)
    await scrollTo(6000)
    await laidOut(() => (fake.store.state.shut = 'key_or_file'), left, shut)
    // Another cause is no opening.
    await laidOut(() => (fake.store.state.shut = 'disk_full'), left, shut)
    await laidOut(() => (fake.store.state.shut = null), 8700, height)
    const opened = { below: below(), shown: button() !== null }
    await arriving('The morning.\n\nThe afternoon.\n\n', 800)
    app.unmount()
    fake.store.state.pending = []
    expect({ opened, after: below() }).toEqual({ opened: { below: 0, shown: false }, after: 0 })
  })

  it('is not one that Update now clears until it is read again, which leaves a user who had scrolled up above what is then shown', async () => {
    const { fake, app, scroller, scrollTo, laidOut, button } = await conversation(5000)
    await scrollTo(3000)
    await laidOut(() => (fake.store.state.renewing = true), 226, 600)
    await laidOut(() => (fake.store.state.renewing = false), 5000, 600)
    const updated = { top: scroller.scrollTop, shown: button() !== null }
    app.unmount()
    fake.store.state.pending = []
    expect(updated).toEqual({ top: 0, shown: true })
  })
})

describe('the conversation\'s way back to the latest message', () => {
  it('is shown scrolled far up, where a reply arriving moves nothing; a press carries the conversation to its end, the way back goes, and the conversation follows the reply again', async () => {
    const { fake, app, scroller, scrollTo, below, arriving, button } = await conversation(5000)
    await scrollTo(0)
    const up = { shown: button() !== null, top: scroller.scrollTop }
    await arriving('The morning.\n\nThe afternoon.\n\n', 1000)
    const arrived = { shown: button() !== null, top: scroller.scrollTop }
    button()!.click()
    // The travel's frames, and the two its button's leaving waits.
    await nextTick()
    for (let frame = 0; frame < 120; frame += 1) vi.advanceTimersToNextFrame()
    await nextTick()
    const pressed = { shown: button() !== null, below: below() }
    await arriving('The morning.\n\nThe afternoon.\n\nThe evening.\n\n', 800)
    const following = { below: below() }
    app.unmount()
    fake.store.state.pending = []
    expect({ up, arrived, pressed, following }).toEqual({
      up: { shown: true, top: 0 },
      arrived: { shown: true, top: 0 },
      pressed: { shown: false, below: 0 },
      following: { below: 0 },
    })
  })

  it('travels on past where the end had been, frame by frame, as a reply that arrives on the way moves it, since the scrolls of its own travel are not the user\'s', async () => {
    const { fake, app, scroller, scrollTo, below, arriving, button } = await conversation(5000)
    await scrollTo(0)
    // Vue hears no press in the millisecond that drew its button.
    await new Promise((resolve) => setTimeout(resolve, 5))
    // Pressed while the view still moves.
    scroller.scrollTop = 1000
    scroller.dispatchEvent(new Event('scroll'))
    button()!.click()
    await nextTick()
    // Each frame's place, which the browser says was scrolled to.
    const places: number[] = []
    const travelled = (frames: number) => {
      for (let frame = 0; frame < frames; frame += 1) {
        vi.advanceTimersToNextFrame()
        scroller.dispatchEvent(new Event('scroll'))
        places.push(scroller.scrollTop)
      }
    }
    travelled(10)
    await arriving('The morning.\n\nThe afternoon.\n\n', 800)
    travelled(110)
    const arrived = below()
    app.unmount()
    fake.store.state.pending = []
    // The end was at 4400 as the travel began, and is at 5200.
    const between = places.filter((place) => place > 4400 && place < 5200)
    expect({ passed: between.length > 3, arrived }).toEqual({ passed: true, arrived: 0 })
  })

  it('leaves the conversation where the user has scrolled it, by a little and with the scroll not yet told, as a reply arrives, and is shown once it has', async () => {
    const { fake, app, scroller, scrollTo, arriving, button } = await conversation(5000)
    await scrollTo(4400)
    scroller.scrollTop = 4360
    await arriving('The morning.\n\nThe afternoon.\n\n', 100)
    const untold = { top: scroller.scrollTop, shown: button() !== null }
    await scrollTo(4500)
    await scrollTo(4460)
    // The frames the button's leaving waits.
    for (let frame = 0; frame < 3; frame += 1) vi.advanceTimersToNextFrame()
    await nextTick()
    const nothingNew = { top: scroller.scrollTop, shown: button() !== null }
    await arriving('The morning.\n\nThe afternoon.\n\nThe evening.\n\n', 100)
    const told = { top: scroller.scrollTop, shown: button() !== null }
    app.unmount()
    fake.store.state.pending = []
    expect({ untold, nothingNew, told }).toEqual({ untold: { top: 4360, shown: true }, nothingNew: { top: 4460, shown: false }, told: { top: 4460, shown: true } })
  })

  it('is shown once the line has come that says why the reply there was ended, with no word more of it', async () => {
    const { fake, app, scroller, scrollTo, arriving, button } = await conversation(5000)
    await scrollTo(4400)
    await scrollTo(4360)
    const before = button() !== null
    await arriving('The morning.\n\n', 44, { ended: 'stopped' })
    const come = { top: scroller.scrollTop, shown: button() !== null }
    app.unmount()
    fake.store.state.pending = []
    expect({ before, come }).toEqual({ before: false, come: { top: 4360, shown: true } })
  })

  it('is not needed for what grows with no word of it: at its end the conversation follows it', async () => {
    const { fake, app, scroller, scrollTo, growing } = await conversation(5000)
    await scrollTo(4400)
    await growing(44)
    const top = scroller.scrollTop
    app.unmount()
    fake.store.state.pending = []
    expect(top).toBe(4444)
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
