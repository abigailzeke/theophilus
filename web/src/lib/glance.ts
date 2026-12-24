// A panel at a glance: what a small surface, as a tile of the board, says of
// it, drawn from this and from nothing else. It is words and facts, and
// never a class, an icon or a size, which are the drawing's.
//
// glanceOf() is made of what the panel is given with (lib/dashboard.ts) and
// knows none by its name, so that a tool the App has never heard of is said
// as every other is. What leads is the one thing worth a glance, by the
// first of these that is so:
// - the panel's tool is in a state that comes first: any but connected, or
//   connected where the panel holds nothing, or one line of text alone,
//   which is then its second line;
// - the panel holds a block, and the first of them leads: a list by the
//   field its panel names, or by its title where its first item has none of
//   that field; a meter by its share; a status by its text; pairs by the
//   first of them; questions by the first that waits for the user, as a
//   list by its title, or, where none does, by how many are answered; and a
//   line of text as itself;
// - it holds none, and says so, or why it could not be filled.
//
// Its ground is what its state is worth in colour: `wanting` for a tool that
// needs the user; `wrong` for a status that is wrong, that of a tool that
// failed among them; `well` for a status of the server's own that is good,
// where no later read of it failed; and `plain` for the rest: a connected
// tool, since that one is connected is no news, and a panel that could not
// be read, since that is said of it, and is no state of its own.
//
// How many things in it wait for the user is what its source counts, and is
// counted from no block here.
//
// Its sentence is what a screen reader hears after the panel's title: how
// many things wait; the panel's own words, each isolated, and the joining
// words of W.dashboard; where the panel could not be filled, why, after
// them, so that what it showed before is not heard as what it holds now;
// and how old that is.

import { shareReading } from './context'
import { inTurn, onlyLine, sentenceFor, stateFirst, type Block, type ListLead, type ReadPanel, type Tone } from './dashboard'
import { momentParts, momentWords, type Moment, type MomentParts } from './moments'
import type { Kind, Mark } from './panel-mark'
import { relativeTime } from './relative'
import { W, endsSentence, isolated } from './words'

// A second line: what is said of a time, as "Next update" or "Resets", and
// the time; or either alone.
interface SecondLine {
  note: string | null
  time: MomentParts | null
}

// What leads, by its kind. Of a list's first item, `by` is the field that
// is large, which the item always has, and the rest of it stands beside.
export type Lead =
  | { kind: 'item'; by: ListLead; title: string; note: string | null; detail: string | null; time: MomentParts | null; picture: string | null }
  | ({ kind: 'share'; label: string; value: number; filled: number; says: string } & SecondLine)
  | ({ kind: 'status'; tone: Tone; text: string } & SecondLine)
  | { kind: 'pair'; name: string; value: string | MomentParts }
  | { kind: 'line'; text: string }
  | { kind: 'nothing'; text: string }

export type Ground = 'well' | 'wanting' | 'wrong' | 'plain'

// What follows the lead: words, and when they are, or the name of what they
// say.
interface Following {
  title: string
  time: MomentParts | null
  name: string | null
}

export interface Glance {
  title: string
  mark: Mark
  kind: Kind | null
  lead: Lead
  // What follows the lead, in order: the list's items after the first, or
  // the questions that wait after it; or, where the first block is neither,
  // what the second holds, where that is a list or pairs.
  after: Following[]
  // How many rows of its first block a wide tile shows, or null where it
  // shows its lead: the panel asks for none, that block has none, or the
  // state of its tool comes first.
  rows: number | null
  // How many things in it wait for the user, or null.
  count: number | null
  // The time that what it shows is of, where that is not now: as the server
  // gives it, or, once it could not be read again, when it was read.
  asOf: Date | null
  ground: Ground
  // Whether the panel says no more than that its tool is there, or turned
  // off, or not checked yet, or than one line of the server's own, as "No
  // files yet.", with nothing in it waiting: none of that is news.
  brief: boolean
  // Whether it is that line of the server's own.
  quiet: boolean
  // Why the panel could not be filled the last time it was read, in words,
  // or null. What it showed before stays, and leads.
  failure: string | null
  sentence: string
  // The sentence without the panel's own words, for a surface where those
  // are heard by themselves: how many things wait, why it is not newer and
  // how old it is; or "" where there is none of these to say.
  standing: string
}

export function glanceOf(panel: ReadPanel, now: Date): Glance {
  const { title, mark, kind, count } = panel
  const line = onlyLine(panel)
  const failure = panel.failure === null ? null : sentenceFor(panel.failure, W.dashboard.notFilledFor, panel.at ? W.dashboard.notRefreshed : W.dashboard.notLoaded)
  const state = stateFirst(panel)
  // A connected tool's one line stands under its state.
  const [first, second]: (Block | undefined)[] = state ? [{ ...state, note: state.tone === 'good' ? line : null }] : panel.blocks
  const lead: Lead = first ? leadOf(first, panel.lead, now) : { kind: 'nothing', text: failure ?? W.dashboard.nothing }
  const after = afterOf(first, now) ?? footOf(second, now)
  const rows = first?.kind === 'list' || first?.kind === 'questions' ? panel.rows : null
  const asOf = panel.asOf ?? (failure !== null && first ? panel.at : null)
  const brief = count === null && (state ? state.tone === 'good' || state.tone === 'waiting' : panel.tool === null && line !== null)

  const waits = count === null ? null : closed(W.dashboard.forYou(count))
  const said = sentenceOf(lead, after, SAY_WHEN.has(panel.lead), isNext(first))
  // Of a panel that holds nothing, why leads, and is said already.
  const why = first ? failure : null
  const since = asOf && closed(W.dashboard.asOf(relativeTime(asOf, now, 'behind').long))
  return { title, mark, kind, lead, after, rows, count, asOf, ground: groundOf(panel, lead), brief, quiet: brief && !state, failure, sentence: joined(waits, said, why, since), standing: joined(waits, why, since) }
}

// How old what a panel shows is, in full, as "As of today at 06:10", for a
// surface with the room for it.
export const asOfWords = (time: Date, now: Date): string => W.dashboard.asOf(momentWords({ date: time, whole: false }, now, { ...spoken, at: W.dashboard.at }))

// Whether the second item of a list comes after the first in time, so that
// it is what is next, and not only what follows in the list. One with no
// time never does.
function isNext(block: Block | undefined): boolean {
  const [one, other] = block?.kind === 'list' ? block.items : []
  return Boolean(one?.time && other?.time && other.time.date > one.time.date)
}

const apart = (time: Moment | null, now: Date) => time && momentParts(time, now, W.dashboard)

// What follows the lead in the block it is of, or null for a block that is
// led by the whole of it.
function afterOf(block: Block | undefined, now: Date): Following[] | null {
  if (block?.kind === 'list') return block.items.slice(1).map(({ title, time }) => ({ title, time: apart(time, now), name: null }))
  if (block?.kind === 'questions') return block.items.filter(({ answered }) => !answered).slice(1).map(({ question }) => ({ title: question, time: null, name: null }))
  return null
}

// What a second block holds, under the first: a list's items, each by its
// detail, or by when it is; and pairs, each value by its name.
function footOf(block: Block | undefined, now: Date): Following[] {
  if (block?.kind === 'list') return block.items.map(({ title, detail, time }) => ({ title, time: detail === null ? apart(time, now) : null, name: detail }))
  if (block?.kind === 'pairs') return block.pairs.map(({ name, value }) => ({ title: typeof value === 'string' ? value : timed(momentParts(value, now, W.dashboard)), time: null, name }))
  return []
}

function leadOf(block: Block, by: ListLead, now: Date): Lead {
  switch (block.kind) {
    case 'text':
      return { kind: 'line', text: block.text }
    case 'questions': {
      const [{ question, answered }] = inTurn(block.items)
      return answered ? { kind: 'line', text: W.dashboard.answeredCount(block.items.length) } : { kind: 'item', by: 'title', title: question, note: null, detail: null, time: null, picture: null }
    }
    case 'list': {
      const [item] = block.items
      const lacks = (by === 'time' || by === 'picture') && item[by] === null
      return { kind: 'item', by: lacks ? 'title' : by, ...item, time: apart(item.time, now) }
    }
    case 'pairs': {
      const [{ name, value }] = block.pairs
      return { kind: 'pair', name, value: typeof value === 'string' ? value : momentParts(value, now, W.dashboard) }
    }
    case 'meter':
      return { kind: 'share', label: block.label, ...shareReading(block.share), note: block.resetsAt && W.dashboard.resets, time: apart(block.resetsAt, now) }
    case 'status':
      return { ...block, time: apart(block.time, now) }
  }
}

function groundOf({ tool, failure }: ReadPanel, lead: Lead): Ground {
  const tone = lead.kind === 'status' ? lead.tone : null
  if (tone === 'wanting' || tone === 'wrong') return tone
  return tone === 'good' && tool === null && failure === null ? 'well' : 'plain'
}

// The sentence. Whatever ends one by itself, as a question does, is given no
// stop, and what follows it begins a sentence of its own.
const { spoken } = W.dashboard
const closed = (words: string) => (endsSentence(words) ? words : `${words}.`)
const joined = (...sentences: (string | null)[]) => sentences.filter((each) => each !== null).join(' ')

// A time at a sentence's start, "Today at 18:30", and among other words,
// "today at 18:30".
const NAMED = new Map<string, string>([[W.dashboard.today, spoken.today], [W.dashboard.yesterday, spoken.yesterday], [W.dashboard.tomorrow, spoken.tomorrow]])
export const timed = ({ day, hour }: MomentParts): string => (hour === null ? day : W.dashboard.at(day, hour))
export const within = ({ day, hour }: MomentParts): string => timed({ day: NAMED.get(day) ?? day, hour })

function dated(name: string, time: MomentParts | null): string {
  if (!time) return closed(name)
  return endsSentence(name) ? `${name} ${timed(time)}.` : `${spoken.dated(name, within(time))}.`
}

function secondLine({ note, time }: SecondLine): string[] {
  if (note === null) return time ? [`${timed(time)}.`] : []
  return [time ? `${isolated(note)} ${within(time)}.` : closed(isolated(note))]
}

// The leads a panel may name whose sentence says the first item's time,
// whether or not that item has the field that leads. After a title that
// leads, a question say, it would be heard as the answer.
const SAY_WHEN: ReadonlySet<ListLead> = new Set<ListLead>(['time', 'picture'])

// `when` is whether the first item's time is said, and `next` whether the
// one after it is what is next.
function sentenceOf(lead: Lead, after: readonly Following[], when: boolean, next: boolean): string {
  switch (lead.kind) {
    case 'nothing':
      return lead.text
    case 'line':
      return closed(isolated(lead.text))
    case 'pair':
      return closed(spoken.of(isolated(lead.name), typeof lead.value === 'string' ? isolated(lead.value) : within(lead.value)))
    case 'share':
      return [closed(spoken.of(isolated(lead.label), lead.says)), ...secondLine(lead)].join(' ')
    case 'status':
      return [closed(isolated(lead.text)), ...secondLine(lead)].join(' ')
    case 'item': {
      const [name, [second]] = [isolated(lead.title), after]
      const wrote = lead.by === 'who' && lead.note !== null ? spoken.of(name, isolated(lead.note)) : name
      const said = when ? dated(name, lead.time) : closed(wrote)
      if (!second) return said
      if (lead.by !== 'time') return `${said} ${spoken.more(after.length)}.`
      const following = isolated(second.title)
      return `${said} ${dated(next ? spoken.next(following) : following, second.time)}`
    }
  }
}
