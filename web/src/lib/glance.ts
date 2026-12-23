// A panel at a glance: what a small surface says of it, a tile of the board
// or a capsule over the conversation, each drawn from this and from nothing
// else. It is words and facts, and never a class, an icon or a size, which
// are the drawing's.
//
// glanceOf() is made of what the panel is given with (lib/dashboard.ts) and
// knows none by its name, so that a tool the App has never heard of is said
// as every other is. What leads is the one thing worth a glance, by the
// first of these that is so:
// - the panel's tool is in a state that comes first: any but connected, or
//   connected where the panel holds one line of text alone, which is then
//   its second line;
// - the panel holds a block, and the first of them leads: a list by the
//   field its panel names, or by its title where its first item has none of
//   that field; a meter by its share; a status by its text; pairs by the
//   first of them; and a line of text as itself;
// - it holds none, and says so, or why it could not be filled.
//
// Its ground is what its state is worth in colour: `well` for a status of
// the server's own that is good; `wanting` for a tool that needs the user;
// `wrong` for a failure; and `plain` for the rest, a connected tool among
// them, since that a tool is connected is no news.
//
// Its sentence is what a screen reader hears after the panel's title: the
// panel's own words, each isolated, and the joining words of W.dashboard.

import { shareReading } from './context'
import { onlyLine, sentenceFor, stateFirst, type Block, type ListLead, type Panel, type Tone } from './dashboard'
import { momentParts, type Moment, type MomentParts } from './moments'
import type { Mark } from './panel-mark'
import { W, isolated } from './words'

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

export function glanceOf(panel: Panel, now: Date): Glance {
  const line = onlyLine(panel)
  const failure = panel.failure === null ? null : sentenceFor(panel.failure, W.dashboard.notRefreshedFor, W.dashboard.notRefreshed)
  const state = stateFirst(panel)
  // A connected tool's one line stands under its state.
  const first: Block | undefined = state ? { ...state, note: state.tone === 'good' ? line : null } : panel.blocks[0]
  const lead: Lead = first ? leadOf(first, panel.lead, now) : { kind: 'nothing', text: failure ?? W.dashboard.nothing }
  const after = first?.kind === 'list' ? first.items.slice(1).map(({ title, time }) => ({ title, time: apart(time, now) })) : []
  return { title: panel.title, mark: panel.mark, lead, after, ground: groundOf(panel, lead), quiet: panel.tool === null && line !== null, failure, sentence: sentenceOf(lead, after) }
}

const apart = (time: Moment | null, now: Date) => time && momentParts(time, now, W.dashboard)

function leadOf(block: Block, by: ListLead, now: Date): Lead {
  switch (block.kind) {
    case 'text':
      return { kind: 'line', text: block.text }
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

function groundOf({ tool, failure }: Panel, lead: Lead): Ground {
  const tone = lead.kind === 'status' ? lead.tone : null
  if (tone === 'wanting') return 'wanting'
  if (failure !== null || tone === 'wrong') return 'wrong'
  return tone === 'good' && tool === null ? 'well' : 'plain'
}

// The sentence. Whatever ends one by itself, as a question does, is given
// no stop, and what follows it begins a sentence of its own.
const { spoken } = W.dashboard
const ends = (words: string) => /[.?!…]\u2069?$/.test(words)
const closed = (words: string) => (ends(words) ? words : `${words}.`)

// A time at a sentence's start, "Today at 18:30", and among other words,
// "today at 18:30".
const NAMED = new Map<string, string>([[W.dashboard.today, spoken.today], [W.dashboard.yesterday, spoken.yesterday], [W.dashboard.tomorrow, spoken.tomorrow]])
const timed = ({ day, hour }: MomentParts) => (hour === null ? day : W.dashboard.at(day, hour))
const within = ({ day, hour }: MomentParts) => timed({ day: NAMED.get(day) ?? day, hour })

function dated(name: string, time: MomentParts | null): string {
  if (!time) return closed(name)
  return ends(name) ? `${name} ${timed(time)}.` : `${spoken.dated(name, within(time))}.`
}

function secondLine({ note, time }: SecondLine): string[] {
  if (note === null) return time ? [`${timed(time)}.`] : []
  return [time ? `${isolated(note)} ${within(time)}.` : closed(isolated(note))]
}

function sentenceOf(lead: Lead, after: Glance['after']): string {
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
      const [name, [next]] = [isolated(lead.title), after]
      const wrote = lead.by === 'who' && lead.note !== null ? spoken.of(name, isolated(lead.note)) : name
      const said = lead.by === 'who' ? closed(wrote) : dated(name, lead.time)
      if (!next) return said
      return `${said} ${lead.by === 'time' ? dated(spoken.next(isolated(next.title)), next.time) : `${spoken.more(after.length)}.`}`
    }
  }
}
