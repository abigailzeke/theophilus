// Panels of tools the App has never heard of, for every test that holds
// something of any panel: each made up as the test runs, of words drawn at
// random, as the server would answer it. UNHEARD is every one there is to
// make: each kind of block at its head, or none; each lead; each state of a
// tool; and each field left out in turn, as a server that does not send it
// yet leaves it out. madeUp() makes one, a different one each time it is
// called, so that nothing can be written for it; a test that fails says the
// panel it was given, whole. rule() says what leads it, rowsOf() which rows
// a wide tile of it shows in place of that, isBrief() whether its tile is
// half as high, and strangeWords() which words of what was drawn or said are
// neither its own nor the App's joining ones.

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
}
const FIELDS: Record<string, readonly string[]> = { none: [], text: ['text'], list: ['title', 'note', 'detail', 'time', 'picture', 'tone'], questions: ['number', 'asks', 'question', 'suggestion', 'why', 'file', 'file_name', 'picture', 'changed', 'time', 'answered'], pairs: ['name', 'value', 'time'], meter: ['label', 'share', 'resets_at'], status: ['tone', 'text', 'note', 'time'] }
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
  const [thing] = ((first?.items ?? first?.pairs ?? [first]) as (Given | undefined)[])
  if (without && thing) delete thing[without]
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
    if (block.kind === 'pairs') return [{ ...block, pairs: (block.pairs as Given[]).filter(({ name, value, time }) => name && (value || time)) }].filter(({ pairs }) => pairs.length)
    return [block]
  }) as Given[]
const isAlone = (held: Given[]) => held.length === 1 && held[0].kind === 'text'
const waiting = (items: unknown) => (items as Given[]).filter(({ answered }) => answered !== true)

// What the rule says leads a panel: worked out here by itself, a line for
// each part of the rule.
export function rule(panel: Given): Given {
  const { tool, state, lead } = panel
  const held = blocksOf(panel)
  const [first] = held
  const alone = isAlone(held)
  const lost = isLost(panel) ? unread(panel) : null
  if (tool && state && state !== 'connected') return { kind: 'status', text: STATES[state as string] ?? state, note: lost }
  if (tool && state && (alone || !first)) return { kind: 'status', tone: 'good', text: 'Connected', note: lost ?? first?.text ?? null }
  if (!first) return { kind: 'nothing', text: unread(panel) ?? 'Nothing to show.' }
  if (first.kind === 'text') return { kind: 'line', text: first.text }
  if (first.kind === 'questions') {
    const [next] = waiting(first.items)
    return next ? { kind: 'item', by: 'title', title: next.question, note: null } : { kind: 'line', text: `${(first.items as Given[]).length} answered` }
  }
  if (first.kind === 'status') return { kind: 'status', tone: first.tone, text: first.text, note: first.note ?? null }
  if (first.kind === 'meter') return { kind: 'share', label: first.label, value: Math.round((first.share as number) * 100) }
  if (first.kind === 'pairs') return { kind: 'pair', name: (first.pairs as Given[])[0].name }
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
// block has none, or the state of its tool comes first.
export function rowsOf(panel: Given): { rows: string[]; rest: string } | null {
  const [first] = blocksOf(panel)
  const { rows: most, tool, state, count } = panel
  if (!most || (tool && state && state !== 'connected') || (first?.kind !== 'list' && first?.kind !== 'questions')) return null
  const items = first.items as Given[]
  const asked = first.kind === 'questions' ? waiting(items) : items
  const inTurn = [...asked, ...items.filter((each) => !asked.includes(each))]
  const [over, under] = [inTurn.slice(0, most as number), inTurn.slice(most as number)]
  const left = under.filter((each) => asked.includes(each)).length
  const more = left && Math.max(asked.length, (count as number) || 0) - over.filter((each) => asked.includes(each)).length
  const answered = under.length - left
  const word = (many: number) => `${first.kind === 'list' ? 'item' : 'question'}${many === 1 ? '' : 's'}`
  return { rows: over.map(({ title, question }) => (title ?? question) as string), rest: [more && `${more} more ${word(more)}`, answered && `${answered}${more ? '' : ` ${word(answered)}`} answered`].filter(Boolean).join(' · ') }
}

// Whether a panel's tile is half as high: nothing in it waits, and it says no
// more than that its tool is there, or off, or not known, or, with no tool,
// than one line; and not that nothing of it could be loaded.
export function isBrief(panel: Given): boolean {
  const { tool, state, count } = panel
  const held = blocksOf(panel)
  if (count || isLost(panel)) return false
  if (!tool) return isAlone(held)
  return Boolean(state) && !['needs sign-in', 'failed'].includes(state as string) && (state !== 'connected' || !held.length || isAlone(held))
}

// Every string of a panel, however deep.
const stringsOf = (given: unknown): string[] => (typeof given === 'string' ? [given] : given && typeof given === 'object' ? Object.values(given).flatMap(stringsOf) : [])

// The words that may join a panel's own: those of the sentences' table; a
// day, a month, an hour, a count and a share; for a panel that holds
// nothing, that it does; for one in which things wait, that they are for the
// user; for questions, that they are answered; and how old a thing is.
const JOINING = [
  ...['Next', 'more', 'Resets', 'at', 'today', 'tomorrow', 'yesterday', 'Today', 'Tomorrow', 'Yesterday', 'Nothing', 'to', 'show', 'for', 'you', 'answered'],
  ...['As', 'of', 'just', 'now', 'ago', ...['minute', 'hour', 'day', 'week', 'month', 'year'].flatMap((unit) => [unit, `${unit}s`])],
  ...['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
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
