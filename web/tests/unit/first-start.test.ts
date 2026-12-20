// The first start: what the names are for and that they stay, word for
// word; each field empty, with a dim example in its place
// that is never sent; both required before Continue; Continue held while
// the names are saved, and a save that failed said; and the portrait in a
// round frame, its photo cropped to the square the frame shows; the frame
// itself is measured round in the browser, by e2e/top.mjs.

import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Names, Result } from '../../src/lib/api'
import { cropOf } from '../../src/lib/photo'
import { W } from '../../src/lib/words'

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

afterEach(() => {
  document.body.innerHTML = ''
})

async function form() {
  await import('../../src/app')
  const made = held.fake!
  made.store.state.phase = 'names'
  // The server's own label for the agent, before any name is confirmed:
  // it is never put in the field.
  made.store.state.names = { confirmed: false, agent: 'Theo', user: null, photo: null }
  made.store.state.form = { busy: false, user: null, agent: null, whole: null, missing: { agent: false, user: false } }
  const asked: Array<[string, string]> = []
  made.api.confirmNames = async (user, agent) => {
    asked.push([user, agent])
    return { ok: true, data: { confirmed: true, agent, user, photo: null } }
  }
  const { default: NamesForm } = await import('../../src/components/NamesForm.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(NamesForm)
  app.mount(root)
  await flush()
  return { root, app, made, asked }
}

const field = (root: Element, id: string) => root.querySelector(`#${id}`) as HTMLInputElement
// Types into a field, as a user does: the kit's Input hands what was typed
// to the form in the same task.
function type(input: HTMLInputElement, value: string) {
  input.value = value
  input.dispatchEvent(new Event('input'))
}
async function submit(root: Element) {
  root.querySelector('form')?.dispatchEvent(new Event('submit', { cancelable: true }))
  await flush()
}

describe('the first start', () => {
  it('says what the names are for, and that they stay, word for word', async () => {
    const { root, app } = await form()
    const seen = {
      title: root.querySelector('[data-testid=names-title]')?.textContent,
      intro: root.querySelector('#names-intro')?.textContent,
      labels: [...root.querySelectorAll('[data-testid=names-form] label')].map((label) => label.textContent),
      continue: root.querySelector('button[type=submit]')?.textContent?.trim(),
    }
    app.unmount()
    expect(seen).toEqual({
      title: 'Names',
      intro: 'Choose a name for your agent, and the name it should call you. Names can’t be changed later.',
      labels: ['Agent name', 'Your name'],
      continue: 'Continue',
    })
  })

  it('starts each field empty, with an example as its placeholder, and the portrait with no initial', async () => {
    const { root, app } = await form()
    const seen = ['name-agent', 'name-user'].map((id) => [field(root, id).value, field(root, id).placeholder, field(root, id).required])
    const initial = root.querySelector('[data-testid=portrait-initial]')?.textContent
    app.unmount()
    expect(seen).toEqual([
      ['', 'Rowan', true],
      ['', 'Ines', true],
    ])
    expect(initial).toBe('')
  })

  it('never sends a placeholder as a name: with a field left empty, it sends nothing and says so beside it', async () => {
    const { root, app, made, asked } = await form()
    await submit(root)
    const both = [made.store.state.form.agent, made.store.state.form.user, document.activeElement?.id]
    type(field(root, 'name-agent'), 'Lark')
    await submit(root)
    const one = [made.store.state.form.agent, made.store.state.form.user, document.activeElement?.id, root.querySelector('#name-user-error')?.textContent]
    type(field(root, 'name-user'), '   ')
    await submit(root)
    const blank = made.store.state.form.user
    app.unmount()
    expect(both).toEqual([W.names.agentMissing, W.names.userMissing, 'name-agent'])
    expect(one).toEqual([null, W.names.userMissing, 'name-user', 'Enter your name.'])
    expect(blank).toBe(W.names.userMissing)
    expect(asked).toEqual([])
    expect([W.names.agentMissing, W.names.userMissing]).toEqual(['Enter a name for your agent.', 'Enter your name.'])
  })

  it('gives an empty field\'s sentence no role where the focus moves to that field, an alert\'s where the focus is already there, and a refused name\'s an alert\'s with the focus left where it was, each named by its field\'s aria-describedby', async () => {
    const { root, app, made } = await form()
    await submit(root)
    const error = (id: string) => root.querySelector(`#${id}-error`)
    const empty = [error('name-agent')?.getAttribute('role'), field(root, 'name-agent').getAttribute('aria-describedby'), error('name-user')?.getAttribute('role'), document.activeElement?.id]
    // Her own name left empty, with the focus already in its field, as
    // when Go is pressed there.
    type(field(root, 'name-agent'), 'Lark')
    field(root, 'name-user').focus()
    await submit(root)
    const there = [error('name-user')?.getAttribute('role'), field(root, 'name-user').getAttribute('aria-describedby'), document.activeElement?.id]
    made.api.confirmNames = async () => ({ ok: false, kind: 'refused', status: 409, error: 'name_taken', message: 'The name is taken.', field: 'agent' })
    type(field(root, 'name-agent'), 'Lark')
    type(field(root, 'name-user'), 'Ana')
    const button = root.querySelector('button[type=submit]') as HTMLButtonElement
    button.focus()
    await submit(root)
    const refused = [error('name-agent')?.getAttribute('role'), error('name-agent')?.textContent, document.activeElement === button]
    app.unmount()
    expect(empty).toEqual([null, 'name-agent-error', null, 'name-agent'])
    expect(there).toEqual(['alert', 'name-user-error', 'name-user'])
    expect(refused).toEqual(['alert', W.names.takenOne, true])
  })

  it('sends what was typed, both names, once both are given', async () => {
    const { root, app, asked } = await form()
    type(field(root, 'name-agent'), 'Lark')
    type(field(root, 'name-user'), 'Ana')
    await submit(root)
    app.unmount()
    expect(asked).toEqual([['Ana', 'Lark']])
  })

  it('holds Continue, saying so, while the names are on their way, and says a save that failed in an alert of its own', async () => {
    const { root, app, made } = await form()
    let answer: (result: Result<Names>) => void = () => {}
    made.api.confirmNames = () => new Promise((resolve) => (answer = resolve))
    type(field(root, 'name-agent'), 'Lark')
    type(field(root, 'name-user'), 'Ana')
    await submit(root)
    const button = root.querySelector('button[type=submit]') as HTMLButtonElement
    const saving = [button.disabled, button.textContent?.trim()]
    answer({ ok: false, kind: 'refused', status: 503, error: 'memory_unavailable', message: 'The memory is unavailable.' })
    await flush()
    const failure = root.querySelector('[data-testid=names-failure]')
    const failed = [button.disabled, button.textContent?.trim(), failure?.getAttribute('role'), failure?.textContent]
    app.unmount()
    expect(saving).toEqual([true, 'Saving…'])
    expect(failed).toEqual([false, 'Continue', 'alert', 'Could not save the names. The memory is unavailable.'])
  })

  it('the initial follows the agent’s name as it is typed', async () => {
    const { root, app } = await form()
    type(field(root, 'name-agent'), 'lark')
    await flush()
    const initial = root.querySelector('[data-testid=portrait-initial]')?.textContent
    app.unmount()
    expect(initial).toBe('L')
  })
})

describe('the round frame', () => {
  it('crops a chosen photo to a square about its middle, the frame’s whole', () => {
    for (const [width, height] of [
      [4032, 3024],
      [3024, 4032],
      [90, 110],
      [1, 5000],
    ]) {
      const crop = cropOf(width, height)
      expect(crop.sw).toBe(crop.sh)
      expect(crop.width).toBe(crop.height)
    }
  })
})

describe('names confirmed on another device first', () => {
  it('go on with the names that stand, which the server keeps for good', async () => {
    const { fake } = await import('./fake')
    const made = fake()
    made.api.names = async () => ({ ok: true, data: { confirmed: false, agent: 'Theo', user: null, photo: null } })
    await made.store.start()
    expect(made.store.state.phase).toBe('names')
    // Another device confirmed first: the server refuses a change.
    made.world.naming = { ok: false, kind: 'refused', status: 409, error: 'names_confirmed', message: 'The names are confirmed, and cannot be changed.' }
    made.api.names = async () => ({ ok: true, data: { confirmed: true, agent: 'Lark', user: 'Ana', photo: null } })
    await made.store.confirmNames('Ines', 'Rowan')
    expect(made.store.state.phase).toBe('ready')
    expect(made.store.state.names).toMatchObject({ confirmed: true, agent: 'Lark', user: 'Ana' })
    expect(made.store.state.form.whole).toBeNull()
  })
})
