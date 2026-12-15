import { describe, expect, it } from 'vitest'
import { W } from '../../src/lib/words'
import { fake } from './fake'

function refusal(error: string, message: string, field?: string) {
  return { ok: false as const, kind: 'refused' as const, status: error === 'name_taken' ? 409 : 400, error, message, ...(field ? { field } : {}) }
}

describe('a refusal of the names', () => {
  it('is said beside the field its field names', async () => {
    const { store, world } = fake()
    world.naming = refusal('names_refused', "the agent's name is longer than 80 characters", 'agent')
    await store.confirmNames('Sam', 'x'.repeat(81))
    expect(store.state.form).toMatchObject({ agent: "The agent's name is longer than 80 characters.", user: null, whole: null })
  })

  it('says a taken name in a whole, plain sentence of its own, beside the field', async () => {
    const { store, world } = fake()
    world.naming = refusal(
      'name_taken',
      "The user's name is already the name of someone or something else in the memory: choose another name for the user.",
      'user',
    )
    await store.confirmNames('Sam', 'Theo')
    expect(store.state.form).toMatchObject({ user: W.names.takenOne, agent: null, whole: null })
    world.naming = refusal(
      'name_taken',
      "The agent's name is already the name of someone or something else in the memory: choose another name for the agent.",
      'agent',
    )
    await store.confirmNames('Sam', 'Theo')
    expect(store.state.form).toMatchObject({ agent: W.names.takenOne, user: null, whole: null })
  })

  it('says the user’s own name as “Your name”', async () => {
    const { store, world } = fake()
    world.naming = refusal('names_refused', "the user's name is empty", 'user')
    await store.confirmNames('', 'Theo')
    expect(store.state.form).toMatchObject({ user: 'Your name is empty.', agent: null, whole: null })
  })

  it('follows its field over the words of its message', async () => {
    const { store, world } = fake()
    world.naming = refusal('names_refused', "the user's name holds a control character", 'agent')
    await store.confirmNames('Sam', 'Theo')
    expect(store.state.form).toMatchObject({ agent: 'Your name holds a control character.', user: null })
  })

  it('is said under the form when it is about neither name', async () => {
    const { store, world } = fake()
    world.naming = refusal('name_taken', 'that name is held by another entity, 42')
    await store.confirmNames('Sam', 'Theo')
    expect(store.state.form).toMatchObject({ whole: W.names.taken, user: null, agent: null })
  })
})
