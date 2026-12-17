// Removing a connection whose name the settings file holds as a lone
// surrogate. GET /api/connections lists every entry of the file by its
// name as written, and JSON gives such a name back to the App, where
// encodeURIComponent cannot encode it for DELETE /api/connections/<name>.

import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createApi } from '../../src/lib/api'

vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  const made = fake()
  const servers = [{ name: 'mail\uD800', kind: 'url', command: null, arguments: null, scheme: 'https', host: 'mcp.example.com', env: [] }]
  // The real client, over a server that answers nothing: the name is
  // encoded before anything is sent.
  const real = createApi((async () => {
    throw new TypeError('no server')
  }) as typeof fetch)
  Object.assign(made.api, {
    connections: async () => ({ ok: true, data: { servers, connectors: { on: true, chosen: null, deployment: true }, found: null } }),
    removeConnection: real.removeConnection,
  })
  return { store: made.store, api: made.api }
})

const flush = async () => {
  for (let round = 0; round < 6; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
}

const text = (element: Element | null) => (element?.textContent ?? '').replace(/\s+/g, ' ').trim()

afterEach(() => {
  document.body.innerHTML = ''
})

describe('removing a connection whose name cannot be encoded', () => {
  it('ends the removal, and says it failed', async () => {
    const { default: ConnectionsGroup } = await import('../../src/components/ConnectionsGroup.vue')
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp(ConnectionsGroup, { noticed: 0 })
    app.mount(root)
    await flush()
    // The App shows the lone surrogate by its code point.
    expect(text(root.querySelector('[data-testid=connections-group] li'))).toContain('mailU+D800')
    ;(root.querySelector('#connection-0-remove') as HTMLButtonElement).click()
    await flush()
    ;(root.querySelector('#connection-0-confirm') as HTMLButtonElement).click()
    await flush()
    const said = text(root.querySelector('[data-testid=connections-group] [role=alert]'))
    const question = root.querySelector('[data-testid=connection-ask]')
    app.unmount()
    expect(said).not.toBe('')
    expect(question).toBeNull()
  })
})
