import { describe, expect, it } from 'vitest'
import { createApi, type Outcome, type StreamHandlers } from '../../src/lib/api'
import { buildEntries, entryTime } from '../../src/lib/conversation'
import type { Quoted } from '../../src/lib/quoted'
import { failureFor } from '../../src/lib/store'
import { W } from '../../src/lib/words'
import { fake, settle } from './fake'

describe('the sentence of each failure', () => {
  it('is a sentence of its own for every error event and every refusal of a sent message', () => {
    const errors = ['no_names', 'provider_unavailable', 'call_failed', 'memory_unavailable', 'file_not_kept', 'already_sent', 'id_taken', 'failed']
    const refusals = [
      'bad_request', 'not_json', 'message_refused', 'origin_refused', 'not_found', 'method_not_allowed', 'request_timeout',
      'busy', 'wrapping_up', 'length_required', 'too_large', 'unsupported_media_type', 'host_refused', 'memory_unavailable', 'unreadable', 'invalid_character',
    ]
    const said = [
      ...errors.map((error) => failureFor({ kind: 'error', error, message: '' }).sentence),
      ...refusals
        .filter((error) => error !== 'memory_unavailable')
        .map((error) => failureFor({ kind: 'refused', status: 400, error, message: error === 'message_refused' ? 'a reason' : '' }).sentence),
      failureFor({ kind: 'unreachable' }).sentence,
      failureFor({ kind: 'broken' }).sentence,
    ]
    expect(new Set(said).size).toBe(said.length)
    for (const sentence of said) expect(sentence).toMatch(/^[A-Z].*\.$/)
  })

  it('says a message refused for an invalid character in the App’s words, whatever the server’s, and offers nothing', () => {
    for (const outcome of [
      { kind: 'refused' as const, status: 400, error: 'invalid_character', message: "a message's text holds half of a surrogate pair, which is not text" },
      { kind: 'error' as const, error: 'invalid_character', message: '' },
    ]) {
      expect(failureFor(outcome)).toEqual({ sentence: 'The server rejected this message: it contains an invalid character.', action: null })
    }
    expect(failureFor({ kind: 'refused', status: 400, error: 'message_refused', message: "a message's text holds more than white space" }).sentence).toBe(
      "The server rejected this message: a message's text holds more than white space.",
    )
  })

  it('says a message whose ID is taken was not sent', () => {
    expect(failureFor({ kind: 'error', error: 'id_taken', message: 'Another message holds this message’s ID.' })).toEqual({
      sentence: 'This message’s ID is already in use, so it was not sent.',
      action: 'send_as_new',
    })
  })
})

describe('what a message does on each failure', () => {
  for (const [kind, sentence] of [
    ['provider_unavailable', W.failure.provider_unavailable],
    ['call_failed', W.failure.call_failed],
    ['memory_unavailable', W.failure.memory_unavailable],
    ['file_not_kept', 'Theophilus cannot write to the folder of this message’s files, so the message was not sent. Check the permissions of the folders under uploads in the Workspace, then resend.'],
    ['failed', W.failure.failed],
  ] as const) {
    it(`after an error of the kind ${kind}, is sent again with the same ID at the user's press`, async () => {
      const { store, sent, world } = fake()
      world.steps.push((_id, _text, handlers) => {
        handlers.started?.()
        handlers.text?.('Half a rep')
        return { kind: 'error', error: kind, message: '' }
      })
      store.send('Plan the trip')
      await settle()
      const pending = store.state.pending[0]
      expect(pending.status).toBe('failed')
      expect(pending.reply).toBe('')
      expect(pending.failure).toEqual({ sentence, action: 'send_again' })
      expect(sent.length).toBe(1)

      store.sendAgain(pending)
      await settle()
      expect(sent.map((each) => each.id)).toEqual([sent[0].id, sent[0].id])
      expect(sent[1].text).toBe('Plan the trip')
      expect(store.state.pending[0].status).toBe('answered')
    })
  }

  it('when the server does not answer at all, is sent again with the same ID', async () => {
    const { store, sent, world } = fake()
    world.steps.push(() => ({ kind: 'unreachable' }))
    store.send('Hello')
    await settle()
    expect(store.state.pending[0].failure).toEqual({ sentence: W.failure.unreachable, action: 'send_again' })
    store.sendAgain(store.state.pending[0])
    await settle()
    expect(sent[1].id).toBe(sent[0].id)
  })

  it('when its stream breaks, reads everything again and is sent again with the same ID', async () => {
    const { store, sent, world, calls } = fake()
    world.steps.push((_id, _text, handlers) => {
      handlers.started?.()
      return { kind: 'broken' }
    })
    store.send('Hello')
    await settle()
    expect(store.state.pending[0].failure).toEqual({ sentence: W.failure.broken, action: 'send_again' })
    expect(calls.messages).toBe(1)
    expect(calls.permissions).toBeGreaterThanOrEqual(1)
    expect(calls.unsaved).toBe(1)
    store.sendAgain(store.state.pending[0])
    await settle()
    expect(sent[1].id).toBe(sent[0].id)
  })

  it('when another message is being answered, is sent again with the same ID', async () => {
    const { store, sent, world } = fake()
    world.steps.push(() => ({ kind: 'refused', status: 409, error: 'busy', message: '' }))
    store.send('Hello')
    await settle()
    expect(store.state.pending[0].failure).toEqual({ sentence: W.failure.busy, action: 'send_again' })
    store.sendAgain(store.state.pending[0])
    await settle()
    expect(sent[1].id).toBe(sent[0].id)
  })

  it('after already_sent, reads the reply from the server’s messages', async () => {
    const { store, world, calls } = fake()
    world.steps.push(() => ({ kind: 'error', error: 'already_sent', message: '' }))
    store.send('Hello')
    world.messages = {
      session: 's1',
      messages: [
        { id: null, sender: 'agent', text: 'The reply, recorded.', time: '2026-12-11T10:00:01.000+08:00' },
        { id: 'id1', sender: 'user', text: 'Hello', time: '2026-12-11T10:00:00.000+08:00' },
      ],
    }
    await settle()
    expect(calls.messages).toBe(1)
    expect(store.state.pending).toEqual([])
    const entries = buildEntries(store.state.server, store.state.pending, store.state.notes)
    expect(entries.map((entry) => (entry.type === 'note' ? '' : entry.text))).toEqual(['Hello', 'The reply, recorded.'])
  })

  it('after already_sent with no reply to read, offers to send it as a new message, with a new ID', async () => {
    const { store, sent, world } = fake()
    world.steps.push(() => ({ kind: 'error', error: 'already_sent', message: '' }))
    store.send('Hello')
    await settle()
    expect(store.state.pending[0].failure).toEqual({ sentence: W.failure.already_sent, action: 'send_as_new' })
    store.sendAsNew(store.state.pending[0])
    await settle()
    expect(sent[1].id).not.toBe(sent[0].id)
  })

  it('on wrapping_up, sends the same message again with the same ID after a wait, and takes the conversation from the server', async () => {
    const { store, sent, world, waits, calls } = fake()
    world.steps.push(() => ({ kind: 'refused', status: 409, error: 'wrapping_up', message: '' }))
    world.steps.push((_id, _text, handlers) => {
      handlers.started?.()
      world.messages = {
        session: 's2',
        messages: [
          { id: null, sender: 'agent', text: 'In the new session.', time: '2026-12-11T10:00:01.000+08:00' },
          { id: 'id1', sender: 'user', text: 'Hello', time: '2026-12-11T10:00:00.000+08:00' },
        ],
      }
      return { kind: 'reply', text: 'In the new session.', contextTokens: 5, contextWindow: 100 }
    })
    store.send('Hello')
    await settle()
    expect(waits.length).toBe(1)
    expect(sent.map((each) => each.id)).toEqual(['id1', 'id1'])
    expect(calls.messages).toBe(1)
    expect(store.state.session).toBe('s2')
    expect(store.state.pending).toEqual([])
    expect(store.state.context).toEqual({ tokens: 5, window: 100 })
  })

  it('after id_taken, is sent as a new message with a new ID', async () => {
    const { store, sent, world } = fake()
    world.steps.push(() => ({ kind: 'error', error: 'id_taken', message: '' }))
    store.send('Hello')
    await settle()
    expect(store.state.pending[0].failure?.action).toBe('send_as_new')
    store.sendAsNew(store.state.pending[0])
    await settle()
    expect(sent.map((each) => each.id)).toEqual(['id1', 'id2'])
  })

  it('after id_taken, stays failed beside the message of its ID that another device sent, read from the server, and is then sent as new', async () => {
    const { store, sent, world } = fake()
    world.steps.push(() => ({ kind: 'error', error: 'id_taken', message: '' }))
    store.send('Hello')
    await settle()
    const t = Date.now()
    world.messages = {
      session: 's1',
      messages: [
        { id: null, sender: 'agent', text: 'Noted.', time: new Date(t).toISOString() },
        { id: 'id1', sender: 'user', text: 'Sent from another device.', time: new Date(t - 1000).toISOString() },
      ],
    }
    await store.readMessages()
    await settle()
    const users = buildEntries(store.state.server, store.state.pending, store.state.notes).filter((entry) => entry.type === 'user')
    expect(users.map((entry) => [entry.text, entry.failure?.action ?? null])).toEqual([['Sent from another device.', null], ['Hello', 'send_as_new']])
    store.sendAsNew(store.state.pending[0])
    await settle()
    expect(sent.map((each) => [each.id, each.text])).toEqual([['id1', 'Hello'], ['id2', 'Hello']])
  })

  it('shows an empty reply as an empty reply, and never as an error', async () => {
    const { store, world } = fake()
    world.steps.push((_id, _text, handlers) => {
      handlers.started?.()
      return { kind: 'reply', text: '', contextTokens: 1, contextWindow: 10 }
    })
    store.send('Say nothing')
    await settle()
    expect(store.state.pending[0].status).toBe('answered')
    expect(store.state.pending[0].failure).toBeNull()
    const entries = buildEntries(store.state.server, store.state.pending, store.state.notes)
    expect(entries[1]).toMatchObject({ type: 'agent', empty: true, streaming: false })
  })

  it('asks for the unsaved sessions after each reply, and sets the context bar from it', async () => {
    const { store, calls } = fake()
    store.send('Hello')
    await settle()
    expect(calls.unsaved).toBe(1)
    expect(store.state.context).toEqual({ tokens: 100, window: 1000 })
  })
})

describe('a message that quotes something', () => {
  const thing = (number: number, words: string): Quoted => ({ panel: 'one', number, revision: number + 1, words, file: null, asks: { suggestion: null }, answer: '', accepted: null })
  const [NIGHT, TRAIN] = [thing(1, 'Which night?'), thing(2, 'Which train?')]

  it('has quotes in its body beside the text, and one that quotes nothing has no such member', async () => {
    const bodies: unknown[] = []
    const api = createApi(async (_input, init) => {
      bodies.push(JSON.parse(init!.body as string))
      return new Response('', { headers: { 'Content-Type': 'text/event-stream' } })
    })
    const quotes = [{ panel: 'one', number: 1, revision: 2 }, { panel: 'two', number: 1 }]
    await api.send('m1', 'Hello', [], {})
    await api.send('m1', 'Hello', [], {}, undefined, [])
    await api.send('m1', '> Which night?\nTuesday', [], {}, undefined, quotes)
    await api.send('m1', '> Which night?\nTuesday', ['f1'], {}, undefined, quotes)
    expect(bodies).toEqual([
      { id: 'm1', text: 'Hello' },
      { id: 'm1', text: 'Hello' },
      { id: 'm1', text: '> Which night?\nTuesday', quotes },
      { id: 'm1', text: '> Which night?\nTuesday', files: ['f1'], quotes },
    ])
  })

  it('is sent for an answer alone, with the user’s words after it, and leaves what is not answered in the box', async () => {
    const { store, sent } = fake()
    store.quoted.quote(NIGHT)
    expect(store.send('')).toBe(false)
    store.quoted.answer(NIGHT, 'Tuesday')
    store.quoted.quote(TRAIN)
    expect(store.send('')).toBe(true)
    await settle()
    expect(store.quoted.state.things).toEqual([TRAIN])
    store.quoted.answer(TRAIN, 'The early one')
    store.send('And thank you.')
    await settle()
    expect(sent).toEqual([
      { id: 'id1', text: '> Which night?\nTuesday', files: [], quotes: [{ panel: 'one', number: 1, revision: 2 }] },
      { id: 'id2', text: '> Which train?\nThe early one\n\nAnd thank you.', files: [], quotes: [{ panel: 'one', number: 2, revision: 3 }] },
    ])
    expect(store.quoted.state.things).toEqual([])
    // On its way it keeps what it quotes, and the user's own words apart.
    expect(store.state.pending.map(({ text, quoted }) => [text, quoted?.words, quoted?.things.map(({ words, answer }) => [words, answer])])).toEqual([
      ['> Which night?\nTuesday', '', [['Which night?', 'Tuesday']]],
      ['> Which train?\nThe early one\n\nAnd thank you.', 'And thank you.', [['Which train?', 'The early one']]],
    ])
  })

  it('that failed brings the same quotes, at the revisions they had, as it is sent again and as it is sent as new', async () => {
    const { store, sent, world } = fake()
    world.steps.push(() => ({ kind: 'unreachable' }), () => ({ kind: 'error', error: 'id_taken', message: '' }))
    store.quoted.quote(NIGHT)
    store.quoted.answer(NIGHT, 'Tuesday')
    store.send('')
    await settle()
    // The question has changed, and stands in the box again, meanwhile.
    store.quoted.quote({ ...NIGHT, revision: 9, words: 'Which evening?' })
    store.quoted.answer(NIGHT, 'Friday')
    store.sendAgain(store.state.pending[0])
    await settle()
    expect(store.state.pending[0].failure?.action).toBe('send_as_new')
    await store.sendAsNew(store.state.pending[0])
    await settle()
    const [first, ...again] = sent
    expect([first.quotes, again.map(({ text, quotes }) => ({ text, quotes }))]).toEqual([[{ panel: 'one', number: 1, revision: 2 }], [first, first].map(({ text, quotes }) => ({ text, quotes }))])
    expect(again.map(({ id }) => id)).toEqual(['id1', 'id2'])
    expect(store.quoted.state.things.map(({ words, answer }) => [words, answer])).toEqual([['Which evening?', 'Friday']])
  })
})

describe('the time of a message and of its reply', () => {
  // The server's, on another day than this device's clock tells.
  const HERS = '2020-01-02T23:59:58.123+08:00'
  const HIS = '2020-01-03T00:04:05.678+08:00'

  // A store with one message sent, whose turn the test drives, and the
  // times the conversation is drawn with.
  async function sent() {
    const made = fake()
    let turn: StreamHandlers = {}
    let end: (outcome: Outcome) => void = () => {}
    made.world.steps.push((_id, _text, handlers) => {
      turn = handlers
      return new Promise((resolve) => (end = resolve))
    })
    made.store.send('Plan the trip')
    await settle()
    const times = () => buildEntries(made.store.state.server, made.store.state.pending, made.store.state.notes, null, made.store.state.answering).map(entryTime)
    return { ...made, times, turn: () => turn, end: async (outcome: Outcome) => (end(outcome), settle()) }
  }

  it('are those the server recorded them with, and a reply being written has none', async () => {
    const { times, turn, end } = await sent()
    turn().started?.()
    turn().recorded?.('user', HERS)
    turn().text?.('Fine.')
    expect(times()).toEqual([HERS, null])
    turn().recorded?.('agent', HIS)
    await end({ kind: 'reply', text: 'Fine.', contextTokens: 1, contextWindow: 10 })
    expect(times()).toEqual([HERS, HIS])
  })

  it('are the same once the conversation is read again, as another device reads it', async () => {
    const { store, world, times, turn, end } = await sent()
    turn().recorded?.('user', HERS)
    turn().recorded?.('agent', HIS)
    await end({ kind: 'reply', text: 'Fine.', contextTokens: 1, contextWindow: 10 })
    const here = times()
    world.messages = { session: 's1', messages: [{ id: null, sender: 'agent', text: 'Fine.', time: HIS }, { id: 'id1', sender: 'user', text: 'Plan the trip', time: HERS }] }
    await store.readMessages()
    expect(store.state.pending).toEqual([])
    expect(times()).toEqual(here)
  })

  it('are not yet a reply’s that another device was sent and this one waits for', async () => {
    const { store, world } = fake()
    world.messages = { session: 's1', messages: [{ id: 'm1', sender: 'user', text: 'Plan the trip', time: HERS }], answering: 'm1' }
    await store.readMessages()
    expect(buildEntries(store.state.server, [], [], null, store.state.answering).map(entryTime)).toEqual([HERS, null])
  })

  it('are a new message’s own when one is sent as new', async () => {
    const { store, world, times, turn, end } = await sent()
    turn().recorded?.('user', HERS)
    await end({ kind: 'error', error: 'already_sent', message: '' })
    expect(times()).toEqual([HERS])
    world.steps.push(() => ({ kind: 'unreachable' }))
    await store.sendAsNew(store.state.pending[0])
    expect(times()).not.toEqual([HERS])
  })
})
