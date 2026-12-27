// Settings in four sections, Agent, Session, You and Log, each with its
// heading and its line, all closed as Settings opens, and each opened and
// closed by itself; back from the log, with the Log open; "New session"
// nowhere in Settings, and the account's usage wherever the provider
// reports one, empty while there is no reading, and named by Session's
// line; the choice of appearance in You; and Models' three roles, word for
// word.

import { createApp, h, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { APPEARANCE_KEY } from '../../src/lib/appearance'
import { W } from '../../src/lib/words'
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

const CHOICES = [
  { name: null, label: 'Default' },
  { name: 'opus', label: 'Opus' },
]

beforeEach(async () => {
  await import('../../src/app')
  held.fake!.world.models = {
    models: ['conversation', 'memory', 'subagents'].map((role) => ({ role, choices: CHOICES, chosen: null, default: null, last_used: null })),
  }
  localStorage.clear()
  document.documentElement.removeAttribute('data-theme')
})

afterEach(() => {
  vi.restoreAllMocks()
  document.body.innerHTML = ''
  localStorage.clear()
  document.documentElement.removeAttribute('data-theme')
})

async function settings(names = named(), context: { tokens: number | null; window: number | null } | null = { tokens: 36000, window: 200000 }) {
  const { default: SettingsPanel } = await import('../../src/components/SettingsPanel.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const opened: number[] = []
  const app = createApp(SettingsPanel, { names, context, onOpenLog: () => opened.push(1) })
  app.mount(root)
  await flush()
  return { root, app, opened }
}

const text = (element: Element | null | undefined) => element?.textContent?.replace(/\s+/g, ' ').trim() ?? null

describe('Settings, in four sections', () => {
  it('has Agent, Session, You and Log, in this order, each with its heading and its line', async () => {
    const { root, app } = await settings()
    const sections = [...root.querySelectorAll('[data-testid=settings-sections] > section')].map((section) => ({
      id: section.id,
      heading: text(section.querySelector('h2')),
      says: text(section.querySelector('[data-slot=collapsible-section-says]')),
      labelledBy: section.getAttribute('aria-labelledby') === section.querySelector('h2 > button')?.id,
    }))
    app.unmount()
    expect(sections).toEqual([
      { id: 'settings-section-agent', heading: 'Agent', says: 'Who the agent is, how it replies, its models and its connections.', labelledBy: true },
      { id: 'settings-section-session', heading: 'Session', says: 'How full this session’s context is.', labelledBy: true },
      { id: 'settings-section-you', heading: 'You', says: 'Your name, how the App looks, and what the agent may do without asking.', labelledBy: true },
      { id: 'settings-section-log', heading: 'Log', says: 'Everything Rowan and Theophilus did, kept for 30 days.', labelledBy: true },
    ])
  })

  it('puts the portrait, the agent name and Models in Agent, and nothing that changes the photo; the context in Session; your name, Appearance and the permissions in You; the log in Log', async () => {
    const { root, app, opened } = await settings()
    const of = (key: string) => root.querySelector(`#settings-section-${key}`)!
    const agent = of('agent')
    const session = of('session')
    const you = of('you')
    const log = of('log')
    const seen = {
      agent: {
        portrait: agent.querySelector('[data-testid=agent-portrait]') !== null,
        name: text(agent.querySelector('[data-testid=profile-name]')),
        label: text(agent.querySelector('[data-testid=profile-label]')),
        photo: root.querySelector('[data-testid=photo-control], input[type=file]') !== null || [...root.querySelectorAll('button')].some((button) => /photo/i.test(button.textContent ?? '')),
        models: text(agent.querySelector('#settings-models')),
        roles: [...agent.querySelectorAll('[data-testid=model-row] label')].map(text),
      },
      session: {
        label: text(session.querySelector('[data-testid=context-bar] [data-testid=meter-bar-label]')),
        percent: text(session.querySelector('[data-testid=context-bar] [data-testid=meter-bar-says]')),
        under: text(session.querySelector('[data-testid=settings-context] [data-testid=settings-says]')),
      },
      you: {
        user: [text(you.querySelector('[data-testid=settings-user] dt')), text(you.querySelector('[data-testid=settings-user] dd'))],
        appearance: text(you.querySelector('#appearance-label')),
        permissions: text(you.querySelector('#settings-permissions')),
        grants: text(you.querySelector('[data-testid=settings-subheading]')),
        shell: text(you.querySelector('[data-testid=every-shell-command] [data-slot=switch-label]')),
        warning: text(you.querySelector('#shell-warning')),
      },
      bdi: [agent.querySelector('[data-testid=profile-name] bdi'), log.querySelector('[data-slot=collapsible-section-says] bdi'), you.querySelector('[data-testid=settings-user] bdi')].map(text),
    }
    ;(log.querySelector('#open-log') as HTMLButtonElement).click()
    app.unmount()
    expect(seen).toEqual({
      agent: { portrait: true, name: 'Rowan', label: 'Agent name', photo: false, models: 'Models', roles: ['Conversation', 'Memory updates', 'Subagents'] },
      session: { label: 'Context usage', percent: '18%', under: 'Updating memory resets the context.' },
      you: {
        user: ['Your name', 'Ines'],
        appearance: 'Appearance',
        permissions: 'Permissions',
        grants: 'Saved permissions',
        shell: 'Allow all shell commands',
        warning: `${W.settings.risk} ${W.settings.checks}`,
      },
      bdi: ['Rowan', 'Rowan', 'Ines'],
    })
    expect(opened).toEqual([1])
  })

  it('says the Log’s line without a name when there is none', async () => {
    const { root, app } = await settings(named({ confirmed: false, agent: '', user: '' }))
    const says = text(root.querySelector('#settings-section-log [data-slot=collapsible-section-says]'))
    app.unmount()
    expect(says).toBe('Everything the agent and Theophilus did, kept for 30 days.')
  })

  it('holds no New session and no question before it, and the account’s usage wherever the provider reports one, as the week’s bar in Session, empty while there is no reading', async () => {
    // Settings takes nothing given in its place, as New session once was;
    // nor does it hold "Update now", which took New session's place at the
    // top of the conversation, or the question it asks.
    const { default: SettingsPanel } = await import('../../src/components/SettingsPanel.vue')
    const shown = async () => {
      const root = document.createElement('div')
      document.body.append(root)
      const app = createApp({
        render: () =>
          h(SettingsPanel, { names: named(), context: { tokens: 36000, window: 200000 } }, { default: () => h('button', { id: 'update-now' }, W.top.updateNow) }),
      })
      app.mount(root)
      await flush()
      const all = text(root) ?? ''
      const week = root.querySelector('#settings-section-session [data-testid=usage-bar]')
      const found = {
        control: root.querySelector('#update-now, #update-question'),
        words: ['New session', W.top.updateNow, W.update.heading, W.update.says('Rowan').join('Rowan')].filter((words) => all.includes(words)),
        // An account usage: its heading, its bars and when each resets.
        // The shell warning's "your account" is no usage.
        usage: all.match(/[Ww]eekly|5-hour|[Ff]ive-hour|Fable usage|Your account|Resets/g),
        says: text(root.querySelector('#settings-section-session [data-slot=collapsible-section-says]')),
        week: week && [text(week.querySelector('[data-testid=meter-bar-label]')), text(week.querySelector('[data-testid=meter-bar-says]')), week.querySelector('[role=meter]')?.getAttribute('aria-valuenow'), week.querySelector('[data-testid=meter-bar-fill]')?.getAttribute('width')],
      }
      app.unmount()
      return found
    }
    const { state } = held.fake!.store
    Object.assign(state, { reportsUsage: false, usage: null })
    const none = await shown()
    state.reportsUsage = true
    const notYet = await shown()
    state.usage = { window: 604800, used: 0.24, resetsAt: new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString() }
    const reported = await shown()
    state.usage = { window: 604800, used: 0.24, resetsAt: new Date(Date.now() - 1000).toISOString() }
    const past = await shown()
    Object.assign(state, { reportsUsage: false, usage: null })
    const says = 'How full this session’s context is, and your weekly usage.'
    expect(none).toEqual({ control: null, words: [], usage: null, says: 'How full this session’s context is.', week: null })
    expect(notYet).toEqual({ control: null, words: [], usage: ['weekly', 'Weekly'], says, week: ['Weekly usage', 'No reading yet', undefined, undefined] })
    expect(reported).toEqual({ control: null, words: [], usage: ['weekly', 'Weekly'], says, week: ['Weekly usage', '24%', '24', '24'] })
    expect(past).toEqual(notYet)
  })

  it('draws the context bar empty, with no percentage, before any reply', async () => {
    const { root, app } = await settings(undefined, null)
    const seen = { meter: root.querySelector('#settings-section-session [role=meter]'), heard: !root.querySelector('#settings-section-session [data-testid=context-bar] [data-testid=meter-bar-says]')?.hasAttribute('aria-hidden') }
    app.unmount()
    expect(seen).toEqual({ meter: null, heard: true })
  })

  it('marks the context bar to warn from half, by its rounded percentage: not at 49, and at 49.5, 50 and 51', async () => {
    const warns: Array<[string | null, boolean]> = []
    for (const tokens of [98000, 99000, 100000, 102000]) {
      const { root, app } = await settings(undefined, { tokens, window: 200000 })
      const bar = root.querySelector('[data-testid=context-bar]')
      warns.push([text(bar?.querySelector('[data-testid=meter-bar-says]')), bar?.hasAttribute('data-warn') ?? false])
      app.unmount()
    }
    expect(warns).toEqual([
      ['49%', false],
      ['50%', true],
      ['50%', true],
      ['51%', true],
    ])
  })
})

describe('the sections, opened and closed', () => {
  // Which are open, by their buttons; and what a closed one holds is out of
  // sight, and out of the keyboard's reach.
  const opened = (root: Element) =>
    [...root.querySelectorAll('[data-testid=settings-section]')]
      .filter((section) => section.querySelector('h2 > button')?.getAttribute('aria-expanded') === 'true')
      .map((section) => section.id.replace('settings-section-', ''))
  const hidden = (root: Element) =>
    [...root.querySelectorAll('[data-testid=settings-section]')]
      .filter((section) => section.querySelector('[data-slot=collapsible-content]')?.hasAttribute('hidden'))
      .map((section) => section.id.replace('settings-section-', ''))
  const press = async (root: Element, key: string) => {
    ;(root.querySelector(`#settings-${key}`) as HTMLButtonElement).click()
    await flush()
  }

  it('are all closed as Settings opens; one is opened without closing another, and closed by a second press; and Settings opened again remembers none', async () => {
    const { root, app } = await settings()
    const seen = [[opened(root), hidden(root)]]
    for (const key of ['agent', 'you', 'agent']) {
      await press(root, key)
      seen.push([opened(root), hidden(root)])
    }
    app.unmount()
    const again = await settings()
    seen.push([opened(again.root), hidden(again.root)])
    again.app.unmount()
    const all = ['agent', 'session', 'you', 'log']
    expect(seen).toEqual([
      [[], all],
      [['agent'], ['session', 'you', 'log']],
      [['agent', 'you'], ['session', 'log']],
      [['you'], ['agent', 'session', 'log']],
      [[], all],
    ])
  })

  it('back from the log, are closed but for the Log, with the focus on View log', async () => {
    const { default: SettingsPanel } = await import('../../src/components/SettingsPanel.vue')
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp(SettingsPanel, { names: named(), context: null, backFromLog: true })
    app.mount(root)
    await flush()
    const seen = { opened: opened(root), focus: document.activeElement?.id }
    app.unmount()
    expect(seen).toEqual({ opened: ['log'], focus: 'open-log' })
  })

  it('keep what was typed in one that is closed and opened again', async () => {
    const { root, app } = await settings()
    await press(root, 'agent')
    const field = root.querySelector('#connection-new-name') as HTMLInputElement
    field.value = 'recipes'
    field.dispatchEvent(new Event('input'))
    await press(root, 'agent')
    await press(root, 'agent')
    const kept = (root.querySelector('#connection-new-name') as HTMLInputElement).value
    app.unmount()
    expect(kept).toBe('recipes')
  })
})

describe('Appearance, in You', () => {
  // Each choice: its value, whether it is checked, and its words.
  const choices = (root: Element) =>
    [...root.querySelectorAll('[data-testid=appearance] [role=radio]')].map((radio) => [radio.getAttribute('value'), radio.getAttribute('aria-checked') === 'true', text(radio)])
  const checked = (root: Element) => root.querySelector('[data-testid=appearance] [role=radio][aria-checked=true]')?.getAttribute('value')

  it('offers System, Light and Dark as one group of radio buttons, System chosen when nothing is kept', async () => {
    const { root, app } = await settings()
    const group = root.querySelector('[data-testid=appearance]')
    const seen = { role: group?.getAttribute('role'), named: group?.getAttribute('aria-labelledby'), choices: choices(root), inputs: root.querySelectorAll('[data-testid=appearance] input').length }
    app.unmount()
    expect(seen).toEqual({
      role: 'radiogroup',
      named: 'appearance-label',
      choices: [
        ['system', true, 'System'],
        ['light', false, 'Light'],
        ['dark', false, 'Dark'],
      ],
      inputs: 0,
    })
  })

  it('shows the look the page has, as the script before the first paint applied it, and never what the storage holds', async () => {
    document.documentElement.setAttribute('data-theme', 'dark')
    localStorage.setItem(APPEARANCE_KEY, 'light')
    const { root, app } = await settings()
    const seen = choices(root).map(([value, on]) => [value, on])
    const chosen = checked(root)
    const line = root.querySelector('#appearance-unkept')
    app.unmount()
    expect(seen).toEqual([
      ['system', false],
      ['light', false],
      ['dark', true],
    ])
    expect(chosen).toBe('dark')
    expect(line).toBeNull()
  })

  it('says under Appearance that a choice the browser would not keep lasts until the page is closed, and only until a choice is kept', async () => {
    const refused = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('The quota has been exceeded.', 'QuotaExceededError')
    })
    const first = await settings()
    ;(first.root.querySelector('#appearance-dark') as HTMLButtonElement).click()
    await flush()
    const said = text(first.root.querySelector('#appearance-unkept'))
    const role = first.root.querySelector('#appearance-unkept')?.getAttribute('role')
    const described = first.root.querySelector('#appearance-dark')?.getAttribute('aria-describedby')
    first.app.unmount()
    // Settings opened again: the page is dark, and the choice still unkept.
    const again = await settings()
    const still = [text(again.root.querySelector('#appearance-unkept')), checked(again.root)]
    // The storage keeps a choice again: the line goes.
    refused.mockRestore()
    ;(again.root.querySelector('#appearance-light') as HTMLButtonElement).click()
    await flush()
    const after = [again.root.querySelector('#appearance-unkept'), localStorage.getItem(APPEARANCE_KEY)]
    again.app.unmount()
    expect([said, role, described]).toEqual(['This device could not keep the choice. It lasts until this page is closed.', 'status', 'appearance-unkept'])
    expect(still).toEqual(['This device could not keep the choice. It lasts until this page is closed.', 'dark'])
    expect(after).toEqual([null, 'light'])
  })

  it('counts System as kept by a storage that is refused, which holds no choice', async () => {
    vi.spyOn(window, 'localStorage', 'get').mockImplementation(() => {
      throw new DOMException('The page has no access to storage.', 'SecurityError')
    })
    const { root, app } = await settings()
    ;(root.querySelector('#appearance-dark') as HTMLButtonElement).click()
    await flush()
    const dark = root.querySelector('#appearance-unkept') !== null
    ;(root.querySelector('#appearance-system') as HTMLButtonElement).click()
    await flush()
    const system = root.querySelector('#appearance-unkept') !== null
    app.unmount()
    expect([dark, system, document.documentElement.hasAttribute('data-theme')]).toEqual([true, false, false])
  })

  it('applies a choice at once and keeps it on this device; System forgets it', async () => {
    const { root, app } = await settings()
    const pick = async (value: string) => {
      ;(root.querySelector(`#appearance-${value}`) as HTMLButtonElement).click()
      await flush()
      return [document.documentElement.getAttribute('data-theme'), localStorage.getItem(APPEARANCE_KEY), checked(root)]
    }
    const dark = await pick('dark')
    const light = await pick('light')
    const system = await pick('system')
    app.unmount()
    expect(dark).toEqual(['dark', 'dark', 'dark'])
    expect(light).toEqual(['light', 'light', 'light'])
    expect(system).toEqual([null, null, 'system'])
  })

  it('follows a choice made in another tab of the App', async () => {
    const { root, app } = await settings()
    localStorage.setItem(APPEARANCE_KEY, 'light')
    window.dispatchEvent(new StorageEvent('storage', { key: APPEARANCE_KEY, newValue: 'light' }))
    await flush()
    const seen = [document.documentElement.getAttribute('data-theme'), checked(root)]
    app.unmount()
    expect(seen).toEqual(['light', 'light'])
  })
})

describe('Models, in Agent', () => {
  it('names the three roles "Conversation", "Memory updates" and "Subagents", with their lines', async () => {
    const { root, app } = await settings()
    const rows = [...root.querySelectorAll('[data-testid=model-row]')].map((row) => [text(row.querySelector('label')), text(row.querySelector('[data-testid=settings-says]'))])
    const under = text(root.querySelector('[data-testid=models-takes-effect]'))
    app.unmount()
    expect(rows).toEqual([
      ['Conversation', 'The agent’s replies.'],
      ['Memory updates', 'The model that updates memory. A more capable model writes more accurate memories.'],
      ['Subagents', 'Agents that the agent starts for parts of its work.'],
    ])
    expect(under).toBe('Takes effect from the next reply or memory update.')
  })
})
