// A fake API server for the store's tests: each call answers from what the
// test set, and is counted.

import type { Answer, Api, EarlierPage, Messages, Names, NoticesOutcome, Outcome, PermissionRequest, Quote, Result, SessionState, Stopped, StreamHandlers, UnsavedSession, Answered, WordsOutcome } from '../../src/lib/api'
import type { AttachedFile } from '../../src/lib/files'
import { createStore } from '../../src/lib/store'
import { attached } from './attached'
import { named } from './named'

export type Step = (id: string, text: string, handlers: StreamHandlers) => Outcome | Promise<Outcome>
// A watch of the agent's first words, as a test scripts it.
export type WordsStep = (handlers: StreamHandlers) => WordsOutcome | Promise<WordsOutcome>
// An upload, as a test scripts it: what the server answers for the file.
export type UploadStep = (file: Blob, name: string, progress: (sent: number, total: number) => void, signal?: AbortSignal) => Result<AttachedFile> | Promise<Result<AttachedFile>>

// The messages and the pages of earlier ones as a test sets them: a field
// it leaves out is given as the server gives it when there is nothing to
// say, with no reply's numbers for the context bar, no message being
// answered, no first words, no earlier page and no one known to have
// requested a wrap-up.
export type GivenSession = Omit<SessionState, 'wrapped_up_by'> & Partial<Pick<SessionState, 'wrapped_up_by'>>
export type GivenPage = Omit<EarlierPage, 'sessions'> & { sessions: Record<string, GivenSession> }
export type GivenMessages = Omit<Messages, 'context_tokens' | 'context_window' | 'answering' | 'first_words' | 'earlier'> & {
  context_tokens?: number | null
  context_window?: number | null
  answering?: string | null
  first_words?: boolean
  earlier?: GivenPage | null
}

// A page a test made not of the page's shape, to see the store refuse it,
// is given as it is.
function pageOf(given: GivenPage): EarlierPage {
  if (given === null || typeof given !== 'object' || given.sessions === null || typeof given.sessions !== 'object') return given as EarlierPage
  const sessions: Record<string, SessionState> = {}
  for (const [session, standing] of Object.entries(given.sessions)) {
    sessions[session] = standing !== null && typeof standing === 'object' ? { wrapped_up_by: null, ...standing } : standing
  }
  return { ...given, sessions }
}

function messagesOf(given: GivenMessages): Messages {
  const { earlier, ...rest } = given
  return { context_tokens: null, context_window: null, answering: null, first_words: false, ...rest, earlier: earlier === undefined || earlier === null ? null : pageOf(earlier) }
}

// The connections of a fresh install, as GET /api/connections gives them,
// and the latest run's servers before any run.
const CONNECTIONS = { servers: [], connectors: { on: true, chosen: null, deployment: true }, found: null }
const NO_RUN = { servers: [], seen_at: null, connectors: null }

export function fake() {
  // Each message sent, with what it quotes where it quotes anything.
  const sent: Array<{ id: string; text: string; files: string[]; quotes?: Quote[] }> = []
  // Each upload, by its name, in order.
  const uploaded: string[] = []
  let uploads = 0
  const answered: Array<{ id: string; answer: Answer }> = []
  // Each message asked to stop, by its ID, in order.
  const stops: string[] = []
  const waits: number[] = []
  // The store's clock, and the calls it has asked for later, which advance
  // runs when their time comes.
  const clock = { time: 0, timers: [] as Array<{ at: number; call: () => void }> }
  const advance = (milliseconds: number) => {
    clock.time += milliseconds
    for (const timer of [...clock.timers].sort((a, b) => a.at - b.at)) {
      if (timer.at > clock.time) continue
      clock.timers.splice(clock.timers.indexOf(timer), 1)
      timer.call()
    }
  }
  const calls = { messages: 0, permissions: 0, unsaved: 0, firstWords: 0, earlier: 0, memory: 0, newSession: 0, usage: 0 }
  const world = {
    steps: [] as Step[],
    // Each watch of the first words, in order; "none" when none is left.
    words: [] as WordsStep[],
    // Each upload in turn; past them, each file arrives at once, with an
    // ID of its own.
    uploads: [] as UploadStep[],
    messages: { session: 's1', messages: [] } as GivenMessages,
    // The answers to the next stops, in order; past them, each is told that
    // the message is being stopped.
    stopAnswers: [] as Array<Result<Stopped> | Promise<Result<Stopped>>>,
    permissions: [] as PermissionRequest[],
    unsaved: [] as UnsavedSession[],
    answers: [] as Array<Result<Answered>>,
    // What confirming the names gives, once; a success by default.
    naming: null as Result<Names> | null,
    // The version of the agent's photo the server holds, given with the
    // names and with the waiting requests.
    photo: null as string | null,
    // Held, so that a test can let a reading of the messages begin and end
    // when it says.
    messagesGate: null as Promise<void> | null,
    // The pages of earlier messages, by the cursor that asks for each, or
    // the answer to give for it; and a gate as for the messages.
    pages: {} as Record<string, GivenPage | Result<GivenPage>>,
    earlierGate: null as Promise<void> | null,
    // The cursors asked for, in order.
    asked: [] as string[],
    // The models' answer, as GET /api/models gives it; how many times it
    // was read; the answers to give the next reads and writes in place of
    // it, in order; and each write, in order.
    models: { models: [] } as { models: Array<Record<string, unknown>> },
    modelsRead: 0,
    modelReads: [] as Array<Result<unknown>>,
    modelWrites: [] as Array<Result<unknown>>,
    setModels: [] as Array<{ role: string; model: string | null }>,
    // The memory's updates, as GET /api/memory gives them, or the answer
    // to give in their place; and what New session gives, once.
    memory: { latest: null, updated_at: null, day_start_hour: 4, next_update_at: null } as unknown,
    memoryRead: null as Result<unknown> | null,
    newSession: null as Result<{ wrapped_up: string | null }> | null,
    // The account's usage, as GET /api/usage gives it, from a provider
    // that reports it and has not yet by default, or the answer to give in
    // its place.
    usage: { reports_usage: true, usage: null } as unknown,
    usageAnswer: null as Result<unknown> | null,
    // The pages of the files under outputs/, by the cursor that asks for
    // each, the first by '', or the answer to give for it, none by
    // default; and the cursors asked for, in order.
    outputs: {} as Record<string, unknown>,
    outputsAsked: [] as string[],
    // The answers to the next deletions of a file under outputs/, in order,
    // each a success past them; and the paths deleted, in order.
    deletions: [] as Array<Result<unknown>>,
    deleted: [] as string[],
    // The dashboard, as GET /api/dashboard gives it, with no panel by
    // default; the answers to give the next reads, and the next changes, in its
    // place, in turn; how many times it was read; and each choice or size of a
    // panel, and each order, in turn.
    dashboard: { panels: [] } as { panels: Array<Record<string, unknown>> },
    dashboardReads: [] as Array<Result<unknown> | Promise<Result<unknown>>>,
    dashboardWrites: [] as Array<Result<unknown> | Promise<Result<unknown>>>,
    dashboardRead: 0,
    chosen: [] as Array<{ id: string; shown?: boolean; size?: string }>,
    arranged: [] as string[][],
  }
  const api: Api = {
    names: async () => ({ ok: true, data: named({ agent: 'Agent', user: 'User', photo: world.photo }) }),
    confirmNames: async (user, agent) => {
      const given = world.naming
      world.naming = null
      return given ?? { ok: true, data: named({ agent, user, photo: world.photo }) }
    },
    messages: async () => {
      calls.messages += 1
      const data = messagesOf(structuredClone(world.messages))
      if (world.messagesGate) await world.messagesGate
      return { ok: true, data }
    },
    send: async (id, text, files, handlers, _signal, quotes = []) => {
      sent.push({ id, text, files: [...files], ...(quotes.length ? { quotes: [...quotes] } : {}) })
      const step = world.steps.shift()
      if (step) return step(id, text, handlers)
      handlers.started?.()
      return { kind: 'reply', text: 'Fine.', contextTokens: 100, contextWindow: 1000 }
    },
    stop: async (id) => {
      stops.push(id)
      return world.stopAnswers.shift() ?? { ok: true, data: { id, stopping: true } }
    },
    upload: async (file, name, progress, signal) => {
      uploaded.push(name)
      const step = world.uploads.shift()
      if (step) return step(file, name, progress, signal)
      progress(file.size, file.size)
      return { ok: true, data: attached({ id: `file${++uploads}`, name, media_type: file.type || 'application/octet-stream', bytes: file.size, width: null, height: null, direction: 'sent' }) }
    },
    firstWords: async (handlers) => {
      calls.firstWords += 1
      const step = world.words.shift()
      if (step) return step(handlers)
      return { kind: 'none' }
    },
    earlier: async (before) => {
      calls.earlier += 1
      world.asked.push(before)
      const given = world.pages[before]
      if (world.earlierGate) await world.earlierGate
      if (given === undefined) return { ok: false, kind: 'refused', status: 400, error: 'bad_request', message: '' }
      if (!('ok' in given)) return { ok: true, data: pageOf(structuredClone(given)) }
      return given.ok ? { ...structuredClone(given), data: pageOf(structuredClone(given.data)) } : structuredClone(given)
    },
    newSession: async () => {
      calls.newSession += 1
      const given = world.newSession
      world.newSession = null
      return given ?? { ok: true, data: { wrapped_up: 's1' } }
    },
    memory: async () => {
      calls.memory += 1
      return world.memoryRead ?? { ok: true, data: structuredClone(world.memory) }
    },
    usage: async () => {
      calls.usage += 1
      return world.usageAnswer ?? { ok: true, data: structuredClone(world.usage) }
    },
    permissions: async () => {
      calls.permissions += 1
      return { ok: true, data: { permissions: structuredClone(world.permissions), photo: world.photo } }
    },
    answer: async (id, answer) => {
      answered.push({ id, answer })
      return world.answers.shift() ?? { ok: true, data: { id, answer, saved: [] } }
    },
    grants: async () => ({ ok: true, data: { grants: [], every_shell_command: false } }),
    removeGrant: async (id) => ({ ok: true, data: { removed: id } }),
    everyShellCommand: async (on) => ({ ok: true, data: { every_shell_command: on } }),
    pacedBubbles: async (on) => ({ ok: true, data: { paced_bubbles: on } }),
    unsavedSessions: async () => {
      calls.unsaved += 1
      return { ok: true, data: { sessions: structuredClone(world.unsaved) } }
    },
    retryUnsaved: async (id) => ({ ok: true, data: { id } }),
    models: async () => {
      world.modelsRead += 1
      return world.modelReads.shift() ?? { ok: true, data: structuredClone(world.models) }
    },
    setModel: async (role, model) => {
      world.setModels.push({ role, model })
      const given = world.modelWrites.shift()
      if (given) return given
      for (const each of world.models.models) if (each.role === role) each.chosen = model
      return { ok: true, data: structuredClone(world.models) }
    },
    // The connections and the latest run's servers, as on a fresh install,
    // unless a test gives its own; each change answers with them unchanged.
    connections: async () => ({ ok: true, data: structuredClone(CONNECTIONS) }),
    addConnection: async () => ({ ok: true, data: structuredClone(CONNECTIONS) }),
    removeConnection: async () => ({ ok: true, data: structuredClone(CONNECTIONS) }),
    copyConnection: async () => ({ ok: true, data: structuredClone(CONNECTIONS) }),
    accountConnectors: async () => ({ ok: true, data: structuredClone(CONNECTIONS) }),
    mcpServers: async () => ({ ok: true, data: structuredClone(NO_RUN) }),
    outputs: async (before) => {
      world.outputsAsked.push(before ?? '')
      const given = world.outputs[before ?? ''] ?? { files: [], before: null }
      return given !== null && typeof given === 'object' && 'ok' in given ? (given as Result<unknown>) : { ok: true, data: structuredClone(given) }
    },
    deleteOutput: async (path) => {
      world.deleted.push(path)
      return world.deletions.shift() ?? { ok: true, data: { deleted: path } }
    },
    dashboard: async () => {
      world.dashboardRead += 1
      return world.dashboardReads.shift() ?? { ok: true, data: structuredClone(world.dashboard) }
    },
    changePanel: async (id, change) => {
      world.chosen.push({ id, ...change })
      const given = world.dashboardWrites.shift()
      if (given) return given
      for (const each of world.dashboard.panels) if (each.id === id) Object.assign(each, change)
      return { ok: true, data: structuredClone(world.dashboard) }
    },
    arrangePanels: async (order) => {
      world.arranged.push([...order])
      const given = world.dashboardWrites.shift()
      if (given) return given
      const place = (panel: Record<string, unknown>) => (order.includes(panel.id as string) ? order.indexOf(panel.id as string) : order.length)
      world.dashboard.panels.sort((one, other) => place(one) - place(other))
      return { ok: true, data: structuredClone(world.dashboard) }
    },
    // The stream of notices, held open until it is stopped. The fake's
    // reads say no notice's number, so the store asks for it only where a
    // test numbers them.
    notices: (_handlers, signal) =>
      new Promise<NoticesOutcome>((resolve) => {
        signal?.addEventListener('abort', () => resolve({ kind: 'ended' }))
      }),
  }
  let ids = 0
  const store = createStore({
    api,
    // A picture's JPEG, as the browser would make it: here, its bytes as
    // they are, named as a JPEG.
    prepare: async (file) => new Blob([file], { type: 'image/jpeg' }),
    newId: () => `id${++ids}`,
    wait: async (milliseconds) => {
      waits.push(milliseconds)
    },
    now: () => clock.time,
    later: (milliseconds, call) => {
      const timer = { at: clock.time + milliseconds, call }
      clock.timers.push(timer)
      return () => {
        const index = clock.timers.indexOf(timer)
        if (index >= 0) clock.timers.splice(index, 1)
      }
    },
  })
  return { api, store, sent, uploaded, answered, stops, waits, calls, world, clock, advance }
}

// Lets every promise the store started run to its end.
export async function settle(): Promise<void> {
  for (let round = 0; round < 5; round += 1) await new Promise((resolve) => setTimeout(resolve, 0))
}

export function request(id: string, grants: PermissionRequest['grants'] = []): PermissionRequest {
  return {
    id,
    tool: 'Bash',
    input: { command: 'git add . && npm test', description: 'Stage, test' },
    grants,
    withdrawn_at: '2026-12-11T09:09:30+08:00',
    seconds_left: 570,
    run_under_setting: false,
  }
}
