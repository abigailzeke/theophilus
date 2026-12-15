// When a name changes while the
// agent's first words are written, the server voids them and writes them
// again at once ("names_changed"). The App should not, meanwhile, give
// Send back over an empty conversation, since the words are already being
// written again; today it does, for as long as its next reading of the
// conversation takes.

import { describe, expect, it } from 'vitest'
import { buildEntries } from '../../src/lib/conversation'
import { fake, settle } from './fake'

describe('the first words written again after a name changed', () => {
  it('keeps Send held, and the conversation not empty, until the words written again are watched', async () => {
    const { store, world } = fake()
    world.messages = { session: null, messages: [], first_words: true }
    let open: () => void = () => {}
    world.words.push((handlers) => {
      handlers.text?.('Good evening, Ana. I am Lark.')
      // The next reading of the conversation takes its time, as on a
      // phone far from the Mac.
      world.messagesGate = new Promise<void>((resolve) => (open = resolve))
      return { kind: 'error', error: 'names_changed', message: 'A name changed while the agent’s first words were written, so they are written again.' }
    })
    world.words.push(() => new Promise(() => {}))
    void store.readMessages()
    await settle()
    // Between the void and the next watch: the words are being written
    // again on the server.
    const drawn = buildEntries(store.state.server, store.state.pending, store.state.notes, store.state.firstWords)
    const empty = !store.state.server.length && !store.state.pending.length && !store.state.firstWords
    expect({ sendHeld: store.state.streaming, empty, drawn: drawn.length }).toEqual({ sendHeld: true, empty: false, drawn: 1 })
    world.messagesGate = null
    open()
    await settle()
  })
})
