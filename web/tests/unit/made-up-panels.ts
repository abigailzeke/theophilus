// Panels of tools the App has never heard of, for every test that holds
// something of any panel: each made up as the test runs, of words drawn at
// random, as the server would answer it. UNHEARD is every one there is to
// make: each kind of block at its head, or none; each lead; each state of a
// tool; and each field left out in turn. madeUp() makes one, a different one
// each time it is called, so that nothing can be written for it; a test that
// fails says the panel it was given, whole. rule() says what leads it, and
// strangeWords() which words of what was drawn or said are neither its own
// nor the App's joining ones.

import { MARKS } from '../../src/lib/panel-mark'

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

// Each kind of block, whole, with every field the kind may have.
const item = () => ({ title: words(), note: words(), detail: words(), time: time(), picture: `${word()}/${word()}.png` })
const WHOLE: Record<string, () => Given> = {
  text: () => ({ text: words() }),
  list: () => ({ items: Array.from({ length: 1 + random(10) }, item) }),
  questions: () => ({ items: Array.from({ length: 1 + random(10) }, (_, at) => ({ number: at + 1, asks: oneOf(['answer', 'review', 'comment', word()]), question: words(), suggestion: words(), why: words(), file: `${word()}/${word()}.png`, file_name: words(), picture: `${word()}/${word()}.png`, changed: time(), time: time() })) }),
  pairs: () => ({ pairs: Array.from({ length: 1 + random(10) }, () => (random(2) ? { name: words(), value: words() } : { name: words(), time: time() })) }),
  meter: () => ({ label: words(), share: random(1001) / 1000, resets_at: time() }),
  status: () => ({ tone: oneOf(['good', 'waiting', 'wrong']), text: words(), note: words(), time: time() }),
}
const FIELDS: Record<string, readonly string[]> = { none: [], text: ['text'], list: ['title', 'note', 'detail', 'time', 'picture'], questions: ['number', 'asks', 'question', 'suggestion', 'why', 'file', 'file_name', 'picture', 'changed', 'time'], pairs: ['name', 'value', 'time'], meter: ['label', 'share', 'resets_at'], status: ['tone', 'text', 'note', 'time'] }
const OF_THE_PANEL = ['mark', 'lead', 'tool', 'state'] as const
const FAILURES: Record<string, string> = { memory_unavailable: 'The memory is unavailable.', queue_unread: 'The work queue cannot be read.', unreachable: 'The server is not responding.', settings_unreadable: 'The settings file cannot be read.' }
// Why a panel is said not to have been filled, or null.
export const failed = ({ failure, at = NOW }: Given) => (failure ? (FAILURES[failure as string] ?? (at ? 'Could not refresh.' : 'Could not load this panel.')) : null)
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
  const panel: Given = { id: `${word()}:${word()}`, title: words(), mark: oneOf([...MARKS, word()]), lead, tool: `${word()}:${word()}`, state, shown: true, failure: null, blocks: first ? [{ kind, ...first }, ...after] : [] }
  if (without && (OF_THE_PANEL as readonly string[]).includes(without)) delete panel[without]
  // One in four could not be filled, for a reason known or not, whether it
  // was ever read or not.
  if (!random(4)) Object.assign(panel, { failure: oneOf([...Object.keys(FAILURES), word()]), at: oneOf([NOW, null]) })
  return panel
}

// What the rule says leads a panel, from the panel as it was given: worked
// out here by itself, a line for each part of the rule.
const NEEDS: Record<string, readonly string[]> = { text: ['text'], meter: ['label', 'share'], status: ['tone', 'text'] }
export function rule(panel: Given): Given {
  const { tool, state, lead, blocks } = panel
  const held = (blocks as Given[]).filter(({ kind, ...rest }) => (NEEDS[kind as string] ?? []).every((field) => field in rest)).flatMap((block) => {
    if (block.kind === 'list') return [{ ...block, items: (block.items as Given[]).filter(({ title }) => title) }].filter(({ items }) => items.length)
    if (block.kind === 'questions') return [{ ...block, items: (block.items as Given[]).filter(({ number, question }) => number && question) }].filter(({ items }) => items.length)
    if (block.kind === 'pairs') return [{ ...block, pairs: (block.pairs as Given[]).filter(({ name, value, time }) => name && (value || time)) }].filter(({ pairs }) => pairs.length)
    return [block]
  }) as Given[]
  const [first] = held
  const alone = held.length === 1 && first.kind === 'text'
  if (tool && state && state !== 'connected') return { kind: 'status', text: STATES[state as string] ?? state, note: null }
  if (tool && state && (alone || !first)) return { kind: 'status', tone: 'good', text: 'Connected', note: first?.text ?? null }
  if (!first) return { kind: 'nothing', text: failed(panel) ?? 'Nothing to show.' }
  if (first.kind === 'text') return { kind: 'line', text: first.text }
  if (first.kind === 'questions') return { kind: 'line', text: `${(first.items as Given[]).length} for you` }
  if (first.kind === 'status') return { kind: 'status', tone: first.tone, text: first.text, note: first.note ?? null }
  if (first.kind === 'meter') return { kind: 'share', label: first.label, value: Math.round((first.share as number) * 100) }
  if (first.kind === 'pairs') return { kind: 'pair', name: (first.pairs as Given[])[0].name }
  const [{ title, note, ...rest }] = first.items as Given[]
  return { kind: 'item', by: lead === 'who' || ((lead === 'time' || lead === 'picture') && rest[lead]) ? lead : 'title', title, note: note ?? null }
}

// Every string of a panel, however deep.
const stringsOf = (given: unknown): string[] => (typeof given === 'string' ? [given] : given && typeof given === 'object' ? Object.values(given).flatMap(stringsOf) : [])

// The words that may join a panel's own: those of the sentences' table; a
// day, a month, an hour, a count and a share; for a panel that holds
// nothing, that it does; and for one that asks, that it is for the user.
const JOINING = [
  ...['Next', 'more', 'Resets', 'at', 'today', 'tomorrow', 'yesterday', 'Today', 'Tomorrow', 'Yesterday', 'Nothing', 'to', 'show', 'for', 'you'],
  ...['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
  ...['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'],
]

// The words of `said` that are neither the panel's own, its tool's state
// among them, nor among those that join them, `more` of which the surface
// may have of its own.
export function strangeWords(given: Given, said: string, more: readonly string[] = []): string[] {
  const own = [...stringsOf(given), ...(typeof given.state === 'string' ? [STATES[given.state] ?? given.state] : [])].sort((one, other) => other.length - one.length)
  const rest = own.reduce((left, words) => left.replaceAll(words, ' '), said.replace(/[\u2068\u2069]/g, ''))
  const joining = new Set([...JOINING, ...more])
  return (rest.match(/[\p{L}\p{N}]+/gu) ?? []).filter((each) => !joining.has(each) && !/^\d+$/.test(each))
}

export const UNHEARD: Unheard[] = Object.entries(FIELDS).flatMap(([kind, fields]) =>
  ['title', 'time', 'who', 'picture', null, word()].flatMap((lead) =>
    [null, ...Object.keys(STATES), word()].flatMap((state) => [null, ...OF_THE_PANEL, ...fields].map((without) => ({ kind, lead, state, without })))),
)
