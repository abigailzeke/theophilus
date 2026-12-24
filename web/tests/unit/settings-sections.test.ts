// Settings in four sections, Agent, Session, You and Log, each
// with its heading and its line; the index that moves to each; "New
// session" nowhere in Settings, and the account's usage wherever the
// provider reports one, empty while there is no reading; the choice of
// appearance in You; and Models' two roles, word for word.

import { createApp, h, nextTick, ref } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { APPEARANCE_KEY } from '../../src/lib/appearance'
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

// jsdom lays nothing out: each section is given a place of its own in
// what Settings scrolls in, which follows that element's scroll, so that a
// move to a section can be read from where the element has scrolled to.
const PLACES: Record<string, number> = { agent: 0, session: 400, you: 800, log: 1200 }
function laidOut(scroller: HTMLElement) {
  scroller.style.overflowY = 'auto'
  for (const [key, place] of Object.entries(PLACES)) {
    const section = scroller.querySelector(`#settings-section-${key}`) as HTMLElement
    section.getBoundingClientRect = () => {
      const top = place - scroller.scrollTop
      return { top, bottom: top + 400, left: 0, right: 0, width: 0, height: 400, x: 0, y: top, toJSON: () => ({}) } as DOMRect
    }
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

async function settings(names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }, context: { tokens: number | null; window: number | null } | null = { tokens: 36000, window: 200000 }) {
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
      says: text(section.querySelector('[data-testid=settings-section-says]')),
      labelledBy: section.getAttribute('aria-labelledby') === section.querySelector('h2')?.id,
    }))
    app.unmount()
    expect(sections).toEqual([
      { id: 'settings-section-agent', heading: 'Agent', says: 'Who the agent is, and the models it runs on.', labelledBy: true },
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
      bdi: [agent.querySelector('[data-testid=profile-name] bdi'), log.querySelector('[data-testid=settings-section-says] bdi'), you.querySelector('[data-testid=settings-user] bdi')].map(text),
    }
    ;(log.querySelector('#open-log') as HTMLButtonElement).click()
    app.unmount()
    expect(seen).toEqual({
      agent: { portrait: true, name: 'Rowan', label: 'Agent name', photo: false, models: 'Models', roles: ['Conversation', 'Memory updates'] },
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
    const { root, app } = await settings({ confirmed: false, agent: '', user: '', photo: null })
    const says = text(root.querySelector('#settings-section-log [data-testid=settings-section-says]'))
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
          h(SettingsPanel, { names: { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }, context: { tokens: 36000, window: 200000 } }, { default: () => h('button', { id: 'update-now' }, W.top.updateNow) }),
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
    expect(none).toEqual({ control: null, words: [], usage: null, week: null })
    expect(notYet).toEqual({ control: null, words: [], usage: ['Weekly'], week: ['Weekly usage', 'No reading yet', undefined, undefined] })
    expect(reported).toEqual({ control: null, words: [], usage: ['Weekly'], week: ['Weekly usage', '24%', '24', '24'] })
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

describe('the index of the sections', () => {
  it('names the four in order, the first marked as the one in view', async () => {
    const { root, app } = await settings()
    const nav = root.querySelector('nav[data-testid=settings-index]')
    const items = [...(nav?.querySelectorAll('button') ?? [])].map((button) => [text(button), button.getAttribute('aria-current')])
    const label = nav?.getAttribute('aria-label')
    app.unmount()
    expect(label).toBe('Settings sections')
    expect(items).toEqual([
      ['Agent', 'location'],
      ['Session', null],
      ['You', null],
      ['Log', null],
    ])
  })

  it('moves to each section, by pointer or by keyboard: the section is brought to the top, its heading takes the focus, and it is marked', async () => {
    const { root, app } = await settings()
    laidOut(root)
    // Settings scrolls itself, and asks the browser to scroll nothing: a
    // section scrolled into view would move every ancestor that can be
    // scrolled, the App's frame among them.
    const scrolled: string[] = []
    const was = Element.prototype.scrollIntoView
    Element.prototype.scrollIntoView = function (this: Element) {
      scrolled.push(this.id)
    }
    const at: number[] = []
    const seen: Array<{ focus: string | undefined; current: string[] }> = []
    try {
      for (const key of ['log', 'you', 'session', 'agent']) {
        const button = root.querySelector(`#settings-index-${key}`) as HTMLButtonElement
        // A pointer's click, and Enter on a button, which a browser turns
        // into the same click.
        button.focus()
        button.click()
        await flush()
        at.push(root.scrollTop)
        seen.push({
          focus: document.activeElement?.id,
          current: [...root.querySelectorAll('[data-testid=settings-index] button[aria-current]')].map((each) => each.id),
        })
      }
    } finally {
      Element.prototype.scrollIntoView = was
      app.unmount()
    }
    expect(at).toEqual([PLACES.log, PLACES.you, PLACES.session, PLACES.agent])
    expect(scrolled).toEqual([])
    expect(seen).toEqual([
      { focus: 'settings-log', current: ['settings-index-log'] },
      { focus: 'settings-you', current: ['settings-index-you'] },
      { focus: 'settings-session', current: ['settings-index-session'] },
      { focus: 'settings-agent', current: ['settings-index-agent'] },
    ])
  })

  it('makes each section’s heading able to take the focus, and each item of the index a button', async () => {
    const { root, app } = await settings()
    const headings = [...root.querySelectorAll('[data-testid=settings-section-title]')].map((heading) => heading.getAttribute('tabindex'))
    const kinds = [...root.querySelectorAll('[data-testid=settings-index] li > *')].map((each) => [each.tagName, each.getAttribute('type')])
    app.unmount()
    expect(headings).toEqual(['-1', '-1', '-1', '-1'])
    expect(kinds).toEqual(Array(4).fill(['BUTTON', 'button']))
  })
})

describe('back from the log', () => {
  // The focus is no longer ever left where it is, as
  // it was in a request's sheet, since a request is now the browser's
  // modal dialog, and nothing behind it can take the focus.
  it('is at the Log section, marked in the index, with the focus on View log', async () => {
    const { default: SettingsPanel } = await import('../../src/components/SettingsPanel.vue')
    const scrolled: string[] = []
    const was = Element.prototype.scrollIntoView
    Element.prototype.scrollIntoView = function (this: Element) {
      scrolled.push(this.id)
    }
    try {
      const root = document.createElement('div')
      document.body.append(root)
      const panel = ref<InstanceType<typeof SettingsPanel> | null>(null)
      const app = createApp({ render: () => h(SettingsPanel, { ref: panel, names: { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }, context: null }) })
      app.mount(root)
      await flush()
      laidOut(root)
      ;(document.getElementById('settings-title') as HTMLElement).focus()
      panel.value?.backFromLog()
      await flush()
      const at = root.scrollTop
      const seen = { focus: document.activeElement?.id, current: [...root.querySelectorAll('[data-testid=settings-index] button[aria-current]')].map((each) => each.id) }
      app.unmount()
      root.remove()
      expect(at).toBe(PLACES.log)
      expect(scrolled).toEqual([])
      expect(seen).toEqual({ focus: 'open-log', current: ['settings-index-log'] })
    } finally {
      Element.prototype.scrollIntoView = was
    }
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
  it('names the two roles "Conversation" and "Memory updates", with their lines', async () => {
    const { root, app } = await settings()
    const rows = [...root.querySelectorAll('[data-testid=model-row]')].map((row) => [text(row.querySelector('label')), text(row.querySelector('[data-testid=settings-says]'))])
    const under = text(root.querySelector('[data-testid=models-takes-effect]'))
    app.unmount()
    expect(rows).toEqual([
      ['Conversation', 'The agent’s replies.'],
      ['Memory updates', 'The model that updates memory. A more capable model writes more accurate memories.'],
    ])
    expect(under).toBe('Takes effect from the next reply or memory update.')
  })
})
