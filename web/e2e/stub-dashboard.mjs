// The dashboard as the stub gives it (stub.mjs), joined from the stub's own
// state as the server joins it from its own (theophilus/dashboard.py,
// own_data.py, module_panels.py and tool_sources.py), by the definitions that ship
// with it: the server's own panels; then those of the services that are installed
// with it; and then one for each other tool there is, by the generic definition:
// the Tool server's, a service's that has no panel, the user's servers, the account's
// connectors that the latest run named, and Claude Code's own. dashboard.mjs holds it to the real server's
// answer, and module-panels.mjs what it says of a service's panels.
//
// A panel is shown by its definition, or as state.panelsShown has it, by its
// ID, and has its definition's size, or the one that state.panelsSize has. Those
// that state.panelsOrder names come first, in its order. One that is hidden holds
// nothing, and neither does one that could not be filled: for a memory that is
// down, a conversation that cannot be opened, or state.panelFailures, which gives
// a word for it, by its ID. The three are changed as the server changes what the
// user chose, by panelChanged() and panelsArranged(), each of which takes the
// body of its route.
//
// Beside those, state.asking holds panels that no server has, each {id, title,
// items}, which ask as the work queue's does: each is drawn by that one's
// definition, under its own ID and title, and its items are as that one's. And
// state.listing holds more, each {id, title, files}, which list files as the
// server's own list of the newest does: each file there is by its path and when
// it was changed, with a note and a detail where it has them.
//
// state.services holds the services, each {id, title, panels, missed, listed}: its
// panels as it has them now, as servers.mjs has one, by which each is filled; why
// the server misses it, or null; and the panels as the server last listed them, by
// which each is what it is, or null while it never did, since a service that was
// never reached has one panel, of its own title, which says why, but for one that
// gave the server no key, which has none. What a panel holds is of the day that it is
// by the drive's clock, in UTC. A service is held to nothing here, so that a journey may
// give what the server would refuse, or a reason for one panel alone that is a
// whole service's.

import { readFileSync } from 'node:fs'
import { toSecond } from './stub.mjs'

const { panels: DEFINED, tool: GENERIC } = JSON.parse(readFileSync(new URL('../../src/theophilus/panel_definitions.json', import.meta.url), 'utf8'))

// How large a tile may be (theophilus/panel_definitions.py).
const SIZES = ['small', 'wide', 'tall']

// Claude Code's own tools, as the server has a run given them, with the titles
// of those whose names are no words; and what the Tool server offers.
const BUILT_IN = ['Read', 'Write', 'Edit', 'Glob', 'Grep', 'Bash', 'WebSearch', 'WebFetch', 'ToolSearch']
const TITLES = { WebSearch: 'Web search', WebFetch: 'Web fetch', ToolSearch: 'Tool search' }
const OWN_TOOLS = 2
const STATES = { 'connected': 'connected', 'needs-auth': 'needs sign-in', 'failed': 'failed', 'pending': 'pending', 'disabled': 'disabled' }

// Every tool there is, in the server's order, with `services`, those of the services
// that have no panel to show them: its ID, its title, its state and how many tools it
// offers, or null where that is not known.
function toolsOf({ connections, mcpServers }, services) {
  const seen = (from, name) => mcpServers.servers.find((server) => server.from === from && server.name === name)
  const offered = (server) => (!server || server.tools === null || (!server.tools.length && server.status !== 'connected') ? null : server.tools.length)
  const stateOf = (server) => STATES[server?.status] ?? 'not seen'
  const tool = (kind, name, title, state, count) => ({ id: `${kind}:${name}`, kind, title, state, count })
  return [
    tool('own', 'theophilus', 'Theophilus', stateOf(seen('tool_server', 'theophilus')), OWN_TOOLS),
    // No run of a drive looks for a service.
    ...services.map(({ id, title }) => tool('module', id, title, 'not seen', null)),
    ...connections.servers.map(({ name }) => tool('connection', name, name, stateOf(seen('server_list', name)), offered(seen('server_list', name)))),
    ...mcpServers.servers.filter(({ from }) => from === 'account').map((server) => tool('account', server.name, server.name.replace(/^claude\.ai /, ''), stateOf(server), offered(server))),
    ...BUILT_IN.map((name) => tool('built-in', name, TITLES[name] ?? name, 'connected', 1)),
  ]
}

// How the memory's latest update stands, by the state GET /api/memory gives.
const STANDINGS = { null: ['waiting', 'Not updated yet'], pending: ['waiting', 'Updating'], done: ['good', 'Updated'], failed: ['wrong', 'Update failed'] }
const WEEK = 7 * 24 * 60 * 60
// How a subagent stands, by its state, in the order in which they are counted;
// the most counts under the first; and the most items of a list.
const SUBAGENT_STANDINGS = { working: ['waiting', 'Working'], failed: ['wrong', 'Failed'], stopped: [null, 'Stopped'], done: ['good', 'Finished'] }
const COUNTS_UNDER = 2
const MOST_ITEMS = 10
const FILES_SHOWN = 5
// The largest picture a panel names: its bytes, and its pixels a side.
const PICTURE_BYTES = 1024 * 1024
const PICTURE_SIDE = 2048
// The most characters of a line, and what none holds: a control character, a
// line separator, a mark that turns the direction of text and half of a surrogate
// pair (theophilus/plain_text.py).
const LINE_LENGTH = 200
const NOT_PLAIN = /[\p{Cc}\p{Cs}\u2028-\u202e\u2066-\u2069]/gu

const text = (words) => [{ kind: 'text', text: words }]
// An object without those of its members that say nothing, as the server leaves
// them out.
const said = (members) => Object.fromEntries(Object.entries(members).filter(([, value]) => value !== null && value !== undefined))
// The name of a file, made one line, and not cut as the server cuts a longer one;
// and whether a block takes its path.
const nameOf = (where) => where.split('/').at(-1).replace(NOT_PLAIN, ' ').trim().replace(/\s+/g, ' ')
const isTaken = (where) => [...where].length <= LINE_LENGTH && where === where.trim() && where.search(NOT_PLAIN) < 0

// What each of the server's own panels holds: its blocks; how many things in it
// wait for the user; and the time that they are of. `found` gives a file under
// outputs/ as the server lists it, or null for one that is gone.
const OWN = {
  queue: async ({ queue }, found) => {
    if (!queue.length) return { blocks: text('Nothing waiting.') }
    const items = []
    for (const { number, revision, asks, question, suggestion, why, file = null, time, answered } of queue) {
      const { file: opens, refused: _, ...about } = file === null ? {} : { file_name: nameOf(file), ...await openedOf(file, found) }
      items.push(said({ number, revision, asks, question, suggestion, why, file: opens, ...about, time, answered: answered || null }))
    }
    return { blocks: [{ kind: 'questions', items }], count: queue.filter(({ answered }) => !answered).length }
  },
  memory: async ({ memory }) => {
    const [tone, words] = STANDINGS[memory.latest]
    const next = memory.next_update_at === null ? {} : { note: 'Next update', time: memory.next_update_at }
    return { blocks: [{ kind: 'status', tone, text: words, ...next }, ...(memory.updated_at === null ? [] : [{ kind: 'pairs', pairs: [{ name: 'Last update', time: memory.updated_at }] }])] }
  },
  context: async ({ context: { tokens, window }, messages, memory, memoryDown }) => {
    if (tokens === null || window === null) return { blocks: text('No reading yet.') }
    const upcoming = memoryDown ? [{ name: 'Next memory update', value: 'The memory is unavailable' }] : memory.next_update_at === null ? [] : [{ name: 'Next memory update', time: memory.next_update_at }]
    return {
      blocks: [
        { kind: 'meter', label: 'This session', share: Math.min(tokens / window, 1) },
        { kind: 'pairs', pairs: [{ name: 'Used', value: `${tokens.toLocaleString('en-GB')} of ${window.toLocaleString('en-GB')} tokens` }, ...upcoming] },
        ...text('Updating memory resets the context.'),
      ],
      as_of: messages.findLast(({ sender }) => sender === 'agent')?.time ?? null,
    }
  },
  usage: async ({ usage }) => {
    if (usage === null || new Date(usage.resets_at) <= new Date()) return { blocks: text('No reading yet.') }
    return { blocks: [{ kind: 'meter', label: usage.window === WEEK ? 'Week' : 'Current period', share: usage.used, resets_at: usage.resets_at }], as_of: usage.read_at ?? null }
  },
  subagents: async ({ subagents }) => {
    if (!subagents.length) return { blocks: text('No recent subagents.') }
    const of = (state) => subagents.filter((each) => each.state === state)
    const titleOf = ({ title }) => title || 'Subagent'
    const ended = subagents.filter((each) => each.ended_at !== null).toSorted((one, other) => new Date(other.ended_at) - new Date(one.ended_at))
    const [first, ...others] = Object.entries(SUBAGENT_STANDINGS).filter(([state]) => of(state).length).map(([state, [tone, word]]) => ({ state, tone: tone ?? 'waiting', words: `${of(state).length} ${word.toLowerCase()}` }))
    const isAlone = subagents.length === 1 && first.state === 'working'
    const under = others.length ? { note: others.slice(0, COUNTS_UNDER).map(({ words }) => words).join(', ') } : first.state === 'done' ? { time: ended[0].ended_at } : isAlone ? { note: titleOf(subagents[0]) } : {}
    const item = ({ state, ...each }, note, time) => said({ title: titleOf(each), note, detail: SUBAGENT_STANDINGS[state][1], time, tone: SUBAGENT_STANDINGS[state][0] })
    const items = [...of('working').map((each) => item(each, each.step, each.started_at)), ...ended.map((each) => item(each, null, each.ended_at))]
    const more = items.length - MOST_ITEMS
    return { blocks: [{ kind: 'status', tone: first.tone, text: first.words, ...under }, { kind: 'list', items: items.slice(0, MOST_ITEMS) }, ...others.slice(COUNTS_UNDER).flatMap(({ words }) => text(`${words}.`)), ...(more > 0 ? text(more === 1 ? '1 more is not listed.' : `${more} more are not listed.`) : [])] }
  },
  files: async ({ outputs }, found) => {
    const newest = outputs.toSorted((one, other) => other.changed - one.changed).slice(0, FILES_SHOWN)
    if (!newest.length) return { blocks: text('No files yet.') }
    return { blocks: [await listOf(newest, found)] }
  },
}

// Files as a list of a panel holds them.
async function listOf(files, found) {
  const items = []
  for (const { path, changed, note, detail } of files) items.push(said({ title: nameOf(path), note, detail, time: toSecond(changed), ...await openedOf(path, found) }))
  return { kind: 'list', items }
}

// What a press on a file opens, with its picture, where it is one that a panel
// shows, and when it was last changed, to the nanosecond; or why it opens
// nothing. Nothing for a file whose path no block takes.
async function openedOf(file, found) {
  if (!isTaken(file)) return {}
  const { shown, refused, exactly } = (await found(file)) ?? { refused: 'gone' }
  if (refused) return { file, refused }
  const { media_type, bytes, width, height } = shown
  const isShown = width !== null && bytes <= PICTURE_BYTES && Math.max(width, height) <= PICTURE_SIDE
  return { file, media_type, bytes, ...(isShown && { picture: file }), changed: exactly }
}

// The panels of a service, as the others are given below, each with what it says of
// itself besides.
function ofService({ id, title, panels, missed, listed }, { names }) {
  const tool = { id: `module:${id}`, kind: 'module', state: null }
  const why = missed && { failure: 'service_unavailable', reason: missed }
  const today = new Date().toISOString().slice(0, 10)
  if (!listed && missed === 'key_missing') return []
  if (!listed) return [[{ id: tool.id, title, mark: 'tool', size: 'small', shown: true, says: { service: title } }, tool, async () => why]]
  // What the service has of one by now, which refuses to read one that it has no more.
  const holds = (now) => (now ? (now.fails ?? { blocks: now.days[today] ?? [] }) : { failure: 'failed' })
  return listed.map(({ icon, empty, days: _, fails: __, ...panel }) => [
    { ...panel, id: `${id}.${panel.id}`, mark: 'tool', says: said({ service: title, icon, empty: empty.map((line) => line.replaceAll('{agent}', names.agent)) }) },
    tool,
    async () => why ?? holds(panels.find((each) => each.id === panel.id)),
  ])
}

// Why a panel could not be filled, or null.
function failureOf(id, { memoryDown, conversationShut, panelFailures }) {
  if (panelFailures[id]) return { failure: panelFailures[id] }
  if (conversationShut !== null && (id === 'memory' || id === 'context')) return { failure: 'conversation_unavailable', reason: conversationShut }
  return memoryDown && id === 'memory' ? { failure: 'memory_unavailable' } : null
}

// Every panel there is, in the default order: its definition, the tool it shows,
// or null, and what it holds, or why that could not be read, asked for as it is
// shown.
function panelsOf(state, found) {
  const like = (given) => DEFINED.find(({ id }) => id === given)
  const offered = state.services.map((service) => ofService(service, state))
  return [
    ...state.asking.map(({ id, title, items }) => [{ ...like('queue'), id, title }, null, () => OWN.queue({ queue: items }, found)]),
    ...state.listing.map(({ id, title, files }) => [{ ...like('files'), id, title }, null, async () => ({ blocks: [await listOf(files, found)] })]),
    ...DEFINED.map((definition) => [definition, null, () => OWN[definition.id](state, found)]),
    ...offered.flat(),
    ...toolsOf(state, state.services.filter((_, at) => !offered[at].length)).map((tool) => [{ ...GENERIC, id: tool.id, title: tool.title }, tool, async () => ({ blocks: tool.count === null ? [] : text(tool.count === 1 ? '1 tool' : `${tool.count} tools`) })]),
  ]
}

// The body's one member and its value, or none for a body of another shape.
const memberOf = (body) => (body !== null && typeof body === 'object' && !Array.isArray(body) && Object.keys(body).length === 1 ? Object.entries(body)[0] : [])
const isPanel = (state, given) => panelsOf(state).some(([{ id }]) => id === given)

// PUT /api/dashboard/<id>: a panel shown or hidden, or given a size. Null once it
// is kept, or why nothing is: the refusal's status, its kind and its words.
export function panelChanged(state, id, body) {
  const [member, value] = memberOf(body)
  const kept = member === 'shown' && typeof value === 'boolean' ? state.panelsShown : member === 'size' && SIZES.includes(value) ? state.panelsSize : null
  if (!kept) return [400, 'bad_request', 'The body is a JSON object with exactly one of shown, which is true or false, and size, which is small, wide or tall.']
  if (!isPanel(state, id)) return [404, 'unknown_panel', 'No panel has that ID now.']
  kept[id] = value
  return null
}

// PUT /api/dashboard: the panels put in an order. The same. An ID of the order
// before that no panel has now keeps its place, after the one it followed, but
// where none is named.
export function panelsArranged(state, body) {
  const [member, order] = memberOf(body)
  if (member !== 'order' || !Array.isArray(order) || !order.every((id) => typeof id === 'string') || new Set(order).size !== order.length) return [400, 'bad_request', "The body is a JSON object with exactly order, a list of panels' IDs, each once."]
  if (!order.every((id) => isPanel(state, id))) return [404, 'unknown_panel', 'No panel has one of those IDs now.']
  const kept = [...order]
  let at = 0
  for (const id of order.length ? state.panelsOrder : []) {
    if (kept.includes(id)) at = kept.indexOf(id) + 1
    else if (isPanel(state, id)) at = kept.length
    else kept.splice(at++, 0, id)
  }
  state.panelsOrder = kept
  return null
}

// What GET /api/dashboard answers, by the stub's state.
export async function dashboardOf(state, found) {
  const panel = async ([{ id, title, mark, lead = null, size, rows = null, shown: byDefault, says }, tool, holds]) => {
    const shown = state.panelsShown[id] ?? byDefault
    const { blocks = [], count = 0, as_of = null, ...failure } = shown ? (failureOf(id, state) ?? (await holds())) : {}
    return { id, title, mark, lead, size: state.panelsSize[id] ?? size, rows, tool: tool?.id ?? null, kind: tool?.kind ?? null, state: tool?.state ?? null, shown, ...says, failure: null, ...failure, count: count || null, as_of, blocks }
  }
  const { panelsOrder: order } = state
  const placeOf = ([{ id }]) => (order.includes(id) ? order.indexOf(id) : order.length)
  const panels = []
  for (const each of panelsOf(state, found).toSorted((one, other) => placeOf(one) - placeOf(other))) panels.push(await panel(each))
  return { panels }
}
