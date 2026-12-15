import { describe, expect, it } from 'vitest'
import { W } from '../../src/lib/words'
import { fake, request, settle } from './fake'

const GRANTS = [
  { tool: 'Bash', family: 'git' },
  { tool: 'Bash', family: 'npm' },
]

// A message whose stream raises a request, waits for the test, and then
// settles it as the test says.
function streaming(world: ReturnType<typeof fake>['world'], id: string, settledBy: () => Promise<{ answer: string | null; by: string | null; withdrawn: string | null }>) {
  world.steps.push(async (_message, _text, handlers) => {
    handlers.started?.()
    handlers.permission?.(request(id, GRANTS))
    const settled = await settledBy()
    handlers.settled?.({ id, ...settled } as never)
    return { kind: 'reply', text: 'Done.', contextTokens: 1, contextWindow: 10 }
  })
}

describe('the permission requests', () => {
  it('shows a request from the stream, and a line once it is settled by another device', async () => {
    const { store, world } = fake()
    let release = () => {}
    streaming(world, 'r1', () => new Promise((resolve) => (release = () => resolve({ answer: 'always', by: 'user', withdrawn: null }))))
    store.send('Tidy up')
    await settle()
    expect(store.state.requests.map((shown) => shown.request.id)).toEqual(['r1'])
    release()
    await settle()
    expect(store.state.requests).toEqual([])
    expect(store.state.notes[0]).toMatchObject({ lead: W.settled.elsewhereAlways, saved: GRANTS, thing: 'git add . && npm test' })
  })

  it('says a request answered here as the user’s own answer', async () => {
    const { store, world, answered } = fake()
    let release = () => {}
    streaming(world, 'r1', () => new Promise((resolve) => (release = () => resolve({ answer: 'allow', by: 'user', withdrawn: null }))))
    store.send('Tidy up')
    await settle()
    await store.answer('r1', 'allow')
    release()
    await settle()
    expect(answered).toEqual([{ id: 'r1', answer: 'allow' }])
    expect(store.state.notes.map((note) => note.lead)).toEqual([W.settled.youAllowed])
  })

  it('says a request withdrawn by time as a refusal that was not the user’s', async () => {
    const { store, world } = fake()
    streaming(world, 'r1', async () => ({ answer: null, by: null, withdrawn: 'timed_out' }))
    store.send('Tidy up')
    await settle()
    expect(store.state.requests).toEqual([])
    expect(store.state.notes[0]).toMatchObject({ lead: W.settled.refused(W.settled.timed_out), refused: true })
  })

  it('says a request allowed by a saved grant', async () => {
    const { store, world } = fake()
    streaming(world, 'r1', async () => ({ answer: 'allow', by: 'grant', withdrawn: null }))
    store.send('One')
    await settle()
    expect(store.state.notes.map((note) => note.lead)).toEqual([W.settled.byGrant])
  })

  it('keeps a request whose Always allow was refused as not offered, and offers it no more', async () => {
    const { store, world } = fake()
    world.permissions = [request('r1', GRANTS)]
    await store.readPermissions()
    world.answers.push({ ok: false, kind: 'refused', status: 409, error: 'not_offered', message: '' })
    await store.answer('r1', 'always')
    expect(store.state.requests[0]).toMatchObject({ offered: false, sentence: W.request.not_offered })
  })

  for (const [error, status, lead] of [
    ['already_answered', 409, W.settled.answeredAlready],
    ['withdrawn', 410, W.settled.withdrawnBefore],
    ['unknown_request', 404, W.settled.unknown],
  ] as const) {
    it(`takes a request off the screen when its answer is refused as ${error}`, async () => {
      const { store, world } = fake()
      world.permissions = [request('r1', GRANTS)]
      await store.readPermissions()
      world.answers.push({ ok: false, kind: 'refused', status, error, message: '' })
      await store.answer('r1', 'allow')
      expect(store.state.requests).toEqual([])
      expect(store.state.notes.map((note) => note.lead)).toEqual([lead])
    })
  }

  it('learns of a request by asking, and drops one that has gone from the list', async () => {
    const { store, world } = fake()
    world.permissions = [request('r1'), request('r2')]
    await store.readPermissions()
    expect(store.state.requests.map((shown) => shown.request.id)).toEqual(['r1', 'r2'])
    expect(store.state.requests[0].offered).toBe(false)
    world.permissions = [request('r2')]
    await store.readPermissions()
    expect(store.state.requests.map((shown) => shown.request.id)).toEqual(['r2'])
    expect(store.state.notes.map((note) => note.lead)).toEqual([W.settled.gone])
  })

  it('never brings back a request this device answered, on a late listing', async () => {
    const { store, world } = fake()
    world.permissions = [request('r1')]
    await store.readPermissions()
    await store.answer('r1', 'deny')
    await store.readPermissions()
    expect(store.state.requests).toEqual([])
  })
})
