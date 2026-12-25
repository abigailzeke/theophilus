// Settings, while it is shown, reads the grants again when a change of the
// settings is noticed, made on whatever device.

import { createApp, h, nextTick, ref } from 'vue'
import { describe, expect, it, vi } from 'vitest'
import { named } from './named'

const held = [{ id: 'g1', tool: 'Bash', family: 'git' }]
let reads = 0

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
        reads += 1
        return { ok: true, data: { grants: [...held], every_shell_command: false } }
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

describe('Settings, as the settings change on another device', () => {
  it('reads the grants again at each change noticed, and shows them', async () => {
    const { default: SettingsPanel } = await import('../../src/components/SettingsPanel.vue')
    const noticed = ref(0)
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp({ render: () => h(SettingsPanel, { names: named({ agent: 'Agent', user: 'User' }), noticed: noticed.value }) })
    app.mount(root)
    await flush()
    expect(reads).toBe(1)
    expect(root.querySelectorAll('[data-testid=grant]').length).toBe(1)
    held.push({ id: 'g2', tool: 'WebFetch', host: 'example.com' } as never)
    noticed.value += 1
    await flush()
    expect(reads).toBe(2)
    const shown = root.querySelectorAll('[data-testid=grant]').length
    app.unmount()
    expect(shown).toBe(2)
  })
})
