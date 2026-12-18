// The appearance, where the browser keeps nothing, and the line under a
// message held while the memory updates.

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { W } from '../../src/lib/words'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

const flush = async () => {
  for (let round = 0; round < 5; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
}

beforeEach(async () => {
  await import('../../src/app')
  held.fake!.world.models = {
    models: ['conversation', 'memory'].map((role) => ({ role, choices: [{ name: null, label: 'Default' }], chosen: null, default: null, last_used: null })),
  }
  document.documentElement.removeAttribute('data-theme')
})

afterEach(() => {
  vi.restoreAllMocks()
  document.body.innerHTML = ''
  document.documentElement.removeAttribute('data-theme')
})

async function settings() {
  const { default: SettingsPanel } = await import('../../src/components/SettingsPanel.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(SettingsPanel, { names: { confirmed: true, agent: 'Rowan', user: 'Ines' }, context: { tokens: 36000, window: 200000 } })
  app.mount(root)
  await flush()
  return { root, app }
}

const checked = (root: Element) => root.querySelector('[data-testid=appearance] [role=radio][aria-checked=true]')?.getAttribute('value') ?? null

describe('the appearance, where the browser keeps nothing', () => {
  it('Settings opened again says the look the page shows, when the storage is refused', async () => {
    vi.spyOn(window, 'localStorage', 'get').mockImplementation(() => {
      throw new DOMException('The page has no access to storage.', 'SecurityError')
    })
    const first = await settings()
    ;(first.root.querySelector('#appearance-dark') as HTMLButtonElement).click()
    await flush()
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark')
    first.app.unmount()
    const again = await settings()
    const said = checked(again.root)
    again.app.unmount()
    expect({ shown: document.documentElement.getAttribute('data-theme'), said }).toEqual({ shown: 'dark', said: 'dark' })
  })

  it('Settings opened again says the look the page shows, when the storage is full', async () => {
    localStorage.clear()
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('The quota has been exceeded.', 'QuotaExceededError')
    })
    const first = await settings()
    ;(first.root.querySelector('#appearance-dark') as HTMLButtonElement).click()
    await flush()
    first.app.unmount()
    const again = await settings()
    const said = checked(again.root)
    again.app.unmount()
    expect({ shown: document.documentElement.getAttribute('data-theme'), said }).toEqual({ shown: 'dark', said: 'dark' })
  })
})

describe('one long session, in the conversation', () => {
  // The conversation is one long session. A message refused while the memory
  // updates is said in the conversation, under the message.
  it('says nothing of a new session in the line under a message held while the memory updates', () => {
    expect(W.failure.wrapping_up).not.toMatch(/\bnew session\b|\bsession (ended|began|started)\b/i)
  })
})
