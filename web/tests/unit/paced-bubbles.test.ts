// A reply's bubbles paced, as the conversation draws them, on a fake
// clock. With the pause between messages off, as the user may turn it in
// Settings, every tile is drawn the moment it is sure, the reply's time
// stands under it at its end, and no wait is ever begun. With it on, each
// tile after the first waits behind the dots, and the reply's time with
// them, whether or not reduced motion is asked for, since a wait moves
// nothing; and never anything but words, nor a reply that is read back,
// told to another device, or that comes while the App is hidden; and what
// is held is drawn at once, before hers, as she sends another, from this
// device or from another, as the pause is turned off, as she presses Stop, or
// as the reply is ended before it is whole.

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Outcome, StreamHandlers } from '../../src/lib/api'
import { W } from '../../src/lib/words'
import { attached } from './attached'
import { media } from './media'
import { named } from './named'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

const FIRST = 'The Baptistery opens at 8:15.'
const SECOND = 'Then the Duomo. Shall I book the dome?'
const THIRD = 'The 9:10 train is free.'
const WHOLE = [FIRST, SECOND, THIRD].join('\n\n')
const reply = (text: string): Outcome => ({ kind: 'reply', text, contextTokens: 1, contextWindow: 10 })

let root: HTMLElement
let unmount = () => {}
const turns: Array<{ handlers: StreamHandlers; end: (outcome: Outcome) => Promise<void> }> = []

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'performance'] })
})
afterEach(async () => {
  for (const turn of turns.splice(0)) await turn.end(reply('Fine.'))
  unmount()
  const { store, world } = held.fake!
  store.state.pending = []
  store.state.server = []
  store.state.earlier = null
  store.state.answering = null
  store.state.requests.splice(0)
  store.state.notes.splice(0)
  world.messages = { session: 's1', messages: [] }
  vi.restoreAllMocks()
  Reflect.deleteProperty(window, 'matchMedia')
  Reflect.deleteProperty(document, 'visibilityState')
  vi.useRealTimers()
  document.body.innerHTML = ''
})

// Lets the store's promises and the view's drawing run, with no time gone.
async function drawnNow() {
  await vi.advanceTimersByTimeAsync(0)
  await nextTick()
}

// The conversation, with the pause between messages on or off.
async function conversation(paced: boolean) {
  await import('../../src/app')
  const fake = held.fake!
  fake.store.state.names = named({ paced_bubbles: paced })
  const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
  root = document.createElement('div')
  document.body.append(root)
  const app = createApp(ConversationView)
  app.mount(root)
  unmount = () => app.unmount()
  // Past the moment its status stands empty.
  await pass(100)
  return fake
}

// Sends a message, whose turn the test then tells.
async function ask(text = 'Plan my Friday.') {
  const fake = held.fake!
  let handlers: StreamHandlers = {}
  let resolve: (outcome: Outcome) => void = () => {}
  fake.world.steps.push((_id, _text, given) => {
    handlers = given
    return new Promise((done) => (resolve = done))
  })
  expect(fake.store.send(text)).toBe(true)
  await drawnNow()
  handlers.started?.()
  await drawnNow()
  const turn = {
    handlers,
    // A reply is recorded before the server says that it is whole.
    end: async (outcome: Outcome) => {
      handlers.recorded?.('agent', new Date().toISOString())
      resolve(outcome)
      await drawnNow()
    },
  }
  turns.push(turn)
  return turn
}
// Tells some of a reply, its pieces drawn at once whatever the store holds
// back between two drawings.
async function tell(turn: { handlers: StreamHandlers }, piece: string) {
  turn.handlers.text?.(piece)
  held.fake!.advance(100)
  await drawnNow()
}
async function pass(milliseconds: number) {
  await vi.advanceTimersByTimeAsync(milliseconds)
  await nextTick()
}

const said = () => [...root.querySelectorAll('[role=status]')].map((each) => each.textContent)
const REDUCED = (query: string) => query.includes('reduce')

// His last reply, as drawn: its tiles, whether the dots stand after them,
// whether its time stands under it, and whether it is still busy.
function his() {
  const message = [...root.querySelectorAll('[data-testid=agent-message]')].at(-1)
  return {
    tiles: [...(message?.querySelectorAll('[data-testid=reply-tile]') ?? [])].map((tile) => tile.textContent?.trim()),
    dots: message?.querySelectorAll('[data-testid=typing]').length,
    timed: message?.querySelectorAll('[data-testid=stamp]').length === 1,
    busy: message?.querySelector('[data-testid=message-text]')?.getAttribute('aria-busy'),
  }
}

describe('with the pause off', () => {
  it('draws each tile the moment it is sure and the reply’s time at its end, and begins no wait', async () => {
    await conversation(false)
    const turn = await ask()
    const trace = [his()]
    for (const piece of [`${FIRST}\n\n`, 'Then the Duomo.', ' Shall I book the dome?\n\n', THIRD]) {
      await tell(turn, piece)
      trace.push(his())
    }
    await turn.end(reply(WHOLE))
    trace.push(his())
    const writing = { dots: 1, timed: false, busy: 'true' }
    expect(trace).toEqual([
      { tiles: [], ...writing },
      { tiles: [FIRST], ...writing },
      { tiles: [FIRST], ...writing },
      { tiles: [FIRST, SECOND], ...writing },
      { tiles: [FIRST, SECOND], ...writing },
      { tiles: [FIRST, SECOND, THIRD], dots: 0, timed: true, busy: 'false' },
    ])
    expect(vi.getTimerCount()).toBe(0)
  })

  it('draws a reply that comes whole, whole', async () => {
    await conversation(false)
    const turn = await ask()
    await turn.end(reply(WHOLE))
    expect(his()).toEqual({ tiles: [FIRST, SECOND, THIRD], dots: 0, timed: true, busy: 'false' })
    expect(vi.getTimerCount()).toBe(0)
  })
})

describe('with the pause on', () => {
  it('draws the first tile as it comes, and each after it once it has waited behind the dots, the reply’s time under the last', async () => {
    await conversation(true)
    const turn = await ask()
    expect(his()).toEqual({ tiles: [], dots: 1, timed: false, busy: 'true' })
    await turn.end(reply(WHOLE))
    const waiting = { dots: 1, timed: false, busy: 'true' }
    expect(his()).toEqual({ tiles: [FIRST], ...waiting })
    // Thirty-eight characters: 700 and thirty-eight times 35.
    await pass(2029)
    expect(his()).toEqual({ tiles: [FIRST], ...waiting })
    await pass(1)
    expect(his()).toEqual({ tiles: [FIRST, SECOND], ...waiting })
    // And twenty-three.
    await pass(1504)
    expect(his()).toEqual({ tiles: [FIRST, SECOND], ...waiting })
    await pass(1)
    expect(his()).toEqual({ tiles: [FIRST, SECOND, THIRD], dots: 0, timed: true, busy: 'false' })
    expect(vi.getTimerCount()).toBe(0)
  })

  it('says its one status while the reply arrives, and for as long as some of it is held', async () => {
    await conversation(true)
    const turn = await ask()
    await tell(turn, `${WHOLE}\n\n`)
    expect([his().tiles.length, said()]).toEqual([1, ['Rowan is replying']])
    await turn.end(reply(WHOLE))
    expect([his().tiles.length, said()]).toEqual([1, ['Rowan is replying']])
    await pass(2030)
    expect([his().tiles.length, said()]).toEqual([2, ['Rowan is replying']])
    await pass(1505)
    expect([his().tiles.length, said()]).toEqual([3, ['']])
  })

  it('has each tile wait as long while reduced motion is asked for', async () => {
    media(REDUCED)
    await conversation(true)
    const turn = await ask()
    await turn.end(reply(WHOLE))
    const waiting = { dots: 1, timed: false, busy: 'true' }
    await pass(2029)
    expect(his()).toEqual({ tiles: [FIRST], ...waiting })
    await pass(1)
    expect(his()).toEqual({ tiles: [FIRST, SECOND], ...waiting })
    await pass(1504)
    expect(his()).toEqual({ tiles: [FIRST, SECOND], ...waiting })
    await pass(1)
    expect(his()).toEqual({ tiles: [FIRST, SECOND, THIRD], dots: 0, timed: true, busy: 'false' })
  })

  it('goes on where it was when the conversation is read again', async () => {
    const fake = await conversation(true)
    const turn = await ask()
    await turn.end(reply(WHOLE))
    await pass(2030)
    expect(his().tiles).toEqual([FIRST, SECOND])
    const [mine] = fake.store.state.pending
    const time = new Date().toISOString()
    fake.world.messages = { session: 's1', messages: [{ id: null, sender: 'agent', text: WHOLE, time }, { id: mine.id, sender: 'user', text: mine.text, time }] }
    await fake.store.readMessages()
    await drawnNow()
    expect(fake.store.state.pending.length).toBe(0)
    expect(his()).toEqual({ tiles: [FIRST, SECOND], dots: 1, timed: false, busy: 'true' })
    await pass(1505)
    expect(his()).toEqual({ tiles: [FIRST, SECOND, THIRD], dots: 0, timed: true, busy: 'false' })
  })

  it('draws everything held at once, in order and before hers, in the same drawing as the message she sends', async () => {
    const fake = await conversation(true)
    const turn = await ask()
    await turn.end(reply(WHOLE))
    expect(his().tiles).toEqual([FIRST])
    fake.world.steps.push(() => new Promise(() => {}))
    const said: string[][] = []
    const watching = new MutationObserver(() => said.push([...root.querySelectorAll('[data-testid=reply-tile], [data-testid=user-message] [data-testid=message-text]')].map((each) => each.textContent?.replace('You: ', '').trim() ?? '')))
    watching.observe(root, { childList: true, subtree: true })
    fake.store.send('And Saturday?')
    await nextTick()
    watching.disconnect()
    expect(said[0]).toEqual(['Plan my Friday.', FIRST, SECOND, THIRD, 'And Saturday?'])
    expect(vi.getTimerCount()).toBe(0)
    // The turn begun here ends with the page: nothing waits for it.
    fake.store.state.streaming = false
  })
})

describe('what is held, with the pause on', () => {
  it('is drawn at once as she sends a message from another device, whose reply’s dots are the only ones', async () => {
    const fake = await conversation(true)
    const turn = await ask()
    await turn.end(reply(WHOLE))
    expect(his()).toMatchObject({ tiles: [FIRST], dots: 1 })
    const [mine] = fake.store.state.pending
    const time = new Date().toISOString()
    fake.world.messages = {
      session: 's1',
      messages: [{ id: 'b1', sender: 'user', text: 'And Saturday?', time }, { id: null, sender: 'agent', text: WHOLE, time }, { id: mine.id, sender: 'user', text: mine.text, time }],
      answering: 'b1',
    }
    await fake.store.readMessages()
    await drawnNow()
    const drawn = [...root.querySelectorAll('[data-testid=reply-tile], [data-testid=typing], [data-testid=user-message] [data-testid=message-text]')].map((each) => each.textContent?.replace('You: ', '').trim())
    expect(drawn).toEqual(['Plan my Friday.', FIRST, SECOND, THIRD, 'And Saturday?', ''])
    expect(said()).toEqual(['Rowan is replying'])
    expect(vi.getTimerCount()).toBe(0)
  })

  it('is held on as the conversation is read again, with a message that failed before drawn below it', async () => {
    const fake = await conversation(true)
    fake.world.steps.push(() => ({ kind: 'unreachable' }))
    fake.store.send('And the train?')
    await drawnNow()
    const turn = await ask()
    await turn.end(reply(WHOLE))
    expect(his().tiles).toEqual([FIRST])
    const [failed, mine] = fake.store.state.pending
    expect(failed.status).toBe('failed')
    const time = new Date().toISOString()
    fake.world.messages = { session: 's1', messages: [{ id: null, sender: 'agent', text: WHOLE, time }, { id: mine.id, sender: 'user', text: mine.text, time }] }
    await fake.store.readMessages()
    await drawnNow()
    const hers = [...root.querySelectorAll('[data-testid=user-message] [data-testid=message-text]')].map((each) => each.textContent?.replace('You: ', '').trim())
    expect(hers).toEqual(['Plan my Friday.', 'And the train?'])
    expect(his()).toEqual({ tiles: [FIRST], dots: 1, timed: false, busy: 'true' })
    await pass(2030)
    expect(his().tiles).toEqual([FIRST, SECOND])
  })

  it('is held on as reduced motion is turned on', async () => {
    const change = media(() => false)
    await conversation(true)
    const turn = await ask()
    await turn.end(reply(WHOLE))
    await pass(1000)
    change(REDUCED)
    await pass(1029)
    expect(his()).toMatchObject({ tiles: [FIRST], dots: 1 })
    await pass(1)
    expect(his()).toMatchObject({ tiles: [FIRST, SECOND], dots: 1 })
    await pass(1505)
    expect(his()).toEqual({ tiles: [FIRST, SECOND, THIRD], dots: 0, timed: true, busy: 'false' })
  })
})

describe('what is held, as the pause is turned off', () => {
  it('is drawn at once, and nothing after it waits', async () => {
    const fake = await conversation(true)
    const turn = await ask()
    await turn.end(reply(WHOLE))
    expect(his()).toMatchObject({ tiles: [FIRST], dots: 1 })
    fake.store.pacedChanged(false)
    await drawnNow()
    expect(his()).toEqual({ tiles: [FIRST, SECOND, THIRD], dots: 0, timed: true, busy: 'false' })
    expect(vi.getTimerCount()).toBe(0)
  })
})

describe('what is held, as the reply is ended', () => {
  const line = () => root.querySelector('[data-testid=reply-ended]')?.textContent ?? null
  // A reply of three tiles, of which one is drawn as it ends.
  async function ends(ended: string) {
    const fake = await conversation(true)
    const turn = await ask()
    await tell(turn, WHOLE)
    expect([his().tiles, his().dots, line(), said()]).toEqual([[FIRST], 1, null, ['Rowan is replying']])
    await turn.end({ ...reply(WHOLE), ended } as Outcome)
    return fake
  }
  const drawn = { tiles: [FIRST, SECOND, THIRD], dots: 0, timed: true, busy: 'false' }

  it('is drawn at once, with why under it, which the one status says too', async () => {
    await ends('stopped')
    expect(his()).toEqual(drawn)
    expect([line(), said()]).toEqual([W.ended.kept.stopped, [W.ended.kept.stopped]])
    expect(vi.getTimerCount()).toBe(0)
  })

  it('is drawn at once for a word that the App does not know, of which nothing is said', async () => {
    await ends('abducted')
    expect(his()).toEqual(drawn)
    expect([line(), said()]).toEqual([null, ['']])
  })
})

describe('what is held, as Stop is pressed', () => {
  const line = () => root.querySelector('[data-testid=agent-message] [data-testid=reply-ended]')?.textContent?.trim() ?? null
  const all = { tiles: [FIRST, SECOND, THIRD], dots: 0 }
  // A reply of three tiles, of which one is drawn as Stop is pressed.
  async function pressed() {
    const fake = await conversation(true)
    const turn = await ask()
    await tell(turn, WHOLE)
    expect(his()).toMatchObject({ tiles: [FIRST], dots: 1 })
    void fake.store.stop()
    await drawnNow()
    return { fake, turn }
  }

  it('is drawn at once and in order, with “Stopping…” under it and no dots, and leaves no wait behind', async () => {
    const { turn } = await pressed()
    expect([his(), line(), said(), vi.getTimerCount()]).toEqual([{ ...all, timed: false, busy: 'true' }, 'Stopping…', ['Stopping…'], 0])
    // What comes after the press waits for the end, and then for nothing else.
    await tell(turn, '\n\nThere is one more.')
    expect(his()).toMatchObject(all)
    await turn.end({ ...reply(`${WHOLE}\n\nThere is one more.`), ended: 'stopped' } as Outcome)
    expect([his(), line(), vi.getTimerCount()]).toEqual([{ tiles: [...all.tiles, 'There is one more.'], dots: 0, timed: true, busy: 'false' }, W.ended.kept.stopped, 0])
  })

  it('is drawn at once where the reply turns out to be whole too, with nothing said to have been stopped', async () => {
    const { turn } = await pressed()
    await turn.end(reply(`${WHOLE}\n\nThere is one more.`))
    expect([his(), line(), said(), vi.getTimerCount()]).toEqual([{ tiles: [...all.tiles, 'There is one more.'], dots: 0, timed: true, busy: 'false' }, null, [''], 0])
  })

  it('and stays drawn where the stop failed, as does all that comes after it', async () => {
    const fake = await conversation(true)
    const turn = await ask()
    await tell(turn, WHOLE)
    fake.world.stopAnswers.push({ ok: false, kind: 'unreachable' })
    await fake.store.stop()
    await tell(turn, '\n\nThere is one more.\n\n')
    expect([his(), line(), said()]).toEqual([{ tiles: [...all.tiles, 'There is one more.'], dots: 1, timed: false, busy: 'true' }, null, ['Rowan is replying']])
  })
})

describe('never paced, with the pause on', () => {
  it('a reply read back as the conversation is loaded', async () => {
    const fake = await conversation(true)
    fake.world.messages = { session: 's1', messages: [{ id: null, sender: 'agent', text: WHOLE, time: '2026-12-13T21:16:00+08:00' }, { id: 'a1', sender: 'user', text: 'Plan my Friday.', time: '2026-12-13T21:15:00+08:00' }] }
    await fake.store.readMessages()
    await drawnNow()
    expect(his()).toEqual({ tiles: [FIRST, SECOND, THIRD], dots: 0, timed: true, busy: 'false' })
    expect(vi.getTimerCount()).toBe(0)
  })

  it('a reply to a message sent from another device', async () => {
    const fake = await conversation(true)
    const asked = { id: 'b1', sender: 'user' as const, text: 'Plan my Friday.', time: '2026-12-13T21:15:00+08:00' }
    fake.world.messages = { session: 's1', messages: [asked], answering: 'b1' }
    await fake.store.readMessages()
    await drawnNow()
    expect(his()).toEqual({ tiles: [], dots: 1, timed: false, busy: 'true' })
    fake.world.messages = { session: 's1', messages: [{ id: null, sender: 'agent', text: WHOLE, time: '2026-12-13T21:16:00+08:00' }, asked] }
    await fake.store.readMessages()
    await drawnNow()
    expect(his().tiles).toEqual([FIRST, SECOND, THIRD])
  })

  it('a reply that comes while the App is hidden, and what is held as it is hidden', async () => {
    await conversation(true)
    const hide = async (state: 'hidden' | 'visible') => {
      Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => state })
      document.dispatchEvent(new Event('visibilitychange'))
      await drawnNow()
    }
    const turn = await ask()
    await tell(turn, `${FIRST}\n\n${SECOND}\n\n`)
    expect(his().tiles).toEqual([FIRST])
    await hide('hidden')
    expect(his().tiles).toEqual([FIRST, SECOND])
    await hide('visible')
    await turn.end(reply(WHOLE))
    expect(his().tiles).toEqual([FIRST, SECOND, THIRD])
    turns.splice(0)

    const away = await ask('And Saturday?')
    await hide('hidden')
    await tell(away, `${FIRST}\n\n`)
    await hide('visible')
    await away.end(reply(WHOLE))
    expect(his()).toEqual({ tiles: [FIRST, SECOND, THIRD], dots: 0, timed: true, busy: 'false' })
  })

  it('a card, which is drawn as it comes with every word said before it', async () => {
    await conversation(true)
    const turn = await ask()
    await tell(turn, `${FIRST}\n\n${SECOND}\n\n`)
    expect(his().tiles).toEqual([FIRST])
    turn.handlers.file?.(attached({ id: 'a1b2c3d4e5f60718', name: 'plan.md', media_type: 'text/markdown', bytes: 41, width: null, height: null, direction: 'presented' }))
    await drawnNow()
    // The dots under the card stand for what is still to come.
    expect(his()).toMatchObject({ tiles: [FIRST, SECOND], dots: 1 })
    expect(root.querySelectorAll('[data-testid=file-card]').length).toBe(1)
    await tell(turn, `${THIRD}\n\n`)
    expect(his()).toMatchObject({ tiles: [FIRST, SECOND, THIRD], dots: 1, timed: false })
    expect(vi.getTimerCount()).toBe(0)
    await turn.end(reply(WHOLE))
    expect(his()).toMatchObject({ tiles: [FIRST, SECOND, THIRD], dots: 0 })
  })

  it('a permission request, under which every word said before it is drawn', async () => {
    await conversation(true)
    const { request } = await import('./fake')
    const turn = await ask()
    await tell(turn, `${FIRST}\n\n${SECOND}\n\n${THIRD}`)
    expect(his().tiles).toEqual([FIRST])
    turn.handlers.permission?.(request('r-1'))
    await drawnNow()
    expect(his()).toMatchObject({ tiles: [FIRST, SECOND, THIRD], dots: 0 })
  })
})
