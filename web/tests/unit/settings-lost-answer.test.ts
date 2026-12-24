// Settings: the switch after a change whose answer
// never came. The server may have turned the setting on before the
// connection broke, so the App has to ask again before it shows a state.

import { createApp, nextTick } from 'vue'
import { describe, expect, it, vi } from 'vitest'
import { named } from './named'

const calls = { grants: 0, switched: 0 }
let held = false

// The server's other routes answer as a fresh install's do.
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  const made = fake()
  return {
    // Settings reads the week's usage from the store: none, as a fresh
    // install has.
    store: made.store,
    api: {
      ...made.api,
      grants: async () => {
        calls.grants += 1
        return { ok: true, data: { grants: [], every_shell_command: held } }
      },
      everyShellCommand: async (on: boolean) => {
        calls.switched += 1
        // The server takes the change, and its answer is lost on the way.
        held = on
        return { ok: false, kind: 'unreachable' }
      },
      removeGrant: async () => ({ ok: false, kind: 'unreachable' }),
    },
  }
})

const flush = async () => {
  for (let round = 0; round < 5; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
}

describe('the switch for every shell command', () => {
  it('never shows Off while the server holds On, after a change whose answer was lost', async () => {
    const { default: SettingsPanel } = await import('../../src/components/SettingsPanel.vue')
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp(SettingsPanel, { names: named({ agent: 'Agent', user: 'User' }) })
    app.mount(root)
    await flush()
    const button = root.querySelector('[data-testid=every-shell-command]') as HTMLButtonElement
    expect(button.getAttribute('aria-checked')).toBe('false')
    button.click()
    await flush()
    expect(calls.switched).toBe(1)
    expect(held).toBe(true)
    const shown = (root.querySelector('[data-testid=every-shell-command]') as HTMLButtonElement).getAttribute('aria-checked')
    app.unmount()
    expect(shown).toBe('true')
  })
})
