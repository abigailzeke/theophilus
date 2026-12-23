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
// route takes it.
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
//   read. A refresh that fails changes nothing;
// - remove() deletes a file, through the one function given that deletes
//   one by its path under outputs/, and, deleted or already gone, takes it
//   out of the list; otherwise it says why it could not (`Deletion`);
// - close() lets go of every file held, and of any read in flight.
// Only the newest read of the first page applies its answer, and an older
// page applies only to the list it was asked of.

import { reactive } from 'vue'
import type { Result } from './api'
import { fileOf, type AttachedFile } from './files'
import { pathOf } from './paths'
import { timeOf } from './when'

// A file under outputs/, as the list holds it: its ID, name and size; the
// folder it lies in there, '' at the top; when it was last changed; and
// either its object, by which it opens, or the kind of its refusal.
export interface Output {
  id: string
  name: string
  bytes: number
  folder: string
  changed: Date
  file: AttachedFile | null
  refused: string | null
}

export interface OutputsPage {
  outputs: Output[]
  before: string | null
}

const isText = (value: unknown): value is string => typeof value === 'string'
const pathUnder = (folder: string, name: string) => (folder ? `${folder}/${name}` : name)

// Shapes one file of a page, or returns null when it is not of its shape:
// a file that opens is a whole file object, its direction the agent's,
// and its refusal null; one that does not has a refusal, a word, and no
// type.
export function outputOf(given: unknown): Output | null {
  if (given === null || typeof given !== 'object' || Array.isArray(given)) return null
  const { folder, changed, refused, media_type: type, ...rest } = given as Record<string, unknown>
  const date = isText(changed) ? timeOf(changed) : null
  if (!isText(folder) || !date) return null
  if (refused === null) {
    const file = fileOf({ ...rest, media_type: type })
    if (!file || file.direction !== 'presented') return null
    const { id, name, bytes } = file
    const address = pathOf`/api/outputs/${pathUnder(folder, name)}`
    return address === null ? null : { id, name, bytes, folder, changed: date, file: { ...file, address }, refused: null }
  }
  const { id, name, bytes } = rest
  if (!isText(refused) || !refused || type !== null || !isText(id) || !id || !isText(name) || !name) return null
  if (typeof bytes !== 'number' || !Number.isSafeInteger(bytes) || bytes < 0) return null
  return { id, name, bytes, folder, changed: date, file: null, refused }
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
  // The number of the newest read of the first page, and of the list it
  // applies to, which open() and close() begin again.
  let firsts = 0
  let lists = 0

  async function first(fresh: boolean) {
    const mine = ++firsts
    const list = lists
    const result = await read()
    if (mine !== firsts || list !== lists) return
    const page = result.ok ? pageOf(result.data) : null
    if (!page) {
      if (fresh) held.phase = 'failed'
      return
    }
    if (fresh || held.phase !== 'shown') {
      held.outputs = page.outputs
      held.before = page.before
    } else merged(page)
    held.phase = 'shown'
  }

  // The first page read again, in place of the files held as far down as
  // it reaches; below it, those held, each once.
  function merged(page: OutputsPage) {
    if (page.before === null) {
      held.outputs = page.outputs
      held.before = null
      return
    }
    const last = page.outputs[page.outputs.length - 1]
    const ids = new Set(page.outputs.map((each) => each.id))
    const below = last ? held.outputs.filter((each) => !ids.has(each.id) && older(each, last)) : []
    held.outputs = [...page.outputs, ...below]
  }

  return {
    state: held,
    open() {
      lists += 1
      held.phase = 'reading'
      held.outputs = []
      held.before = null
      held.olderBusy = false
      held.olderFailed = false
      void first(true)
    },
    retry() {
      if (held.phase !== 'failed') return
      held.phase = 'reading'
      void first(true)
    },
    refresh() {
      if (held.phase === 'shown') void first(false)
    },
    async older() {
      const before = held.before
      if (held.phase !== 'shown' || before === null || held.olderBusy) return
      const list = lists
      held.olderBusy = true
      held.olderFailed = false
      const result = await read(before)
      if (list !== lists) return
      held.olderBusy = false
      const page = result.ok ? pageOf(result.data) : null
      if (!page) {
        held.olderFailed = true
        return
      }
      const ids = new Set(held.outputs.map((each) => each.id))
      held.outputs = [...held.outputs, ...page.outputs.filter((each) => !ids.has(each.id))]
      if (held.before === before) held.before = page.before
    },
    async remove(output: Output): Promise<Deletion> {
      const result = await deleteOne(outputPath(output))
      if (!result.ok && result.kind === 'unreachable') return 'unreachable'
      if (!result.ok && result.error !== 'gone') return result.error === 'not_a_file' ? 'not_a_file' : 'failed'
      held.outputs = held.outputs.filter((each) => each.id !== output.id)
      return 'deleted'
    },
    close() {
      lists += 1
      firsts += 1
      held.phase = 'reading'
      held.outputs = []
      held.before = null
      held.olderBusy = false
      held.olderFailed = false
    },
  }
}

export type Outputs = ReturnType<typeof createOutputs>

// Whether a file stands below another in the list: changed earlier, or at
// the same time and after it by its ID, as the server orders them.
function older(each: Output, than: Output): boolean {
  const [a, b] = [each.changed.getTime(), than.changed.getTime()]
  return a < b || (a === b && each.id > than.id)
}
