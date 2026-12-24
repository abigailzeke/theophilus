// Settings after a removal whose answer was lost: it shows what the server
// holds, which it reads again.

import { createApp, nextTick } from 'vue'
import { describe, expect, it, vi } from 'vitest'
import { named } from './named'

const held = [
  { id: 'g1', tool: 'Bash', family: 'git' },
  { id: 'g2', tool: 'WebFetch', host: 'example.com' },
]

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
      grants: async () => ({ ok: true, data: { grants: [...held], every_shell_command: false } }),
      everyShellCommand: async () => ({ ok: false, kind: 'unreachable' }),
      removeGrant: async (id: string) => {
        // The server removes it, and its answer is lost on the way.
        held.splice(
          held.findIndex((grant) => grant.id === id),
          1,
        )
        return { ok: false, kind: 'unreachable' }
      },
    },
  }
})

const flush = async () => {
  for (let round = 0; round < 5; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
}

describe('Settings, after a removal whose answer was lost', () => {
  it('shows the grants the server holds, and says why', async () => {
    const { default: SettingsPanel } = await import('../../src/components/SettingsPanel.vue')
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp(SettingsPanel, { names: named({ agent: 'Agent', user: 'User' }) })
    app.mount(root)
    await flush()
    expect(root.querySelectorAll('[data-testid=grant]').length).toBe(2)
    ;(root.querySelector('[data-testid=grant] button') as HTMLButtonElement).click()
    await flush()
    const shown = [...root.querySelectorAll('[data-testid=grant-words]')].map((words) => words.textContent)
    const said = root.querySelector('[data-testid=settings-permissions] [role=alert]')?.textContent
    app.unmount()
    expect(shown).toEqual(['Fetching any page from example.com.'])
    expect(said).toBe('The server did not confirm the change. This shows the current settings.')
  })
})
