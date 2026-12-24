// The setting that allows every shell command: while it saves, its switch is
// not disabled, which would move the keyboard's focus off it; it says to a
// screen reader that it is busy and unavailable, ignores a second press, and
// keeps the focus.

import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { named } from './named'

const held = vi.hoisted(() => ({ on: false, sent: [] as boolean[], release: (() => undefined) as () => void }))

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
      grants: async () => ({ ok: true, data: { grants: [], every_shell_command: held.on } }),
      everyShellCommand: (on: boolean) => {
        held.sent.push(on)
        return new Promise((resolve) => {
          held.release = () => {
            held.on = on
            resolve({ ok: true, data: { every_shell_command: on } })
          }
        })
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

afterEach(() => {
  document.body.innerHTML = ''
})

describe('the switch that allows every shell command, while it saves', () => {
  it('keeps the focus, says it is busy, and takes one press', async () => {
    const { default: SettingsPanel } = await import('../../src/components/SettingsPanel.vue')
    const root = document.createElement('div')
    document.body.append(root)
    createApp(SettingsPanel, { names: named({ agent: 'Agent', user: 'User' }) }).mount(root)
    await flush()
    const toggle = root.querySelector('[data-testid=every-shell-command]') as HTMLButtonElement
    expect(toggle.getAttribute('aria-disabled')).toBeNull()
    toggle.focus()
    toggle.click()
    await flush()
    expect(toggle.disabled).toBe(false)
    expect(toggle.getAttribute('aria-disabled')).toBe('true')
    expect(toggle.getAttribute('aria-busy')).toBe('true')
    expect(document.activeElement).toBe(toggle)
    toggle.click()
    await flush()
    expect(held.sent).toEqual([true])
    held.release()
    await flush()
    expect(toggle.getAttribute('aria-checked')).toBe('true')
    expect(toggle.getAttribute('aria-disabled')).toBeNull()
    expect(toggle.getAttribute('aria-busy')).toBeNull()
    expect(document.activeElement).toBe(toggle)
  })
})
