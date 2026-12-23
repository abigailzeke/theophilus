// The Log screen's data: reading, shaping and holding log entries.
//
// createLogStore(deps) owns the screen's state, in one of two modes:
// - the whole log, newest first, under the chosen level and parts. Older
//   pages are read on request, and newer entries by follow();
// - one message's entries, oldest first.
// It holds at most HELD_MOST entries, and never touches the DOM.
//
// shapeEntry, shapePage and shapeMessage turn the server's untrusted JSON
// into LogEntry values; every string of an entry is drawn as text only.
// sentenceOf(entry) describes an entry in words, from W.log. PARTS groups
// the server's component names into the parts the filter offers.

import { reactive } from 'vue'
import type { Level, LogApi, Result } from './api'
import type { Said } from './grants'
import { dayKey, dayLabel, timeOf } from './when'
import { W } from './words'

// How often, in milliseconds, the screen polls for newer entries while it
// is in view.
export const LOG_POLL = 5000

// The most entries the screen holds. Past it, the entries farthest from
// the reader are dropped:
// - paging back drops the newest, which the pill then counts as newer;
// - newer entries arriving while the reader is near the top drop the
//   oldest, which "Show older" reads again.
// In a trial, 5,000 rendered rows took 76 MB, and a page of them 131 ms.
export const HELD_MOST = 6000

// Where the reader is within the held entries.
export type Near = 'top' | 'bottom'

export const LEVELS: readonly Level[] = ['debug', 'info', 'warning', 'error']

export type LogValue = string | number | boolean

// One log entry, as both routes return it. `fields` is a list of
// [name, value] pairs. That keeps their order, and a field named like an
// object member, such as "constructor", is still only a name.
export interface LogEntry {
  id: number
  time: string
  level: string
  component: string
  name: string
  message_id: string | null
  session: string | null
  task: number | null
  duration_ms: number | null
  outcome: string | null
  repeated: number
  last_time: string | null
  fields: Array<[string, LogValue]>
}

export interface LogPage {
  entries: LogEntry[]
  before: number | null
  dropped: number
  oldest_time: string | null
}

export interface MessageLog {
  id: string
  entries: LogEntry[]
  complete: boolean
}

// The message whose entries are shown. Its time and text come from the
// App's conversation, never from the log.
export interface About {
  id: string
  time: string | null
  text: string
}

const object = (value: unknown): Record<string, unknown> | null =>
  value !== null && typeof value === 'object' && !Array.isArray(value) ? (value as Record<string, unknown>) : null
const own = (shaped: Record<string, unknown>, name: string): unknown => (Object.hasOwn(shaped, name) ? shaped[name] : undefined)
const string = (value: unknown): string | null => (typeof value === 'string' ? value : null)
const whole = (value: unknown): number | null => (typeof value === 'number' && Number.isSafeInteger(value) ? value : null)
const finite = (value: unknown): number | null => (typeof value === 'number' && Number.isFinite(value) ? value : null)

// Shapes one entry from untrusted JSON. Returns null when it has no ID to
// page by.
export function shapeEntry(raw: unknown): LogEntry | null {
  const shaped = object(raw)
  if (!shaped) return null
  const id = whole(own(shaped, 'id'))
  if (id === null) return null
  const fields: Array<[string, LogValue]> = []
  const given = object(own(shaped, 'fields'))
  if (given) {
    for (const [name, value] of Object.entries(given)) {
      if (typeof value === 'string' || typeof value === 'boolean' || finite(value) !== null) fields.push([name, value as LogValue])
    }
  }
  const repeated = whole(own(shaped, 'repeated'))
  return {
    id,
    time: string(own(shaped, 'time')) ?? '',
    level: string(own(shaped, 'level')) ?? '',
    component: string(own(shaped, 'component')) ?? '',
    name: string(own(shaped, 'name')) ?? '',
    message_id: string(own(shaped, 'message_id')),
    session: string(own(shaped, 'session')),
    task: whole(own(shaped, 'task')),
    duration_ms: finite(own(shaped, 'duration_ms')),
    outcome: string(own(shaped, 'outcome')),
    repeated: repeated !== null && repeated > 0 ? repeated : 1,
    last_time: string(own(shaped, 'last_time')),
    fields,
  }
}

function shapeEntries(value: unknown): LogEntry[] {
  if (!Array.isArray(value)) return []
  const seen = new Set<number>()
  const entries: LogEntry[] = []
  for (const raw of value) {
    const entry = shapeEntry(raw)
    if (entry && !seen.has(entry.id)) {
      seen.add(entry.id)
      entries.push(entry)
    }
  }
  return entries
}

export function shapePage(raw: unknown): LogPage {
  const shaped = object(raw) ?? {}
  const dropped = whole(own(shaped, 'dropped'))
  return {
    entries: shapeEntries(own(shaped, 'entries')),
    before: whole(own(shaped, 'before')),
    dropped: dropped !== null && dropped > 0 ? dropped : 0,
    oldest_time: string(own(shaped, 'oldest_time')),
  }
}

export function shapeMessage(raw: unknown): MessageLog {
  const shaped = object(raw) ?? {}
  return {
    id: string(own(shaped, 'id')) ?? '',
    entries: shapeEntries(own(shaped, 'entries')),
    complete: own(shaped, 'complete') !== false,
  }
}

// What an entry's sentence may read of it:
// - component and name;
// - outcome, when it is not "ok";
// - succeeded, or null when the entry has no outcome;
// - the memory task;
// - each field by type, through text(), count() and flag().
// A field the entry lacks reads as null, never as a default value.
export interface Facts {
  component: string
  name: string
  outcome: string | null
  succeeded: boolean | null
  task: number | null
  text(field: string): string | null
  count(field: string): number | null
  flag(field: string): boolean | null
}

export function factsOf(entry: LogEntry): Facts {
  const value = (field: string) => entry.fields.find(([name]) => name === field)?.[1]
  return {
    component: entry.component,
    name: entry.name,
    outcome: entry.outcome !== null && entry.outcome !== 'ok' ? entry.outcome : null,
    succeeded: entry.outcome === null ? null : entry.outcome === 'ok',
    task: entry.task,
    text: (field) => {
      const given = value(field)
      return typeof given === 'string' ? given : null
    },
    count: (field) => {
      const given = value(field)
      return typeof given === 'number' ? given : null
    },
    flag: (field) => {
      const given = value(field)
      return typeof given === 'boolean' ? given : null
    },
  }
}

// Describes an entry in one plain sentence, from W.log: by its component
// and name, or, for a call across a port, by the call, whoever made it. An
// entry with an unknown name is described by that name, with its component
// shown beside it; it is never hidden.
export function sentenceOf(entry: LogEntry): Said {
  // Theophilus marks may appear in the value of any field.
  return W.log.sentences.expand(sentenceWords(entry))
}

function sentenceWords(entry: LogEntry): Said {
  const facts = factsOf(entry)
  const byPart = W.log.sentences.byPart as Record<string, Record<string, (facts: Facts) => Said>>
  const calls = W.log.sentences.calls as Record<string, { done: (facts: Facts) => Said; doing: (facts: Facts) => Said; failed?: (facts: Facts) => Said }>
  const part = Object.hasOwn(byPart, entry.component) ? byPart[entry.component] : null
  if (part && Object.hasOwn(part, entry.name)) {
    const words = part[entry.name](facts)
    if (facts.outcome !== null && !W.log.sentences.saysOutcome.includes(`${entry.component} ${entry.name}`)) {
      return [...words, ...W.log.sentences.endedWith(facts.outcome)]
    }
    return words
  }
  if (Object.hasOwn(calls, entry.name)) {
    const call = calls[entry.name]
    // User settings, agent photo, dashboard and work queue calls are logged
    // under their own component, with the calling component in `caller`. The
    // sentence names the caller when the entry has one.
    const caller = OWN_PARTS.includes(entry.component) ? facts.text('caller') : null
    if (facts.outcome !== null) {
      if (call.failed) return call.failed(facts)
      return caller !== null ? W.log.sentences.failedFor(caller, call.doing(facts), facts.outcome) : [...call.doing(facts), ...W.log.sentences.failedWith(facts.outcome)]
    }
    // A call with no outcome is not described as successful.
    if (facts.succeeded === null) return [...call.doing(facts), ...(caller !== null ? W.log.sentences.forWhom(caller) : []), ...W.log.sentences.unknownOutcome]
    return caller !== null ? W.log.sentences.by(caller, call.done(facts)) : [...call.done(facts), { text: '.' }]
  }
  return W.log.sentences.unknown(entry.name)
}

// Components whose calls are logged under their own name, with a `caller`
// field.
const OWN_PARTS: readonly string[] = ['user_settings', 'agent_photo', 'dashboard', 'work_queue']

// Held entries grouped by day, in held order, each day under a heading.
// An entry with an invalid time joins the day of the entry before it, or
// of the one after when it comes first. If no entry has a valid time,
// there is no heading.
export interface DayGroup {
  key: string
  label: string
  entries: LogEntry[]
}

export function dayGroups(entries: readonly LogEntry[], now: Date, timeZone?: string): DayGroup[] {
  const days: Array<string | null> = entries.map((entry) => {
    const date = timeOf(entry.time)
    return date ? dayKey(date, timeZone) : null
  })
  const labels = new Map<string, string>()
  entries.forEach((entry, index) => {
    const day = days[index]
    const date = timeOf(entry.time)
    if (day !== null && date && !labels.has(day)) labels.set(day, dayLabel(date, now, W.log, timeZone))
  })
  let known = days.find((day) => day !== null) ?? null
  const groups: DayGroup[] = []
  entries.forEach((entry, index) => {
    if (days[index] !== null) known = days[index]
    const last = groups[groups.length - 1]
    const day = known ?? ''
    if (last && last.key.startsWith(`${day}#`)) last.entries.push(entry)
    else groups.push({ key: `${day}#${groups.length}`, label: day ? (labels.get(day) ?? '') : '', entries: [entry] })
  })
  return groups
}

// The parts the filter offers, each with the server components it covers.
// Every log component is in one of them.
export const PARTS = [
  { key: 'conversation', components: ['chat_turn', 'first_words'] },
  { key: 'agent', components: ['agent', 'provider'] },
  { key: 'permissions', components: ['guardrails'] },
  { key: 'memory', components: ['worker', 'memory_task', 'memory', 'wrap_up'] },
  { key: 'scheduler', components: ['scheduler'] },
  { key: 'tool_server', components: ['tool_server'] },
  { key: 'requests', components: ['api_server'] },
  { key: 'dashboard', components: ['dashboard'] },
  { key: 'work_queue', components: ['work_queue'] },
  { key: 'settings', components: ['user_settings', 'naming', 'agent_photo'] },
  { key: 'theophilus', components: ['theophilus'] },
  { key: 'log', components: ['log'] },
] as const

export type PartKey = (typeof PARTS)[number]['key']
export const PART_KEYS: readonly PartKey[] = PARTS.map((part) => part.key)

// The components to request. Returns [], meaning every component, when
// every part is chosen.
export function componentsOf(chosen: readonly PartKey[]): string[] {
  if (PART_KEYS.every((key) => chosen.includes(key))) return []
  return PARTS.filter((part) => chosen.includes(part.key)).flatMap((part) => [...part.components])
}

export interface LogDeps {
  api: LogApi
}

// The sentence shown for a failed read.
export function failureOf(result: Exclude<Result<unknown>, { ok: true }>, message = false): string {
  if (result.kind === 'unreachable') return W.log.unreachable
  if (result.error === 'log_unavailable') return W.log.unavailable
  if (message && result.error === 'bad_request') return W.log.badMessage
  return W.log.failed
}

export function createLogStore(deps: LogDeps) {
  const { api } = deps
  // Count of reads from the top. The answer to any read, page or newer
  // check started before the newest read from the top is dropped.
  let readings = 0
  let newerBusy = false

  const state = reactive({
    mode: 'all' as 'all' | 'message',
    level: 'info' as Level,
    parts: [...PART_KEYS] as PartKey[],
    // Newest first for the whole log; oldest first for one message.
    entries: [] as LogEntry[],
    before: null as number | null,
    dropped: 0,
    oldest: null as string | null,
    loaded: false,
    reading: false,
    olderBusy: false,
    // The sentence for a failed read, and what "Try again" retries.
    failure: null as string | null,
    retry: null as 'top' | 'older' | 'newer' | null,
    about: null as About | null,
    complete: true,
    // Newer entries that are not held. The pill shows them, and they are
    // read only when it is pressed. `gapAbove` counts them, `manyAbove`
    // says there are more than were counted, and `begunAgain` says the log
    // was reset under the held entries.
    gapAbove: 0,
    manyAbove: false,
    begunAgain: false,
  })
  // The newest ID returned under these filters, held or not. Newer entries
  // are requested after it.
  let newestSeen = 0
  const newestOf = (entries: LogEntry[]) => entries.reduce((most, entry) => (entry.id > most ? entry.id : most), 0)
  function forgetAbove() {
    state.gapAbove = 0
    state.manyAbove = false
    state.begunAgain = false
    newestSeen = 0
  }

  const narrowed = () => !PART_KEYS.every((key) => state.parts.includes(key))
  const query = () => ({ level: state.level, components: componentsOf(state.parts) })

  function fail(result: Exclude<Result<unknown>, { ok: true }>, retry: 'top' | 'older' | 'newer') {
    state.failure = failureOf(result, state.mode === 'message')
    state.retry = retry
  }

  // Whether the log no longer keeps any held entry: its oldest entry is
  // newer than the newest held, or it keeps nothing. A damaged log that
  // was reset numbers its IDs from 1 again, so held IDs say nothing about
  // it; its oldest time does.
  function goneBelow(page: LogPage): boolean {
    if (!state.entries.length) return false
    if (page.oldest_time === null) return true
    const oldest = timeOf(page.oldest_time)
    // A loop, not Math.max(...array): spreading a long array into a call
    // can overflow the stack.
    let newest = -Infinity
    for (const entry of state.entries) newest = Math.max(newest, timeOf(entry.time)?.getTime() ?? -Infinity)
    return oldest !== null && Number.isFinite(newest) && oldest.getTime() > newest
  }

  const resetIn = (entries: LogEntry[]) => entries.some((entry) => entry.component === 'log' && entry.name === 'reset')

  // Reads the whole log from its newest entry, under the chosen filters.
  async function readTop(): Promise<void> {
    const mine = ++readings
    state.reading = true
    if (state.mode === 'all' && state.parts.length === 0) {
      state.entries = []
      state.before = null
      state.loaded = true
      state.reading = false
      state.failure = null
      return
    }
    const result = await api.read(query())
    if (mine !== readings) return
    state.reading = false
    if (!result.ok) {
      fail(result, 'top')
      return
    }
    const page = shapePage(result.data)
    state.failure = null
    state.entries = page.entries.length > HELD_MOST ? page.entries.slice(0, HELD_MOST) : page.entries
    state.before = page.entries.length > HELD_MOST ? state.entries[HELD_MOST - 1].id : page.before
    state.dropped = page.dropped
    state.oldest = page.oldest_time
    state.loaded = true
    forgetAbove()
    newestSeen = newestOf(page.entries)
  }

  // Reads the page older than the oldest held entry, with the same
  // filters.
  async function older(): Promise<void> {
    if (state.mode !== 'all' || state.before === null || state.olderBusy || state.reading) return
    const mine = readings
    state.olderBusy = true
    const result = await api.read({ ...query(), before: state.before })
    state.olderBusy = false
    if (mine !== readings) return
    if (!result.ok) {
      fail(result, 'older')
      return
    }
    const page = shapePage(result.data)
    // The log was reset under the reader: keep the held entries, and let
    // the pill say so.
    if (goneBelow(page)) {
      state.begunAgain = true
      return
    }
    const held = new Set(state.entries.map((entry) => entry.id))
    state.failure = null
    const entries = state.entries.concat(page.entries.filter((entry) => !held.has(entry.id)))
    // Past HELD_MOST, drop the newest; the pill counts them as newer.
    const over = entries.length - HELD_MOST
    if (over > 0) state.gapAbove += over
    state.entries = over > 0 ? entries.slice(over) : entries
    state.before = page.before
    state.dropped = page.dropped
    state.oldest = page.oldest_time
  }

  // Reads entries newer than newestSeen, with the same filters. They are
  // prepended while the held entries reach the top with no gap. Otherwise,
  // as when more than a page arrived, they are only counted, and the held
  // entries and the reader's place stay as they are until the pill is
  // pressed. A log reset under the held entries is reported the same way.
  //
  // Returns how many entries were prepended, or 'top' when nothing was
  // held and the log was read from the top. `prepare` is called just
  // before the held entries change, so the screen can keep the reader's
  // place. `near` says where the reader is: past HELD_MOST, near the top
  // drops the oldest entries, and near the bottom only counts the newer
  // ones.
  async function newer(prepare?: () => void, near: Near = 'top'): Promise<number | 'top'> {
    if (state.mode !== 'all' || !state.loaded || state.reading || newerBusy) return 0
    if (state.parts.length === 0 || state.begunAgain) return 0
    if (newestSeen === 0) {
      await readTop()
      return 'top'
    }
    const mine = readings
    const after = newestSeen
    newerBusy = true
    const result = await api.read({ ...query(), after })
    newerBusy = false
    if (mine !== readings) return 0
    if (!result.ok) {
      fail(result, 'newer')
      return 0
    }
    const page = shapePage(result.data)
    state.failure = null
    state.dropped = page.dropped
    if (goneBelow(page) || resetIn(page.entries)) {
      state.begunAgain = true
      return 0
    }
    state.oldest = page.oldest_time
    const held = new Set(state.entries.map((entry) => entry.id))
    const fresh = page.entries.filter((entry) => !held.has(entry.id) && entry.id > after)
    newestSeen = Math.max(newestSeen, newestOf(fresh))
    if (page.before !== null) state.manyAbove = true
    if (page.before !== null || state.gapAbove > 0 || state.manyAbove) {
      state.gapAbove += fresh.length
      return 0
    }
    if (!fresh.length) return 0
    const over = state.entries.length + fresh.length - HELD_MOST
    if (over > 0 && near === 'bottom') {
      state.gapAbove += fresh.length
      return 0
    }
    prepare?.()
    const entries = fresh.concat(state.entries)
    state.entries = over > 0 ? entries.slice(0, HELD_MOST) : entries
    if (over > 0) state.before = state.entries[state.entries.length - 1].id
    return fresh.length
  }

  // Reads all of one message's entries again, oldest first.
  async function readMessage(): Promise<void> {
    const about = state.about
    if (state.mode !== 'message' || !about) return
    const mine = ++readings
    state.reading = true
    const result = await api.readMessage(about.id)
    if (mine !== readings) return
    state.reading = false
    if (!result.ok) {
      fail(result, 'top')
      return
    }
    const answer = shapeMessage(result.data)
    state.failure = null
    state.entries = answer.entries
    state.complete = answer.complete
    state.loaded = true
  }

  function begin(mode: 'all' | 'message', about: About | null) {
    readings += 1
    state.mode = mode
    state.about = about
    state.entries = []
    state.before = null
    state.loaded = false
    state.failure = null
    state.retry = null
    state.complete = true
    forgetAbove()
  }

  function openAll(): Promise<void> {
    begin('all', null)
    return readTop()
  }

  function openMessage(about: About): Promise<void> {
    begin('message', about)
    return readMessage()
  }

  // Filters. Each change empties the list and reads the log again from the
  // top.
  function refilter(): Promise<void> {
    state.entries = []
    state.before = null
    state.loaded = false
    state.failure = null
    state.retry = null
    forgetAbove()
    return readTop()
  }

  function setLevel(level: Level): Promise<void> {
    state.level = LEVELS.includes(level) ? level : 'info'
    return refilter()
  }

  function setParts(parts: readonly PartKey[]): Promise<void> {
    state.parts = PART_KEYS.filter((key) => parts.includes(key))
    return refilter()
  }

  // Removing a chip: removePart() drops one part, and resetLevel() returns
  // the level to its default. Removing the last chosen part selects every
  // part again.
  function removePart(part: PartKey): Promise<void> {
    const left = state.parts.filter((key) => key !== part)
    return setParts(left.length ? left : PART_KEYS)
  }

  function resetLevel(): Promise<void> {
    return setLevel('info')
  }

  // Polled while the screen is in view: reads newer entries of the whole
  // log, or one message's entries again. Does nothing after a failed read
  // until the user tries again.
  async function follow(prepare?: () => void, near: Near = 'top'): Promise<number | 'top'> {
    if (state.failure !== null) return 0
    if (state.mode === 'message') {
      if (!state.reading) await readMessage()
      return 0
    }
    return newer(prepare, near)
  }

  async function tryAgain(prepare?: () => void, near: Near = 'top'): Promise<number | 'top'> {
    const retry = state.retry
    state.failure = null
    state.retry = null
    if (state.mode === 'message') {
      await readMessage()
      return 0
    }
    if (retry === 'older') {
      await older()
      return 0
    }
    if (retry === 'newer') return newer(prepare, near)
    await readTop()
    return 'top'
  }

  return {
    state,
    narrowed,
    openAll,
    openMessage,
    readTop,
    older,
    newer,
    follow,
    tryAgain,
    setLevel,
    setParts,
    removePart,
    resetLevel,
  }
}

export type LogStore = ReturnType<typeof createLogStore>
