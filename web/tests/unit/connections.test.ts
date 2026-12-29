// Settings' Connections group, its data from the
// server's untrusted answers, the form's reading of what was typed, the
// account's connectors with what the latest reply found of each, the
// tools of each by the names their server gives, and the Log's sentences
// for the new calls.

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { plain } from '../../src/lib/grants'
import { commandSpaces, connectorName, nameProblem, readEnvironment, shapeConnections, shapeSeen, splitArguments, stateWord, toolNameOf, urlProblem } from '../../src/lib/connections'
import { READS_FOR } from '../../src/lib/live'
import { sentenceOf, type LogEntry, type LogValue } from '../../src/lib/log'
import { W } from '../../src/lib/words'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

async function theFake() {
  await import('../../src/app')
  return held.fake!
}

const flush = async () => {
  for (let round = 0; round < 6; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
}

const C = W.connections
const SECRET = 'NEVER-SHOWN-7d1'

// What the server answers, and what it was sent.
interface Served {
  data: Record<string, unknown>
  seen: Record<string, unknown>
  sent: Array<[string, unknown]>
  answers: Array<{ ok: false; kind: 'refused'; status: number; error: string; message: string; field?: string } | { ok: false; kind: 'unreachable' }>
}

// As the server shows them: a program by its
// command's last path component and how many arguments it has, a URL by its
// scheme and host.
const program = (name: string, more: Record<string, unknown> = {}) => ({ name, kind: 'program', command: 'uvx', arguments: 3, scheme: null, host: null, env: ['RECIPES_KEY'], left_out: null, ...more })
const atUrl = (name: string) => ({ name, kind: 'url', command: null, arguments: null, scheme: 'https', host: 'mcp.example.com', env: [] })

let served: Served

beforeEach(async () => {
  const fake = await theFake()
  served = {
    data: { servers: [], connectors: { on: true, chosen: null, deployment: true }, found: null },
    seen: { servers: [], seen_at: null, connectors: null },
    sent: [],
    answers: [],
  }
  const answer = (call: string, given: unknown, change: () => void) => {
    served.sent.push([call, given])
    const next = served.answers.shift()
    if (next) return next
    change()
    return { ok: true as const, data: structuredClone(served.data) }
  }
  Object.assign(fake.api, {
    connections: async () => ({ ok: true, data: structuredClone(served.data) }),
    mcpServers: async () => ({ ok: true, data: structuredClone(served.seen) }),
    addConnection: async (server: Record<string, unknown>) =>
      answer('add', server, () => (served.data.servers as unknown[]).push(program(String(server.name)))),
    removeConnection: async (name: string) =>
      answer('remove', name, () => (served.data.servers = (served.data.servers as Array<{ name: string }>).filter((each) => each.name !== name))),
    copyConnection: async (name: string) =>
      answer('copy', name, () => {
        ;(served.data.servers as unknown[]).push(program(name))
        served.data.found = (served.data.found as Array<{ name: string }>).filter((each) => each.name !== name)
      }),
    accountConnectors: async (on: boolean) =>
      answer('switch', on, () => (served.data.connectors = { on, chosen: on, deployment: true })),
  })
})

afterEach(() => {
  document.body.innerHTML = ''
})

async function group(noticed = 0) {
  const { default: ConnectionsGroup } = await import('../../src/components/ConnectionsGroup.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(ConnectionsGroup, { noticed })
  app.mount(root)
  await flush()
  return { root, app }
}

const text = (element: Element | null) => (element?.textContent ?? '').replace(/\s+/g, ' ').trim()
const all = (root: Element, selector: string) => [...root.querySelectorAll(selector)].map((each) => text(each))
const button = (root: Element, words: string) => [...root.querySelectorAll('button')].find((each) => text(each) === words) as HTMLButtonElement
function type(root: Element, id: string, value: string) {
  const field = root.querySelector(`#${id}`) as HTMLInputElement | HTMLTextAreaElement
  field.value = value
  field.dispatchEvent(new Event('input'))
}

describe('the data the group reads', () => {
  it('shapes the connections, and takes nothing it does not know', () => {
    expect(shapeConnections({ servers: [program('recipes'), { name: 3 }, 'x'], connectors: { on: false, chosen: false, deployment: true }, found: [{ name: 'mail', kind: 'program' }, { name: 'odd', kind: 'sdk' }] })).toEqual({
      servers: [{ name: 'recipes', kind: 'program', command: 'uvx', arguments: 3, scheme: null, host: null, env: ['RECIPES_KEY'], leftOut: null }],
      connectors: { on: false, chosen: false, deployment: true },
      found: [{ name: 'mail', kind: 'program', command: null, arguments: null, scheme: null, host: null }],
    })
    expect(shapeConnections({ servers: [], connectors: {}, found: null })?.found).toBeNull()
    expect(shapeConnections({ servers: 'x', connectors: {} })).toBeNull()
    expect(shapeConnections(null)).toBeNull()
  })

  it('shapes the latest run’s servers, with their tools and where each came from', () => {
    expect(
      shapeSeen({
        servers: [
          { name: 'claude.ai Gmail', status: 'connected', from: 'account', tools: ['search_threads', 4] },
          { name: 'x', status: null, from: 'elsewhere', tools: null },
          { name: 'lamp', status: 'connected', from: 'module', tools: ['fill'] },
        ],
        seen_at: '2026-12-13T14:02:00+08:00',
        connectors: true,
      }),
    ).toEqual({
      servers: [
        { name: 'claude.ai Gmail', status: 'connected', from: 'account', tools: ['search_threads'] },
        { name: 'x', status: null, from: 'other', tools: null },
        { name: 'lamp', status: 'connected', from: 'module', tools: ['fill'] },
      ],
      seenAt: '2026-12-13T14:02:00+08:00',
      connectors: true,
    })
  })

  it('splits the arguments as a shell does', () => {
    expect(splitArguments('recipes-mcp --dir ~/Recipes')).toEqual(['recipes-mcp', '--dir', '~/Recipes'])
    expect(splitArguments(`  a "b c" 'd "e"' f\\ g "" `)).toEqual(['a', 'b c', 'd "e"', 'f g', ''])
    expect(splitArguments('a "b')).toBeNull()
    expect(splitArguments('')).toEqual([])
  })

  it('reads the variables one NAME=value a line, and names a wrong line by its number alone', () => {
    expect(readEnvironment('A=1\n\nB_2==x=y\r\n')).toEqual({ env: { A: '1', B_2: '=x=y' } })
    expect(readEnvironment('')).toEqual({ env: {} })
    expect(readEnvironment(`A=1\n${SECRET}`)).toEqual({ line: 2 })
    expect(readEnvironment(`1A=${SECRET}`)).toEqual({ line: 1 })
    expect(readEnvironment('A=1\nA=2')).toEqual({ line: 2 })
  })

  it('checks a name as the server does', () => {
    expect(nameProblem('', [])).toBe('name_missing')
    expect(nameProblem(' Claude.ai Mail', [])).toBe('name_connector')
    expect(nameProblem('Theophilus', [])).toBe('name_tool_server')
    expect(nameProblem('my notes', [])).toBe('name_form')
    expect(nameProblem('n'.repeat(65), [])).toBe('name_form')
    expect(nameProblem('Notes', ['notes'])).toBe('name_taken')
    expect(nameProblem('notes-2_x', ['notes'])).toBeNull()
    expect([urlProblem('https://mcp.example.com/x'), urlProblem('http://127.0.0.1:9000'), urlProblem('ftp://x'), urlProblem('https://'), urlProblem('https://a b')]).toEqual([false, false, true, true, true])
  })

  it('reads the latest run’s servers again on their notice, as a change of the settings, and the dashboard, which shows each one’s state', () => {
    expect(READS_FOR.servers).toEqual(['settings', 'dashboard'])
  })
})

describe('the Connections group', () => {
  it('shows each of the user’s servers with its kind, its program and count or host, and its variables’ names alone', async () => {
    served.data.servers = [program('recipes'), atUrl('weather'), { name: 'odd', kind: null, command: null, arguments: null, scheme: null, host: null, env: [] }]
    const { root } = await group()
    expect(text(root.querySelector('#settings-connections'))).toBe('Connections')
    expect(all(root, '[data-testid=connections-own] > [data-testid=connections-list] > [data-testid=connection] [data-testid=connection-name]')).toEqual(['recipes', 'weather', 'odd'])
    expect(all(root, '[data-testid=connection-thing]')).toEqual(['Local program · uvx, 3 arguments', 'URL · mcp.example.com', 'Unknown type'])
    expect(all(root, '[data-testid=connection-names]')).toEqual(['Environment variables: RECIPES_KEY'])
    expect(root.textContent).not.toContain(SECRET)
  })

  it('says of one whose name a service installed with Theophilus has that it is not used, and what to do, and of no other', async () => {
    served.data.servers = [program('recipes'), { ...atUrl('Lamp'), left_out: 'named_like_a_module' }, { ...atUrl('later'), left_out: 'a reason of a later version' }]
    const { root } = await group()
    const lines = [...root.querySelectorAll('[data-testid=connections-own] [data-testid=connection]')].map((row) => [text(row.querySelector('[data-testid=connection-name]')), all(row, '[data-testid=connection-not-used]')])
    expect(lines).toEqual([['recipes', []], ['Lamp', ['Not used: this name belongs to a service installed with Theophilus. Remove it, and add it again under another name.']], ['later', []]])
    // It is the user's still, and can be removed.
    expect([...root.querySelectorAll('[data-testid=connection]')].map((row) => Boolean(button(row, 'Remove')))).toEqual([true, true, true])
  })

  it('says of a name that the server keeps for such a service whose it is, at the field', async () => {
    const { root } = await group()
    type(root, 'connection-new-name', 'lamp')
    type(root, 'connection-new-command', 'uvx')
    served.answers = [{ ok: false, kind: 'refused', status: 400, error: 'name_module', message: 'whatever the server says', field: 'name' }]
    button(root, 'Add connection').click()
    await flush()
    expect(text(root.querySelector('#connection-new-name-error'))).toBe('This name is reserved for a service installed with Theophilus.')
    expect(root.querySelector('#connection-new-name')!.getAttribute('aria-invalid')).toBe('true')
  })

  it('says there are none, and the line about the next message', async () => {
    const { root } = await group()
    expect(text(root.querySelector('[data-testid=connections-none]'))).toBe('No connections added.')
    expect(root.textContent).toContain('Available to the agent from the next message. Each of its tools asks your permission before its first use.')
  })

  it('says MCP servers in its one line, for those who know the term, and nowhere else', async () => {
    const { root } = await group()
    expect(text(root.querySelector('[data-testid=connections-own] [data-testid=settings-says]'))).toBe('Programs and services the agent can use as tools, known as MCP servers.')
    const words = JSON.stringify(Object.entries(C).filter(([key]) => key !== 'says').map(([, value]) => (typeof value === 'function' ? value(1 as never) : value)))
    expect(words).not.toMatch(/MCP/)
  })

  it('adds a local program with its arguments and variables, and empties the form', async () => {
    const { root } = await group()
    type(root, 'connection-new-name', 'recipes')
    type(root, 'connection-new-command', 'uvx')
    type(root, 'connection-new-args', 'recipes-mcp --dir "~/My Recipes"')
    type(root, 'connection-new-env', `RECIPES_KEY=${SECRET}\n`)
    button(root, 'Add connection').click()
    await flush()
    expect(served.sent).toEqual([['add', { name: 'recipes', command: 'uvx', args: ['recipes-mcp', '--dir', '~/My Recipes'], env: { RECIPES_KEY: SECRET } }]])
    expect(all(root, '[data-testid=connections-own] > [data-testid=connections-list] [data-testid=connection-name]')).toEqual(['recipes'])
    expect((root.querySelector('#connection-new-env') as HTMLTextAreaElement).value).toBe('')
    expect(text(root.querySelector('[data-testid=connections-said]'))).toBe('Connection added.')
  })

  it('adds a server reached at a URL', async () => {
    const { root } = await group()
    ;(root.querySelector('#connection-new-kind-url') as HTMLButtonElement).click()
    await flush()
    expect(root.querySelector('#connection-new-command')).toBeNull()
    type(root, 'connection-new-name', 'weather')
    type(root, 'connection-new-url', ' https://mcp.example.com/weather ')
    button(root, 'Add connection').click()
    await flush()
    expect(served.sent).toEqual([['add', { name: 'weather', url: 'https://mcp.example.com/weather' }]])
  })

  it.each([
    ['', 'uvx', '', '', 'name', C.name_missing],
    ['claude.ai Gmail', 'uvx', '', '', 'name', C.name_connector],
    ['theophilus', 'uvx', '', '', 'name', C.name_tool_server],
    ['my notes', 'uvx', '', '', 'name', C.name_form],
    ['recipes', 'uvx', '', '', 'name', C.name_taken],
    ['n', '', '', '', 'command', C.command_missing],
    ['n', 'uvx', 'a "b', '', 'args', C.argsQuote],
    ['n', 'uvx', '', `A=1\n${SECRET}`, 'env', C.envLine(2)],
  ])('refuses %j before it sends, under the field, and says why', async (name, command, args, env, field, words) => {
    served.data.servers = [program('recipes')]
    const { root } = await group()
    type(root, 'connection-new-name', name)
    type(root, 'connection-new-command', command)
    type(root, 'connection-new-args', args)
    type(root, 'connection-new-env', env)
    button(root, 'Add connection').click()
    await flush()
    expect(served.sent).toEqual([])
    const input = root.querySelector(`#connection-new-${field}`) as HTMLElement
    expect(input.getAttribute('aria-invalid')).toBe('true')
    expect(text(root.querySelector(`#connection-new-${field}-error`))).toBe(words)
    expect(input.getAttribute('aria-describedby')).toContain(`connection-new-${field}-error`)
    expect(document.activeElement).toBe(input)
    expect(root.textContent).not.toContain(SECRET)
  })

  it('refuses a URL that is not one', async () => {
    const { root } = await group()
    ;(root.querySelector('#connection-new-kind-url') as HTMLButtonElement).click()
    await flush()
    type(root, 'connection-new-name', 'w')
    type(root, 'connection-new-url', 'mcp.example.com')
    button(root, 'Add connection').click()
    await flush()
    expect(text(root.querySelector('#connection-new-url-error'))).toBe(C.url_form)
  })

  it('says what the server refused, under the field it names, in the App’s own words', async () => {
    const { root } = await group()
    served.answers.push({ ok: false, kind: 'refused', status: 409, error: 'name_taken', message: 'x', field: 'name' })
    type(root, 'connection-new-name', 'recipes')
    type(root, 'connection-new-command', 'uvx')
    button(root, 'Add connection').click()
    await flush()
    expect(text(root.querySelector('#connection-new-name-error'))).toBe(C.name_taken)
  })

  it('asks before it removes one, Cancel keeps it with the focus back on its Remove, and a removal sends the focus to the heading', async () => {
    served.data.servers = [program('recipes')]
    const { root } = await group()
    button(root, 'Remove').click()
    await flush()
    expect(text(root.querySelector('[data-testid=connection-ask-words]'))).toBe('Remove recipes?')
    expect(text(root.querySelector('[data-testid=connection-ask] [data-testid=settings-says]'))).toBe(C.removeSays)
    expect(document.activeElement?.id).toBe('connection-0-confirm')
    button(root, 'Cancel').click()
    await flush()
    expect(root.querySelector('[data-testid=connection-ask]')).toBeNull()
    expect(document.activeElement?.id).toBe('connection-0-remove')
    expect(served.sent).toEqual([])
    button(root, 'Remove').click()
    await flush()
    ;(root.querySelector('#connection-0-confirm') as HTMLButtonElement).click()
    await flush()
    expect(served.sent).toEqual([['remove', 'recipes']])
    expect(text(root.querySelector('[data-testid=connections-none]'))).toBe('No connections added.')
    expect(text(root.querySelector('[data-testid=connections-said]'))).toBe('Connection removed.')
    expect(document.activeElement?.id).toBe('settings-connections')
  })

  it('offers what the user’s own Claude Code holds, and copies one with one tap', async () => {
    served.data.found = [
      { name: 'personal-mail', kind: 'program', command: 'uvx', arguments: 1, scheme: null, host: null },
      { name: 'board', kind: 'url', command: null, arguments: null, scheme: 'https', host: 'board.example' },
    ]
    const { root } = await group()
    expect(text(root.querySelector('#connections-found-heading'))).toBe('Found in your Claude Code')
    expect(all(root, '[data-testid=connections-found] [data-testid=connection-name]')).toEqual(['personal-mail', 'board'])
    expect(all(root, '[data-testid=connections-found] [data-testid=connection-thing]')).toEqual(['Local program · uvx, 1 argument', 'URL · board.example'])
    ;(root.querySelector('#connection-found-0') as HTMLButtonElement).click()
    await flush()
    expect(served.sent).toEqual([['copy', 'personal-mail']])
    expect(all(root, '[data-testid=connections-found] [data-testid=connection-name]')).toEqual(['board'])
    expect(all(root, '[data-testid=connections-own] > [data-testid=connections-list] [data-testid=connection-name]')).toEqual(['personal-mail'])
  })

  it('shows no part for Claude Code when nothing is offered', async () => {
    served.data.found = []
    const { root } = await group()
    expect(root.querySelector('[data-testid=connections-found]')).toBeNull()
  })

  it('says the account’s connectors are listed after the next reply, before any run', async () => {
    const { root } = await group()
    const toggle = root.querySelector('#account-connectors') as HTMLButtonElement
    expect(toggle.getAttribute('role')).toBe('switch')
    expect(toggle.getAttribute('aria-checked')).toBe('true')
    expect(text(toggle.querySelector('[data-testid=switch-label]'))).toBe('Account connectors')
    expect(text(root.querySelector('[data-testid=connections-account-line]'))).toBe(C.accountBefore)
    expect(root.textContent).toContain(C.accountSlow)
  })

  it('lists each connector the latest run had, by its name without “claude.ai ”, with its state, when, its tools and where to sign in', async () => {
    const today = new Date()
    today.setHours(14, 2, 0, 0)
    served.seen = {
      servers: [
        { name: 'theophilus', status: 'connected', from: 'tool_server', tools: ['search_memory'] },
        { name: 'claude.ai Gmail', status: 'connected', from: 'account', tools: ['search_threads', 'get_thread'] },
        { name: 'claude.ai Calendar', status: 'pending', from: 'account', tools: [] },
        { name: 'claude.ai Board', status: 'needs-auth', from: 'account', tools: [] },
        { name: 'claude.ai Drive', status: 'failed', from: 'account', tools: null },
        { name: 'claude.ai Notes', status: 'restarting', from: 'account', tools: null },
      ],
      seen_at: today.toISOString(),
      connectors: true,
    }
    const { root } = await group()
    expect(text(root.querySelector('[data-testid=connections-account-line]'))).toBe('As of your last message, at 14:02.')
    expect(all(root, '[data-testid=connections-account-list] [data-testid=connection-name]')).toEqual(['Gmail', 'Calendar', 'Board', 'Drive', 'Notes'])
    expect(all(root, '[data-testid=connections-account-list] [data-testid=connection-state]')).toEqual(['Connected', 'Still connecting', 'Needs sign-in', 'Failed', 'Restarting'])
    const toggle = button(root, '2 tools')
    expect(toggle.getAttribute('aria-expanded')).toBe('false')
    expect((root.querySelector('#connector-0-tools') as HTMLElement).hidden).toBe(true)
    expect(root.querySelectorAll('#connector-0-tools li')).toHaveLength(0)
    toggle.click()
    await flush()
    expect(toggle.getAttribute('aria-expanded')).toBe('true')
    expect(all(root, '#connector-0-tools li')).toEqual(['search_threads', 'get_thread'])
    const signIn = root.querySelector('[data-testid=connections-account-list] a') as HTMLAnchorElement
    expect(signIn.href).toBe('https://claude.ai/customize/connectors')
    const drawn = [...(signIn.parentElement?.childNodes ?? [])].filter((node) => node.nodeType !== Node.TEXT_NODE || node.textContent)
    expect(drawn.map((node) => (node.nodeType === Node.TEXT_NODE ? node.textContent : node.nodeName))).toEqual([
      'The agent cannot sign in for you. Sign in at:',
      'BR',
      'A',
    ])
    expect(signIn.textContent).toBe('claude.ai/customize/connectors')
    expect(root.textContent).not.toContain('search_memory')
  })

  it('shows the tools and state of the user’s own server that the run named', async () => {
    served.data.servers = [program('recipes')]
    served.seen = { servers: [{ name: 'recipes', status: 'connected', from: 'server_list', tools: ['find_recipe'] }], seen_at: '2026-12-13T14:02:00+08:00', connectors: false }
    const { root } = await group()
    expect(all(root, '[data-testid=connections-own] > [data-testid=connections-list] [data-testid=connection-state]')).toEqual(['Connected'])
    button(root, '1 tool').click()
    await flush()
    expect(all(root, '#connection-0-tools li')).toEqual(['find_recipe'])
  })

  it('says nothing stale while the switch is off, and the list it had once it is on again', async () => {
    served.seen = { servers: [{ name: 'claude.ai Gmail', status: 'connected', from: 'account', tools: [] }], seen_at: '2026-12-13T14:02:00+08:00', connectors: true }
    const { root } = await group()
    ;(root.querySelector('#account-connectors') as HTMLButtonElement).click()
    await flush()
    expect(served.sent).toEqual([['switch', false]])
    expect(root.querySelector('#account-connectors')?.getAttribute('aria-checked')).toBe('false')
    expect(text(root.querySelector('[data-testid=connections-account-line]'))).toBe(C.accountOff)
    expect(root.querySelector('[data-testid=connections-account-list]')).toBeNull()
  })

  it('says the connectors are listed after the next reply when the latest run had them off', async () => {
    served.seen = { servers: [], seen_at: '2026-12-13T14:02:00+08:00', connectors: false }
    const { root } = await group()
    expect(text(root.querySelector('[data-testid=connections-account-line]'))).toBe(C.accountBefore)
  })

  it('says when the latest run had none', async () => {
    served.seen = { servers: [], seen_at: '2026-12-13T14:02:00+08:00', connectors: true }
    const { root } = await group()
    expect(root.textContent).toContain(C.accountNone)
  })

  it('reads the connections and the latest run’s servers again when a change is noticed', async () => {
    const { default: ConnectionsGroup } = await import('../../src/components/ConnectionsGroup.vue')
    const { reactive, h } = await import('vue')
    const props = reactive({ noticed: 0 })
    const root = document.createElement('div')
    document.body.append(root)
    createApp({ render: () => h(ConnectionsGroup, { noticed: props.noticed }) }).mount(root)
    await flush()
    served.data.servers = [program('made-elsewhere')]
    served.seen = { servers: [{ name: 'claude.ai Gmail', status: 'connected', from: 'account', tools: [] }], seen_at: '2026-12-13T14:02:00+08:00', connectors: true }
    props.noticed += 1
    await flush()
    expect(all(root, '[data-testid=connections-own] > [data-testid=connections-list] [data-testid=connection-name]')).toEqual(['made-elsewhere'])
    expect(all(root, '[data-testid=connections-account-list] [data-testid=connection-name]')).toEqual(['Gmail'])
  })

  it('says a failed change, and shows what the server holds', async () => {
    served.data.found = [{ name: 'personal-mail', kind: 'program' }]
    const { root } = await group()
    served.answers.push({ ok: false, kind: 'unreachable' })
    ;(root.querySelector('#connection-found-0') as HTMLButtonElement).click()
    await flush()
    expect(text(root.querySelector('[data-testid=connections-group] [role=alert]'))).toBe(C.saveUnreachable)
  })
})

const entry = (name: string, fields: Record<string, LogValue>, component = 'user_settings'): LogEntry => ({
  id: 1,
  time: '2026-12-13T14:02:00.000+08:00',
  level: 'info',
  component,
  name,
  message_id: null,
  session: null,
  task: null,
  duration_ms: 3,
  outcome: 'ok',
  repeated: 1,
  last_time: null,
  fields: Object.entries(fields),
})

describe('the Log’s sentences for the new calls', () => {
  it('says each, by the connection’s name alone', () => {
    expect(plain(sentenceOf(entry('user_settings.add_mcp_server', { caller: 'api_server', server: 'recipes', created: true })))).toBe('The API server added the connection recipes.')
    expect(plain(sentenceOf(entry('user_settings.add_mcp_server', { caller: 'api_server', created: false })))).toBe('The API server found another connection with the same name, so nothing was added.')
    expect(plain(sentenceOf(entry('user_settings.remove_mcp_server', { caller: 'api_server', server: 'recipes', removed: true })))).toBe('The API server removed the connection recipes.')
    expect(plain(sentenceOf(entry('user_settings.remove_mcp_server', { caller: 'api_server', removed: false })))).toBe('The API server found no connection to remove.')
    expect(plain(sentenceOf(entry('user_settings.set_connectors', { caller: 'api_server', on: false })))).toBe('The API server turned off “Account connectors”.')
    expect(plain(sentenceOf(entry('user_settings.set_connectors', { caller: 'api_server', on: true })))).toBe('The API server turned on “Account connectors”.')
  })

  it('says why a server named like Theophilus’s own was left out', () => {
    expect(plain(sentenceOf({ ...entry('server_skipped', { server: 'theophilus', reason: 'named_like_the_tool_server' }, 'provider'), level: 'warning' }))).toBe(
      'Left out the MCP server theophilus: the name “theophilus” is reserved for Theophilus’s own tools.',
    )
  })
})

describe('names, commands and lines of the Connections group', () => {
  it('draws an account connector’s name without Claude Code’s leading “claude.ai ”, and any other name whole', () => {
    expect(connectorName('claude.ai Gmail')).toBe('Gmail')
    expect(connectorName('claude.ai Google Calendar')).toBe('Google Calendar')
    expect(connectorName('claude.ai monday.com')).toBe('monday.com')
    expect(connectorName('claude.ai ')).toBe('claude.ai ')
    expect(connectorName('claude.ai  ')).toBe('claude.ai  ')
    expect(connectorName('claude.aiGmail')).toBe('claude.aiGmail')
    expect(connectorName('Claude.ai Gmail')).toBe('Claude.ai Gmail')
    expect(connectorName('Gmail claude.ai ')).toBe('Gmail claude.ai ')
  })

  it('writes a state it has no words for with its first letter in capitals', () => {
    expect(stateWord('restarting')).toBe('Restarting')
    expect(stateWord('Restarting')).toBe('Restarting')
    expect(stateWord('needs-reauth')).toBe('Needs-reauth')
    expect(stateWord('')).toBe('')
  })

  it('folds a name as Claude Code does in its tools’ names, and checks it so', () => {
    expect(toolNameOf('claude.ai Gmail')).toBe('claude_ai_Gmail')
    expect(nameProblem('claude_ai_Gmail', [])).toBe('name_connector')
    expect(nameProblem('Claude AI Calendar', [])).toBe('name_connector')
    expect(nameProblem('CLAUDE_AI', [])).toBe('name_connector')
    expect(nameProblem('q__w', [])).toBe('name_underscores')
    expect(nameProblem('a._b', [])).toBe('name_underscores')
    expect(nameProblem('claude-ai', [])).toBeNull()
    expect(nameProblem('a_b', [])).toBeNull()
  })

  it.each([
    ['claude_ai_Gmail', 'uvx', 'name', C.name_connector],
    ['q__w', 'uvx', 'name', C.name_underscores],
    ['n', 'npx -y some-server', 'command', C.command_spaces],
  ])('refuses %j before it sends, under the field, and says why', async (name, command, field, words) => {
    const { root } = await group()
    type(root, 'connection-new-name', name)
    type(root, 'connection-new-command', command)
    button(root, 'Add connection').click()
    await flush()
    expect(served.sent).toEqual([])
    expect(text(root.querySelector(`#connection-new-${field}-error`))).toBe(words)
    expect(document.activeElement?.id).toBe(`connection-new-${field}`)
  })

  it('takes a command that is an absolute path with a space in it', async () => {
    expect([commandSpaces('npx -y x'), commandSpaces(' uvx '), commandSpaces('/Applications/My App/server'), commandSpaces('my server')]).toEqual([true, false, false, true])
    const { root } = await group()
    type(root, 'connection-new-name', 'app')
    type(root, 'connection-new-command', '/Applications/My App/server')
    button(root, 'Add connection').click()
    await flush()
    expect(served.sent).toEqual([['add', { name: 'app', command: '/Applications/My App/server', args: [], env: {} }]])
  })

  it('trims an environment line round its name and round its value', async () => {
    expect(readEnvironment('KEY = abc\n  OTHER=  x y  ')).toEqual({ env: { KEY: 'abc', OTHER: 'x y' } })
    const { root } = await group()
    type(root, 'connection-new-name', 'recipes')
    type(root, 'connection-new-command', 'uvx')
    type(root, 'connection-new-env', `KEY = ${SECRET} `)
    button(root, 'Add connection').click()
    await flush()
    expect(served.sent).toEqual([['add', { name: 'recipes', command: 'uvx', args: [], env: { KEY: SECRET } }]])
  })

  it('shows a program with no arguments by its program alone', async () => {
    served.data.servers = [program('notes', { command: 'notes-mcp', arguments: 0 })]
    const { root } = await group()
    expect(all(root, '[data-testid=connection-thing]')).toEqual(['Local program · notes-mcp'])
  })

  it('says under a server of the user’s own that needs a sign-in that Theophilus cannot give it one', async () => {
    served.data.servers = [program('board'), program('mail')]
    served.seen = {
      servers: [
        { name: 'board', status: 'needs-auth', from: 'server_list', tools: [] },
        { name: 'mail', status: 'connected', from: 'server_list', tools: ['send'] },
      ],
      seen_at: new Date().toISOString(),
      connectors: false,
    }
    const { root } = await group()
    expect(all(root, '[data-testid=connections-own] > [data-testid=connections-list] [data-testid=connection-state]')).toEqual(['Needs sign-in', 'Connected'])
    expect(all(root, '[data-testid=connection-own-sign-in]')).toEqual([C.ownSignIn])
    expect(root.querySelectorAll('[data-testid=connections-own] > [data-testid=connections-list] > [data-testid=connection]')[0].querySelector('[data-testid=connection-own-sign-in]')).not.toBeNull()
  })

  it('keeps the account connectors’ switch enabled and focused while it saves, says it is busy, and ignores a second press', async () => {
    const fake = await theFake()
    let release: () => void = () => undefined
    const sent: boolean[] = []
    fake.api.accountConnectors = (on: boolean) => {
      sent.push(on)
      return new Promise((resolve) => {
        release = () => {
          served.data.connectors = { on, chosen: on, deployment: true }
          resolve({ ok: true, data: structuredClone(served.data) })
        }
      })
    }
    const { root } = await group()
    const toggle = root.querySelector('#account-connectors') as HTMLButtonElement
    toggle.focus()
    toggle.click()
    await flush()
    expect(toggle.disabled).toBe(false)
    expect(toggle.getAttribute('aria-disabled')).toBe('true')
    expect(toggle.getAttribute('aria-busy')).toBe('true')
    expect(document.activeElement).toBe(toggle)
    toggle.click()
    await flush()
    expect(sent).toEqual([false])
    release()
    await flush()
    expect(toggle.getAttribute('aria-disabled')).toBeNull()
    expect(toggle.getAttribute('aria-checked')).toBe('false')
    expect(document.activeElement).toBe(toggle)
  })

  it('says the skip of a name with two underscores in a row, and the folded prefix, in the Log', () => {
    const skip = (reason: string) => ({ ...entry('server_skipped', { server: 'q__w', reason }, 'provider'), level: 'warning' })
    expect(plain(sentenceOf(skip('named_with_two_underscores')))).toBe('Left out the MCP server q__w: a name with two underscores in a row can give its tools another server’s names.')
    expect(plain(sentenceOf(skip('named_like_a_connector')))).toBe('Left out the MCP server q__w: a name that begins with “claude.ai” or “claude_ai” is reserved for the account’s connectors.')
  })

  it('reads its found servers’ line in the standard of the App’s words', () => {
    expect(C.foundSays).toBe('Servers set up in your own Claude Code. Adding one copies its environment variables too. Their values are never shown.')
  })
})
