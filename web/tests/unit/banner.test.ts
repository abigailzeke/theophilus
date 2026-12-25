// The banner at the top of the conversation: what it says from each answer
// to the reads that meet a silent server, a conversation that cannot be
// opened and a memory that is down; that it goes when its cause does, and
// gives way to a graver one; what the answer to a message says of each;
// what of the conversation an open App then shows; and a message refused
// for the conversation.

import { describe, expect, it } from 'vitest'
import type { Outcome, Refusal, Unreachable } from '../../src/lib/api'
import { bannerFor, failureFor, type Causes } from '../../src/lib/store'
import { W } from '../../src/lib/words'
import { fake, settle } from './fake'

const refused = (error: string, reason?: string): Refusal => ({ ok: false, kind: 'refused', status: 503, error, message: 'The server’s own words.', ...(reason === undefined ? {} : { reason }) })
const silent: Unreachable = { ok: false, kind: 'unreachable' }
const AT = '2026-12-14T09:00:00.000+08:00'

// A store that is open on a conversation, whose reads of the messages and
// of the memory's update a test answers in place of the server's.
async function opened() {
  const made = fake()
  const messages = made.api.messages
  const memory = made.api.memory
  const answers = { messages: null as Refusal | Unreachable | null, memory: null as Refusal | Unreachable | null }
  made.api.messages = async () => answers.messages ?? messages()
  made.api.memory = async () => answers.memory ?? memory()
  await made.store.start()
  await settle()
  const read = async (given: Partial<typeof answers>) => {
    Object.assign(answers, given)
    await made.store.refresh()
    await settle()
    return made.store.state.banner
  }
  return { ...made, answers, read }
}

const SHUT = 'The conversation cannot be opened.'
const DOWN = 'The memory is unavailable. You can read the conversation, but not send a message.'
const BEHIND = 'Some of the conversation is not shown yet. It is saved and will appear here.'

describe('the banner', () => {
  it('says nothing while all is well', async () => {
    expect((await opened()).store.state.banner).toBe(null)
  })

  it.each([
    ['key_missing', `${SHUT} Its key is missing.`],
    ['key_refused', `${SHUT} Its key file cannot be used.`],
    ['key_or_file', `${SHUT} Its key does not match it, or its file is damaged. Restore the key, or move conversation.db to another folder to rebuild the conversation from the memory.`],
    ['other_version', `${SHUT} A newer version of Theophilus wrote it.`],
    ['in_use', `${SHUT} Close the program that is using its file.`],
    ['no_access', `${SHUT} Check the permissions of its file and folder.`],
    ['other_program', SHUT],
    ['disk_full', SHUT],
    ['failed', SHUT],
    ['toString', SHUT],
    [undefined, SHUT],
  ])('says why the conversation cannot be opened: %s', async (reason, says) => {
    const one = await opened()
    expect(await one.read({ messages: refused('conversation_unavailable', reason) })).toBe(says)
    // Opened again, with nothing else done, it says nothing.
    expect(await one.read({ messages: null })).toBe(null)
  })

  it('holds why the conversation cannot be read, through Update now too, which is told of by itself', async () => {
    const one = await opened()
    expect(one.store.state).toMatchObject({ shut: null, renewing: false })
    await one.read({ messages: refused('conversation_unavailable', 'key_missing') })
    expect(one.store.state).toMatchObject({ shut: 'key_missing', renewing: false })
    await one.store.newSession()
    await settle()
    expect(one.store.state).toMatchObject({ shut: 'key_missing', renewing: false })
    await one.read({ messages: refused('conversation_unavailable') })
    expect(one.store.state.shut).toBe('')
    await one.read({ messages: null })
    expect(one.store.state).toMatchObject({ shut: null, renewing: false })
  })

  it('says so too while the conversation is still read from a memory that is down', async () => {
    const one = await opened()
    const memory = refused('memory_unavailable')
    expect(await one.read({ messages: memory, memory })).toBe(SHUT)
  })

  it('says that the memory is down while the conversation is read', async () => {
    const one = await opened()
    expect(await one.read({ memory: refused('memory_unavailable') })).toBe(DOWN)
    // A good read of the messages is not the memory's.
    await one.store.readMessages()
    expect(one.store.state.banner).toBe(DOWN)
    expect(await one.read({ memory: null })).toBe(null)
  })

  it('says nothing of the memory where its update has no answer, or one that is not about it', async () => {
    const one = await opened()
    for (const memory of [silent, refused('failed'), refused('settings_unreadable')]) expect(await one.read({ memory })).toBe(null)
  })

  it('says nothing of the memory where its update is refused for the conversation', async () => {
    const one = await opened()
    await one.read({ memory: refused('conversation_unavailable', 'key_missing') })
    expect(one.store.state.banner).toBe(null)
  })

  it('gives way to the graver cause, and says the other once that one ends', async () => {
    const one = await opened()
    const memory = refused('memory_unavailable')
    const messages = refused('conversation_unavailable', 'key_missing')
    expect(await one.read({ memory })).toBe(DOWN)
    expect(await one.read({ messages })).toBe(`${SHUT} Its key is missing.`)
    expect(await one.read({ messages: silent })).toBe(W.serverSilent)
    expect(await one.read({ messages })).toBe(`${SHUT} Its key is missing.`)
    expect(await one.read({ messages: null })).toBe(DOWN)
    expect(await one.read({ memory: null })).toBe(null)
  })

  it('says that something is not shown while the server says so, and no longer', async () => {
    const one = await opened()
    one.world.messages = { session: 's1', messages: [{ id: 'm-1', sender: 'user', text: 'Hello.', time: AT }], behind: 'pending' }
    expect(await one.read({})).toBe(BEHIND)
    expect(one.store.state.behind).toBe('pending')
    // What the user reads of it is shown as ever.
    expect(one.store.state.server.map((message) => message.text)).toEqual(['Hello.'])
    // It is graver than a memory that is down, which hides nothing.
    expect(await one.read({ memory: refused('memory_unavailable') })).toBe(BEHIND)
    one.world.messages = { ...one.world.messages, behind: null }
    expect(await one.read({})).toBe(DOWN)
    expect(await one.read({ memory: null })).toBe(null)
    // A server from before it said so has nothing to say.
    delete one.world.messages.behind
    expect(await one.read({})).toBe(null)
    expect(one.store.state.behind).toBe(null)
  })

  it.each([
    ['disk_full', 'Some of the conversation is saved but not shown, because the disk is full. Free up disk space.'],
    ['in_use', 'Some of the conversation is saved but not shown, because another program is using its file. Close that program.'],
    ['no_access', 'Some of the conversation is saved but not shown, because its file cannot be accessed. Check the permissions of the file and its folder.'],
    ['failed', 'Some of the conversation is saved but not shown, because it could not be added. Theophilus keeps trying.'],
    ['pending', BEHIND],
    ['key_missing', BEHIND],
    ['toString', BEHIND],
  ])('says why something is not shown where it has failed, and what the user does: %s', async (behind, says) => {
    const one = await opened()
    one.world.messages = { session: 's1', messages: [], behind }
    expect(await one.read({})).toBe(says)
    one.world.messages = { session: 's1', messages: [], behind: null }
    expect(await one.read({})).toBe(null)
  })

  it('keeps the agent’s first words shown while the server’s messages lack them', async () => {
    const one = await opened()
    one.store.state.firstWords = { text: 'Hello. I am Rowan.', done: true }
    one.world.messages = { session: null, messages: [], behind: 'pending' }
    await one.read({})
    expect(one.store.state.firstWords).toEqual({ text: 'Hello. I am Rowan.', done: true })
    one.world.messages = { session: 's1', messages: [{ id: null, sender: 'agent', text: 'Hello. I am Rowan.', time: AT }] }
    await one.read({})
    expect(one.store.state.firstWords).toBe(null)
  })

  it('takes the causes in one order, whatever else holds', () => {
    const says = (silent: boolean, shut: string | null, behind: string | null, memoryDown: boolean) => bannerFor({ silent, shut, behind, memoryDown } satisfies Causes)
    const either = [false, true]
    const lacks = [null, 'pending', 'disk_full']
    for (const shut of [null, 'key_missing']) for (const behind of lacks) for (const down of either) expect(says(true, shut, behind, down)).toBe(W.serverSilent)
    for (const behind of lacks) for (const down of either) expect(says(false, '', behind, down)).toBe(SHUT)
    for (const down of either) expect(says(false, null, 'pending', down)).toBe(BEHIND)
    expect(says(false, null, null, true)).toBe(DOWN)
    expect(says(false, null, null, false)).toBe(null)
  })
})

describe('the banner, by the answer to a message', () => {
  type One = Awaited<ReturnType<typeof opened>>
  const answered: Outcome = { kind: 'reply', text: 'Fine.', contextTokens: 1, contextWindow: 10 }
  // A message sent, whose stream says of it what the server's does: that it
  // is recorded, where it was, and then `outcome`, or nothing yet.
  const sending = async (one: One, outcome: Outcome | null, recorded = outcome === null || outcome.kind === 'reply') => {
    one.world.steps.push((_id, _text, handlers) => {
      if (recorded) handlers.recorded?.('user', AT)
      return outcome ?? new Promise(() => {})
    })
    expect(one.store.send('And the tickets?')).toBe(true)
    await settle()
    return one.store.state.banner
  }

  it('goes as soon as a message is recorded, since the memory took it, and not only once it is answered', async () => {
    const one = await opened()
    expect(await one.read({ memory: refused('memory_unavailable') })).toBe(DOWN)
    expect(await sending(one, null)).toBe(null)
    expect(one.store.state.pending.map((pending) => pending.recordedAt)).toEqual([{ user: AT }])
  })

  it('goes too where a message was refused for the memory, once it is sent again and recorded', async () => {
    const one = await opened()
    expect(await sending(one, { kind: 'error', error: 'memory_unavailable', message: '' })).toBe(DOWN)
    one.world.steps.push((_id, _text, handlers) => {
      handlers.recorded?.('user', AT)
      return new Promise(() => {})
    })
    one.store.sendAgain(one.store.state.pending[0]!)
    await settle()
    expect(one.store.state.banner).toBe(null)
  })

  it('goes where it said that the server is silent, once the server says that a message is recorded', async () => {
    const one = await opened()
    expect(await one.read({ messages: silent })).toBe(W.serverSilent)
    expect(await sending(one, null)).toBe(null)
  })

  it.each([
    { said: 'recorded', outcome: null, after: null, other: refused('memory_unavailable'), then: DOWN },
    { said: 'refused for the memory', outcome: { kind: 'error', error: 'memory_unavailable', message: '' } as Outcome, after: DOWN, other: null, then: null },
  ])('goes by a message $said and not by a read of the memory that began before it, and by one that began after', async ({ outcome, after, other, then }) => {
    const one = await opened()
    await one.read({ memory: other === null ? null : refused('memory_unavailable') })
    const memory = one.api.memory
    const read = async (meanwhile: () => Promise<unknown>) => {
      let end = () => {}
      const held = new Promise<void>((resolve) => (end = resolve))
      one.api.memory = () => held.then(memory)
      const reading = one.store.readMemory()
      await meanwhile()
      end()
      await reading
      return one.store.state.banner
    }
    expect(await read(() => sending(one, outcome))).toBe(after)
    expect(await read(settle)).toBe(then)
  })

  it('goes on another device as it is told of the message that is being answered, where the memory then answers, and stays where it does not', async () => {
    const one = await opened()
    await one.read({ memory: refused('memory_unavailable') })
    one.world.messages = { session: 's1', messages: [{ id: 'm-1', sender: 'user', text: 'Hello.', time: AT }], answering: 'm-1' }
    await one.store.readMessages()
    await settle()
    expect(one.store.state.banner).toBe(DOWN)
    one.answers.memory = null
    // One that is not recorded yet says nothing of the memory.
    one.world.messages = { ...one.world.messages, answering: 'm-2' }
    await one.store.readMessages()
    await settle()
    expect(one.store.state.banner).toBe(DOWN)
    one.world.messages = { ...one.world.messages, answering: 'm-1' }
    await one.store.readMessages()
    await settle()
    expect(one.store.state.banner).toBe(null)
    // It is asked for no more than that.
    const asked = one.calls.memory
    await one.store.readMessages()
    await settle()
    expect(one.calls.memory).toBe(asked)
  })

  it('says that the memory is down once a message is refused for it', async () => {
    const one = await opened()
    expect(await sending(one, { kind: 'error', error: 'memory_unavailable', message: '' })).toBe(DOWN)
    expect(await sending(one, { kind: 'error', error: 'call_failed', message: '' })).toBe(DOWN)
    expect(await one.read({})).toBe(null)
  })

  it('says why the conversation cannot be read once a message is refused for it, and nothing where it can be', async () => {
    const one = await opened()
    const conversation = (reason: string): Outcome => ({ kind: 'error', error: 'conversation_unavailable', message: '', reason })
    // Full, or held by another program: the conversation is read as ever.
    expect(await sending(one, conversation('disk_full'))).toBe(null)
    one.answers.messages = refused('conversation_unavailable', 'key_missing')
    expect(await sending(one, conversation('key_missing'))).toBe(`${SHUT} Its key is missing.`)
  })

  it('goes, and the conversation is read again, once a message is answered in one that could not be read', async () => {
    const one = await opened()
    await one.read({ messages: refused('conversation_unavailable', 'key_missing') })
    one.answers.messages = null
    const before = one.calls.messages
    one.world.messages = { session: 's1', messages: [{ id: null, sender: 'agent', text: 'Fine.', time: AT }, { id: 'm-1', sender: 'user', text: 'Hello.', time: AT }] }
    expect(await sending(one, answered)).toBe(null)
    expect(one.calls.messages).toBeGreaterThan(before)
    expect(one.store.state.server.map((message) => message.text)).toEqual(['Hello.', 'Fine.'])
  })
})

describe('an open App whose conversation can no longer be read', () => {
  it('shows none of it, and keeps what the user has written and had no answer to', async () => {
    const one = await opened()
    one.world.messages = {
      session: 's1',
      context_tokens: 5,
      context_window: 10,
      messages: [{ id: 'm-1', sender: 'user', text: 'Hello.', time: AT }],
      earlier: { messages: [{ session: 's0', sender: 'user', text: 'Before.', time: AT }], sessions: { s0: { consolidation: 'done', wrapped_up_at: AT } }, before: null },
    }
    await one.read({})
    const { state } = one.store
    expect([state.session, state.server.length, state.earlier?.messages.length, state.context?.tokens]).toEqual(['s1', 1, 1, 5])
    // One answered here and not read back yet, with a request it settled;
    // and one refused for the conversation, which the next read is too.
    one.world.steps.push((_id, _text, handlers) => {
      handlers.permission?.({ id: 'r-1', tool: 'Bash', input: {}, grants: [], withdrawn_at: AT, seconds_left: 60, run_under_setting: false })
      handlers.settled?.({ id: 'r-1', answer: 'allow', by: 'user', withdrawn: null })
      return { kind: 'reply', text: 'Fine.', contextTokens: 6, contextWindow: 10 }
    })
    one.store.send('And the tickets?')
    await settle()
    expect([state.pending[0]?.status, state.notes.length]).toEqual(['answered', 1])
    one.answers.messages = refused('conversation_unavailable', 'key_or_file')
    one.world.steps.push(() => ({ kind: 'error', error: 'conversation_unavailable', message: '', reason: 'key_or_file' }))
    one.store.send('A long letter.')
    await settle()
    await one.read({})
    expect(state).toMatchObject({ shut: 'key_or_file', session: null, server: [], earlier: null, context: null, firstWords: null, notes: [] })
    expect(state.pending.map((pending) => [pending.text, pending.status, pending.failure?.action])).toEqual([['A long letter.', 'failed', 'send_again']])

    // Opened again, all of it is shown, with that message below it.
    expect(await one.read({ messages: null })).toBe(null)
    expect(state.server.map((message) => message.text)).toEqual(['Hello.'])
    expect(state.earlier?.messages.map((message) => message.text)).toEqual(['Before.'])
    expect(state.pending.map((pending) => pending.text)).toEqual(['A long letter.'])
  })

  it('keeps a message whose reply is being written', async () => {
    const one = await opened()
    one.world.steps.push((_id, _text, handlers) => {
      handlers.started?.()
      handlers.text?.('Half a rep')
      return new Promise(() => {})
    })
    one.store.send('Hello.')
    await settle()
    await one.read({ messages: refused('conversation_unavailable', 'key_missing') })
    expect(one.store.state.pending.map((pending) => [pending.text, pending.status, pending.reply])).toEqual([['Hello.', 'streaming', 'Half a rep']])
  })

  it('shows no first words that were written and cannot be read', async () => {
    const one = await opened()
    one.store.state.firstWords = { text: 'Hello. I am Rowan.', done: true }
    await one.read({ messages: refused('conversation_unavailable', 'key_missing') })
    expect(one.store.state.firstWords).toBe(null)
  })
})

describe('a message refused for the conversation', () => {
  const says = (reason?: string) => failureFor({ kind: 'error', error: 'conversation_unavailable', message: '', ...(reason === undefined ? {} : { reason }) })

  it('says that it was not sent, and offers to send it again', () => {
    const sentence = 'The conversation cannot be opened, so this message was not sent.'
    for (const reason of [undefined, 'key_missing', 'key_refused', 'key_or_file', 'other_version', 'other_program', 'toString']) expect(says(reason)).toEqual({ sentence, action: 'send_again' })
    expect(failureFor({ kind: 'refused', status: 503, error: 'conversation_unavailable', message: '', reason: 'key_missing' })).toEqual({ sentence, action: 'send_again' })
  })

  it.each([
    ['disk_full', 'The disk is full, so this message was not sent. Free up disk space, then resend.'],
    ['in_use', 'Another program is using the conversation file, so this message was not sent. Close that program, then resend.'],
    ['no_access', 'Theophilus cannot access the conversation file, so this message was not sent. Check the permissions of the file and its folder, then resend.'],
    ['failed', 'The conversation could not be updated, so this message was not sent.'],
  ])('never says that it cannot be opened where it may still be read: %s', (reason, sentence) => {
    expect(says(reason)).toEqual({ sentence, action: 'send_again' })
  })
})
