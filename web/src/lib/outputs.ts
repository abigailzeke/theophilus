// The files under outputs/ in the Workspace, as the Files view lists them
// (FilesView): what the agent has written there for the user, read from
// GET /api/outputs a page at a time, newest first by when each was last
// changed. Its body is untrusted, so outputOf() and pageOf() shape it, and
// a file not of its shape is passed over.
//
// Each file is the object a file of the conversation is (lib/files.ts),
// by which it opens as a card does, its bytes at an address of their own,
// GET /api/outputs/<path>; with what a list adds: the folder it lies in
// under outputs/, when it was last changed, and, for a file the server would
// not serve, the kind of its refusal, in place of the object. Its ID is what
// the list, its rows and the way back to one tell it from another by, and no
// route takes it. The address names the file's version, its size and the
// nanosecond it was changed, which the server passes over: a file the agent
// has rewritten is at another address, so that neither the browser nor
// lib/open.ts gives what it read of the one before.
//
// createOutputs() holds the list for the view, through one function that
// reads a page, given it, and nothing else of the App:
// - open() reads the first page afresh, as the view opens, and says so
//   while it reads (`reading`), or that it could not (`failed`), which
//   retry() reads again;
// - older() reads the page after the last one held, once the first is in
//   hand, and appends it; a failure says so where it is asked
//   (`olderFailed`), and the next older() reads it again;
// - refresh() reads the first page again, as a notice asks, with the list
//   kept as it is shown until the answer comes, and merges it in: the
//   first page's files in place of those held as far down as it reaches,
//   then those held below it, each once, so that the older pages read stay
//   read. Where no file of the page stands where one held did, more may
//   have come than a page holds, and the page and its cursor are taken in
//   place of the list. A refresh that fails changes nothing. One asked
//   while the first page is being read is made once that read has answered,
//   since what it reads may be older than the notice, and once for however
//   many were asked; with no list held, nothing is read;
// - remove() deletes a file, through the one function given that deletes
//   one by its path under outputs/, and, deleted or already gone, takes it
//   out of the list; otherwise it says why it could not (`Deletion`);
// - close() lets go of every file held, and of any read in flight.
// The first page is read once at a time, and an answer applies only to the
// list it was asked of.
//
// The files stand in the server's order, by each one's own cursor: when it
// was changed, in nanoseconds, and its ID. `changed` is the same time to the
// second, for a reader, and never says which of two files is the newer.

import { reactive } from 'vue'
import type { Result } from './api'
import { fileOf, type AttachedFile } from './files'
import { HALF_PAIR, pathOf } from './paths'
import { timeOf } from './when'

// A file under outputs/, as the list holds it: its ID, name and size; the
// folder it lies in there, '' at the top; when it was last changed; its
// place in the server's order, its cursor; either its object, by which it
// opens, or the kind of its refusal; and whether it can be deleted, which
// one whose path is not UTF-8 cannot be, since no address names it.
export interface Output {
  id: string
  name: string
  bytes: number
  folder: string
  changed: Date
  cursor: string
  file: AttachedFile | null
  refused: string | null
  deletable: boolean
}

export interface OutputsPage {
  outputs: Output[]
  before: string | null
}

// A file's cursor, as the server gives it: a time in nanoseconds, and its
// ID.
const CURSOR = /^-?\d+\.[0-9a-f]+$/

const isText = (value: unknown): value is string => typeof value === 'string'
const pathUnder = (folder: string, name: string) => (folder ? `${folder}/${name}` : name)

// Shapes one file of a page, or returns null when it is not of its shape:
// a file that opens is a whole file object, its direction the agent's,
// and its refusal null; one that does not has a refusal, a word, and no
// type.
export function outputOf(given: unknown): Output | null {
  if (given === null || typeof given !== 'object' || Array.isArray(given)) return null
  const { folder, changed, cursor, refused, media_type: type, ...rest } = given as Record<string, unknown>
  const date = isText(changed) ? timeOf(changed) : null
  if (!isText(folder) || !date || !isText(cursor) || !CURSOR.test(cursor)) return null
  if (refused === null) {
    const file = fileOf({ ...rest, media_type: type })
    if (!file || file.direction !== 'presented') return null
    const { id, name, bytes } = file
    const version = `${bytes}-${cursor.split('.')[0]}`
    const address = pathOf`/api/outputs/${pathUnder(folder, name)}?version=${version}`
    return address === null ? null : { id, name, bytes, folder, changed: date, cursor, file: { ...file, address }, refused: null, deletable: true }
  }
  const { id, name, bytes } = rest
  if (!isText(refused) || !refused || type !== null || !isText(id) || !id || !isText(name) || !name) return null
  if (typeof bytes !== 'number' || !Number.isSafeInteger(bytes) || bytes < 0) return null
  return { id, name, bytes, folder, changed: date, cursor, file: null, refused, deletable: !HALF_PAIR.test(pathUnder(folder, name)) }
}

// What something other than the list tells of a file under outputs/, as a
// question that is about one does: its path there, its name, its media type,
// its size and when it was last changed, each null where it is not told.
export interface OutputFacts {
  path: string | null
  name: string
  mediaType: string | null
  bytes: number | null
  changed: string | null
}

// The object by which that file opens, or null for one with no path, no type
// or no size, which is gone or cannot be opened. Its address names its version
// too: by when it was changed where that is told, as the address of its picture
// does (lib/dashboard.ts), so that both are one, and by its size where it is
// not. Its path is what tells it from another.
export function fileFrom({ path, name, mediaType, bytes, changed }: OutputFacts): AttachedFile | null {
  if (path === null || mediaType === null || bytes === null) return null
  const address = pathOf`/api/outputs/${path}?version=${changed ?? String(bytes)}`
  return address === null ? null : { id: path, name, media_type: mediaType, bytes, width: null, height: null, direction: 'presented', address }
}

// Shapes a page: its files of the shape, once each by their ID, in its
// order, and its cursor; or null when the body is not a page.
export function pageOf(given: unknown): OutputsPage | null {
  if (given === null || typeof given !== 'object' || Array.isArray(given)) return null
  const { files, before } = given as Record<string, unknown>
  if (!Array.isArray(files) || (before !== null && (!isText(before) || !before))) return null
  const seen = new Set<string>()
  const outputs: Output[] = []
  for (const each of files) {
    const output = outputOf(each)
    if (!output || seen.has(output.id)) continue
    seen.add(output.id)
    outputs.push(output)
  }
  return { outputs, before }
}

// Where a file's link stood in the Files view when a file was opened from
// it: the file's ID, and the top of its link on the screen.
export interface RowStanding {
  output: string
  top: number
}

// The files held, grouped by the day each was last changed on, in order.
export interface OutputDay {
  key: string
  outputs: Output[]
}
export function outputDays(outputs: readonly Output[], dayOf: (date: Date) => string): OutputDay[] {
  const days: OutputDay[] = []
  for (const output of outputs) {
    const key = dayOf(output.changed)
    const last = days[days.length - 1]
    if (last?.key === key) last.outputs.push(output)
    else days.push({ key, outputs: [output] })
  }
  return days
}

// Reads a page: the first, or the one after the cursor given; and deletes
// the file at a path under outputs/.
export type ReadOutputs = (before?: string) => Promise<Result<unknown>>
export type DeleteOutput = (path: string) => Promise<Result<unknown>>

// How a deletion ended: the file deleted, or found gone, and out of the
// list; or not deleted, with no answer, refused as no file the App can
// delete, or failed otherwise.
export type Deletion = 'deleted' | 'unreachable' | 'not_a_file' | 'failed'

// A file's path under outputs/.
export const outputPath = (output: Output) => pathUnder(output.folder, output.name)

// How the first read stands: reading, failed, or shown.
export type OutputsPhase = 'reading' | 'failed' | 'shown'

export function createOutputs(read: ReadOutputs, deleteOne: DeleteOutput) {
  const held = reactive({
    phase: 'reading' as OutputsPhase,
    outputs: [] as Output[],
    before: null as string | null,
    olderBusy: false,
    olderFailed: false,
  })
  // The number of the list held, which open() and close() begin again, so
  // that an answer to an earlier one is passed over; whether one is held;
  // whether its first page is being read; and whether a notice came
  // meanwhile, for which it is read once more.
  let list = 0
  let isHeld = false
  let isReading = false
  let isDue = false

  function begin(isOpened: boolean) {
    list += 1
    isHeld = isOpened
    isReading = false
    isDue = false
    Object.assign(held, { phase: 'reading', outputs: [], before: null, olderBusy: false, olderFailed: false })
  }

  async function readFirst() {
    const mine = list
    isReading = true
    isDue = false
    const result = await read()
    if (mine !== list) return
    isReading = false
    const page = result.ok ? pageOf(result.data) : null
    if (page) {
      if (held.phase === 'shown') merge(page)
      else take(page)
      held.phase = 'shown'
    } else if (held.phase !== 'shown') held.phase = 'failed'
    if (isDue) void readFirst()
  }

  function take(page: OutputsPage) {
    held.outputs = page.outputs
    held.before = page.before
    held.olderFailed = false
  }

  // The first page read again, in place of the files held as far down as
  // it reaches; below it, those held, each once. Where the page and the list
  // have no file in one place, what lies between them is not known, and the
  // page is taken whole.
  function merge(page: OutputsPage) {
    const places = new Set(held.outputs.map((each) => each.cursor))
    const last = page.outputs.at(-1)
    if (page.before === null || !last || !page.outputs.some((each) => places.has(each.cursor))) return take(page)
    const ids = new Set(page.outputs.map((each) => each.id))
    held.outputs = [...page.outputs, ...held.outputs.filter((each) => !ids.has(each.id) && isBelow(each, last))]
  }

  return {
    state: held,
    open() {
      begin(true)
      void readFirst()
    },
    retry() {
      if (held.phase !== 'failed') return
      held.phase = 'reading'
      if (!isReading) void readFirst()
    },
    refresh() {
      if (!isHeld) return
      if (isReading) isDue = true
      else void readFirst()
    },
    async older() {
      const before = held.before
      if (held.phase !== 'shown' || before === null || held.olderBusy) return
      const mine = list
      held.olderBusy = true
      held.olderFailed = false
      const result = await read(before)
      if (mine !== list) return
      held.olderBusy = false
      // A refresh took another list in this one's place meanwhile.
      if (held.before !== before) return
      const page = result.ok ? pageOf(result.data) : null
      if (!page) {
        held.olderFailed = true
        return
      }
      const ids = new Set(held.outputs.map((each) => each.id))
      held.outputs = [...held.outputs, ...page.outputs.filter((each) => !ids.has(each.id))]
      held.before = page.before
    },
    async remove(output: Output): Promise<Deletion> {
      const result = await deleteOne(outputPath(output))
      if (!result.ok && result.kind === 'unreachable') return 'unreachable'
      if (!result.ok && result.error !== 'gone') return result.error === 'not_a_file' ? 'not_a_file' : 'failed'
      held.outputs = held.outputs.filter((each) => each.id !== output.id)
      return 'deleted'
    },
    close() {
      begin(false)
    },
  }
}

export type Outputs = ReturnType<typeof createOutputs>

// Whether a file stands below another in the server's order: changed
// earlier, or at the same nanosecond and after it by its ID.
function isBelow(each: Output, than: Output): boolean {
  const [[a, id], [b, other]] = [each.cursor.split('.'), than.cursor.split('.')]
  return a === b ? id > other : BigInt(a) < BigInt(b)
}
