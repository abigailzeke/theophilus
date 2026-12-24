// The App does the same whatever its words say: no behaviour is decided by
// comparing a sentence the user reads. Each case rewords a sentence, as the
// owner may, and checks that what the App does is unchanged.

import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { W } from '../../src/lib/words'
import { fake, request, settle } from './fake'
import { eye } from './forms'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

const flush = async () => {
  for (let round = 0; round < 6; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
}

// Sets a member of W for one case; afterEach puts every one back.
const reworded: Array<() => void> = []
function reword<T extends object>(group: T, member: keyof T & string, words: unknown): void {
  const members = group as Record<string, unknown>
  const was = members[member]
  members[member] = words
  reworded.push(() => (members[member] = was))
}

afterEach(() => {
  for (const undo of reworded.splice(0).reverse()) undo()
  document.body.innerHTML = ''
})

// A message whose stream raises the request r1, and settles it, as
// another device answered it, once release is called.
function raised(made: ReturnType<typeof fake>, answer: 'allow' | 'deny') {
  let release = () => {}
  made.world.steps.push(async (_message, _text, handlers) => {
    handlers.started?.()
    handlers.permission?.(request('r1'))
    await new Promise<void>((resolve) => (release = resolve))
    handlers.settled?.({ id: 'r1', answer, by: 'user', withdrawn: null })
    return { kind: 'reply', text: 'Done.', contextTokens: 1, contextWindow: 10 }
  })
  return () => release()
}

// This device answers r1 with Allow; the other device's answer is settled
// while it is on its way, and the server then refuses it as answered
// already.
async function answeredTwice(made: ReturnType<typeof fake>, other: 'allow' | 'deny') {
  const release = raised(made, other)
  made.store.send('Tidy up')
  await settle()
  made.api.answer = async () => {
    release()
    await settle()
    return { ok: false, kind: 'refused', status: 409, error: 'already_answered', message: '' }
  }
  await made.store.answer('r1', 'allow')
  await settle()
  return made.store.state.notes.map((note) => note.lead)
}

describe('a note of a request answered on two devices', () => {
  it('says it was answered already, though this device’s own answer is reworded', async () => {
    reword(W.settled, 'youAllowed', 'Allowed once')
    expect(await answeredTwice(fake(), 'allow')).toEqual([W.settled.answeredAlready])
  })

  it('keeps what the other device answered, though its words are reworded', async () => {
    reword(W.settled, 'elsewhereDenied', 'You denied it on another device')
    expect(await answeredTwice(fake(), 'deny')).toEqual(['You denied it on another device'])
  })
})

describe('the names form', () => {
  async function form() {
    await import('../../src/app')
    const made = held.fake!
    made.store.state.phase = 'names'
    made.store.state.names = { confirmed: false, agent: 'Theo', user: null, photo: null }
    const { default: NamesForm } = await import('../../src/components/NamesForm.vue')
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp(NamesForm)
    app.mount(root)
    await flush()
    return { root, app, made }
  }

  it('keeps the server’s refusal beside the field as the user types, though the empty field’s words read the same', async () => {
    reword(W.names, 'userMissing', 'Your name is empty.')
    const { root, app, made } = await form()
    made.world.naming = { ok: false, kind: 'refused', status: 400, error: 'names_refused', message: "the user's name is empty", field: 'user' }
    await made.store.confirmNames(' ', 'Lark')
    const before = made.store.state.form.user
    const input = root.querySelector('#name-user') as HTMLInputElement
    input.value = 'A'
    input.dispatchEvent(new Event('input'))
    await flush()
    const after = made.store.state.form.user
    app.unmount()
    expect(before).toBe('Your name is empty.')
    expect(after).toBe('Your name is empty.')
  })
})

describe('the memory’s line', () => {
  it('leaves the top out of amber under half of the context, though the line before the first update reads as the one of an update due', async () => {
    reword(W.top, 'notYet', W.top.due)
    await import('../../src/app')
    const made = held.fake!
    made.store.state.phase = 'ready'
    made.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }
    made.store.state.server = [{ id: 'm1', sender: 'user', text: 'Plan Saturday.', time: '2026-12-13T08:00:00+08:00' }]
    made.store.state.context = { tokens: 18000, window: 100000 }
    made.store.state.memory = { latest: null, updatedAt: null, hour: 4, next: null }
    const { default: ConversationTop } = await import('../../src/components/ConversationTop.vue')
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp(ConversationTop)
    app.mount(root)
    await flush()
    const seen = {
      line: eye(root.querySelector('[data-testid=memory-last]')),
      half: root.querySelector('[data-testid=conversation-top][data-state=half]') !== null,
      amber: root.querySelector('#update-now')?.classList.contains('before:bg-warning-fill'),
    }
    app.unmount()
    expect(seen).toEqual({ line: W.top.due.short, half: false, amber: false })
  })
})
