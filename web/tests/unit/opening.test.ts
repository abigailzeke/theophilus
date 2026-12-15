import { describe, expect, it } from 'vitest'
import { W } from '../../src/lib/words'
import { fake } from './fake'

describe('a refusal when the App opens', () => {
  it('says that this address is not one Theophilus answers to, for a 421', async () => {
    const { store, api } = fake()
    api.names = async () => ({ ok: false, kind: 'refused', status: 421, error: 'host_refused', message: 'This server does not answer to that host name.' })
    await store.start()
    expect(store.state.phase).toBe('refused')
    expect(store.state.refusedSentence).toBe(W.openHost)
  })

  it('has its own sentence for any other refusal, apart from the server not answering', async () => {
    const { store, api } = fake()
    api.names = async () => ({ ok: false, kind: 'refused', status: 500, error: 'failed', message: 'Something went wrong.' })
    await store.start()
    expect(store.state).toMatchObject({ phase: 'refused', refusedSentence: W.openRefused })
    api.names = async () => ({ ok: false, kind: 'unreachable' })
    await store.start()
    expect(store.state.phase).toBe('unreachable')
  })
})
