// The dashboard, as the App holds it while it is on the screen
// (DashboardView, CustomiseView): every panel, shown or hidden, read from
// GET /api/dashboard and drawn from its blocks. The body is untrusted, so
// panelsOf() shapes it, and a panel, a block, an item or a pair not of its
// shape is passed over. Every string of one is drawn as text alone.
//
// No panel is known here by its name. What tells one from another is what
// it is given with: the tool it shows, or none for the server's own data;
// that tool's state; and its blocks, by their kind.
//
// createDashboard() holds the panels for the two views, through two
// functions given it, one that reads the dashboard and one that shows or
// hides a panel, and nothing else of the App:
// - open() reads the dashboard afresh, as the view opens, and says so while
//   it reads (`reading`), or that it could not (`failed`, by the kind in
//   `failure`), which retry() reads again;
// - refresh() reads it again, as a notice asks, with the panels kept as
//   they are shown until the answer comes; one that fails changes nothing.
//   Given a panel's ID, as its own control asks, that panel is `refreshing`
//   until the answer, and a read that fails is then its `failure`. The
//   server gives every panel in one answer, so each is as fresh as the one
//   asked for;
// - choose() shows or hides a panel. While the server answers, the panel
//   is `saving`, and a choice it did not keep says why (`notSaved`). The
//   choices go to the server one at a time, in the order they were made,
//   since each answer is the whole dashboard;
// - lapsed() says whether a share shown is of a window that has started
//   again since it was read, which no notice tells;
// - close() lets go of every panel, and of any read in flight. Nothing is
//   read while nothing is held.
//
// Each panel says when what it shows was read (`at`). Where a later answer
// says that a panel could not be filled, what it showed stays, with its
// time and the kind of failure.
//
// The dashboard is read once at a time. A read asked for while one is out,
// or before whose answer a choice was kept, is made once that one has
// answered, since what it reads may be older; and an answer applies only to
// the dashboard it was asked of.

import { reactive } from 'vue'
import type { Result } from './api'
import { momentOf, type Moment } from './moments'
import { W } from './words'

// How something stands: well; on its way, or not known yet; wanting
// something of the user, which only a tool's state says; or wrong.
export type Tone = 'good' | 'waiting' | 'wanting' | 'wrong'

// An item of a list. A block's item may also hold when it ends, which
// nothing here draws.
export interface ListedItem {
  title: string
  note: string | null
  detail: string | null
  time: Moment | null
}

export type Block =
  | { kind: 'text'; text: string }
  | { kind: 'list'; items: ListedItem[] }
  | { kind: 'pairs'; pairs: { name: string; value: string | Moment }[] }
  | { kind: 'meter'; label: string; share: number; resetsAt: Moment }
  | { kind: 'status'; tone: Tone; text: string }

// A panel as the server gives one: its ID and title; the ID of the tool it
// shows and that tool's state, or null for each; whether it is shown; its
// blocks; and why it could not be filled, or null.
export interface Panel {
  id: string
  title: string
  tool: string | null
  state: string | null
  shown: boolean
  blocks: Block[]
  failure: string | null
}

export interface HeldPanel extends Panel {
  at: Date | null
  refreshing: boolean
  saving: boolean
  notSaved: string | null
}

type Shaped = Record<string, unknown>
const object = (given: unknown): Shaped | null => (given !== null && typeof given === 'object' && !Array.isArray(given) ? (given as Shaped) : null)
const isText = (given: unknown): given is string => typeof given === 'string' && given !== ''
const orNull = (given: unknown): string | null => (isText(given) ? given : null)
const present = <T>(one: T | null): one is T => one !== null
// Those of a list's objects that are of their shape, in order.
const shapedOf = <T>(given: unknown, shape: (one: Shaped) => T | null): T[] => (Array.isArray(given) ? given.map(object).filter(present).map(shape).filter(present) : [])

const TONES: ReadonlySet<unknown> = new Set<Tone>(['good', 'waiting', 'wrong'])

// Each kind of block, shaped from an object of that kind, or null.
const BLOCKS: Record<Block['kind'], (given: Shaped) => Block | null> = {
  text: ({ text }) => (isText(text) ? { kind: 'text', text } : null),
  list: (given) => {
    const items = shapedOf(given.items, ({ title, note, detail, time }) => (isText(title) ? { title, note: orNull(note), detail: orNull(detail), time: momentOf(time) } : null))
    return items.length ? { kind: 'list', items } : null
  },
  pairs: (given) => {
    const pairs = shapedOf(given.pairs, ({ name, value, time }) => {
      const said = isText(value) ? value : momentOf(time)
      return isText(name) && said !== null ? { name, value: said } : null
    })
    return pairs.length ? { kind: 'pairs', pairs } : null
  },
  meter: ({ label, share, resets_at: resets }) => {
    const resetsAt = momentOf(resets)
    return isText(label) && typeof share === 'number' && share >= 0 && share <= 1 && resetsAt ? { kind: 'meter', label, share, resetsAt } : null
  },
  status: ({ tone, text }) => (TONES.has(tone) && isText(text) ? { kind: 'status', tone: tone as Tone, text } : null),
}

const blockOf = (given: Shaped): Block | null => (typeof given.kind === 'string' && Object.hasOwn(BLOCKS, given.kind) ? BLOCKS[given.kind as Block['kind']](given) : null)

function panelOf({ id, title, tool, state, shown, blocks, failure }: Shaped): Panel | null {
  if (!isText(id) || !isText(title) || typeof shown !== 'boolean') return null
  return { id, title, tool: orNull(tool), state: orNull(state), shown, blocks: shapedOf(blocks, blockOf), failure: orNull(failure) }
}

// Shapes the answer of either route: its panels, once each by their ID, in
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
const STATES: Record<string, { tone: Tone; text: string }> = {
  'connected': { tone: 'good', text: W.connections.connected },
  'needs sign-in': { tone: 'wanting', text: W.connections.needsAuth },
  'failed': { tone: 'wrong', text: W.connections.failed },
  'pending': { tone: 'waiting', text: W.connections.pending },
  'disabled': { tone: 'waiting', text: W.connections.disabled },
  'not seen': { tone: 'waiting', text: W.dashboard.notSeen },
}

// What a panel draws: its tool's state first, where it shows a tool, then
// its blocks.
export function drawnBlocks({ state, blocks }: Panel): Block[] {
  if (state === null) return blocks
  return [{ kind: 'status', ...(Object.hasOwn(STATES, state) ? STATES[state] : { tone: 'waiting' as const, text: state }) }, ...blocks]
}

// The kinds of failure that are the App's own: no answer, and an answer
// that is no dashboard. Every other is the server's word.
const UNREACHABLE = 'unreachable'
const FAILED = 'failed'

// The answer of either route: its panels, or the kind of its failure.
function answerOf(result: Result<unknown>): { panels: Panel[] } | { kind: string } {
  if (!result.ok) return { kind: result.kind === 'unreachable' ? UNREACHABLE : result.error }
  const panels = panelsOf(result.data)
  return panels ? { panels } : { kind: FAILED }
}

// The sentence for a kind of failure: its own among `sentences`, or `other`.
export const sentenceFor = (kind: string, sentences: Record<string, string>, other: string): string => (Object.hasOwn(sentences, kind) ? sentences[kind] : other)

export type DashboardPhase = 'reading' | 'failed' | 'shown'

export type ReadDashboard = () => Promise<Result<unknown>>
export type ShowPanel = (id: string, shown: boolean) => Promise<Result<unknown>>

export function createDashboard(read: ReadDashboard, show: ShowPanel, now: () => Date = () => new Date()) {
  const held = reactive({ phase: 'reading' as DashboardPhase, failure: null as string | null, panels: [] as HeldPanel[] })
  // The number of the dashboard held, which open() and close() begin again;
  // whether one is held; whether it is being read, and whether it is to be
  // read once more after that; how many choices the server has answered;
  // and the choices still to be sent, in order.
  let dashboard = 0
  let isHeld = false
  let isReading = false
  let isDue = false
  let choices = 0
  let sending: Promise<void> = Promise.resolve()

  const panelOfId = (id: string) => held.panels.find((panel) => panel.id === id)

  function begin(isOpened: boolean) {
    dashboard += 1
    isHeld = isOpened
    isReading = false
    isDue = false
    Object.assign(held, { phase: 'reading', failure: null, panels: [] })
  }

  function take(panels: Panel[]) {
    const at = now()
    held.panels = panels.map((panel) => {
      const before = panelOfId(panel.id)
      const kept = { refreshing: before?.refreshing ?? false, saving: before?.saving ?? false, notSaved: before?.notSaved ?? null }
      if (panel.failure === null) return { ...panel, ...kept, at }
      const stays = panel.shown && before?.blocks.length
      return { ...panel, ...kept, blocks: stays ? before.blocks : [], at: stays ? before.at : null }
    })
    held.phase = 'shown'
    held.failure = null
  }

  async function readNow() {
    const mine = dashboard
    const before = choices
    isReading = true
    isDue = false
    const answer = answerOf(await read())
    if (mine !== dashboard) return
    isReading = false
    if (before !== choices) isDue = true
    else if ('panels' in answer) take(answer.panels)
    if (isDue) return void readNow()
    if ('kind' in answer && held.phase !== 'shown') Object.assign(held, { phase: 'failed', failure: answer.kind })
    for (const panel of held.panels) {
      if (panel.refreshing && 'kind' in answer) panel.failure = answer.kind
      panel.refreshing = false
    }
  }

  function refresh(id?: string) {
    if (!isHeld) return
    const panel = id === undefined ? undefined : panelOfId(id)
    if (panel) Object.assign(panel, { refreshing: true, failure: null })
    if (isReading) isDue = true
    else void readNow()
  }

  async function send(id: string, shown: boolean, mine: number) {
    const answer = answerOf(await show(id, shown))
    choices += 1
    if (mine !== dashboard) return
    if ('panels' in answer) take(answer.panels)
    const panel = panelOfId(id)
    if (panel) Object.assign(panel, { saving: false, notSaved: 'kind' in answer ? answer.kind : null })
    // What the server holds after a choice it did not say it kept.
    if ('kind' in answer) refresh()
  }

  return {
    state: held,
    open() {
      begin(true)
      void readNow()
    },
    retry() {
      if (held.phase !== 'failed') return
      Object.assign(held, { phase: 'reading', failure: null })
      refresh()
    },
    refresh,
    choose(id: string, shown: boolean): Promise<void> {
      const panel = panelOfId(id)
      if (panel && !panel.saving) {
        Object.assign(panel, { saving: true, notSaved: null })
        const mine = dashboard
        sending = sending.then(() => send(id, shown, mine))
      }
      return sending
    },
    lapsed: (at: Date): boolean =>
      held.panels.some((panel) => panel.at !== null && panel.blocks.some((block) => block.kind === 'meter' && block.resetsAt.date > panel.at! && block.resetsAt.date <= at)),
    close() {
      begin(false)
    },
  }
}

export type Dashboard = ReturnType<typeof createDashboard>
