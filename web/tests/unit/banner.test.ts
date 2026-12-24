// The banner at the top of the conversation: what it says from each answer
// to the reads that meet a silent server, a conversation that cannot be
// opened and a memory that is down; that it goes when its cause does, and
// gives way to a graver one; and a message refused for the conversation.

import { describe, expect, it } from 'vitest'
import type { Refusal, Unreachable } from '../../src/lib/api'
import { bannerFor, failureFor, type Causes } from '../../src/lib/store'
import { W } from '../../src/lib/words'
import { fake, settle } from './fake'

const refused = (error: string, reason?: string): Refusal => ({ ok: false, kind: 'refused', status: 503, error, message: 'The server’s own words.', ...(reason === undefined ? {} : { reason }) })
const silent: Unreachable = { ok: false, kind: 'unreachable' }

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
  return { ...made, read }
}

const SHUT = 'The conversation cannot be opened.'
const DOWN = 'The memory is unavailable. You can read the conversation, but not send a message.'

describe('the banner', () => {
  it('says nothing while all is well', async () => {
    expect((await opened()).store.state.banner).toBe(null)
  })

  it.each([
    ['key_missing', `${SHUT} Its key is missing.`],
    ['key_refused', `${SHUT} Its key file cannot be used.`],
    ['key_or_file', `${SHUT} Its key does not match it, or its file is damaged.`],
    ['other_version', `${SHUT} A newer version of Theophilus wrote it.`],
    ['other_program', SHUT],
    ['in_use', SHUT],
    ['no_access', SHUT],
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

  it('keeps an empty conversation from being described while it cannot be opened, and after Update now', async () => {
    const one = await opened()
    expect(one.store.state.renewing).toBe(false)
    await one.read({ messages: refused('conversation_unavailable', 'key_missing') })
    expect(one.store.state.renewing).toBe(true)
    await one.store.newSession()
    await settle()
    expect(one.store.state.renewing).toBe(true)
    await one.read({ messages: null })
    expect(one.store.state.renewing).toBe(false)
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

  it('takes the causes in one order, whatever else holds', () => {
    const says = (silent: boolean, shut: string | null, memoryDown: boolean) => bannerFor({ silent, shut, memoryDown } satisfies Causes)
    for (const shut of [null, 'key_missing']) for (const down of [false, true]) expect(says(true, shut, down)).toBe(W.serverSilent)
    for (const down of [false, true]) expect(says(false, '', down)).toBe(SHUT)
    expect(says(false, null, true)).toBe(DOWN)
    expect(says(false, null, false)).toBe(null)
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
    ['no_access', 'The server cannot write to the conversation file, so this message was not sent. Check the file’s permissions, then resend.'],
    ['failed', 'The conversation could not be updated, so this message was not sent.'],
  ])('never says that it cannot be opened where it may still be read: %s', (reason, sentence) => {
    expect(says(reason)).toEqual({ sentence, action: 'send_again' })
  })
})
