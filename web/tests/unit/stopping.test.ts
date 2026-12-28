// Stopping a reply, in the store: which message's reply can be stopped now, by
// its ID, this device's own or another's, and when none can; what the App does
// by each answer of the server's; one press, however often it is made, that
// names its message and is never felt by the next one's reply; what arrives
// after it, which is gathered and drawn as the reply ends, or at once where the
// stop failed; that one which the server never answers has failed after its
// limit, which is the request's own; and how the reply then ended, which is the
// server's word alone.

import { describe, expect, it, vi } from 'vitest'
import { watch } from 'vue'
import { createApi, STOP_WAIT } from '../../src/lib/api'
import type { Outcome, Refusal, Result, ServerMessage, Stopped, StreamHandlers, Unreachable } from '../../src/lib/api'
import { buildEntries } from '../../src/lib/conversation'
import { STOP_AGAIN } from '../../src/lib/store'
import { W } from '../../src/lib/words'
import { attached } from './attached'
import { fake, settle } from './fake'

const PLAN = attached({ id: 'a1b2c3d4e5f60718', name: 'plan.md', media_type: 'text/markdown', bytes: 41, width: null, height: null, direction: 'presented' })
const T = '2026-12-27T10:00:00.000+08:00'
const REFUSED: Refusal = { ok: false, kind: 'refused', status: 500, error: 'failed', message: '' }
const UNREACHABLE: Unreachable = { ok: false, kind: 'unreachable' }

const reply = (text: string, ended?: string): Outcome => ({ kind: 'reply', text, contextTokens: 1, contextWindow: 10, ...(ended ? { ended } : {}) })
const answered = (id: string, stopping: boolean): Result<Stopped> => ({ ok: true, data: { id, stopping } })
const asked = (id: string, ended: string | null = null): ServerMessage => ({ id, sender: 'user', text: 'Plan my Friday.', time: T, ended })
const replied = (text: string, ended: string | null = null): ServerMessage => ({ id: null, sender: 'agent', text, time: T, ended })

// A promise that the test settles.
function later<T>() {
  let give: (value: T) => void = () => {}
  const promise = new Promise<T>((resolve) => (give = resolve))
  return { promise, give }
}

// A store with a message of this device's sent, whose turn the test drives.
async function sent(made = fake()) {
  const { store, world } = made
  let turn: StreamHandlers = {}
  const { promise, give } = later<Outcome>()
  world.steps.push((_id, _text, handlers) => {
    turn = handlers
    return promise
  })
  expect(store.send('Plan my Friday.')).toBe(true)
  const pending = store.state.pending.at(-1)!
  await settle()
  return {
    ...made,
    pending,
    turn,
    end: async (outcome: Outcome) => {
      give(outcome)
      await settle()
    },
    // What the App says of the stop: which can be stopped, which is, and why
    // not.
    now: () => [store.stoppable(), store.stopping(), store.stopSentence()],
  }
}
// The same, with some of its reply written.
async function writing(made = fake()) {
  const it = await sent(made)
  it.turn.started?.()
  it.turn.text?.('The dome is free')
  return it
}
// A store that reads a message of another device's, being answered.
async function elsewhere() {
  const made = fake()
  made.world.messages = { session: 's1', messages: [asked('b1')], answering: 'b1' }
  await made.store.readMessages()
  return { ...made, now: () => [made.store.stoppable(), made.store.stopping(), made.store.stopSentence()] }
}

describe('the message whose reply can be stopped', () => {
  it('is this device’s own from when its request goes out until its stream has ended', async () => {
    const made = fake()
    const before = made.store.stoppable()
    const { store, turn, end } = await sent(made)
    const seen = [before, store.stoppable()]
    turn.started?.()
    turn.text?.('The dome')
    seen.push(store.stoppable())
    await end(reply('The dome is free.'))
    expect([...seen, store.stoppable()]).toEqual([null, 'id1', 'id1', null])
  })

  it('is the one the server answers for another device, and this device’s own before that', async () => {
    const { store, world, now } = await elsewhere()
    const other = now()
    const { promise } = later<Outcome>()
    world.steps.push(() => promise)
    store.send('And Saturday?')
    expect([other, now()]).toEqual([['b1', null, null], ['id1', null, null]])
  })

  it('is never the agent’s first words', async () => {
    const made = fake()
    made.world.words.push(() => new Promise(() => {}))
    void made.store.watchFirstWords()
    await settle()
    expect([made.store.state.streaming, made.store.stoppable()]).toEqual([true, null])
  })

  it('is no message that waits for a memory update, and is it once that is sent again', async () => {
    const made = fake()
    const seen: Array<[string, string | null]> = []
    made.world.steps.push(() => ({ kind: 'refused', status: 409, error: 'wrapping_up', message: '' }), () => new Promise(() => {}))
    made.store.send('Good morning.')
    watch(() => made.store.state.pending[0].status, (status) => seen.push([status, made.store.stoppable()]), { flush: 'sync' })
    await settle()
    expect([seen[0], made.store.stoppable()]).toEqual([['waiting', null], 'id1'])
  })

  it('is no message whose files are uploaded again to send it as new, and is it once it goes out', async () => {
    const made = fake()
    const { store, world } = made
    store.tray.add([new File(['# Notes'], 'notes.md', { type: 'text/markdown' })])
    await settle()
    world.steps.push(() => ({ kind: 'error', error: 'already_sent', message: '' }), () => new Promise(() => {}))
    store.send('Read this.')
    await settle()
    const upload = later<Awaited<ReturnType<typeof made.api.upload>>>()
    world.uploads.push(() => upload.promise)
    void store.sendAsNew(store.state.pending[0])
    await settle()
    const uploading = [store.state.pending[0].status, store.stoppable()]
    upload.give({ ok: true, data: { ...PLAN, id: 'f2', direction: 'sent' } })
    await settle()
    expect([uploading, store.state.pending[0].status, store.stoppable()]).toEqual([['sending', null], 'sending', 'id2'])
  })
})

describe('a press on Stop', () => {
  it('names the message, once however often it is made, and holds until the reply has ended', async () => {
    const { store, stops, end, now } = await writing()
    void store.stop()
    const pressed = now()
    void store.stop()
    await settle()
    void store.stop()
    await settle()
    expect([pressed, now(), stops]).toEqual([['id1', 'id1', null], ['id1', 'id1', null], ['id1']])
    await end(reply('The dome is free', 'stopped'))
    expect([now(), stops, store.state.stop]).toEqual([[null, null, null], ['id1'], null])
  })

  it('asks nothing where nothing can be stopped', async () => {
    const { store, stops } = fake()
    await store.stop()
    expect([stops, store.state.stop]).toEqual([[], null])
  })

  it('that overtook the message asks again every 250 ms, until the server has it', async () => {
    const { store, world, stops, waits, turn, end, now } = await sent()
    const late = later<Result<Stopped>>()
    world.stopAnswers.push(answered('id1', false), answered('id1', false), late.promise)
    void store.stop()
    await settle()
    const early = [stops.length, [...waits], now()]
    // The server has the message now, but had not as it was asked.
    turn.started?.()
    late.give(answered('id1', false))
    await settle()
    expect([early, stops.length, waits, now()]).toEqual([[3, [STOP_AGAIN, STOP_AGAIN], ['id1', 'id1', null]], 4, [STOP_AGAIN, STOP_AGAIN, STOP_AGAIN], ['id1', 'id1', null]])
    await end(reply('', 'stopped'))
    expect([store.state.pending[0].status, stops.length]).toEqual(['failed', 4])
  })

  it('that overtook the message asks no more once that has failed', async () => {
    const { store, world, stops, end } = await sent()
    const late = later<Result<Stopped>>()
    world.stopAnswers.push(late.promise)
    void store.stop()
    await end({ kind: 'unreachable' })
    late.give(answered('id1', false))
    await settle()
    expect([stops, store.state.stop, store.state.pending[0].failure?.sentence]).toEqual([['id1'], null, W.failure.unreachable])
  })

  it('on a reply that has ended by then waits for the end that is on its way, and asks nothing more', async () => {
    const { store, world, stops, waits, end, now } = await writing()
    world.stopAnswers.push(answered('id1', false))
    void store.stop()
    await settle()
    const waiting = [now(), [...stops], [...waits]]
    await end(reply('The dome is free on Friday.'))
    expect([waiting, now()]).toEqual([[['id1', 'id1', null], ['id1'], []], [null, null, null]])
  })

  it('is not made that the server refuses or does not hear, and says so, and can be made again', async () => {
    for (const [answer, sentence] of [[REFUSED, 'Could not stop the reply.'], [UNREACHABLE, 'Could not stop the reply. The server is not responding.']] as const) {
      const { store, world, stops, now } = await writing()
      world.stopAnswers.push(answer)
      await store.stop()
      const failed = now()
      void store.stop()
      expect([failed, now()]).toEqual([['id1', null, sentence], ['id1', 'id1', null]])
      await settle()
      expect(stops).toEqual(['id1', 'id1'])
    }
  })

  it('that the server takes and never answers has failed once STOP_WAIT has passed, and can be made again; and what the server still makes of the first is how the reply ends', async () => {
    const it = await writing()
    // The requests as the browser makes them, each given up at its signal alone,
    // and an answer to one that comes after that.
    const requests: Array<{ wait: number; pass: () => void; answer: () => void }> = []
    const timeout = vi.spyOn(AbortSignal, 'timeout').mockImplementation((wait) => {
      const limit = new AbortController()
      requests.push({ wait, pass: () => limit.abort(), answer: () => {} })
      return limit.signal
    })
    it.api.stop = createApi(((_path: RequestInfo | URL, { signal }: RequestInit = {}) =>
      new Promise<Response>((answer, giveUp) => {
        signal?.addEventListener('abort', () => giveUp(signal.reason))
        Object.assign(requests.at(-1) ?? {}, { answer: () => answer(new Response(JSON.stringify({ id: 'id1', stopping: true }), { status: 202 })) })
      })) as typeof fetch).stop
    void it.store.stop()
    await settle()
    const seen = [it.now()]
    requests[0]?.pass()
    await settle()
    seen.push(it.now())
    requests[0]?.answer()
    await settle()
    seen.push(it.now())
    void it.store.stop()
    seen.push(it.now())
    timeout.mockRestore()
    expect([STOP_WAIT, requests.map(({ wait }) => wait)]).toEqual([15000, [STOP_WAIT, STOP_WAIT]])
    const failed = ['id1', null, W.composer.notStoppedUnreachable]
    expect(seen).toEqual([['id1', 'id1', null], failed, failed, ['id1', 'id1', null]])
    await it.end(reply('The dome is free', 'stopped'))
    expect([it.now(), it.pending.ended]).toEqual([[null, null, null], 'stopped'])
  })

  it('that failed is said no more as the reply ends, nor as another message goes out', async () => {
    const own = await writing()
    own.world.stopAnswers.push(REFUSED)
    await own.store.stop()
    await own.end(reply('The dome is free.'))
    expect([own.now(), own.store.state.stop]).toEqual([[null, null, null], null])
    const other = await elsewhere()
    other.world.stopAnswers.push(REFUSED)
    await other.store.stop()
    const said = other.now()
    other.world.steps.push(() => new Promise(() => {}))
    other.store.send('And Saturday?')
    expect([said, other.now()]).toEqual([['b1', null, W.composer.notStopped], ['id1', null, null]])
  })

  it('whose answer comes once the next message is out is never felt by that one’s reply', async () => {
    for (const answer of [answered('id1', false), REFUSED, answered('id1', true)]) {
      const first = await writing()
      const { store, world, stops } = first
      const late = later<Result<Stopped>>()
      world.stopAnswers.push(late.promise)
      void store.stop()
      await first.end(reply('The dome is free.'))
      const next = await writing(first)
      late.give(answer)
      await settle()
      const drawn = [next.pending.reply, next.pending.sure]
      next.turn.text?.(' on Friday')
      next.advance(100)
      expect([next.now(), stops, drawn, next.pending.reply]).toEqual([['id2', null, null], ['id1'], ['The dome is free', 0], 'The dome is free on Friday'])
    }
  })
})

describe('a press on Stop for another device’s message', () => {
  it('holds until the messages say that it has ended, and how', async () => {
    const { store, world, stops, now } = await elsewhere()
    void store.stop()
    await settle()
    const pressed = now()
    await store.readMessages()
    const still = now()
    world.messages = { session: 's1', messages: [replied('The dome', 'stopped'), asked('b1')] }
    await store.readMessages()
    expect([pressed, still, now(), stops, store.state.stop]).toEqual([['b1', 'b1', null], ['b1', 'b1', null], [null, null, null], ['b1'], null])
  })

  it('that has ended reads the messages, and Stop goes with what they say', async () => {
    const { store, world, calls, now } = await elsewhere()
    world.messages = { session: 's1', messages: [replied('The dome is free.'), asked('b1')] }
    world.stopAnswers.push(answered('b1', false))
    const before = calls.messages
    await store.stop()
    expect([calls.messages - before, now(), store.state.server.length]).toEqual([1, [null, null, null], 2])
  })

  it('that has ended leaves nothing to stop though the messages cannot be read', async () => {
    const { api, store, world, now } = await elsewhere()
    api.messages = async () => UNREACHABLE
    world.stopAnswers.push(answered('b1', false))
    await store.stop()
    expect(now()).toEqual([null, null, null])
  })
})

describe('a conversation that cannot be read', () => {
  it('has nothing to stop, and holds no message back', async () => {
    const { api, store, now } = await elsewhere()
    api.messages = async () => ({ ok: false, kind: 'refused', status: 503, error: 'conversation_unavailable', message: '', reason: 'disk_full' })
    await store.readMessages()
    expect(now()).toEqual([null, null, null])
  })
})

describe('what arrives of a reply', () => {
  it('is drawn whole and sure at the press, and nothing after it until the reply ends, by the whole text that the end gives', async () => {
    const { store, pending, turn, advance, end } = await writing()
    turn.text?.(' on Friday, and')
    const before = [pending.reply, pending.sure]
    void store.stop()
    const drawn = 'The dome is free on Friday, and'
    const pressed = [pending.reply, pending.sure]
    turn.text?.(' on Saturday')
    turn.file?.(PLAN)
    advance(5000)
    await settle()
    expect([before, pressed, [pending.reply, pending.sure, pending.presented]]).toEqual([['The dome is free', 0], [drawn, drawn.length], [drawn, drawn.length, undefined]])
    await end(reply(`${drawn} on Saturday`, 'stopped'))
    expect([pending.reply, pending.presented, pending.ended, pending.status]).toEqual([`${drawn} on Saturday`, [PLAN], 'stopped', 'answered'])
  })

  it('is drawn at once where the stop failed, a file among it, and goes on as it comes', async () => {
    const { store, world, pending, turn, advance } = await writing()
    turn.file?.({ ...PLAN, id: 'f0' })
    const late = later<Result<Stopped>>()
    world.stopAnswers.push(late.promise)
    void store.stop()
    turn.text?.(' on Friday')
    turn.file?.(PLAN)
    const held = [pending.reply, pending.presented?.length]
    late.give(REFUSED)
    await settle()
    const drawn = 'The dome is free on Friday'
    expect([held, [pending.reply, pending.sure, pending.presented?.map(({ id }) => id)]]).toEqual([['The dome is free', 1], [drawn, drawn.length, ['f0', PLAN.id]]])
    advance(100)
    turn.text?.(' at 10:30.')
    expect(pending.reply).toBe(`${drawn} at 10:30.`)
  })

  it('and is kept as a file alone is a reply that was stopped, though it came after the press', async () => {
    const { store, pending, turn, end } = await sent()
    turn.started?.()
    void store.stop()
    turn.file?.(PLAN)
    await end(reply('', 'stopped'))
    expect([pending.status, pending.failure, pending.presented]).toEqual(['answered', null, [PLAN]])
  })
})

describe('how the reply ended', () => {
  const lines = ({ store }: ReturnType<typeof fake>) =>
    buildEntries(store.state.server, store.state.pending, [], null, store.state.answering, store.stopping()).map((entry) =>
      entry.type === 'note' ? null : [entry.type, entry.text, entry.stopping ? 'stopping' : (entry.ended ?? null), entry.type === 'user' ? (entry.failure && [entry.failure.sentence, entry.failure.action]) : entry.streaming],
    )

  it('is whole where it came whole, whatever was asked', async () => {
    const it = await writing()
    void it.store.stop()
    await settle()
    const during = lines(it)
    await it.end(reply('The dome is free on Friday.'))
    expect([during, lines(it), it.now()]).toEqual([
      [['user', 'Plan my Friday.', null, null], ['agent', 'The dome is free', 'stopping', true]],
      [['user', 'Plan my Friday.', null, null], ['agent', 'The dome is free on Friday.', null, false]],
      [null, null, null],
    ])
  })

  it('is what the messages say where its stream breaks after the press: with what was kept, or with nothing, and Resend here', async () => {
    for (const [messages, after] of [
      [[replied('The dome is free', 'stopped'), asked('id1')], [['user', 'Plan my Friday.', null, null], ['agent', 'The dome is free', 'stopped', false]]],
      [[asked('id1', 'stopped')], [['user', 'Plan my Friday.', 'stopped', [null, 'send_again']]]],
    ] as const) {
      const it = await writing()
      void it.store.stop()
      await settle()
      it.world.messages = { session: 's1', messages: [...messages] }
      await it.end({ kind: 'broken' })
      expect([lines(it), it.now(), it.store.state.stop]).toEqual([after, [null, null, null], null])
    }
  })

  it('is still to come where its stream breaks and the server goes on stopping it', async () => {
    const it = await writing()
    void it.store.stop()
    await settle()
    it.world.messages = { session: 's1', messages: [asked('id1')], answering: 'id1' }
    await it.end({ kind: 'broken' })
    const during = [lines(it), it.now(), [...it.stops]]
    it.world.messages = { session: 's1', messages: [asked('id1', 'stopped')] }
    await it.store.readMessages()
    expect([during, lines(it), it.now()]).toEqual([
      [[['user', 'Plan my Friday.', 'stopping', null]], ['id1', 'id1', null], ['id1']],
      [['user', 'Plan my Friday.', 'stopped', [null, 'send_again']]],
      [null, null, null],
    ])
  })

  it('is not known where the messages cannot be read either; and sent again, it is a message like any other, that nobody has stopped', async () => {
    const it = await writing()
    void it.store.stop()
    await settle()
    it.api.messages = async () => UNREACHABLE
    await it.end({ kind: 'broken' })
    const unknown = [lines(it), it.now()]
    it.world.steps.push(() => new Promise(() => {}))
    it.store.sendAgain(it.pending)
    expect([unknown, it.now(), lines(it)]).toEqual([
      [[['user', 'Plan my Friday.', null, [W.failure.broken, 'send_again']]], [null, null, null]],
      ['id1', null, null],
      [['user', 'Plan my Friday.', null, null]],
    ])
  })
})
