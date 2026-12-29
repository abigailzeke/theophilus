// Panels of tools the App has never heard of, for every test that holds
// something of any panel: each made up as the test runs, of words drawn at
// random, as the server would answer it. UNHEARD is every one there is to
// make: each kind of block at its head, or none; each lead; each state of a
// tool; and each field left out in turn, as a server that does not send it
// yet leaves it out. madeUp() makes one, a different one each time it is
// called, so that nothing can be written for it; a test that fails says the
// panel it was given, whole. rule() says what leads it, rowsOf() which rows
// a wide tile of it shows in place of that, tally() what is heard of a day beside
// its rows, and strangeWords() which words of what was drawn or said are neither
// its own nor the App's joining ones.

import { KINDS, MARKS } from '../../src/lib/panel-mark'

// Thursday 15 April 2027, at 08:16, by this device's clock.
export const NOW = new Date(2027, 3, 15, 8, 16)

export type Given = Record<string, unknown>

const random = (below: number) => Math.floor(Math.random() * below)
const oneOf = <T>(all: readonly T[]): T => all[random(all.length)]
// A word nobody has said, and a few of them.
const word = () => `x${Array.from({ length: 3 + random(6) }, () => oneOf([...'bcdfghjklmnpqrtvwz'])).join('')}`
const words = () => Array.from({ length: 1 + random(3) }, word).join(' ')
const time = () => {
  const date = new Date(2027, 3, 15 + random(500) - 250, random(24), random(60))
  return random(4) ? date.toISOString() : date.toISOString().slice(0, 10)
}
// A time before now, to the minute.
const before = () => new Date(NOW.getTime() - random(400 * 24 * 60) * 60_000).toISOString()

// Each kind of block, whole, with every field the kind may have.
const item = () => ({ title: words(), note: words(), detail: words(), time: time(), picture: `${word()}/${word()}.png`, tone: oneOf(['good', 'waiting', 'wrong', word()]) })
const WHOLE: Record<string, () => Given> = {
  text: () => ({ text: words() }),
  list: () => ({ items: Array.from({ length: 1 + random(10) }, item) }),
  questions: () => ({ items: Array.from({ length: 1 + random(10) }, (_, at) => ({ number: at + 1, asks: oneOf(['answer', 'review', 'comment', word()]), question: words(), suggestion: words(), why: words(), file: `${word()}/${word()}.png`, file_name: words(), picture: `${word()}/${word()}.png`, changed: time(), time: time(), answered: oneOf([true, false, word()]) })) }),
  pairs: () => ({ pairs: Array.from({ length: 1 + random(10) }, () => (random(2) ? { name: words(), value: words() } : { name: words(), time: time() })) }),
  meter: () => ({ label: words(), share: random(1001) / 1000, resets_at: time() }),
  status: () => ({ tone: oneOf(['good', 'waiting', 'wrong']), text: words(), note: words(), time: time() }),
  schedule: () => {
    let number = random(9)
    const several = Array.from({ length: 1 + random(3) }, (_, at) => ({ ...(at || random(3) ? { title: words() } : {}), items: Array.from({ length: 1 + random(6) }, () => ({ number: (number += 1 + random(9)), title: words(), ...onADay() })) }))
    return { day: random(5) ? '2027-04-15' : date(random(9) - 4), total: 1 + random(30), groups: several }
  },
}
// When a thing of a day is, near NOW: at an hour of that day mostly, and on one
// beside it, or as a date alone; with an end after it, or not; done or not.
const date = (from: number) => `2027-04-${15 + from}`
const onADay = (): Given => {
  const from = random(4) ? 0 : random(5) - 2
  const begins = new Date(2027, 3, 15 + from, 5 + random(6), random(60))
  const ends = new Date(begins.getTime() + (random(5) - 1) * 40 * 60_000 + (random(5) ? 0 : 172_800_000))
  return { time: random(4) ? begins.toISOString() : date(from), until: random(5) ? ends.toISOString() : date(from + random(3)), done: oneOf([true, false, false, word()]) }
}
const FIELDS: Record<string, readonly string[]> = { none: [], text: ['text'], list: ['title', 'note', 'detail', 'time', 'picture', 'tone'], questions: ['number', 'asks', 'question', 'suggestion', 'why', 'file', 'file_name', 'picture', 'changed', 'time', 'answered'], pairs: ['name', 'value', 'time'], meter: ['label', 'share', 'resets_at'], status: ['tone', 'text', 'note', 'time'], schedule: ['day', 'total', 'groups', 'number', 'title', 'time', 'until', 'done'] }
const OF_THE_PANEL = ['mark', 'lead', 'size', 'rows', 'tool', 'kind', 'state', 'count', 'as_of'] as const
// The states that are themselves why a panel could not be filled.
const NOT_READY = ['needs sign-in', 'failed', 'pending', 'disabled']
const FAILURES: Record<string, string> = { memory_unavailable: 'The memory is unavailable.', queue_unread: 'The work queue cannot be read.', unreachable: 'The server is not responding.', settings_unreadable: 'The settings file cannot be read.' }
// Why a conversation that cannot be read is not, by the reason given with it.
const SHUT = 'The conversation cannot be opened.'
const REASONS: Record<string, string> = { key_missing: `${SHUT} Its key is missing.`, key_or_file: `${SHUT} Its key does not match it, or its file is damaged. Restore the key, or move conversation.db to another folder to rebuild the conversation from the memory.`, in_use: `${SHUT} Close the program that is using its file.` }
// Why a panel is said not to have been filled, or null, as where how its tool
// stands is why; and whether it is that nothing of it could be loaded.
export function failed({ tool, state, failure, reason, unanswered, at = NOW }: Given): string | null {
  if (!failure || (tool && NOT_READY.includes(state as string) && !unanswered)) return null
  if (failure === 'conversation_unavailable') return REASONS[reason as string] ?? SHUT
  return FAILURES[failure as string] ?? (at ? 'Could not refresh.' : 'Could not load.')
}
const isLost = (panel: Given) => failed(panel) !== null && panel.at === null
// What is said first of that where the panel has nothing else to show, or null.
export const unread = (panel: Given): string | null => failed(panel) && (panel.at === null ? 'Could not load.' : 'Could not refresh.')
const STATES: Record<string, string> = { 'connected': 'Connected', 'needs sign-in': 'Needs sign-in', 'failed': 'Failed', 'pending': 'Still connecting', 'disabled': 'Turned off', 'not seen': 'Not checked yet' }

export interface Unheard {
  kind: string
  lead: string | null
  state: string | null
  without: string | null
}

// A panel made up: the kind of its first block, or none; its lead; its
// tool's state; the field left out of it; and, half the time, blocks after
// the first.
export function madeUp({ kind, lead, state, without }: Unheard): Given {
  const [first] = kind === 'none' ? [] : [WHOLE[kind]()]
  const [thing] = ((first?.items ?? first?.pairs ?? (first?.groups as Given[] | undefined)?.[0]?.items ?? [first]) as (Given | undefined)[])
  if (without && thing) delete thing[without]
  if (without && first) delete first[without]
  const after = first && random(2) ? Array.from({ length: 1 + random(3) }, () => oneOf(Object.keys(WHOLE))).map((each) => ({ kind: each, ...WHOLE[each]() })) : []
  const panel: Given = {
    id: `${word()}:${word()}`, title: words(), mark: oneOf([...MARKS, word()]), lead, size: oneOf(['small', 'wide', 'tall', word()]), rows: oneOf([null, 1 + random(12)]),
    tool: `${word()}:${word()}`, kind: oneOf([...KINDS, word()]), state, shown: true,
    blocks: first ? [{ kind, ...first }, ...after] : [], count: oneOf([null, 1 + random(40)]), as_of: oneOf([null, before()]), failure: null,
  }
  if (without && (OF_THE_PANEL as readonly string[]).includes(without)) delete panel[without]
  // One in four could not be filled, for a reason known or not, whether it
  // was ever read or not, by itself or as every other.
  if (!random(4)) Object.assign(panel, { failure: oneOf([...Object.keys(FAILURES), 'conversation_unavailable', word()]), reason: oneOf([null, ...Object.keys(REASONS), word()]), at: oneOf([NOW, null]), unanswered: oneOf([true, false]) })
  return panel
}

// The blocks of a panel that are of their shape, from the panel as it was
// given, each with those of its things that are of theirs.
const NEEDS: Record<string, readonly string[]> = { text: ['text'], meter: ['label', 'share'], status: ['tone', 'text'] }
const blocksOf = ({ blocks }: Given): Given[] =>
  (blocks as Given[]).filter(({ kind, ...rest }) => (NEEDS[kind as string] ?? []).every((field) => field in rest)).flatMap((block) => {
    if (block.kind === 'list') return [{ ...block, items: (block.items as Given[]).filter(({ title }) => title) }].filter(({ items }) => items.length)
    if (block.kind === 'questions') return [{ ...block, items: (block.items as Given[]).filter(({ number, question }) => number && question) }].filter(({ items }) => items.length)
    if (block.kind === 'schedule') return [{ day: block.day, ...block, groups: ((block.groups ?? []) as Given[]).map((group) => ({ ...group, items: (group.items as Given[]).filter(({ number, title }) => number && title) })).filter(({ items }) => items.length) }].filter(({ day, groups }) => day && groups.length)
    if (block.kind === 'pairs') return [{ ...block, pairs: (block.pairs as Given[]).filter(({ name, value, time }) => name && (value || time)) }].filter(({ pairs }) => pairs.length)
    return [block]
  }) as Given[]
const isAlone = (held: Given[]) => held.length === 1 && held[0].kind === 'text'
const waiting = (items: unknown) => (items as Given[]).filter(({ answered }) => answered !== true)

// The things of a day, each with when it begins and ends, where it has an hour,
// or the day in that one's place; whether it is past at NOW, and under way; and,
// of them all, how many are left and done.
const dayOf = (when: unknown) => new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short' }).format(typeof when === 'string' && when.length > 10 ? new Date(when) : new Date(`${when}T00:00`))
function thingsOf({ day, groups, total }: Given) {
  const all = (groups as Given[]).flatMap(({ title, items }) => (items as Given[]).map((each) => ({ ...each, group: title as string | undefined })) as (Given & { group?: string })[])
  const hour = (when: unknown) => (typeof when === 'string' && when.length > 10 ? new Date(when) : null)
  const things = all.map(({ title, time, until, done, group }) => {
    const [begins, ends] = [hour(time), hour(until)]
    const isEnd = begins !== null && ends !== null && ends >= begins
    const isPast = begins !== null && (isEnd ? ends <= NOW : all.some((other) => { const next = hour(other.time); return next !== null && next > begins && next <= NOW }))
    const isAway = time !== undefined && dayOf(time) !== dayOf(day)
    const when = isAway ? dayOf(time) : begins && begins.toTimeString().slice(0, 5)
    return { title: title as string, group: group ?? null, done: done === true, isPast, begins, isNow: done !== true && isEnd && begins <= NOW && NOW < ends, when }
  })
  const [done, count] = [things.filter((each) => each.done).length, Math.max(things.length, (total as number) ?? 0)]
  return { things, count, done, left: count - done, on: dayOf(day) === dayOf(NOW.toISOString()) ? 'Today' : dayOf(day) }
}
// The one of them that leads: of those under way the one that began last, or the
// first that is not past, or the first, of those not done; or none.
function nextOf(things: ReturnType<typeof thingsOf>['things']) {
  const undone = things.filter((each) => !each.done)
  const latest = Math.max(...undone.map(({ isNow, begins }) => (isNow ? begins!.getTime() : -Infinity)))
  return undone.find(({ isNow, begins }) => isNow && begins!.getTime() === latest) ?? undone.find(({ isPast }) => !isPast) ?? undone[0]
}
const more = (many: number) => `${many} more item${many === 1 ? '' : 's'}`
const items = (many: number) => `${many} item${many === 1 ? '' : 's'}`

// What is heard of a day beside its rows, or "" where its panel shows none.
export function tally(panel: Given): string {
  const [first] = leading(panel)
  if (first?.kind !== 'schedule' || isStated(panel)) return ''
  const { things, count, done, left } = thingsOf(first)
  if (left && done === things.length) return `${more(left)}, ${items(done)} done.`
  return left ? `${left} left${done ? `, ${done} done` : ''}.` : `All done, ${items(count)}.`
}
// Whether the state of its tool comes first; and the blocks that a glance leads
// with: none, of a day that has ended and could not be read again.
const isStated = ({ tool, state }: Given) => Boolean(tool && state && state !== 'connected')
const leading = (panel: Given): Given[] => {
  const held = blocksOf(panel)
  return panel.failure && held[0]?.kind === 'schedule' && (held[0].day as string) < '2027-04-15' ? [] : held
}

// What the rule says leads a panel: worked out here by itself, a line for
// each part of the rule.
export function rule(panel: Given): Given {
  const { tool, state, lead } = panel
  const held = leading(panel)
  const [first] = held
  const alone = isAlone(held)
  const lost = isLost(panel) ? unread(panel) : null
  if (tool && state && state !== 'connected') return { kind: 'status', text: STATES[state as string] ?? state, note: lost }
  if (tool && state && (alone || !blocksOf(panel).length)) return { kind: 'status', tone: 'good', text: 'Connected', note: lost ?? first?.text ?? null }
  if (!first) return { kind: 'nothing', text: unread(panel) ?? 'Nothing to show.' }
  if (first.kind === 'text') return { kind: 'line', text: first.text }
  if (first.kind === 'questions') {
    const [next] = waiting(first.items)
    return next ? { kind: 'item', by: 'title', title: next.question, note: null } : { kind: 'line', text: `${(first.items as Given[]).length} answered` }
  }
  if (first.kind === 'status') return { kind: 'status', tone: first.tone, text: first.text, note: first.note ?? null }
  if (first.kind === 'meter') return { kind: 'share', label: first.label, value: Math.round((first.share as number) * 100) }
  if (first.kind === 'pairs') return { kind: 'pair', name: (first.pairs as Given[])[0].name }
  if (first.kind === 'schedule') {
    const { things, count, done, left } = thingsOf(first)
    const next = nextOf(things)
    if (!next) return { kind: 'turn', when: null, title: left ? more(left) : 'All done', note: left ? `${items(done)} done` : items(count) }
    if (next.isNow && !panel.failure) return { kind: 'turn', when: 'Now', title: next.title }
    return { kind: 'turn', when: next.when, title: next.title, note: next.when === null ? next.group : null }
  }
  const [{ title, note, ...rest }] = first.items as Given[]
  return { kind: 'item', by: lead === 'who' || ((lead === 'time' || lead === 'picture') && rest[lead]) ? lead : 'title', title, note: note ?? null }
}

// Why, whole, under the words that say a panel could not be read, where those
// are there and there are words for why; or null.
export function cause(panel: Given): string | null {
  const [says, why, { text, note }] = [unread(panel), failed(panel), rule(panel)]
  return says !== null && why !== says && (text === says || note === says) ? why : null
}

// The rows a wide tile of a panel shows in place of what leads it, each by
// what it says first, and what the row under them says, or "" where there is
// none: how many more there are, of those it holds or, where its source counts
// more than those, of what that counts, and how many are answered, each by
// what the block is of; or null where it shows what leads: the panel asks for none, its first
// block has none, or the state of its tool comes first. `most` is how many of the
// rows it asks for they have: of a day all, for two of its things each.
export function rowsOf(panel: Given): { rows: string[]; rest: string; most: number } | null {
  const [first] = leading(panel)
  const { rows: most, count } = panel
  if (!most || isStated(panel) || !['list', 'questions', 'schedule'].includes(first?.kind as string)) return null
  if (first.kind === 'schedule') {
    const { things, count: all, on } = thingsOf(first)
    const lines = 2 * (most as number)
    const room = all === things.length && all <= lines ? lines : lines - 1
    // Those that go before the others, in the order of the day: what is not past;
    // or, where all of it is, what there is from the first that is not done on.
    // Those that are past are left out from the first on, and only once those are
    // all out are any of the rest, from the last back; and what leads never is.
    const isFirst = things.some(({ isPast }) => !isPast) ? things.map(({ isPast }) => !isPast) : things.map((_, at) => things.slice(0, at + 1).some(({ done }) => !done))
    const next = nextOf(things)
    const places = [...things.keys()].filter((at) => things[at] !== next)
    const out = [...places.filter((at) => !isFirst[at]), ...places.filter((at) => isFirst[at]).reverse()].slice(0, Math.max(0, things.length - room))
    const over = things.filter((_, at) => !out.includes(at))
    const under = things.filter((each) => !over.includes(each))
    const done = under.filter((each) => each.done).length
    const left = all - over.length - done
    return { rows: over.map(({ when }) => when ?? on), rest: [left && more(left), done && (left ? `${done} done` : `${items(done)} done`)].filter(Boolean).join(' · '), most: most as number }
  }
  const each = first.items as Given[]
  const asked = first.kind === 'questions' ? waiting(each) : each
  const inTurn = [...asked, ...each.filter((one) => !asked.includes(one))]
  const [over, under] = [inTurn.slice(0, most as number), inTurn.slice(most as number)]
  const left = under.filter((each) => asked.includes(each)).length
  const past = left && Math.max(asked.length, (count as number) || 0) - over.filter((each) => asked.includes(each)).length
  const answered = under.length - left
  const word = (many: number) => `${first.kind === 'list' ? 'item' : 'question'}${many === 1 ? '' : 's'}`
  return { rows: over.map(({ title, question }) => (title ?? question) as string), rest: [past && `${past} more ${word(past)}`, answered && `${answered}${past ? '' : ` ${word(answered)}`} answered`].filter(Boolean).join(' · '), most: over.length }
}

// Every string of a panel, however deep.
const stringsOf = (given: unknown): string[] => (typeof given === 'string' ? [given] : given && typeof given === 'object' ? Object.values(given).flatMap(stringsOf) : [])

// The words that may join a panel's own: those of the sentences' table; a
// day, a month, an hour, a count and a share; for a panel that holds
// nothing, that it does; for one in which things wait, that they are for the
// user; for questions, that they are answered; for a day, what is under way and
// until when, and how many are left and done; and how old a thing is.
const JOINING = [
  ...['Next', 'more', 'Resets', 'at', 'today', 'tomorrow', 'yesterday', 'Today', 'Tomorrow', 'Yesterday', 'Nothing', 'to', 'show', 'for', 'you', 'answered'],
  ...['until', 'left', 'done', 'All', 'item', 'items'],
  ...['As', 'of', 'just', 'now', 'ago', ...['minute', 'hour', 'day', 'week', 'month', 'year'].flatMap((unit) => [unit, `${unit}s`])],
  ...['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
  ...['Jan', 'Feb', 'Mar', 'Apr', 'Jun', 'Jul', 'Aug', 'Sept', 'Oct', 'Nov', 'Dec'],
  ...['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'],
]

// The words of `said`, whole, that are neither the panel's own, its tool's
// state among them, nor among those that join them, `more` of which the
// surface may have of its own.
const wordsIn = (said: string): string[] => said.replace(/[\u2068\u2069]/g, '').match(/[\p{L}\p{N}]+/gu) ?? []
export function strangeWords(given: Given, said: string, more: readonly string[] = []): string[] {
  const own = [...stringsOf(given), ...(typeof given.state === 'string' ? [STATES[given.state] ?? given.state] : [])]
  const known = new Set([...own.flatMap(wordsIn), ...JOINING, ...more])
  return wordsIn(said).filter((each) => !known.has(each) && !/^\d+(?:m|h|d|w|mo|y)?$/.test(each))
}

export const UNHEARD: Unheard[] = Object.entries(FIELDS).flatMap(([kind, fields]) =>
  ['title', 'time', 'who', 'picture', null, word()].flatMap((lead) =>
    [null, ...Object.keys(STATES), word()].flatMap((state) => [null, ...OF_THE_PANEL, ...fields].map((without) => ({ kind, lead, state, without })))),
)
