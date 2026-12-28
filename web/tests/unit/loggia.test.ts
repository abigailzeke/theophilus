// Loggia: what its look adds to the App. The day's labels and
// the runs' times; the arc round the portrait, and the initial in its
// niche; a tap on a message, which shows its time and "What happened";
// "Update now", in New session's place, which asks first; the agent's
// words in a request, in a tile under a label of the App's, and the line
// that drains with the time; and the box to type in, which asks to be
// written to the agent by name. And the head of a message's log, and the names
// of its controls, by the message's first line.

import { createApp, h, nextTick, shallowRef } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import AgentPortrait from '../../src/components/AgentPortrait.vue'
import PermissionRequest from '../../src/components/PermissionRequest.vue'
import { buildEntries, type Entry } from '../../src/lib/conversation'
import { marksAcross } from '../../src/lib/timeline'
import type { ServerMessage } from '../../src/lib/api'
import type { Pending, Shown } from '../../src/lib/store'
import { W } from '../../src/lib/words'
import { request } from './fake'
import { heard } from './forms'
import { pastTheMountingMillisecond } from './kit-mount'
import { desktop, media } from './media'
import { named } from './named'

// The store the conversation and Update now are drawn from: the fake
// API's, held here so that each test can set what the server holds.
const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  const { createLogStore } = await import('../../src/lib/log')
  const nothing = async () => ({ ok: true as const, data: { entries: [], complete: true } })
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api, logStore: createLogStore({ api: { read: nothing, readMessage: nothing } }) }
})

// The fake is made when the App's module is first asked for.
async function theFake() {
  await import('../../src/app')
  return held.fake!
}

const flush = async () => {
  for (let round = 0; round < 5; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
}

afterEach(() => {
  document.body.innerHTML = ''
})

function mounted(component: Parameters<typeof createApp>[0], props: Record<string, unknown> = {}) {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(component, props)
  app.mount(root)
  return { root, app }
}

// Midnight of 12 December 2026, by UTC, and a time that many minutes from
// it, as the server writes a time.
const MIDNIGHT = Date.UTC(2026, 11, 12)
const at = (minutes: number) => new Date(MIDNIGHT + minutes * 60000).toISOString()
const NOW = new Date(MIDNIGHT + 9 * 3600000)

const ACROSS_MIDNIGHT: ServerMessage[] = [
  { id: 'first_words', sender: 'agent', text: 'Hello Ines, I’m Rowan.', time: at(-14) },
  { id: 'a1', sender: 'user', text: 'Plan my mornings.', time: at(-13) },
  { id: null, sender: 'agent', text: 'Gladly.', time: at(-12.6) },
  { id: 'a2', sender: 'user', text: 'Is the Uffizi open early?', time: at(3) },
  { id: null, sender: 'agent', text: 'Yes, from 8:15.', time: at(3.2) },
]

const pending = (id: string, text: string, status: Pending['status'], reply = ''): Pending => ({
  key: `k-${id}`,
  id,
  text,
  status,
  reply,
  failure: null,
  afterWrapUp: false,
  waits: 0,
})

// The messages' marks, as the conversation draws them, with no line where
// the memory was updated among them.
const entryMarks = (entries: Entry[], now: Date) => marksAcross(entries.map((entry) => ({ entry })), now, 'UTC')

describe('the day’s labels and the messages’ times', () => {
  it('puts a day’s label where the day changes, with its first message’s time, and a time under every message', () => {
    const entries = buildEntries(ACROSS_MIDNIGHT, [], [])
    const marks = entryMarks(entries, NOW)
    expect(entries.map((entry) => marks.get(entry.key)?.day ?? null)).toEqual([
      { label: 'Yesterday', time: '23:46' },
      null,
      null,
      { label: 'Today', time: '00:03' },
      null,
    ])
    // Every message carries its own time, those of the same minute too.
    expect(entries.map((entry) => marks.get(entry.key)?.stamp ?? null)).toEqual(['23:46', '23:47', '23:47', '00:03', '00:03'])
  })

  it('names an older day by its date', () => {
    const entries = buildEntries([{ id: 'a', sender: 'user', text: 'Hi.', time: '2026-12-09T10:00:00Z' }], [], [])
    expect(entryMarks(entries, NOW).get(entries[0].key)?.day).toEqual({ label: 'Wednesday 9 December', time: '10:00' })
  })

  it('gives no time to a reply being written, and gives the message it answers its own', () => {
    const entries = buildEntries([], [pending('p1', 'Plan it.', 'streaming', 'Here is')], [])
    const marks = entryMarks(entries, new Date())
    const stamps = entries.map((entry) => marks.get(entry.key)?.stamp ?? null)
    expect(stamps[0]).toMatch(/^\d\d:\d\d$/)
    expect(stamps[1]).toBeNull()
    // The day's label is there from the first message.
    expect(marks.get(entries[0].key)?.day?.label).toBe('Today')
  })

  it('gives no time to a message being sent, nor to one that failed', () => {
    for (const status of ['sending', 'failed', 'waiting'] as const) {
      const entries = buildEntries([], [pending('p1', 'Plan it.', status)], [])
      expect(entryMarks(entries, new Date()).get(entries[0].key)?.stamp).toBeNull()
    }
  })

  it('marks nothing of a message whose time cannot be read', () => {
    const entries = buildEntries([{ id: 'a', sender: 'user', text: 'Hi.', time: 'yesterday' }], [], [])
    expect(entryMarks(entries, NOW).get(entries[0].key)).toEqual({ day: null, stamp: null })
  })
})

describe('the portrait', () => {
  const portrait = (props: Record<string, unknown>) => mounted(AgentPortrait, { name: 'rowan', size: 'top', ...props })

  // The context is measured by the context usage bar in Settings'
  // Session, and the portrait keeps a plain border. What the arc was held
  // to, the bar is held to now.
  const bar = async (numbers: { tokens: number | null; window: number | null } | null) => {
    await theFake()
    const { default: SettingsPanel } = await import('../../src/components/SettingsPanel.vue')
    const { root, app } = mounted(SettingsPanel, { names: named(), context: numbers })
    await flush()
    return { root: root.querySelector('[data-testid=context-bar]') as HTMLElement, app }
  }
  const filled = (root: Element) => root.querySelector('[data-testid=meter-bar-fill]')?.getAttribute('width') ?? null

  it('draws the context as a bar from the left, by its share', async () => {
    const { root, app } = await bar({ tokens: 18, window: 100 })
    const fill = root.querySelector('[data-testid=meter-bar-fill]')
    const meter = root.querySelector('[role=meter]')
    app.unmount()
    expect(filled(root)).toBe('18')
    expect(meter?.getAttribute('aria-valuemax')).toBe('100')
    // It fills from the left: the fill starts where its track does.
    expect(fill?.getAttribute('x')).toBeNull()
  })

  // With no numbers, nothing is measured.
  it('draws no arc when the context has no numbers, the track alone at 0%, and nothing when no context is given', async () => {
    const empty = await bar(null)
    expect(empty.root.querySelector('[role=meter]')).toBeNull()
    expect(filled(empty.root)).toBeNull()
    empty.app.unmount()
    const nothing = await bar({ tokens: 0, window: 100 })
    expect(nothing.root.querySelector('[role=meter]')).not.toBeNull()
    expect(filled(nothing.root)).toBeNull()
    nothing.app.unmount()
    const none = portrait({})
    expect(none.root.querySelector('svg')).toBeNull()
    none.app.unmount()
  })

  it('shows a share too small to round to 1% as the arc’s first point, and a full one whole', async () => {
    const small = await bar({ tokens: 1, window: 1000 })
    expect(filled(small.root)).toBe('1')
    expect(small.root.querySelector('[data-testid=meter-bar-says]')?.textContent).toBe(W.context.little)
    small.app.unmount()
    const full = await bar({ tokens: 1400, window: 1000 })
    expect(filled(full.root)).toBe('100')
    full.app.unmount()
  })

  it('holds the agent’s initial, a capital, from its first letter or figure, for the eye alone', () => {
    const { root, app } = portrait({ name: '\u202e émile' })
    const initial = root.querySelector('[data-testid=portrait-initial]')?.textContent
    const hidden = root.querySelector('[data-testid=agent-portrait]')?.getAttribute('aria-hidden')
    app.unmount()
    expect(initial).toBe('É')
    expect(hidden).toBe('true')
  })
})

describe('a tap on a message', () => {
  async function conversation(messages = ACROSS_MIDNIGHT) {
    const fake = await theFake()
    fake.world.messages = { session: 's1', messages: [...messages].reverse() }
    await fake.store.readMessages()
    const opened: unknown[][] = []
    const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
    const { root, app } = mounted(ConversationView, { onWhatHappened: (...given: unknown[]) => opened.push(given) })
    await flush()
    return { root, app, opened }
  }

  it('shows the message’s time and "What happened" under it, and a second tap hides them', async () => {
    const { root, app, opened } = await conversation()
    expect(root.querySelector('[data-testid=message-menu]')).toBeNull()
    const message = root.querySelectorAll('[data-testid=user-message] [data-testid=message-text]')[0] as HTMLElement
    message.click()
    await nextTick()
    const menu = root.querySelector('[data-testid=user-message] [data-testid=message-menu]')
    const toggle = root.querySelector('[data-testid=user-message] [data-testid=message-more]')
    expect(menu?.querySelector('time')?.textContent).toMatch(/^\d\d:\d\d$/)
    expect(menu?.querySelector('time')?.getAttribute('datetime')).toBe(at(-13))
    expect(menu?.querySelector('button')?.textContent?.trim()).toBe(W.log.whatHappened)
    expect(toggle?.getAttribute('aria-expanded')).toBe('true')
    message.click()
    await nextTick()
    expect(root.querySelector('[data-testid=message-menu]')).toBeNull()
    // "What happened" opens the log of the message, from its control,
    // pressed as a person presses it, after the millisecond of its mounting.
    message.click()
    await nextTick()
    await pastTheMountingMillisecond()
    ;(root.querySelector('[data-testid=user-message] [data-testid=message-menu] button') as HTMLButtonElement).click()
    await nextTick()
    expect(opened).toEqual([[{ id: 'a1', time: at(-13), text: 'Plan my mornings.' }, { control: 'more-s1', about: 'a1', reply: false }]])
    expect(root.querySelector('[data-testid=message-menu]')).toBeNull()
    app.unmount()
  })

  // A double click chooses a word, and leaves
  // the message as it was; a triple click too.
  it('leaves the message as it was after a double click or a triple click', async () => {
    const { root, app } = await conversation()
    const message = root.querySelectorAll('[data-testid=agent-message] [data-testid=message-text]')[1] as HTMLElement
    const click = (detail: number) => message.dispatchEvent(new MouseEvent('click', { bubbles: true, detail }))
    click(1)
    click(2)
    await nextTick()
    const afterDouble = root.querySelector('[data-testid=message-menu]')
    click(1)
    click(2)
    click(3)
    await nextTick()
    const afterTriple = root.querySelector('[data-testid=message-menu]')
    click(1)
    await nextTick()
    const afterOne = root.querySelector('[data-testid=message-menu]')
    app.unmount()
    expect(afterDouble).toBeNull()
    expect(afterTriple).toBeNull()
    expect(afterOne).not.toBeNull()
  })

  it('keeps each message’s own control for a keyboard, with its present name', async () => {
    const { root, app } = await conversation()
    const names = [...root.querySelectorAll('[data-testid=message-more]')].map((button) => button.getAttribute('aria-label'))
    const first = root.querySelector('[data-testid=user-message] [data-testid=message-more]') as HTMLButtonElement
    first.click()
    await nextTick()
    const shown = root.querySelector('[data-testid=user-message] [data-testid=message-menu]') !== null
    app.unmount()
    expect(names).toHaveLength(4)
    expect(names[0]).toMatch(/^Details of your message from .+: Plan my mornings\.$/)
    expect(names[1]).toMatch(/^Details of the reply to your message from .+: Plan my mornings\.$/)
    expect(shown).toBe(true)
  })

  it('is named, and its log headed, by the question it quotes as that was asked', async () => {
    const text = '> Is \\_\\_init\\_\\_.py kept?\nYes.'
    const { root, app } = await conversation([{ id: 'a1', sender: 'user', text, time: at(1) }, { id: null, sender: 'agent', text: 'Kept.', time: at(1.2) }])
    const names = [...root.querySelectorAll('[data-testid=message-more]')].map((button) => button.getAttribute('aria-label')!.replace(/^.*? from .*?: /, ''))
    app.unmount()
    const { default: LogScreen } = await import('../../src/components/LogScreen.vue')
    const log = mounted(LogScreen, { about: { id: 'a1', time: at(1), text } })
    await flush()
    const head = log.root.querySelector('[data-testid=log-quote]')?.textContent
    log.app.unmount()
    expect([...names, head]).toEqual(Array(3).fill('> Is __init__.py kept?'))
  })

  it('does nothing when it lands on a link in a reply, or on the first words', async () => {
    const fake = await theFake()
    fake.world.messages = {
      session: 's1',
      messages: [
        { id: null, sender: 'agent', text: 'See [the fares](https://fares.example.com).', time: at(2) },
        { id: 'a1', sender: 'user', text: 'Where?', time: at(1) },
        { id: 'first_words', sender: 'agent', text: 'Hello.', time: at(0) },
      ],
    }
    await fake.store.readMessages()
    const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
    const { root, app } = mounted(ConversationView)
    await flush()
    const link = root.querySelector('[data-testid=reply-text] a') as HTMLAnchorElement
    link.addEventListener('click', (event) => event.preventDefault())
    link.click()
    await nextTick()
    const afterLink = root.querySelector('[data-testid=message-menu]')
    ;(root.querySelectorAll('[data-testid=agent-message] [data-testid=message-text]')[0] as HTMLElement).click()
    await nextTick()
    const afterFirstWords = root.querySelector('[data-testid=message-menu]')
    app.unmount()
    expect(afterLink).toBeNull()
    expect(afterFirstWords).toBeNull()
  })

  it('draws the day’s labels and a time under every message', async () => {
    // Two days apart, so that the day changes in any zone.
    const earlier = (time: string) => new Date(Date.parse(time) - 2 * 24 * 3600000).toISOString()
    const { root, app } = await conversation(ACROSS_MIDNIGHT.map((message, index) => (index < 3 ? { ...message, time: earlier(message.time) } : message)))
    const labels = [...root.querySelectorAll('[data-testid=day]')].map((day) => day.textContent?.replace(/\s+/g, ' ').trim())
    const stamps = root.querySelectorAll('p[data-testid=stamp]').length
    app.unmount()
    expect(labels).toHaveLength(2)
    expect(labels.every((day) => /^(Today|Yesterday|[A-Z][a-z]+day \d+ [A-Z][a-z]+) \d\d:\d\d$/.test(day ?? ''))).toBe(true)
    expect(stamps).toBe(5)
  })
})

// New session has left Settings for "Update now", beside the memory's
// line at the top of the conversation, whose question
// is a sheet above the box to type in. Each of New session's checks is
// brought to it here.
describe('"Update now", at the top, in New session’s place', () => {
  async function opened() {
    const fake = await theFake()
    fake.world.messages = { session: 's1', messages: [...ACROSS_MIDNIGHT].reverse() }
    fake.world.memory = { latest: 'done', updated_at: at(-60), day_start_hour: 4, next_update_at: at(28 * 60) }
    fake.store.state.streaming = false
    const newSession = vi.spyOn(fake.api, 'newSession')
    newSession.mockClear()
    media(desktop)
    const { default: App } = await import('../../src/App.vue')
    const { root, app } = mounted(App)
    await flush()
    return { root, app, newSession, fake }
  }

  it('asks first, with its explanation, Cancel first and with the focus, and Update now picked out as the action', async () => {
    const { root, app, newSession, fake } = await opened()
    expect(root.querySelector('#update-question')).toBeNull()
    ;(root.querySelector('#update-now') as HTMLButtonElement).click()
    await flush()
    const question = root.querySelector('#update-question')
    const buttons = [...(question?.querySelectorAll('button') ?? [])]
    // The fake's agent is called Agent.
    const agent = fake.store.state.names?.agent ?? ''
    const [before, after] = W.update.says(agent)
    expect(agent).not.toBe('')
    // Its words, and then when the next automatic update is, from the
    // memory's read.
    const next = question?.querySelector('[data-testid=update-next]')?.textContent ?? ''
    expect(next).toMatch(/^The next automatic update is in \d+ (minute|hour|day)s?\.$/)
    expect(question?.querySelector('#update-question-says')?.textContent?.replace(/\s+/g, ' ').trim()).toBe(`${before}${agent}${after} ${next}`)
    expect(question?.getAttribute('role')).toBe('dialog')
    expect(buttons.map((button) => button.textContent?.trim())).toEqual([W.update.cancel, W.update.go])
    // Updating loses nothing, so its answer is the primary one, where New
    // session drew both alike.
    expect(buttons.map((button) => button.dataset.variant === 'default')).toEqual([false, true])
    expect(document.activeElement?.id).toBe('update-cancel')
    expect(newSession).not.toHaveBeenCalled()
    app.unmount()
  })

  it('starts nothing on Cancel, and puts the focus back on Update now', async () => {
    const { root, app, newSession } = await opened()
    ;(root.querySelector('#update-now') as HTMLButtonElement).click()
    await flush()
    ;(root.querySelector('#update-cancel') as HTMLButtonElement).click()
    await flush()
    expect(root.querySelector('#update-question')).toBeNull()
    expect(document.activeElement?.id).toBe('update-now')
    expect(newSession).not.toHaveBeenCalled()
    app.unmount()
  })

  it('wraps the session up once it is confirmed, says so while it works, and gives the conversation its box again', async () => {
    const { root, app, newSession, fake } = await opened()
    ;(root.querySelector('#update-now') as HTMLButtonElement).click()
    await flush()
    fake.world.messages = { session: null, messages: [] }
    ;(root.querySelector('#update-go') as HTMLButtonElement).click()
    await nextTick()
    const working = heard(root.querySelector('[data-testid=memory-last]'))
    await flush()
    const box = (root.querySelector('[data-testid=composer]') as HTMLElement | null)?.style.display
    const question = root.querySelector('#update-question')
    app.unmount()
    expect(working).toBe(W.top.running)
    expect(newSession).toHaveBeenCalledTimes(1)
    expect(question).toBeNull()
    expect(box).not.toBe('none')
  })

  it('says nothing was updated when the session was not wrapped up, and keeps the reason in view', async () => {
    const { root, app, newSession } = await opened()
    newSession.mockResolvedValueOnce({ ok: false, kind: 'refused', status: 503, error: 'memory_unavailable', message: 'The memory is unavailable.' } as never)
    ;(root.querySelector('#update-now') as HTMLButtonElement).click()
    await flush()
    ;(root.querySelector('#update-go') as HTMLButtonElement).click()
    await flush()
    const said = root.querySelector('[data-testid=memory-sentence]')?.textContent?.trim()
    app.unmount()
    expect(newSession).toHaveBeenCalledTimes(1)
    expect(said).toBe(W.newSession.memory)
  })

  it('takes the question away while a reply is written', async () => {
    const { root, app, fake } = await opened()
    ;(root.querySelector('#update-now') as HTMLButtonElement).click()
    await flush()
    fake.store.state.streaming = true
    await flush()
    const question = root.querySelector('#update-question')
    const held = root.querySelector('#update-now')?.getAttribute('aria-disabled')
    fake.store.state.streaming = false
    app.unmount()
    expect(question).toBeNull()
    expect(held).toBe('true')
  })

  it('leaves the log and how full the context is to Settings', async () => {
    // The control that opens the log stands in Settings' own Log section,
    // and the context in its Session section.
    await theFake()
    const { default: SettingsPanel } = await import('../../src/components/SettingsPanel.vue')
    const opened: number[] = []
    const panel = mounted(SettingsPanel, { names: named(), context: { tokens: 36000, window: 200000 }, onOpenLog: () => opened.push(1) })
    await flush()
    const says = panel.root.querySelector('#settings-section-session [data-testid=context-bar] [data-testid=meter-bar-says]')?.textContent
    const heading = panel.root.querySelector('#settings-section-session h2')?.textContent
    ;(panel.root.querySelector('#open-log') as HTMLButtonElement).click()
    panel.app.unmount()
    expect(opened).toEqual([1])
    expect(says).toMatch(/^(No data|<?\d+%)/)
    expect(heading).toBe(W.settings.sessionHeading)
  })
})

describe('the context, when it has no numbers', () => {
  // No measure, and so no percentage, before any reply and after one that gave
  // none: the label and an empty bar, and no sentence shown; a screen reader
  // alone hears it.
  it('draws no bar and gives no measure, only its sentence', async () => {
    await theFake()
    const { default: SettingsPanel } = await import('../../src/components/SettingsPanel.vue')
    const session = async (numbers: { tokens: number | null; window: number | null } | null) => {
      const made = mounted(SettingsPanel, { names: named(), context: numbers })
      await flush()
      return { root: made.root.querySelector('[data-testid=context-bar]') as HTMLElement, app: made.app }
    }
    for (const [numbers, says] of [
      [null, W.context.empty],
      [{ tokens: null, window: null }, W.context.unknown],
    ] as const) {
      const { root, app } = await session(numbers)
      // The track alone, kept from a screen reader: the bar's one shape.
      const track = root.querySelector('svg')
      const seen = {
        meter: root.querySelector('[role=meter]'),
        track: [track?.getAttribute('aria-hidden'), track?.children.length],
        says: root.querySelector('[data-testid=meter-bar-says]')?.textContent,
        heard: !root.querySelector('[data-testid=meter-bar-says]')?.hasAttribute('aria-hidden'),
      }
      app.unmount()
      expect(seen).toEqual({ meter: null, track: ['true', 1], says, heard: true })
      expect(says).not.toMatch(/%/)
    }
    const { root, app } = await session({ tokens: 0, window: 200000 })
    const meter = root.querySelector('[role=meter]')?.getAttribute('aria-valuetext')
    app.unmount()
    expect(meter).toBe(W.context.share(0))
  })
})

describe('Settings, in Loggia', () => {
  it('shows who the agent is first, then the session, then the user’s name, the appearance, the grants and the switch, then the log', async () => {
    await theFake()
    const { default: SettingsPanel } = await import('../../src/components/SettingsPanel.vue')
    const { root, app } = mounted({
      render: () => h(SettingsPanel, { names: named(), context: { tokens: 18, window: 100 } }),
    })
    await flush()
    const title = root.querySelector('#settings-title')
    // Four sections, each under its heading, with Models and
    // Permissions under headings of their own inside Agent and You; and the
    // switches, the pause between messages', the connectors' and the shell's.
    const HEADINGS = '[data-testid=settings-section] h2, [data-testid=settings-sub], [data-testid=settings-subheading]'
    const PARTS = {
      profile: '[data-testid=profile]',
      'settings-context': '[data-testid=settings-context]',
      'settings-user': '[data-testid=settings-user]',
      appearance: '[data-testid=appearance]',
      switch: '[role=switch]',
      risk: '[data-testid=shell-risk]',
    }
    const order = [...root.querySelectorAll(`${HEADINGS}, ${Object.values(PARTS).join(', ')}`)].map((element) =>
      element.matches(HEADINGS) ? element.textContent?.trim() : Object.entries(PARTS).find(([, part]) => element.matches(part))?.[0],
    )
    const seen = {
      title: [title?.textContent, title?.tagName],
      label: root.querySelector('[data-testid=profile-label]')?.textContent,
      name: root.querySelector('[data-testid=profile-name]')?.textContent,
      arc: root.querySelector('[data-testid=profile] svg')?.getAttribute('data-percent'),
      user: [...root.querySelectorAll('[data-testid=settings-user] dt, [data-testid=settings-user] dd')].map((part) => part.textContent),
      // Each part of a switch, by the App's handle where the App drew it,
      // or by the kit's name where the kit's switch did.
      parts: [...root.querySelectorAll('[role=switch] > span')].map((part) => part.getAttribute('data-testid') ?? part.getAttribute('data-slot')),
    }
    app.unmount()
    // The title is in view, the portrait no longer carries the
    // context, and the contents stand in groups under their headings.
    expect(seen).toEqual({
      title: [W.settings.title, 'H1'],
      label: W.settings.agent,
      name: 'Rowan',
      arc: undefined,
      user: [W.settings.user, 'Ines'],
      parts: Array(3).fill(['switch-label', 'switch-state', 'switch-track']).flat(),
    })
    expect(order).toEqual([
      W.settings.agentHeading,
      'profile',
      'switch',
      W.settings.modelsHeading,
      W.connections.heading,
      W.connections.add,
      'switch',
      W.settings.sessionHeading,
      'settings-context',
      W.settings.youHeading,
      'settings-user',
      'appearance',
      W.settings.permissionsHeading,
      W.settings.grants,
      'switch',
      'risk',
      W.settings.logHeading,
    ])
  })
})

describe('a request, in Loggia', () => {
  function shown(deadline: number): Shown {
    return { request: request('r1', [{ tool: 'Bash', family: 'git' }]), deadline, answering: false, sentence: null, offered: true, after: null }
  }

  function sheet(deadline: number) {
    const root = document.createElement('div')
    document.body.append(root)
    const now = shallowRef(0)
    const app = createApp({ render: () => h(PermissionRequest, { shown: shown(deadline), more: 0, agent: 'Agent', now: now.value, onAnswer: () => {} }) })
    app.mount(root)
    return { root, app, now }
  }

  // Whose words they are is seen by the agent's
  // portrait beside them, in place of the App's label over them, and a
  // screen reader still hears the label.
  it('draws the agent’s words in a tile beside its portrait, and says whose they are', async () => {
    const { root, app } = sheet(570000)
    await nextTick()
    const labels = [...root.querySelectorAll('[data-testid=field-label]')].map((each) => each.textContent)
    const words = root.querySelector('[data-testid=agent-words]')
    const portrait = words?.previousElementSibling
    app.unmount()
    expect(labels).not.toContain(W.request.agentsWords)
    expect([portrait?.getAttribute('data-testid'), portrait?.getAttribute('data-size')]).toEqual(['agent-portrait', 'request'])
    expect(portrait?.getAttribute('aria-hidden')).toBe('true')
    expect(portrait?.querySelector('[data-testid=portrait-initial]')?.textContent).toBe('A')
    expect(words?.textContent).toBe(`${W.request.agentsWords}: Stage, test`)
    expect(words?.querySelector('[data-testid=agent-words-label]')?.textContent).toBe(`${W.request.agentsWords}: `)
  })

  it('drains the line beside the time left, from full to empty', async () => {
    const { root, app, now } = sheet(600000)
    await nextTick()
    // The line's fill, as its share of the line's hundred units.
    const width = () => root.querySelector('[data-testid=time-indicator]')?.getAttribute('width')
    const start = width()
    now.value = 300000
    await nextTick()
    const half = width()
    now.value = 600000
    await nextTick()
    const end = width()
    const says = root.querySelector('[data-testid=request-time]')?.textContent
    const hidden = root.querySelector('[data-testid=time-track]')?.getAttribute('aria-hidden')
    app.unmount()
    expect([start, half, end]).toEqual(['100', '50', '0'])
    expect(says).toBe(W.request.timeUp)
    expect(hidden).toBe('true')
  })
})

describe('the box to type in', () => {
  it('asks to be written to the agent by name', async () => {
    expect(W.composer.placeholder('Rowan')).toBe('Message Rowan')
    expect(W.composer.placeholder('')).toBe('Message')
    const { default: MessageComposer } = await import('../../src/components/MessageComposer.vue')
    const { root, app } = mounted({ render: () => h(MessageComposer, { agent: 'Rowan' }) })
    await nextTick()
    const placeholder = (root.querySelector('textarea') as HTMLTextAreaElement).placeholder
    app.unmount()
    expect(placeholder).toBe('Message Rowan')
  })
})

describe('the top of the conversation', () => {
  it('names the gear Settings, whatever the agent is called, and the way back the conversation', () => {
    expect(W.header.openSettings).toBe('Settings')
    expect(W.settings.back).toBe('Back to the conversation')
  })
})
