// "Pause between messages", in Settings' Agent section, directly under the
// agent's name: the switch shows what the server holds; a press moves it to
// the choice at once and holds it there until the server answers; the
// conversation reads the same value; and after a refusal or a lost answer
// it shows what the server holds, with the reason under it.

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Result } from '../../src/lib/api'
import { named } from './named'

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

// The server: what it holds, each choice it was sent, and how it answers
// the next, once the answer is let go.
let server = true
const sent: boolean[] = []
let answer: (on: boolean) => Result<{ paced_bubbles: boolean }> = (on) => ({ ok: true, data: { paced_bubbles: (server = on) } })
let letGo: () => void = () => {}

let root: HTMLElement
let unmount = () => {}
beforeEach(async () => {
  await import('../../src/app')
  const { api, store } = held.fake!
  server = true
  sent.length = 0
  answer = (on) => ({ ok: true, data: { paced_bubbles: (server = on) } })
  store.state.names = named({ paced_bubbles: true })
  api.names = async () => ({ ok: true, data: named({ paced_bubbles: server }) })
  api.pacedBubbles = async (on) => {
    sent.push(on)
    await new Promise<void>((resolve) => (letGo = resolve))
    return answer(on)
  }
  const { default: SettingsPanel } = await import('../../src/components/SettingsPanel.vue')
  root = document.createElement('div')
  document.body.append(root)
  const app = createApp(SettingsPanel, { names: store.state.names, context: null })
  app.mount(root)
  unmount = () => app.unmount()
  await flush()
})
afterEach(() => {
  unmount()
  document.body.innerHTML = ''
})

const control = () => root.querySelector('#paced-bubbles') as HTMLButtonElement
const shown = () => ({
  on: control().getAttribute('aria-checked') === 'true',
  state: control().querySelector('[data-slot=switch-state]')?.textContent?.trim(),
  busy: control().getAttribute('aria-busy') === 'true',
  says: root.querySelector('[data-testid=pause] [role=alert]')?.textContent?.trim() ?? null,
})
const ON = { on: true, state: 'On', busy: false, says: null }
const OFF = { on: false, state: 'Off', busy: false, says: null }

describe('Pause between messages', () => {
  it('stands directly under the agent’s name, with its line, on as the server says', () => {
    const under = root.querySelector('[data-testid=profile]')?.nextElementSibling
    expect(under?.contains(control())).toBe(true)
    expect(control().querySelector('[data-slot=switch-label]')?.textContent?.trim()).toBe('Pause between messages')
    expect(document.getElementById(control().getAttribute('aria-describedby') ?? '')?.textContent).toBe('Replies arrive one message at a time, as a person would send them.')
    expect(shown()).toEqual(ON)
  })

  it('moves to the choice at once, takes no other press until the server has answered, and the conversation reads the choice from then on', async () => {
    control().click()
    await flush()
    expect(shown()).toEqual({ ...OFF, busy: true })
    expect(held.fake!.store.state.names?.paced_bubbles).toBe(true)
    control().click()
    await flush()
    letGo()
    await flush()
    expect(sent).toEqual([false])
    expect(shown()).toEqual(OFF)
    expect(held.fake!.store.state.names?.paced_bubbles).toBe(false)
  })

  it('refused, goes back to what the server holds, and says why until it is pressed again', async () => {
    answer = () => ({ ok: false, kind: 'refused', status: 500, error: 'failed', message: '' })
    control().click()
    await flush()
    letGo()
    await flush()
    expect(shown()).toEqual({ ...ON, says: 'Could not change the settings.' })
    answer = (on) => ({ ok: true, data: { paced_bubbles: (server = on) } })
    control().click()
    await flush()
    expect(shown()).toEqual({ ...OFF, busy: true })
    letGo()
    await flush()
    expect(shown()).toEqual(OFF)
  })

  it('its answer lost, shows what the server took, and says that it read it again', async () => {
    answer = (on) => {
      server = on
      return { ok: false, kind: 'unreachable' }
    }
    control().click()
    await flush()
    letGo()
    await flush()
    expect(shown()).toEqual({ ...OFF, says: 'The server did not confirm the change. This shows the current settings.' })
  })

  it('follows a change made on another device', async () => {
    server = false
    await held.fake!.store.readNames()
    await flush()
    expect(shown()).toEqual(OFF)
  })
})
