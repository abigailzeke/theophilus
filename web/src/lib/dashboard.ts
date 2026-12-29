// The dashboard, as the App holds it, on the screen or not (src/dashboard.ts):
// every panel, shown or hidden, read from GET /api/dashboard and drawn from
// its blocks. The body is untrusted, so panelsOf() shapes it, and a panel, a
// block, an item or a pair not of its shape is passed over. Every string of
// one is drawn as text alone.
//
// No panel is known here by its name. What tells one from another is what
// it is given with: a word for what it is about, its mark; which field of a
// list is drawn large, its lead; how large its tile is, and how many rows
// of its first block that tile shows; the tool it shows, or none for the
// server's own data, with where that tool comes from, its kind, and its
// state; how many things in it wait for the user; and its blocks, by their
// kind. One of a service that is installed with the server has that service's
// title too, and may have an icon of its own and what it says while it holds
// nothing. A server that sends less is of an earlier version, and its panels
// are drawn all the same.
//
// createDashboard() holds the panels for every reader of them at once,
// through three functions given it, one that reads the dashboard, one that
// changes a panel, whether it is shown or its size, and one that puts the
// panels in an order, and a clock, and nothing else of the App:
// - hold() keeps the dashboard for whoever shows nothing of it, and returns the
//   function that lets go of it. The first to hold it has it read afresh, and
//   says so while it is read (`reading`), or that it could not be (`failed`, by
//   the kind in `failure`). One that holds it while another does has the panels
//   there are, which are read again behind them. A tick after none holds it,
//   every panel is let go of, and any read in flight, so that a view that closes
//   as the next one opens in its place loses nothing; nothing is asked for while
//   nothing is held;
// - open() is for a view that shows it, which holds it the same, and says what
//   there is to say of the changes that were not kept. A tick after the last
//   view has closed, whoever holds the dashboard still, what it said is let go
//   of;
// - retry() reads all of it again, as the user asks where it could not be
//   read: one that never came, which is then read as for the first time, or
//   one that is shown, which is `refreshing` until the answer, or until it is
//   said that none comes. No other read is, so that what asked for this one can
//   be held;
// - refresh() reads it again, as a notice asks, with the panels kept as
//   they are shown until the answer comes. Given a panel's ID, as its own
//   control asks, that panel is `refreshing` as the whole is by retry(). The
//   server gives every panel in one answer, so each is as fresh as the one
//   asked for, and one that does not come is every panel's `failure`;
// - reached() says that the server is reached again, as the stream of notices
//   opens. What could not be read is then read at once, and nothing else is;
// - choose() shows or hides a panel, at once, which is `saving` until the
//   server has answered;
// - resize() gives a panel a size, at once, and the panel is not `saving` by it;
// - arrange() puts the panels in the order of the IDs given, at once, and is
//   told which panel was moved to make it;
// - again() asks once more for each change that the server did not keep, of
//   the panels as they are given by then, but for one of a panel that has gone;
// - tellGone() has it said that a panel has gone which a view was brought back
//   to, by its ID, and found shown no more;
// - noted() lets go of what is said of a panel that has gone, once the user has
//   seen it;
// - lapsed() says whether what is shown is over since it was last asked for,
//   which no notice tells: a share's window that has started again, or a day that
//   has ended by this device's clock. So each is asked for once more by a view
//   that is open, and no more by it where that fails, since such a read is made
//   again by itself; and a day that has ended and is what comes back, as from a
//   server whose clock is a little behind, or one with nothing in it, which does
//   not say which day it is, again until two minutes past midnight.
//
// `waiting` is how many things wait for the user in all the panels together,
// each by its source's own count: of those shown alone, since a panel that is
// hidden holds nothing. And `saving` is whether any change has no answer yet,
// whatever it is of.
//
// A change is of one thing about one panel, whether it is shown or its size, or
// of the order of them all, and holds what it is of and what it sets. So a size
// and a hide of one panel are two changes, of which neither says how the other
// ended nor takes its place.
//
// What is given is what the server last confirmed, with every change it has not
// answered yet, a choice, a size or an order, made on it in the order they were
// asked for. So a change is there as it is asked for; an answer that comes late
// undoes none that was asked for since; and one that the server did not keep is
// gone from what is given, with the others still there. They go to the server
// one at a time, in that order, since each answer is the whole dashboard, and
// whoever has asked for one may let go of the dashboard: it is sent all the
// same, and is there as the dashboard is held again. A choice of what is given
// already is none, and so is a size. Of orders that wait one after another the
// last alone is sent, since each is the whole order, with what was moved for
// any of them.
//
// A change that the server did not keep is held as that change, with why, and
// `notKept` says the last of them, until it is asked for again, by again() or
// anew, or what the server confirms has it, as after an answer that was lost.
// No other change takes it away: of an order, what was moved is asked for
// again, and never the whole of it, so that nothing kept since is undone. Where
// a later change of the same thing about the same panel, or a later order, has
// yet to be answered, that says how it ended, as it was made of it. Only a view
// that has the dashboard to show can say what was not kept, and only what one
// has said is let go of as the last view closes, whoever holds the dashboard
// still. Any other is said to the next.
//
// Of a panel that has gone nothing can be kept. That it has gone is then all
// that is said, by the title it had, whatever was asked of it, until that is
// noted, or the server has the panel again. A change of it that is refused for
// that takes the panel away at once, as an answer without it does. What else
// was not kept is said before or after, and is not let go of with it. The same
// is said, in the same way, of one that nothing was asked of and that a view
// was brought back to (`tellGone`), after every change that was not kept, and
// no more once it is shown again. While the server is not reached that alone is
// said, and nothing of a panel that has gone (`saidOf`), which then waits to
// be, and is not let go of either.
//
// A panel that is shown holds nothing before the server has answered, and is
// as one that is read for the first time.
//
// Each panel says when what it shows was read (`at`), or that it never was.
// Where a later answer says that a panel could not be filled, or none
// comes, what it showed stays, be it nothing, with how many things in it
// waited, the time it is of and the kind of failure. The state of its tool
// is that of the last answer: as new as the failure that came with it, and
// as old as the rest where none came (`unanswered`). A change for which the
// server was not reached says as much of every panel, and any other answer to
// one, that it is reached again. And each says when it was last asked for
// (`asked`), whatever came of that: at each read of the dashboard, of one that
// failed as that is said, and at each change that the whole of it answered.
//
// The dashboard is read once at a time. A read asked for while one is out, or
// before whose answer a change was answered, is made once that one has, since
// what it reads may be older; and what a read gives applies only to the
// dashboard it was asked of.
//
// A read that fails and that can heal by itself is made again by itself, six
// times after waits that grow (lib/waits.ts), and then every minute for as long
// as a view has the dashboard open. A read that a notice asks for meanwhile takes
// no try's place, and is none of the six where it fails too. They begin anew once
// one succeeds, as the user asks, by retry() or a panel's own control, as the
// dashboard is held once more, and as the server is reached again. What a failed
// read says is said once the first try has failed too, or has been out for a
// moment with no answer, so that nothing moves for what heals by that try within
// the moment, and what was asked for is still `refreshing`. It then stays said
// until a read succeeds, or a change is answered with the whole dashboard,
// whatever begins anew. A failure that would come again however often it is asked
// is said at once, and is not tried again. Nor is a change, nor a panel that an
// answer says could not be filled.

import { computed, reactive, shallowRef } from 'vue'
import type { Result } from './api'
import { askedAgain, askedFor, isArranged, leftOf, madeOf, type Asked } from './arrange'
import { momentOf, type Moment } from './moments'
import type { OutputFacts } from './outputs'
import { kindOf, markOf, type Kind, type Mark } from './panel-mark'
import { outputAddress } from './paths'
import { idsOf } from './place'
import { createTries, type Later } from './waits'
import { dayKey, nanosecondOf, timeOf } from './when'
import { W } from './words'

// How something stands: well; on its way, or not known yet; wanting
// something of the user, which only a tool's state says; or wrong.
export type Tone = 'good' | 'waiting' | 'wanting' | 'wrong'

// Which field of a list's first item is drawn large: its title; its time;
// its title again, as whoever wrote, with the note for what they wrote
// about; or its picture.
const LEADS = ['title', 'time', 'who', 'picture'] as const
export type ListLead = (typeof LEADS)[number]

// An item of a list, its picture by the address of its bytes, and how the
// item itself stands, where it has a state of its own. Of one that is a file
// under outputs/, whosever list it is in, what is told of that file, by which it
// opens (lib/outputs.ts, fileFrom()), or null where it has no path; and the
// server's word for why it does not open, or null. One with both does not open.
// A block's item may also hold when it ends, which nothing here draws.
export interface ListedItem {
  title: string
  note: string | null
  detail: string | null
  time: Moment | null
  picture: string | null
  tone: Tone | null
  file: OutputFacts | null
  refused: string | null
}

// What a question asks of the user: an answer, to review a file, or to
// comment on one.
const ASKS = ['answer', 'review', 'comment'] as const
export type Asks = (typeof ASKS)[number]

// A question from the agent, which the user answers in the conversation: its
// number, by which it is told from the others, and its revision, by which it is
// told from itself before the agent rewrote it; what it asks for, and what it
// asks; the answer the agent suggests, and why; the file it is about, by its
// path under outputs/, and that file's name, which stands without the path
// where the server gives none; the file's media type and its size, null where
// it is gone or cannot be opened, and when it was last changed, as the server
// writes it, since no Date holds all of it; its picture, by the address of its
// bytes; when it was asked, which nothing here draws; and whether the user has
// answered it, though the agent has not settled it yet.
export interface Question {
  number: number
  revision: number | null
  asks: Asks
  question: string
  suggestion: string | null
  why: string | null
  file: string | null
  fileName: string | null
  mediaType: string | null
  bytes: number | null
  changed: string | null
  picture: string | null
  time: Moment | null
  answered: boolean
}

// A thing of one day: its number, by which it is told from the others of its
// block as they are read again; its title; when it begins and when it ends, each
// a time or a date alone, or null; and whether it is done. Neither is held to
// the day that the block is of, nor the one to the other, and what they say at a
// moment is lib/schedule.ts's to tell.
export interface Scheduled {
  number: number
  title: string
  time: Moment | null
  until: Moment | null
  done: boolean
}

// One day in rows, for any panel: the day; its things, in the order they are
// given, in groups, each with a title or none; and how many the day has, which
// may be more than are here, and is never fewer.
export interface ScheduleBlock {
  kind: 'schedule'
  day: Moment
  total: number
  groups: { title: string | null; items: Scheduled[] }[]
}

// How something stands, with a second line, where it has one: what is
// said of a time, and the time.
export interface StatusBlock {
  kind: 'status'
  tone: Tone
  text: string
  note: string | null
  time: Moment | null
}

export type Block =
  | { kind: 'text'; text: string }
  | { kind: 'list'; items: ListedItem[] }
  | { kind: 'questions'; items: Question[] }
  | { kind: 'pairs'; pairs: { name: string; value: string | Moment }[] }
  | { kind: 'meter'; label: string; share: number; resetsAt: Moment | null }
  | StatusBlock
  | ScheduleBlock

// What a panel is to hold, as far as is known before any of it is read: rows
// of words, rows that each have a picture, or a reading.
export type Awaited = 'rows' | 'pictures' | 'reading'

// How large a panel's tile is.
export const PANEL_SIZES = ['small', 'wide', 'tall'] as const
export type PanelSize = (typeof PANEL_SIZES)[number]

// A panel as the server gives one: its ID and title; its mark, and the lead
// of its list; what it is to hold; its tile's size, and how many rows of its
// first block that tile shows where it is wide, or null for one that shows
// its lead; the ID of the tool it shows, its kind and its state, or null for
// each; whether it is shown; its blocks; how many things in it wait for the
// user, as its source counts them, or null for none; the time that what it
// shows is of, where that is not when it was read; the icon that stands in its
// mark's place, by an address that holds the whole of it; what it says while it
// holds nothing, and what the user can do then; the title of the service that it
// is of, or null for one of the server's own or of another tool; and why it could
// not be filled, or null, with the reason for that, and what that service says of
// it, where the server gives them.
export interface Panel {
  id: string
  title: string
  mark: Mark
  lead: ListLead
  awaits: Awaited
  size: PanelSize
  rows: number | null
  tool: string | null
  kind: Kind | null
  state: string | null
  shown: boolean
  blocks: Block[]
  count: number | null
  asOf: Date | null
  icon: string | null
  empty: { says: string; invites: string } | null
  service: string | null
  failure: string | null
  reason: string | null
  why: string | null
}

// A panel with when what it shows was read, or null where it never was; when it
// was last asked for, whatever came of that; and whether it could not be read
// again since the dashboard could not, and not since the server said so of it.
export interface ReadPanel extends Panel {
  at: Date | null
  asked: Date
  unanswered: boolean
}

export interface HeldPanel extends ReadPanel {
  refreshing: boolean
  saving: boolean
}

// A change that the server did not keep: whether it was of one panel, which was
// to be shown or hidden, of that one's size, or of the order of them all; that
// panel, or the one that was moved, by its ID, with its title; and the kind of
// the failure. Of a panel that has gone it is of that panel, whatever was asked
// of it, and `unknown_panel`.
export interface NotKept {
  of: 'panel' | 'size' | 'order'
  id: string
  title: string
  failure: string
}

type Shaped = Record<string, unknown>
const object = (given: unknown): Shaped | null => (given !== null && typeof given === 'object' && !Array.isArray(given) ? (given as Shaped) : null)
const isText = (given: unknown): given is string => typeof given === 'string' && given !== ''
const isNumber = (given: unknown): given is number => Number.isSafeInteger(given) && (given as number) >= 1
// A whole number that may be past what JavaScript tells from the next one, as
// JSON's may be: known to no more than that, it still says that something is
// there.
const isWhole = (given: unknown): given is number => Number.isInteger(given) && (given as number) >= 1
const isSize = (given: unknown): given is number => Number.isSafeInteger(given) && (given as number) >= 0
const orNull = (given: unknown): string | null => (isText(given) ? given : null)
const present = <T>(one: T | null): one is T => one !== null
// Those of a list's objects that are of their shape, in order.
const shapedOf = <T>(given: unknown, shape: (one: Shaped) => T | null): T[] => (Array.isArray(given) ? given.map(object).filter(present).map(shape).filter(present) : [])

const TONES = ['good', 'waiting', 'wrong'] as const
const toneOf = (given: unknown): Tone | null => TONES.find((tone) => tone === given) ?? null

// A path under outputs/, such as "trips/map.png": names joined by "/", none
// of them hidden or a step up, as the server's own rule has it.
const OUTPUT_PATH = /^(?!\.)[^/]+(?:\/(?!\.)[^/]+)*$/
const outputPathOf = (given: unknown): string | null => (isText(given) && OUTPUT_PATH.test(given) ? given : null)

// The media type of a file, a type and a subtype with no parameter, as the
// server's own rule has it.
const MEDIA_TYPE = /^[a-z]+\/[a-z0-9][a-z0-9.+-]*$/
const mediaTypeOf = (given: unknown): string | null => (isText(given) && MEDIA_TYPE.test(given) ? given : null)

// What is told of the file under outputs/ that a list's item is, or that a
// question is about, each null where it is not told or not of its form: its
// path there, its media type, its size and when it was last changed.
function toldOf({ file, media_type: mediaType, bytes, changed }: Shaped): Omit<OutputFacts, 'name'> {
  return { path: outputPathOf(file), mediaType: mediaTypeOf(mediaType), bytes: isSize(bytes) ? bytes : null, changed: momentOf(changed) && orNull(changed) }
}

// Those facts of a list's item, with the file's name, which is the last part of
// its path, whole though the item's title may be cut; or null where it has no
// path.
function factsOf({ path, ...facts }: ReturnType<typeof toldOf>): OutputFacts | null {
  return path === null ? null : { path, name: path.slice(path.lastIndexOf('/') + 1), ...facts }
}

// The word that it is refused by, or null where none is given. What is given and
// is no word refuses it all the same, as '', a word that nobody knows.
const refusedOf = (given: unknown): string | null => (given === undefined || given === null ? null : (orNull(given) ?? ''))

// The address of its picture, by what is told of it (lib/paths.ts), so that one
// that the agent has made again is not drawn as it was. Null for anything that
// is no path under outputs/.
function pictureOf(given: unknown, { bytes, changed }: Pick<OutputFacts, 'bytes' | 'changed'>): string | null {
  const path = outputPathOf(given)
  return path && outputAddress(path, bytes, nanosecondOf(changed))
}

// The address of a panel's own icon: an SVG that is whole in the address, in
// base64, so that it is asked of nobody, and nothing in it ends the style that
// it is written into. Null for any other.
const ICON = /^data:image\/svg\+xml;base64,[A-Za-z0-9+/]+={0,2}$/
const iconOf = (given: unknown): string | null => (isText(given) && ICON.test(given) ? given : null)

// What a panel says while it holds nothing, and what the user can do then: both,
// or neither.
function emptyOf(given: unknown): Panel['empty'] {
  const [says, invites] = Array.isArray(given) ? given : []
  return isText(says) && isText(invites) ? { says, invites } : null
}

// Each kind of block, shaped from an object of that kind, or null.
const BLOCKS: Record<Block['kind'], (given: Shaped) => Block | null> = {
  text: ({ text }) => (isText(text) ? { kind: 'text', text } : null),
  list: (given) => {
    const items = shapedOf(given.items, (item) => {
      const { title, note, detail, time, picture, tone, refused } = item
      const facts = toldOf(item)
      return isText(title) ? { title, note: orNull(note), detail: orNull(detail), time: momentOf(time), picture: pictureOf(picture, facts), tone: toneOf(tone), file: factsOf(facts), refused: refusedOf(refused) } : null
    })
    return items.length ? { kind: 'list', items } : null
  },
  questions: (given) => {
    const items = shapedOf(given.items, (item) => {
      const { number, revision, asks, question, suggestion, why, file_name: fileName, picture, time, answered } = item
      if (!isNumber(number) || !isText(question)) return null
      const { path: file, ...facts } = toldOf(item)
      return {
        number, revision: isNumber(revision) ? revision : null, asks: ASKS.find((each) => each === asks) ?? 'answer', question, suggestion: orNull(suggestion), why: orNull(why),
        file, fileName: orNull(fileName), ...facts, picture: pictureOf(picture, facts), time: momentOf(time), answered: answered === true,
      }
    })
    // One number is one question's alone.
    const numbers = items.map(({ number }) => number)
    const each = items.filter(({ number }, at) => numbers.indexOf(number) === at)
    return each.length ? { kind: 'questions', items: each } : null
  },
  pairs: (given) => {
    const pairs = shapedOf(given.pairs, ({ name, value, time }) => {
      const said = isText(value) ? value : momentOf(time)
      return isText(name) && said !== null ? { name, value: said } : null
    })
    return pairs.length ? { kind: 'pairs', pairs } : null
  },
  meter: ({ label, share, resets_at: resets }) => (isText(label) && typeof share === 'number' && share >= 0 && share <= 1 ? { kind: 'meter', label, share, resetsAt: momentOf(resets) } : null),
  status: ({ tone: given, text, note, time }) => {
    const tone = toneOf(given)
    return tone && isText(text) ? { kind: 'status', tone, text, note: orNull(note), time: momentOf(time) } : null
  },
  schedule: ({ day: given, total, groups: several }) => {
    const day = momentOf(given)
    // One number is one thing's alone, whichever group each is in.
    const numbers = new Set<number>()
    const groups = shapedOf(several, ({ title: named, items: things }) => {
      const items = shapedOf(things, ({ number, title, time, until, done }) => {
        if (!isWhole(number) || !isText(title) || numbers.has(number)) return null
        numbers.add(number)
        return { number, title, time: momentOf(time), until: momentOf(until), done: done === true }
      })
      return items.length ? { title: orNull(named), items } : null
    })
    return day?.whole && groups.length ? { kind: 'schedule', day, total: Math.max(numbers.size, isWhole(total) ? total : 0), groups } : null
  },
}

const blockOf = (given: Shaped): Block | null => (typeof given.kind === 'string' && Object.hasOwn(BLOCKS, given.kind) ? BLOCKS[given.kind as Block['kind']](given) : null)

// What a panel is to hold, by the lead and the rows as they are sent, since
// a lead that is not sent is given one here: only a list has a lead, and only
// a block of several things, whichever it is, has rows, so one with neither is a
// reading.
const awaitedOf = (lead: unknown, rows: unknown): Awaited => (lead === 'picture' ? 'pictures' : isText(lead) || isNumber(rows) ? 'rows' : 'reading')

function panelOf({ id, title, mark, lead, size, rows, tool, kind, state, shown, blocks, count, as_of: asOf, icon, empty, service, failure, reason, why }: Shaped): Panel | null {
  if (!isText(id) || !isText(title) || typeof shown !== 'boolean') return null
  return {
    id, title, mark: markOf(mark), lead: LEADS.find((each) => each === lead) ?? 'title', awaits: awaitedOf(lead, rows), size: PANEL_SIZES.find((each) => each === size) ?? 'small', rows: isNumber(rows) ? rows : null,
    tool: orNull(tool), kind: kindOf(kind), state: orNull(state), shown,
    blocks: shapedOf(blocks, blockOf), count: isNumber(count) ? count : null, asOf: timeOf(orNull(asOf)),
    icon: iconOf(icon), empty: emptyOf(empty), service: orNull(service), failure: orNull(failure), reason: orNull(reason), why: orNull(why),
  }
}

// Shapes the answer of each route: its panels, once each by their ID, in
// its order; or null when the body is not a dashboard.
export function panelsOf(given: unknown): Panel[] | null {
  const body = object(given)
  if (!body || !Array.isArray(body.panels)) return null
  const found = new Map<string, Panel>()
  for (const panel of shapedOf(body.panels, panelOf)) if (!found.has(panel.id)) found.set(panel.id, panel)
  return [...found.values()]
}

// A tool's state, as the status of its panel: in the words and the tone
// Settings says it in, and, for one no reply has reported, that it has not
// been checked. A state the App has no words for is said as the server
// gives it.
const CONNECTED = 'connected'
const STATES: Record<string, { tone: Tone; text: string }> = {
  [CONNECTED]: { tone: 'good', text: W.connections.connected },
  'needs sign-in': { tone: 'wanting', text: W.connections.needsAuth },
  'failed': { tone: 'wrong', text: W.connections.failed },
  'pending': { tone: 'waiting', text: W.connections.pending },
  'disabled': { tone: 'waiting', text: W.connections.disabled },
  'not seen': { tone: 'waiting', text: W.dashboard.notSeen },
}

// The states in which a tool is not there to be asked, so that each is itself
// why its panel could not be filled. Connected is none of them, nor is one
// that says only that the tool's state is not known.
const NOT_READY: ReadonlySet<string> = new Set(['needs sign-in', 'failed', 'pending', 'disabled'])

// The server's word for a panel that it does not have.
const UNKNOWN = 'unknown_panel'

// A panel that has gone, from the dashboard or from what is shown of it, for a
// view that shows it still: what it held as it was last shown, as one that
// could not be read again, the state of its tool among it; and whether a panel
// is one.
export const goneFrom = (panel: HeldPanel): HeldPanel => ({ ...panel, ...missedBy(UNKNOWN), refreshing: false, saving: false })
export const hasGone = ({ failure }: ReadPanel): boolean => failure === UNKNOWN

// Whether a change was not kept since its panel has gone.
export const isOfGone = ({ of, failure }: NotKept): boolean => of === 'panel' && failure === UNKNOWN

// Whether the server was not reached, which every panel knows of itself; and
// what is to be said, among such panels, of the change that was not kept.
export const isSilent = (panels: readonly ReadPanel[]): boolean => panels.some(({ unanswered }) => unanswered)
export const saidOf = (notKept: NotKept | null, panels: readonly ReadPanel[]): NotKept | null => (notKept && isOfGone(notKept) && isSilent(panels) ? null : notKept)

// Whether how a panel's tool stands is why the panel could not be filled,
// which its state then says by itself. It never is why the whole dashboard
// could not be read, nor why the panel has gone.
export const failsByState = ({ tool, state, failure, unanswered }: ReadPanel): boolean => failure !== null && !unanswered && tool !== null && state !== null && NOT_READY.has(state)

// Questions as they are shown: those that wait for the user, and then those
// answered, each in the order it was asked.
export const inTurn = (items: readonly Question[]): Question[] => [...items.filter((item) => !item.answered), ...items.filter((item) => item.answered)]

// How many more there are after the first `shown` of the things a block
// holds, `held` of them, or 0 after the last: of those, or, where the panel's
// source counts more, of all it counts, since a list holds only the first of
// them.
export const moreAfter = (shown: number, held: number, count: number | null): number => (held > shown ? Math.max(held, count ?? 0) - shown : 0)

// The line of a panel that holds one line of text and nothing else, or
// null.
export function onlyLine({ blocks: [first, ...rest] }: Panel): string | null {
  return first?.kind === 'text' && !rest.length ? first.text : null
}

// The state of a panel's tool, where it comes before what the panel holds:
// any state but connected, which is news; and connected where the panel
// has no more to say than a line, or nothing. Null for any other, and for a
// panel of the server's own.
export function stateFirst(panel: Panel): StatusBlock | null {
  const { tool, state } = panel
  if (tool === null || state === null || (state === CONNECTED && panel.blocks.length && onlyLine(panel) === null)) return null
  return { kind: 'status', ...(Object.hasOwn(STATES, state) ? STATES[state] : { tone: 'waiting' as const, text: state }), note: null, time: null }
}

// What an opened panel draws: its tool's state, where that comes first,
// then its blocks.
export function drawnBlocks(panel: Panel): Block[] {
  const state = stateFirst(panel)
  return state ? [state, ...panel.blocks] : panel.blocks
}

// The kinds of failure that are the App's own: no answer, and an answer
// that is no dashboard. Every other is the server's word.
const UNREACHABLE = 'unreachable'
const FAILED = 'failed'

// Whether a request that failed may succeed as it is made again: one that had no
// answer; one that the server could not answer now; and one whose answer was a
// good one but could not be read, which is all that is known of an answer that
// broke off. Any other would be refused again.
const NOT_NOW: ReadonlySet<number> = new Set([408, 429])
const canHeal = (result: Exclude<Result<unknown>, { ok: true }>): boolean => result.kind === 'unreachable' || result.status < 300 || result.status >= 500 || NOT_NOW.has(result.status)

// The answer of each route: its panels, or the kind of its failure, with
// whether that can heal by itself, which an answer that is no dashboard cannot.
function answerOf(result: Result<unknown>): { panels: Panel[] } | { kind: string; heals: boolean } {
  if (!result.ok) return { kind: result.kind === 'unreachable' ? UNREACHABLE : result.error, heals: canHeal(result) }
  const panels = panelsOf(result.data)
  return panels ? { panels } : { kind: FAILED, heals: false }
}

export type DashboardPhase = 'reading' | 'failed' | 'shown'

export type ReadDashboard = () => Promise<Result<unknown>>
// What a change sets of a panel: whether it is shown, or its size.
export type PanelChange = { shown: boolean } | { size: PanelSize }
export type ChangePanel = (id: string, change: PanelChange) => Promise<Result<unknown>>
export type ArrangePanels = (order: readonly string[]) => Promise<Result<unknown>>

// What is held of a panel that was never read.
const NEVER_READ: Pick<ReadPanel, 'blocks' | 'count' | 'asOf' | 'at'> = { blocks: [], count: null, asOf: null, at: null }

// What is known of a panel once no answer came that was to have it.
const missedBy = (failure: string) => ({ failure, reason: null, why: null, unanswered: true })

// A change the user has asked for: of one panel, what of it is changed and what
// that sets; or the panels put in an order.
interface Choice {
  of: 'panel' | 'size'
  id: string
  sets: PanelChange
}
type Change = Choice | Asked
const isOrder = (change: Change): change is Asked => 'ids' in change
const ofWhat = (change: Change): NotKept['of'] => (isOrder(change) ? 'order' : change.of)
// Whether the later of two changes says how the other ended: both are orders, or
// both are of one thing about one panel.
const isOfSame = (one: Change, other: Change): boolean => ofWhat(one) === ofWhat(other) && (isOrder(one) || one.id === other.id)
// The panels that a change is of: the one changed, or each that was moved, the
// last of them last.
const idsIn = (change: Change): string[] => [...(isOrder(change) ? change.past.map(({ id }) => id) : []), change.id]

// The panels with what is set of one of them, which is being saved where that is
// whether it is shown.
const chosen = (panels: HeldPanel[], { of, id, sets }: Choice): HeldPanel[] =>
  panels.map((panel) => {
    if (panel.id !== id) return panel
    const changed = { ...panel, ...sets, saving: panel.saving || of === 'panel' }
    return changed.shown && !panel.shown ? { ...changed, ...NEVER_READ, failure: null, reason: null, why: null, unanswered: false } : changed
  })
const isSet = (panel: Panel, sets: PanelChange): boolean => Object.entries(sets).every(([name, to]) => panel[name as keyof Panel] === to)

// The panels in the order of `ids`, and any other after those, as the server
// puts them.
function arranged(panels: HeldPanel[], { ids }: Asked): HeldPanel[] {
  const places = new Map(ids.map((id, at) => [id, at]))
  const placeOf = ({ id }: HeldPanel) => places.get(id) ?? ids.length
  return [...panels].sort((one, other) => placeOf(one) - placeOf(other))
}

// What a change makes of the panels; whether they have it already; and what is
// left to ask for of it once another is asked for, or null for nothing.
const made = (panels: HeldPanel[], change: Change): HeldPanel[] => (isOrder(change) ? arranged(panels, change) : chosen(panels, change))
const isIn = (panels: readonly Panel[], change: Change): boolean => (isOrder(change) ? isArranged(idsOf(panels), change) : panels.some((panel) => panel.id === change.id && isSet(panel, change.sets)))
const leftBy = (change: Change, anew: Change): Change | null => (isOrder(change) && isOrder(anew) ? leftOf(change, anew) : isOfSame(change, anew) ? null : change)

// Whether a panel is among those shown.
export const isShown = (id: string, panels: readonly Panel[]): boolean => panels.some((panel) => panel.id === id && panel.shown)

// A change that was not kept, and the kind of the failure.
interface Refused {
  change: Change
  failure: string
}

// How far past midnight a day that has ended is asked for again though it was read
// since then: a device's clock may be a little ahead of the server's.
const AHEAD = 2 * 60_000

// Whether what a panel shows is over since it was last asked for. One of a
// service that holds nothing is of a day too, one with nothing in it, which does not
// say of which: just past midnight it may be the one that has ended.
function isOver({ shown, service, blocks, asked, failure }: HeldPanel, now: Date): boolean {
  const isEmptyDay = shown && service !== null && !blocks.length
  const isOfADay = isEmptyDay || blocks.some(({ kind }) => kind === 'schedule')
  const hasJustBegun = dayKey(new Date(now.getTime() - AHEAD)) < dayKey(now)
  const mayHaveEnded = isEmptyDay || blocks.some((block) => block.kind === 'schedule' && dayKey(block.day.date) < dayKey(now))
  const isGivenOld = failure === null && asked < now && hasJustBegun && mayHaveEnded
  return isGivenOld || (isOfADay && dayKey(asked) < dayKey(now)) || blocks.some((block) => block.kind === 'meter' && block.resetsAt !== null && block.resetsAt.date > asked && block.resetsAt.date <= now)
}

const nothingRead = () => ({ phase: 'reading' as DashboardPhase, failure: null as string | null, refreshing: false })

export function createDashboard(read: ReadDashboard, set: ChangePanel, order: ArrangePanels, later: Later, now: () => Date = () => new Date()) {
  // The panels as the server last confirmed them; the changes it has not
  // answered yet, in the order they were asked for; and those it did not keep,
  // each with why.
  const confirmed = shallowRef<Omit<HeldPanel, 'saving'>[]>([])
  const changes = shallowRef<Change[]>([])
  const refused = shallowRef<Refused[]>([])
  // The panel that a view was brought back to and did not find, by its ID.
  const sought = shallowRef<string | null>(null)
  // The title of each panel there was, by its ID, for one that has gone.
  const titles = new Map<string, string>()
  const settled = computed(() => confirmed.value.map((panel): HeldPanel => ({ ...panel, saving: false })))
  // The panel that a change was of, the last of several that is there; or none,
  // where it has gone.
  const idOf = (change: Change): string | undefined => idsIn(change).findLast((id) => confirmed.value.some((panel) => panel.id === id))
  const isGone = ({ change }: Refused): boolean => idOf(change) === undefined
  // That a panel has gone, as it is said of it.
  const goneOf = (id: string): NotKept => ({ of: 'panel', id, title: titles.get(id)!, failure: UNKNOWN })
  const held = reactive({
    ...nothingRead(),
    panels: computed(() => changes.value.reduce(made, settled.value)),
    waiting: computed((): number => held.panels.reduce((sum, { shown, count }) => sum + (shown ? (count ?? 0) : 0), 0)),
    saving: computed(() => changes.value.length > 0),
    notKept: computed((): NotKept | null => {
      if (held.phase !== 'shown') return null
      const last = refused.value.at(-1)
      if (!last) return sought.value === null || isShown(sought.value, held.panels) ? null : goneOf(sought.value)
      const { change, failure } = last
      const id = idOf(change)
      return id === undefined ? goneOf(change.id) : { of: ofWhat(change), id, title: titles.get(id)!, failure }
    }),
  })
  // Those that are said now, by the last of them: that they were not kept, for
  // which one Retry asks again, or that their panels have gone.
  const saidNow = () => refused.value.filter((each) => saidOf(held.notKept, held.panels) !== null && isGone(each) === isGone(refused.value.at(-1)!))
  const letGoOf = (those: readonly Refused[]) => void (refused.value = refused.value.filter((each) => !those.includes(each)))
  // Whether it is said now that the panel a view was brought back to has gone.
  const saysSought = (): boolean => {
    const said = saidOf(held.notKept, held.panels)
    return said !== null && isOfGone(said) && said.id === sought.value
  }
  // How many hold the dashboard, and how many of those are views; whether it is
  // held, which it is still for a tick after the last of them has let go; the
  // number of the one held, which begins again as it is first held and as it is
  // let go of; whether it is being read, and whether it is to be read once more
  // after that; why the last read of it failed, or null where the server has given
  // it since, and the tries of one that does, since they last began anew; how many
  // changes the server has answered; the one it is asked for now; and the last of
  // them all, once it is answered.
  let holders = 0
  let views = 0
  let isHeld = false
  let dashboard = 0
  let isReading = false
  let isDue = false
  let missed: string | null = null
  let tries = newTries()
  let answered = 0
  let sent: Change | null = null
  let sending: Promise<void> = Promise.resolve()

  function newTries() {
    return createTries(later, () => void (holders && !isReading && readNow()), () => views > 0, tellMissed)
  }
  function beginAnew() {
    tries.end()
    tries = newTries()
  }

  function begin(isKept: boolean) {
    dashboard += 1
    isHeld = isKept
    isReading = false
    isDue = false
    missed = null
    beginAnew()
    confirmed.value = []
    Object.assign(held, nothingRead())
  }

  function take(panels: Panel[]) {
    missed = null
    const at = now()
    for (const { id, title } of panels) titles.set(id, title)
    const had = new Map(confirmed.value.map((panel) => [panel.id, panel]))
    confirmed.value = panels.map((panel) => {
      const before = had.get(panel.id)
      const kept = { unanswered: false, refreshing: before?.refreshing ?? false, asked: at }
      if (panel.failure === null) return { ...panel, ...kept, at }
      // One that was hidden was not read, whatever its time.
      const { blocks, count, asOf, at: since } = panel.shown && before?.shown ? before : NEVER_READ
      return { ...panel, ...kept, blocks, count, asOf, at: since }
    })
    refused.value = refused.value.filter(({ change }) => !isIn(confirmed.value, change))
    if (sought.value !== null && isShown(sought.value, confirmed.value)) sought.value = null
    Object.assign(held, { phase: 'shown', failure: null })
  }

  // Says of the whole dashboard that it could not be read.
  function say(kind: string) {
    if (held.phase !== 'shown') Object.assign(held, { phase: 'failed', failure: kind })
    confirmed.value = confirmed.value.map((panel) => ({ ...panel, ...missedBy(kind), asked: now() }))
  }
  // Lets go of what asked for the read, whose end is known.
  function release() {
    held.refreshing = false
    confirmed.value = confirmed.value.map((panel) => ({ ...panel, refreshing: false }))
  }
  // Once a failure is to be said: says it, unless the server has given the whole
  // since, as its answer to a change.
  function tellMissed() {
    if (missed !== null) say(missed)
    release()
  }

  async function readNow() {
    const mine = dashboard
    const before = answered
    const its = tries
    tries.made()
    isReading = true
    isDue = false
    const answer = answerOf(await read())
    if (mine !== dashboard) return
    isReading = false
    missed = 'kind' in answer ? answer.kind : null
    const isOlder = before !== answered
    if (isOlder) isDue = true
    if ('panels' in answer) {
      beginAnew()
      if (!isOlder) take(answer.panels)
    } else if (its !== tries) {
      // It was out as the tries began anew, and is none of them: it is made
      // again at once.
      isDue = true
    } else {
      const isKnown = !answer.heals || tries.failed()
      if (isKnown && !isOlder) tellMissed()
    }
    // A try whose time came while it was out is made now that it has failed.
    if (isDue || tries.isDue()) return void readNow()
    if ('panels' in answer) release()
  }

  function refresh(id?: string) {
    if (!holders) return
    if (id !== undefined) {
      beginAnew()
      confirmed.value = confirmed.value.map((panel) => (panel.id === id ? { ...panel, refreshing: true } : panel))
    }
    if (isReading) isDue = true
    else void readNow()
  }

  function reached() {
    beginAnew()
    if (missed !== null && !isReading) refresh()
  }

  function retry() {
    if (!holders) return
    beginAnew()
    if (held.phase === 'shown') held.refreshing = true
    else Object.assign(held, nothingRead())
    refresh()
  }

  // Asks the server for the first change that waits, once every one before it
  // has been answered, and takes its answer.
  async function send() {
    const [change] = changes.value
    sent = change
    const answer = answerOf(await (isOrder(change) ? order(change.ids) : set(change.id, change.sets)))
    sent = null
    answered += 1
    changes.value = changes.value.slice(1)
    // A panel that the server does not have goes with its answer, and by that
    // alone is said to have gone.
    const gone = 'kind' in answer && answer.kind === UNKNOWN && !isOrder(change) ? change.id : null
    if ('kind' in answer) refuse(change, gone === null ? answer.kind : FAILED)
    if (!isHeld) return
    if ('panels' in answer) return take(answer.panels)
    const isLost = answer.kind === UNREACHABLE
    confirmed.value = confirmed.value.filter(({ id }) => id !== gone).map((panel) => (isLost ? { ...panel, ...missedBy(UNREACHABLE) } : panel.unanswered && panel.failure === UNREACHABLE ? { ...panel, failure: null, unanswered: false } : panel))
    // What the server holds after one it did not say it kept.
    refresh()
  }

  // Holds a change that was not kept, unless the same has been asked for since,
  // of an order with what was moved for this one.
  function refuse(change: Change, failure: string) {
    const later = changes.value.find((each) => isOfSame(each, change))
    if (!later) refused.value = [...refused.value, { change, failure }]
    else if (isOrder(change) && isOrder(later)) changes.value = changes.value.map((each) => (each === later ? madeOf(change, later) : each))
  }

  function ask(change: Change): Promise<void> {
    refused.value = refused.value.flatMap(({ change: one, failure }) => {
      const left = leftBy(one, change)
      return left ? [{ change: left, failure }] : []
    })
    const last = changes.value.at(-1)
    const isInPlace = isOrder(change) && last !== undefined && isOrder(last) && last !== sent
    changes.value = isInPlace ? [...changes.value.slice(0, -1), madeOf(last, change)] : [...changes.value, change]
    if (!isInPlace) sending = sending.then(send)
    return sending
  }
  // The same of one panel, but for one that is not there, or has it already.
  const choice = (change: Choice): Promise<void> => (!held.panels.some(({ id }) => id === change.id) || isIn(held.panels, change) ? sending : ask(change))

  // What lets go, once, however often it is called: `letGo` as it is called, and
  // what that returns a task later, past whatever this one still has to open.
  function lettingGo(letGo: () => () => void): () => void {
    let holds = true
    return () => {
      if (!holds) return
      holds = false
      setTimeout(letGo())
    }
  }

  function hold(): () => void {
    holders += 1
    if (!isHeld) {
      begin(true)
      void readNow()
    } else if (held.phase === 'failed') retry()
    else {
      beginAnew()
      refresh()
    }
    return lettingGo(() => {
      holders -= 1
      return () => {
        if (!holders && isHeld) begin(false)
      }
    })
  }

  function open(): () => void {
    views += 1
    const letGo = hold()
    return lettingGo(() => {
      views -= 1
      const [said, wasSought] = [saidNow(), saysSought()]
      letGo()
      return () => {
        if (views) return
        letGoOf(said)
        if (wasSought) sought.value = null
      }
    })
  }

  return {
    state: held,
    hold,
    open,
    retry,
    refresh,
    reached,
    choose: (id: string, shown: boolean): Promise<void> => choice({ of: 'panel', id, sets: { shown } }),
    resize: (id: string, size: PanelSize): Promise<void> => choice({ of: 'size', id, sets: { size } }),
    arrange(ids: readonly string[], id: string): Promise<void> {
      return held.phase === 'shown' ? ask(askedFor(idsOf(held.panels), ids, id)) : sending
    },
    again(): Promise<void> {
      if (held.phase !== 'shown') return sending
      for (const { change } of refused.value.filter((each) => !isGone(each))) void ask(isOrder(change) ? askedAgain(idsOf(held.panels), change) : change)
      return sending
    },
    tellGone: (id: string) => void (sought.value = id),
    noted() {
      if (saysSought()) sought.value = null
      letGoOf(saidNow().filter(isGone))
    },
    lapsed: (at: Date): boolean => held.panels.some((panel) => isOver(panel, at)),
  }
}

export type Dashboard = ReturnType<typeof createDashboard>
