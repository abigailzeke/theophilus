// The conversation as the entries the view draws.
//
// buildEntries(server, pending, notes, firstWords, answering, stopping) merges
// the server's messages, the messages being sent (Pending), the notes (Note)
// and the agent's first words into one list of Entry, oldest first.
// - Each entry's `about` names the user message whose log its control
//   opens. A reply belongs to the user message before it in the same
//   session; the first words belong to none.
// - A message the server reports as being answered (`answering`), with no
//   reply drawn on this device, is followed by an empty streaming reply.
// - A reply streaming on this device carries its message's `sure`.
// - A reply that was ended before it was whole carries how, `ended`, in the
//   server's word, and so does a message of the user's of which nothing was
//   kept, whose failure then says nothing itself; but none while it is being
//   answered again.
// - The one whose reply is being stopped (`stopping`) is marked so, and what is
//   to come of it is not: the reply, or, where nothing of that is drawn, the
//   user's message, with no reply after it.
// - A message carries its files, in either direction, where it has any:
//   the server's, or, until the server holds it, those it was sent with,
//   and for a reply, those presented with it as it was written. A reply
//   with files and no words is not empty.
//
// entryTime(entry) returns an entry's time: its record's on the server, so
// that it is the same on every device. A message has the time this device
// first drew it until its record's is known. A reply has none until then:
// neither one being written, nor one that was empty, which is never recorded.
// earlierRuns(messages) returns the earlier messages as runs, one per
// session, never mixed with these. Nothing here reads the store or calls
// the server.

import type { EarlierMessage, ServerMessage } from './api'
import type { AttachedFile } from './files'
import type { About } from './log'
import { toRaw } from 'vue'
import type { Failure, FirstWords, Note, Pending } from './store'

// The message a log was opened from, for the way back to it: its control,
// by its id, and the message by what outlives the key that id is made of,
// since a message sent on this device takes the server's key once the
// server holds it: the id of the user's message it is about, and whether
// it is the reply to that message.
export interface OpenedFrom {
  control: string
  about: string
  reply: boolean
}

// Where a file's card stood as the reader opened from it: the file's ID,
// which its card carries as its handle, data-card, and its top on the
// screen.
export interface CardStanding {
  file: string
  top: number
}

export type Entry =
  | { type: 'user'; key: string; text: string; files?: AttachedFile[]; status: Pending['status'] | null; failure: Failure | null; pending: Pending | null; about: About | null; ended?: string; stopping?: boolean }
  | { type: 'agent'; key: string; text: string; files?: AttachedFile[]; streaming: boolean; empty: boolean; about: About | null; sure?: number; ended?: string; stopping?: boolean }
  | { type: 'note'; key: string; note: Note }

// When this device first drew each message being sent, by ID. It is the
// message's time until its record's is known, and names its controls. Kept
// for the life of the page.
const firstDrawn = new Map<string, string>()
function drawnAt(id: string): string {
  let time = firstDrawn.get(id)
  if (time === undefined) {
    time = new Date().toISOString()
    firstDrawn.set(id, time)
  }
  return time
}

// A message's time while only this device holds it: its record's, once the
// stream has said it.
const sentAt = (each: Pending) => each.recordedAt?.user ?? drawnAt(each.id)

// Each message's time, by the entry drawn for it.
const times = new WeakMap<Entry, string>()

// An entry's time as ISO 8601, or null for a note.
export function entryTime(entry: Entry): string | null {
  return times.get(entry) ?? null
}

// The earlier messages, drawn above the open session's as one run per
// session, each followed by that session's note. Every entry is settled,
// has its own time and an `about` of null, so it has no log control, no
// status and nothing to resend.
//
// An entry's key is assigned the first time its message object is drawn,
// and kept while it is held, so it stays stable as older pages are
// prepended. Two identical messages get two keys, and no key can collide
// with one of the open session's.
export interface EarlierRun {
  session: string
  key: string
  entries: Entry[]
}

const slots = new WeakMap<object, number>()
let slotted = 0
function slotOf(message: EarlierMessage): number {
  const raw = toRaw(message)
  let slot = slots.get(raw)
  if (slot === undefined) {
    slot = ++slotted
    slots.set(raw, slot)
  }
  return slot
}

export function earlierRuns(messages: EarlierMessage[]): EarlierRun[] {
  const runs: EarlierRun[] = []
  for (const message of messages) {
    const key = `earlier ${slotOf(message)}`
    const files = carried(message.files)
    const entry: Entry =
      message.sender === 'user'
        ? { type: 'user', key, text: message.text, ...files, status: null, failure: null, pending: null, about: null, ...endedAs(message.ended) }
        : { type: 'agent', key, text: message.text, ...files, streaming: false, empty: emptyReply(message.text, message.files), about: null, ...endedAs(message.ended) }
    times.set(entry, message.time)
    const last = runs[runs.length - 1]
    if (last && last.session === message.session) last.entries.push(entry)
    else runs.push({ session: message.session, key: '', entries: [entry] })
  }
  // A run's key comes from its last message, which no other run holds.
  for (const run of runs) run.key = `plaque ${run.entries[run.entries.length - 1].key}`
  return runs
}

// Whether a reply has nothing to draw: no words and no file.
const emptyReply = (text: string, files: readonly AttachedFile[] = []) => text.trim() === '' && !files.length

// How a run was ended, where it was.
const endedAs = (ended: string | null | undefined): { ended?: string } => (ended ? { ended } : {})

// An entry's files, where it has any.
const carried = (files: AttachedFile[] | undefined): { files?: AttachedFile[] } => (files?.length ? { files } : {})

export function buildEntries(
  server: ServerMessage[],
  pending: Pending[],
  notes: Note[],
  firstWords: FirstWords | null = null,
  answering: string | null = null,
  stopping: string | null = null,
): Entry[] {
  const all: Entry[] = []
  // Each message is added with its time.
  const entries = {
    push(entry: Entry, time: string | null = null) {
      if (time !== null) times.set(entry, time)
      all.push(entry)
    },
  }
  // Once done, the first words are recorded; when the server's messages
  // hold them, that copy is drawn instead.
  if (firstWords && !(firstWords.done && server.length)) {
    entries.push({ type: 'agent', key: 'first-words', text: firstWords.text, streaming: !firstWords.done, empty: false, about: null }, drawnAt('first-words'))
  }
  // A message refused as taken is never the server's message of its ID.
  const byId = new Map(pending.filter((each) => !each.taken).map((each) => [each.id, each]))
  const placed = new Set<string>()
  const ids = new Set<string>()
  for (const message of server) if (message.id) ids.add(message.id)
  for (const each of pending) ids.add(each.id)
  const notesAfter = (id: string) => notes.filter((note) => note.after === id)

  // A message's reply while only this device holds it: still streaming,
  // or empty, which the server never records.
  const localReply = (each: Pending, key: string, about: About) => {
    const files = carried(each.presented)
    if (each.status === 'streaming') {
      if (isStoppedUnread(each)) return
      entries.push({ type: 'agent', key, text: each.reply, ...files, streaming: true, empty: false, about, sure: each.sure, ...(each.id === stopping ? { stopping: true } : {}) })
    } else if (each.status === 'answered') {
      entries.push({ type: 'agent', key, text: each.reply, ...files, streaming: false, empty: emptyReply(each.reply, each.presented), about, ...endedAs(each.ended) }, each.recordedAt?.agent)
    }
  }
  // Whether the reply to a message of this device's is being stopped with
  // nothing of it drawn.
  const isStoppedUnread = (each: Pending) => each.id === stopping && emptyReply(each.reply, each.presented)
  // What a message of this device's says of its own turn, under it.
  const saidOf = (each: Pending) => (isStoppedUnread(each) ? { failure: null, stopping: true } : { failure: each.failure, ...(each.status === 'failed' ? endedAs(each.ended) : {}) })

  // The latest user message seen so far in the server's list.
  let lastUser: About | null = null
  server.forEach((message, index) => {
    const files = carried(message.files)
    if (message.sender === 'agent') {
      entries.push({ type: 'agent', key: `s${index}`, text: message.text, ...files, streaming: false, empty: emptyReply(message.text, message.files), about: lastUser, ...endedAs(message.ended) }, message.time)
      return
    }
    const about = message.id ? { id: message.id, time: message.time, text: message.text } : null
    lastUser = about
    const mine = message.id ? byId.get(message.id) : undefined
    const answered = server[index + 1]?.sender === 'agent'
    // The server reports this message as being answered.
    const isAnswering = answering !== null && message.id === answering && !answered
    const isStopping = isAnswering && message.id === stopping
    entries.push({
      type: 'user',
      key: `s${index}`,
      text: message.text,
      ...files,
      status: mine && !answered ? mine.status : null,
      ...(mine && !answered ? saidOf(mine) : { failure: null, ...(isStopping ? { stopping: true } : isAnswering ? {} : endedAs(message.ended)) }),
      pending: mine && !answered ? mine : null,
      about,
    }, message.time)
    if (message.id) for (const note of notesAfter(message.id)) entries.push({ type: 'note', key: note.key, note })
    if (mine) {
      placed.add(mine.id)
      if (!answered) localReply(mine, `${mine.key}r`, about ?? { id: mine.id, time: sentAt(mine), text: mine.text })
    }
    // This device draws no reply for one that is being answered.
    const drawn = mine && (mine.status === 'sending' || mine.status === 'streaming' || mine.status === 'answered')
    if (isAnswering && !isStopping && !drawn) {
      entries.push({ type: 'agent', key: 'answering', text: '', streaming: true, empty: false, about })
    }
  })

  for (const each of pending) {
    if (placed.has(each.id)) continue
    const about = { id: each.id, time: sentAt(each), text: each.text }
    entries.push({ type: 'user', key: each.key, text: each.text, ...carried(each.files?.map((file) => file.file)), status: each.status, ...saidOf(each), pending: each, about }, about.time)
    for (const note of notesAfter(each.id)) entries.push({ type: 'note', key: note.key, note })
    localReply(each, `${each.key}r`, about)
  }

  for (const note of notes) {
    if (note.after === null || !ids.has(note.after)) entries.push({ type: 'note', key: note.key, note })
  }
  return all
}
