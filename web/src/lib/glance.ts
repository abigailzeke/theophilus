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
//   first of them; questions by how many wait for the user; and a line of
//   text as itself;
// - it holds none, and says so, or why it could not be filled.
//
// Its ground is what its state is worth in colour: `wanting` for a tool that
// needs the user; `wrong` for a status that is wrong, that of a tool that
// failed among them, and for a panel that could not be filled and has
// nothing to show; `well` for a status of the server's own that is good,
// where no later read of it failed; and `plain` for the rest: a connected
// tool, since that one is connected is no news, and a panel that could not
// be read again and still shows what it held, since that is not what failed.
//
// Its sentence is what a screen reader hears after the panel's title: the
// panel's own words, each isolated, and the joining words of W.dashboard;
// the first question after how many there are; and, where the panel could
// not be filled, why, at its end, so that what it showed before is not heard
// as what it holds now.

import { shareReading } from './context'
import { onlyLine, stateFirst, type Block, type ListLead, type ReadPanel, type Tone } from './dashboard'
import { momentParts, type Moment, type MomentParts } from './moments'
import type { Mark } from './panel-mark'
import { W, conversationShut, endsSentence, isolated, sentenceFor } from './words'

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

export interface Glance {
  title: string
  mark: Mark
  lead: Lead
  // The list's items after the first, in order.
  after: { title: string; time: MomentParts | null }[]
  ground: Ground
  // Whether the panel is one of the server's own with no more to say than
  // a line, as "No files yet."
  quiet: boolean
  // Why the panel could not be filled the last time it was read, in words,
  // or null. What it showed before stays, and leads.
  failure: string | null
  sentence: string
}

// Why a panel could not be filled, in words: of a conversation that cannot
// be read, those the conversation itself is shown with.
function failureOf({ failure, reason, at }: ReadPanel): string | null {
  if (failure === null) return null
  if (failure === 'conversation_unavailable') return conversationShut(reason ?? '')
  return sentenceFor(failure, W.dashboard.notFilledFor, at ? W.dashboard.notRefreshed : W.dashboard.notLoaded)
}

export function glanceOf(panel: ReadPanel, now: Date): Glance {
  const line = onlyLine(panel)
  const failure = failureOf(panel)
  const state = stateFirst(panel)
  // A connected tool's one line stands under its state.
  const first: Block | undefined = state ? { ...state, note: state.tone === 'good' ? line : null } : panel.blocks[0]
  const lead: Lead = first ? leadOf(first, panel.lead, now) : { kind: 'nothing', text: failure ?? W.dashboard.nothing }
  const items = first?.kind === 'list' ? first.items : []
  const after = items.slice(1).map(({ title, time }) => ({ title, time: apart(time, now) }))
  const said = first?.kind === 'questions' ? asking(first) : sentenceOf(lead, after, SAY_WHEN.has(panel.lead), isLater(items[1]?.time, items[0]?.time))
  const sentence = failure !== null && first ? `${closed(said)} ${failure}` : said
  return { title: panel.title, mark: panel.mark, lead, after, ground: groundOf(panel, lead), quiet: panel.tool === null && line !== null, failure, sentence }
}

// Whether a time comes after another, which a missing one never does.
const isLater = (time: Moment | null | undefined, than: Moment | null | undefined): boolean => Boolean(time && than && time.date > than.date)

const apart = (time: Moment | null, now: Date) => time && momentParts(time, now, W.dashboard)

function leadOf(block: Block, by: ListLead, now: Date): Lead {
  switch (block.kind) {
    case 'text':
      return { kind: 'line', text: block.text }
    case 'questions':
      return { kind: 'line', text: W.dashboard.forYou(block.items.length) }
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
  if (lead.kind === 'nothing') return failure === null ? 'plain' : 'wrong'
  const tone = lead.kind === 'status' ? lead.tone : null
  if (tone === 'wanting' || tone === 'wrong') return tone
  return tone === 'good' && tool === null && failure === null ? 'well' : 'plain'
}

// The sentence. Whatever ends one by itself, as a question does, is given no
// stop, and what follows it begins a sentence of its own.
const { spoken } = W.dashboard
const closed = (words: string) => (endsSentence(words) ? words : `${words}.`)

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

// How many questions wait, and the first of them.
const asking = ({ items }: Extract<Block, { kind: 'questions' }>) => `${closed(W.dashboard.forYou(items.length))} ${closed(isolated(items[0].question))}`

// The leads a panel may name whose sentence says the first item's time,
// whether or not that item has the field that leads. After a title that
// leads, a question say, it would be heard as the answer.
const SAY_WHEN: ReadonlySet<ListLead> = new Set<ListLead>(['time', 'picture'])

// `when` is whether the first item's time is said, and `isNext` whether the
// second item's comes after it, so that it is what is next, and not only
// what follows in the list.
function sentenceOf(lead: Lead, after: Glance['after'], when: boolean, isNext: boolean): string {
  switch (lead.kind) {
    case 'nothing':
      return lead.text
    case 'line':
      return isolated(lead.text)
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
      return `${said} ${dated(isNext ? spoken.next(following) : following, second.time)}`
    }
  }
}
