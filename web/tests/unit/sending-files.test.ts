// A message sent with files, by the store, against the fake server: Send
// held until every file has arrived; a message of files alone; "Resend"
// naming the same files, and "Send as new" uploading them again and never
// naming a file twice; a message whose file the server no longer has
// given back to the box, its files uploaded again; and the files of every
// message read, in either direction, the earlier pages' among them.

import { describe, expect, it } from 'vitest'
import { buildEntries, earlierRuns } from '../../src/lib/conversation'
import { pageOf } from '../../src/lib/store'
import { W } from '../../src/lib/words'
import { attached } from './attached'
import { fake, settle } from './fake'

const file = (name: string, type: string) => new File(['%PDF-1.4'], name, { type })
const PRESENTED = attached({ id: 'p1', name: 'plan.md', media_type: 'text/markdown', bytes: 812, width: null, height: null, direction: 'presented' })

describe('a message with files', () => {
  it('is sent once every file has arrived, naming them in order, and words may be none', async () => {
    const made = fake()
    let arrive: () => void = () => {}
    made.world.uploads.push(
      (_file, name) => new Promise((resolve) => (arrive = () => resolve({ ok: true, data: attached({ id: 'f1', name, media_type: 'application/pdf', bytes: 8, width: null, height: null, direction: 'sent' }) }))),
    )
    made.store.tray.add([file('itinerary.pdf', 'application/pdf'), file('notes.md', 'text/markdown')])
    await settle()
    expect(made.store.send('')).toBe(false)
    expect(made.store.tray.state.items.length).toBe(2)
    arrive()
    await settle()
    expect(made.store.send('  ')).toBe(true)
    await settle()
    expect(made.sent).toEqual([{ id: 'id1', text: '  ', files: ['f1', 'file1'] }])
    expect(made.store.tray.state.items).toEqual([])
    const [entry] = buildEntries([], made.store.state.pending, [])
    expect(entry.type === 'user' && entry.files?.map((each) => each.id)).toEqual(['f1', 'file1'])
  })

  it('of words alone is sent as before, naming no file', async () => {
    const made = fake()
    made.store.send('Hello')
    await settle()
    expect(made.sent).toEqual([{ id: 'id1', text: 'Hello', files: [] }])
  })

  it('sent again names the same files; sent as new names new ones, uploaded again from the same bytes', async () => {
    const made = fake()
    made.world.steps.push(() => ({ kind: 'error', error: 'provider_unavailable', message: '' }))
    made.world.steps.push(() => ({ kind: 'error', error: 'id_taken', message: '' }))
    made.store.tray.add([file('itinerary.pdf', 'application/pdf')])
    await settle()
    made.store.send('The itinerary.')
    await settle()
    const pending = made.store.state.pending[0]
    expect(pending.failure?.action).toBe('send_again')
    made.store.sendAgain(pending)
    await settle()
    expect(pending.failure?.action).toBe('send_as_new')
    await made.store.sendAsNew(pending)
    await settle()
    expect(made.sent.map((each) => [each.id, each.files])).toEqual([
      ['id1', ['file1']],
      ['id1', ['file1']],
      ['id2', ['file2']],
    ])
    expect(made.uploaded).toEqual(['itinerary.pdf', 'itinerary.pdf'])
    expect(pending.status).toBe('answered')
  })

  it('sent as new stops its other uploads as soon as one fails, so that nothing holds the conversation', async () => {
    const made = fake()
    made.world.steps.push(() => ({ kind: 'error', error: 'already_sent', message: '' }))
    made.store.tray.add([file('one.pdf', 'application/pdf'), file('two.pdf', 'application/pdf')])
    await settle()
    made.store.send('Two.')
    await settle()
    let stopped: AbortSignal | undefined
    made.world.uploads.push(() => ({ ok: false, kind: 'unreachable' }))
    made.world.uploads.push((_file, _name, _progress, signal) => new Promise((resolve) => {
      stopped = signal
      signal?.addEventListener('abort', () => resolve({ ok: false, kind: 'unreachable' }))
    }))
    await made.store.sendAsNew(made.store.state.pending[0])
    await settle()
    expect([stopped?.aborted, made.store.state.pending[0].status, made.store.state.streaming]).toEqual([true, 'failed', false])
  })

  it('sent as new, when a file cannot be uploaded again, fails with its sentence and is not sent', async () => {
    const made = fake()
    made.world.steps.push(() => ({ kind: 'error', error: 'already_sent', message: '' }))
    made.store.tray.add([file('itinerary.pdf', 'application/pdf')])
    await settle()
    made.store.send('The itinerary.')
    await settle()
    made.world.uploads.push(() => ({ ok: false, kind: 'unreachable' }))
    const pending = made.store.state.pending[0]
    await made.store.sendAsNew(pending)
    await settle()
    expect([pending.status, pending.failure, made.sent.length, made.store.state.streaming]).toEqual(['failed', { sentence: W.failure.filesNotUploaded, action: 'send_as_new' }, 1, false])
  })

  for (const outcome of [
    { kind: 'refused' as const, status: 400, error: 'unknown_file', message: 'A file this message names is not one the server holds for it.' },
    { kind: 'error' as const, error: 'unknown_file', message: '' },
  ]) {
    it(`refused as naming a file the server no longer has (${outcome.kind}), goes back to the box, its files uploaded again`, async () => {
      const made = fake()
      made.world.steps.push(() => outcome)
      made.store.tray.add([file('itinerary.pdf', 'application/pdf')])
      await settle()
      made.store.send('The itinerary.')
      await settle()
      expect(made.store.state.pending).toEqual([])
      expect(made.store.tray.state.items.map((item) => [item.name, item.status, item.file?.id])).toEqual([['itinerary.pdf', 'arrived', 'file2']])
      expect(made.store.tray.state.sentences).toEqual([W.files.expired])
      expect(made.store.tray.takeBack()).toBe('The itinerary.')
      made.store.send('The itinerary.')
      await settle()
      expect(made.sent.map((each) => each.files)).toEqual([['file1'], ['file2']])
    })
  }
})

describe('a message given back that quotes something', () => {
  it('brings back what it quoted, each with its answer, as quotes, and the user’s own words alone as words; a question quoted again meanwhile is there once', async () => {
    const thing = (number: number, words: string) => ({ panel: 'one', number, revision: 1, words, file: null, asks: { suggestion: null }, answer: '', accepted: null })
    const [night, train, seats] = [thing(1, 'Which night?'), thing(2, 'Which train?'), thing(3, 'Which seats?')]
    const { store, sent, world } = fake()
    let refuse: () => void = () => {}
    world.steps.push(() => new Promise((resolve) => (refuse = () => resolve({ kind: 'refused', status: 400, error: 'unknown_file', message: '' }))))
    store.tray.add([file('itinerary.pdf', 'application/pdf')])
    await settle()
    for (const [each, answer] of [[night, 'Tuesday'], [train, 'The early one']] as const) {
      store.quoted.quote(each)
      store.quoted.answer(each, answer)
    }
    store.send('The itinerary.')
    await settle()
    // Written while the message was on its way.
    store.quoted.quote(seats)
    store.quoted.quote(train)
    store.quoted.answer(train, 'By the window')
    refuse()
    await settle()
    expect([store.state.pending, store.tray.takeBack(), store.tray.state.items.map(({ name }) => name)]).toEqual([[], 'The itinerary.', ['itinerary.pdf']])
    expect(store.quoted.state.things.map(({ words, answer }) => [words, answer])).toEqual([['Which night?', 'Tuesday'], ['Which train?', 'The early one\nBy the window'], ['Which seats?', '']])
    // Sent again, it is the message it was, with what was added to it.
    store.send('The itinerary.')
    await settle()
    expect(sent[1]).toEqual({ id: 'id2', text: '> Which night?\nTuesday\n\n> Which train?\nThe early one\nBy the window\n\nThe itinerary.', files: ['file2'], quotes: [1, 2].map((number) => ({ panel: 'one', number, revision: 1 })) })
  })
})

describe('the files of a message read', () => {
  it('are shaped for the open session, in either direction, and a message with none carries none', async () => {
    const made = fake()
    made.world.messages = {
      session: 's1',
      messages: [
        { id: null, sender: 'agent', text: '', time: '2026-12-21T09:01:00+08:00', files: [PRESENTED, { id: 'malformed' }] } as never,
        { id: 'm1', sender: 'user', text: 'Plan it.', time: '2026-12-21T09:00:00+08:00', files: [] } as never,
      ],
    }
    await made.store.readMessages()
    expect(made.store.state.server).toEqual([
      { id: 'm1', sender: 'user', text: 'Plan it.', time: '2026-12-21T09:00:00+08:00' },
      { id: null, sender: 'agent', text: '', time: '2026-12-21T09:01:00+08:00', files: [PRESENTED] },
    ])
    const entries = buildEntries(made.store.state.server, [], [])
    // A reply of files and no words draws its files, and is not empty.
    expect(entries.map((entry) => entry.type !== 'note' && [entry.type, entry.files?.length ?? 0, entry.type === 'agent' && entry.empty])).toEqual([
      ['user', 0, false],
      ['agent', 1, false],
    ])
  })

  it('are shaped on an earlier page too, and drawn with its messages', () => {
    const page = pageOf({
      messages: [
        { session: 's0', sender: 'agent', text: '', time: '2026-12-20T09:01:00+08:00', files: [PRESENTED] },
        { session: 's0', sender: 'user', id: 'e1', text: 'Plan it.', time: '2026-12-20T09:00:00+08:00', files: [] },
      ],
      sessions: {},
      before: null,
    })
    expect(page?.messages.map((message) => message.files ?? [])).toEqual([[], [PRESENTED]])
    const [run] = earlierRuns(page?.messages ?? [])
    expect(run.entries.map((entry) => entry.type === 'agent' && [entry.empty, entry.files?.length])).toEqual([false, [false, 1]])
  })
})
