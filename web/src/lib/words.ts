// The App's own words, and the sentences of the log.
//
// W holds the App's labels and sentences, grouped by screen:
// - a label is one to three words, in sentence case;
// - a button is a verb, or a verb and its object;
// - a sentence is short and plain, in the present tense, or in the past
//   tense for what the log records.
//
// Above W, BY_PART (by component, then entry name) and CALLS (by port
// call) build each log entry's sentence from its Facts. lib/log.ts reaches
// them through W.log.sentences.

import { MOST_BYTES, MOST_FILES, MOST_PICTURE_BYTES } from './files'
import { grantWords, mcpParts, type Said } from './grants'
import { capText, marksIn } from './logtext'
import type { Facts } from './log'
import type { Sharing } from './open'
import { sessionWhen, timeOf } from './when'

// Log sentences. Each Say builds one entry's sentence from its Facts. A
// string from the entry becomes a subject, drawn with its characters made
// visible. A number is formatted by the App, with figure().

type Say = (facts: Facts) => Said
const t = (text: string) => ({ text })
const s = (subject: string) => ({ subject })
// A subject that is not a field's value, such as an entry's outcome or
// name. expand() reads no Theophilus marks in it.
const RAW = new WeakSet<object>()
const raw = (subject: string) => {
  const piece = { subject }
  RAW.add(piece)
  return piece
}
const figure = (value: number) => value.toLocaleString('en-GB')
const counted = (value: number, one: string, many: string) => (value === 1 ? `1 ${one}` : `${figure(value)} ${many}`)
const moreItems = (count: number) => counted(count, 'more item', 'more items')
const when = (text: string): Said => {
  const date = timeOf(text)
  return [t(date ? sessionWhen(date.toISOString()) : W.log.anUnknownTime)]
}
// What went wrong, by the class the server records it by, as the words
// after "failed: "; the classes are the server's own, then the system's.
// Any other class is an unexpected error, since its name says nothing to a
// user; and a word that is no class is null.
const UNEXPECTED = 'an unexpected error'
const FAILURES: Record<string, string> = {
  // A message, and the reply to it.
  NoNames: 'the names are not confirmed yet',
  MessageRefused: 'the message is not valid',
  AlreadySent: 'the message was already sent',
  ConversationIdTaken: 'another message has the same ID',
  AttachmentRefused: 'the memory did not accept a file',
  SessionClosed: 'the session is closed',
  Unavailable: 'the agent is unavailable',
  ModelUnavailable: 'the model is not available',
  CallFailed: 'the agent stopped with an error',
  TimedOut: 'the agent reached the time limit',
  Ended: 'the agent was stopped before it finished',
  EndedBeforeStart: 'the message was stopped before the agent began',
  // The agent's first message, and the names.
  NothingSaid: 'the agent wrote nothing',
  NamesChanged: 'a name was changed while it was being written',
  TemplateRefused: 'its instruction could not be prepared',
  NameRefused: 'the name is not valid',
  NameTaken: 'the name is already in use in the memory',
  TakenName: 'the name is already in use in the memory',
  NamesConfirmed: 'the names are already confirmed',
  // The memory, its key and its tasks.
  MemoryUnavailable: 'the memory is unavailable',
  MemoryKeyUnavailable: 'the memory key cannot be read',
  KeyFileRefused: 'the memory key cannot be read',
  KeyExists: 'there is already a memory key',
  SearchRefused: 'the search is not valid',
  TaskNotRunning: 'the task was no longer running',
  UnknownPage: 'there is no such page',
  UnknownCursor: 'there is no such page',
  // The conversation's own record, and its key.
  ConversationUnavailable: 'the conversation file cannot be read or saved',
  ConversationKeyUnavailable: 'the conversation key cannot be read',
  ConversationKeyFileRefused: 'the conversation key cannot be read',
  // Files, the agent's photo and what a request carries.
  FileRefused: 'the file is not supported',
  FileNotKept: 'the folder of its files cannot be written to',
  PhotoRefused: 'the image is not supported',
  BodyRefused: 'what was sent is incomplete or not valid',
  NotRead: 'the file cannot be read',
  NotFlushed: 'the disk did not confirm the change',
  // The settings, the usage, the connections and the permissions.
  SettingsUnreadable: 'the settings file cannot be read',
  UsageUnavailable: 'the usage file cannot be read or saved',
  ConnectionRefused: 'the connection is not valid',
  UnknownRequest: 'there is no such request',
  AlreadyAnswered: 'the request was already answered',
  Withdrawn: 'the request was withdrawn',
  NotOffered: 'the answer was not one of those offered',
  UnknownGrant: 'there is no such permission',
  // The dashboard and the work queue.
  ChoiceRefused: 'the dashboard’s file cannot be changed',
  DefinitionRefused: 'a panel’s definition is not valid',
  NotFilled: 'what it shows cannot be read',
  QueueRefused: 'the work queue did not accept the change',
  QueueUnread: 'the work queue cannot be read',
  // The services installed with Theophilus.
  ModulesRefused: 'the list of the installed services cannot be read',
  ModuleUnavailable: 'the installed service cannot be reached',
  ClientKeyUnavailable: 'the key to an installed service cannot be read',
  ClientKeyFileRefused: 'the key to an installed service cannot be read',
  PanelsUnavailable: 'the dashboard panels of an installed service cannot be read',
  // Theophilus itself.
  StartRefused: 'another Theophilus is using its memory, or its memory key is missing',
  Stopping: 'Theophilus is stopping',
  LogUnavailable: 'the log is unavailable',
  // The system's.
  OSError: 'the system reported an error',
  PermissionError: 'access was denied',
  FileNotFoundError: 'a file or a folder is missing',
  FileExistsError: 'a file of that name already exists',
  TimeoutError: 'it took too long',
  BrokenPipeError: 'the connection was closed',
  ConnectionResetError: 'the connection was closed',
  ConnectionAbortedError: 'the connection was closed',
  ConnectionRefusedError: 'the connection was refused',
}
const failureWords = (name: string): string | null => {
  if (Object.hasOwn(FAILURES, name)) return FAILURES[name]
  // A class's name begins with a capital, but for Python's few that end in
  // "error", as zlib's does.
  return /^_*[A-Z]|error$/.test(name) ? UNEXPECTED : null
}
const failure = (name: string) => {
  const words = failureWords(name)
  return words !== null ? t(words) : raw(name)
}
const error = (facts: Facts, field = 'error'): Said => {
  const given = facts.text(field)
  return given !== null ? [t(': '), failure(given)] : []
}
// A file's name, or any name the App did not write, isolated between
// U+2068 and U+2069, so that a direction mark in it, U+202E among them,
// turns none of the words round it.
export function isolated(name: string): string {
  return `\u2068${name}\u2069`
}

// Whether words end a sentence by themselves, as a question does, in any
// script, inside a quotation or a bracket too, and isolated or not: they are
// then given no stop.
export const endsSentence = (words: string): boolean => /[\p{Sentence_Terminal}…][\p{Pe}\p{Pf}"']*\u2069?$/u.test(words)

// A file's size, in the binary units a file's limit is set in, as the
// photo's limit of 1 MB is said: bytes under a kilobyte, whole kilobytes
// under a megabyte, and megabytes to one decimal place, none when whole.
const KILOBYTE = 1024
const MEGABYTE = KILOBYTE * KILOBYTE
function sizeWords(bytes: number): string {
  if (!Number.isSafeInteger(bytes) || bytes < 0) return 'Unknown size'
  if (bytes < KILOBYTE) return counted(bytes, 'byte', 'bytes')
  if (Math.round(bytes / KILOBYTE) < KILOBYTE) return `${figure(Math.round(bytes / KILOBYTE))} KB`
  return `${figure(Math.round((bytes / MEGABYTE) * 10) / 10)} MB`
}

// A file's type, by its media type, in the words a file's type is known
// by.
const TYPES: Record<string, string> = {
  'application/pdf': 'PDF',
  'text/markdown': 'Markdown',
  'text/csv': 'CSV',
  'text/plain': 'Text',
  'image/jpeg': 'JPEG image',
  'image/png': 'PNG image',
  'image/webp': 'WebP image',
}
function typeWords(mediaType: string): string {
  return Object.hasOwn(TYPES, mediaType) ? TYPES[mediaType] : 'File'
}

// A file as an entry logs it: its type, its width and height where it is
// a picture, and its size, each stated only when the entry has it.
const fileSaid = (f: Facts): Said => {
  const type = f.text('media_type')
  const width = f.count('width')
  const height = f.count('height')
  const bytes = f.count('bytes')
  const said: Said = []
  if (type !== null) said.push(Object.hasOwn(TYPES, type) ? t(TYPES[type]) : s(type))
  if (width !== null && height !== null) said.push(t(`${said.length ? ', ' : ''}${figure(width)} × ${figure(height)} pixels`))
  if (bytes !== null) said.push(t(`${said.length ? ', ' : ''}${counted(bytes, 'byte', 'bytes')}`))
  return said.length ? [t(': '), ...said] : []
}

// The names of Settings' switches: each the label of its switch, and quoted
// where a sentence names it.
const SHELL_SETTING = 'Allow all shell commands'
const ACCOUNT_SETTING = 'Account connectors'
const PAUSE_SETTING = 'Pause between messages'
const quoted = (setting: string) => `“${setting}”`

// The App's words for a mask Theophilus wrote into a command, from the
// token between U+E000 and U+E001.
function markWords(token: string): string {
  if (token === 'hidden') return W.log.marks.hidden
  const found = /^(chars|lines|more):([0-9]{1,9})$/.exec(token)
  if (!found) return W.log.marks.masked
  const count = Number(found[2])
  if (found[1] === 'chars') return counted(count, 'character', 'characters')
  if (found[1] === 'lines') return counted(count, 'line', 'lines')
  return counted(count, 'more character', 'more characters')
}

// A field's value as Said: text runs become subjects and Theophilus masks
// become marks. A mask may appear in any bounded text. The value is cut at
// TEXT_MOST, and the cut is stated.
export function markedSaid(value: string): Said {
  const cut = capText(value)
  const said: Said = marksIn(cut.text).map((run) => ('token' in run ? { mark: markWords(run.token) } : s(run.text)))
  if (cut.shown < cut.total) said.push(t(W.log.cut(cut.shown, cut.total)))
  return said
}

// A string that is not a field's value, cut the same way, with no marks
// read.
export function cutSaid(value: string): Said {
  const cut = capText(value)
  return cut.shown < cut.total ? [raw(cut.text), t(W.log.cut(cut.shown, cut.total))] : [raw(value)]
}

// Expands a sentence: reads the marks in each field's value, and cuts
// every string at TEXT_MOST.
function expand(said: Said): Said {
  return said.flatMap((piece) => ('subject' in piece ? (RAW.has(piece) ? cutSaid(piece.subject) : markedSaid(piece.subject)) : [piece]))
}

// What the agent did or asked to do, from the tool and its logged fields,
// as the words after "to", e.g. "run the shell command git status".
function act(facts: Facts): Said {
  const tool = facts.text('tool')
  const command = facts.text('command')
  const path = facts.text('path')
  const host = facts.text('host')
  // A search's file filter: `glob`, else `pattern`. Glob entries log it
  // under `pattern`, Grep entries under `glob`, and Grep entries from older
  // versions under `pattern`.
  const files = facts.text('glob') ?? facts.text('pattern')
  const matching = files !== null ? [t(' matching '), s(files)] : []
  const inPath = path !== null ? [t(' in '), s(path)] : []
  switch (tool) {
    case 'Bash': {
      const words: Said = command !== null ? [t('run the shell command '), s(command)] : [t('run a shell command')]
      if (facts.flag('background') === true) words.push(t(' in the background'))
      return words
    }
    case 'Write':
      return path !== null ? [t('write '), s(path)] : [t('write a file')]
    case 'Edit':
      return path !== null ? [t('edit '), s(path)] : [t('edit a file')]
    case 'Read':
      return path !== null ? [t('read '), s(path)] : [t('read a file')]
    case 'Glob':
      return [t('find files'), ...matching, ...inPath]
    case 'Grep':
      return [t('search files'), ...matching, ...inPath]
    case 'WebFetch':
      return host !== null ? [t('fetch a page from '), s(host)] : [t('fetch a page')]
    case 'WebSearch':
      return [t('search the web')]
    case 'ToolSearch':
      return [t('look up a tool')]
    case 'Agent':
      return [t('run a subagent')]
    case 'mcp__theophilus__search_memory':
      return [t('search the memory'), ...searchedBy(facts)]
    case 'mcp__theophilus__present_file':
      return path !== null ? [t('show you '), s(path)] : [t('show you a file')]
  }
  if (tool === null) return [t('use a tool')]
  const mcp = mcpParts(tool)
  if (mcp) return [t('use the tool '), s(mcp.tool), t(' of the server '), s(mcp.server)]
  return [t('use the tool '), s(tool)]
}

// How the memory was searched, never the search terms.
function searchedBy(facts: Facts): Said {
  const key = facts.text('key')
  if (key === null) return []
  const said: Record<string, string> = { entity: ' by name', date: ' by date', words: ' by keywords', of: ' from an earlier result' }
  return Object.hasOwn(said, key) ? [t(said[key])] : [t(' by '), s(key)]
}

const PERIODS: Record<string, string> = { day: 'a day', week: 'a week', month: 'a month', year: 'a year' }
const period = (facts: Facts): Said => {
  const given = facts.text('period')
  if (given === null) return [t('a period')]
  return Object.hasOwn(PERIODS, given) ? [t(PERIODS[given])] : [s(given)]
}

// Why Guardrails decided a request without asking the user.
const DECIDED_BY: Record<string, string> = {
  own_tool: ' (one of Theophilus’s own tools)',
  not_callable: ' (a Theophilus tool that cannot be called)',
  module: ' (a service installed with Theophilus)',
  module_refused: ' (its caller cannot make this change)',
  outputs: ' (in the Workspace’s outputs folder)',
  grant: ' (saved permission)',
  stopped: ' (Theophilus is stopping)',
  unreadable: ' (unreadable request)',
  no_turn: ' (no reply in progress)',
  too_many: ' (too many requests waiting)',
  timed_out: ' (no answer in time)',
  run_ending: ' (the reply was being ended)',
}

// Why a request was withdrawn, as the words after "because".
const WITHDRAWN: Record<string, string> = {
  timed_out: 'nobody answered in time',
  run_ending: 'the reply was being ended',
  turn_ended: 'the reply finished before an answer arrived',
  connection_closed: 'the connection closed before an answer arrived',
  stopping: 'Theophilus is stopping',
}

// The decision the agent reports for a call, when it reports one.
const DECISIONS: Record<string, string> = {
  user_temporary: ' (allowed once)',
  user_reject: ' (denied)',
  config: ' (allowed by built-in rules)',
}

// Why an MCP server list entry was left out of a run, or a service installed with
// Theophilus altogether, said after its name. Keyed by the reason from the server's
// claude_code_tools.name_problem, and the last, of a service alone, module_list's.
const SKIPPED_FOR: Record<string, string> = {
  no_name: ': its name is missing or invalid.',
  named_like_a_connector: ': a name that begins with “claude.ai” or “claude_ai” is reserved for the account’s connectors.',
  named_like_the_tool_server: ': the name “theophilus” is reserved for Theophilus’s own tools.',
  named_like_a_module: ': this name belongs to a service installed with Theophilus.',
  named_with_two_underscores: ': a name with two underscores in a row can give its tools another server’s names.',
  no_path: ': the path to its keys is invalid.',
}

// How a run of the agent ended: the time limit that stopped it, if one did,
// then the exit code it left, which says nothing of a run that was ended.
const timedOut = (after: number) => `timed out after ${counted(after, 'second', 'seconds')}`
const exitCode = (facts: Facts): string[] => {
  const exit = facts.outcome === 'Ended' ? null : facts.count('exit_code')
  return exit !== null ? [`exit code ${exit}`] : []
}
const limitAndExit = (facts: Facts): string[] => {
  const after = facts.count('timed_out_after')
  return [...(after !== null ? [timedOut(after)] : []), ...exitCode(facts)]
}

// Why a run of the agent was ended before it ended by itself, by its cause:
// for one the App does not know, no more than that it was. A limit's length is
// the log's to say, and is left out where it is missing.
const ENDED_BY: Record<string, (facts: Facts) => string> = {
  stopped: () => 'The agent was stopped at your request.',
  silent: (facts) => {
    const after = facts.count('silent_after')
    return `The agent was stopped after ${after !== null ? `${counted(after, 'second', 'seconds')} of` : 'a'} silence.`
  },
  timed_out: (facts) => {
    const after = facts.count('timed_out_after')
    return `The agent ${after !== null ? timedOut(after) : 'timed out'}.`
  },
  server_stopped: () => 'The agent was stopped because Theophilus was stopping.',
}
// The same of a message that somebody ended before the agent had begun, so
// that there was no agent to stop: it waited for its turn, or the agent was
// still being started.
const ENDED_BEFORE_START: Record<string, string> = {
  stopped: 'The message was stopped at your request before the agent began.',
  server_stopped: 'The message was stopped before the agent began, because Theophilus was stopping.',
}
const endedBy = (facts: Facts): string | null => {
  const cause = facts.text('cause')
  if (cause === null) return null
  if (facts.outcome === 'EndedBeforeStart' && Object.hasOwn(ENDED_BEFORE_START, cause)) return ENDED_BEFORE_START[cause]
  return Object.hasOwn(ENDED_BY, cause) ? ENDED_BY[cause](facts) : 'The agent was stopped before it finished.'
}
// How many tool calls it cut off, after why it was ended; or nothing.
const cutOff = (facts: Facts): string => {
  const cut = facts.count('cut')
  return cut ? ` ${counted(cut, 'tool call was', 'tool calls were')} cut off, and may be half done.` : ''
}

// How a run that no cause ended came to its end: what it took, and what it
// left.
const finished = (facts: Facts): Said => {
  const turns = facts.count('turns')
  const denials = facts.count('denials')
  const subtype = facts.text('subtype')
  const after = facts.count('timed_out_after')
  return [
    t(`The agent ${after !== null ? timedOut(after) : 'finished'}`),
    ...(turns !== null ? [t(` after ${counted(turns, 'turn', 'turns')}`)] : []),
    ...(denials ? [t(`, with ${counted(denials, 'denial', 'denials')}`)] : []),
    ...(subtype !== null && subtype !== 'success' ? [t(': '), s(subtype)] : []),
    ...exitCode(facts).map((each) => t(`, ${each}`)),
    t('.'),
  ]
}

const providerFailed = (lead: string): Say => (facts) => {
  if (facts.text('reason') === 'model_unavailable') return [t(`${lead}: the model is not available.`)]
  const ended = limitAndExit(facts)
  if (ended.length) return [t(`${lead}: ${ended.join(', ')}.`)]
  return [t(`${lead}: `), failure(facts.outcome ?? ''), t('.')]
}

// An entry's outcome, said after its sentence.
const outcomeSaid = (outcome: string): Said => [t(' Outcome: '), failure(outcome), t('.')]

// A request entry's lead, by outcome: "ok", "refused" or "failed". Any
// other outcome is appended after the sentence.
const REQUEST_LEAD: Record<string, string> = { refused: 'Rejected', failed: 'Failed to answer' }
const requestLead = (f: Facts) => (f.outcome !== null && Object.hasOwn(REQUEST_LEAD, f.outcome) ? REQUEST_LEAD[f.outcome] : 'Answered')
const requestEnd = (f: Facts): Said => (f.outcome !== null && !Object.hasOwn(REQUEST_LEAD, f.outcome) ? outcomeSaid(f.outcome) : [])

// The panel a dashboard entry is about, by its ID, as the words after "the
// dashboard panel".
const panelOf = (f: Facts): Said => {
  const panel = f.text('panel')
  return panel !== null ? [t(' '), s(panel)] : []
}
// The size it was given, as the words after the panel.
const sizeOf = (f: Facts): Said => {
  const size = f.text('size')
  return size !== null ? [t(' to '), s(size)] : []
}

// An item of the work queue, by its number, which is all the log keeps of
// one; and why a change of the queue, or a read of it, came to nothing, by
// the entry's reason, or else by its outcome.
const itemOf = (f: Facts) => (f.count('item') !== null ? `item ${f.count('item')}` : 'an item')
const QUEUE_REFUSED: Record<string, string> = {
  full: 'it holds as many open items as it can',
  no_item: 'no open item has that number',
  cannot_read: 'its file cannot be read',
  not_a_file: 'its file is not a regular file',
  too_large: 'its file is too large',
  not_a_queue: 'its file is damaged',
  newer_version: 'its file was saved by a newer version of Theophilus',
  cannot_write: 'its file could not be saved',
}
// Why, from a table of an entry's reasons: in its words, or as the entry
// gives it; or, with no reason, by what went wrong.
const why = (f: Facts, reasons: Record<string, string>) => {
  const reason = f.text('reason')
  if (reason === null) return failure(f.outcome ?? '')
  return Object.hasOwn(reasons, reason) ? t(reasons[reason]) : raw(reason)
}
const queueRefused = (f: Facts): Said => [t(': '), why(f, QUEUE_REFUSED), t('.')]

// Why a panel of the dashboard could not be filled; and why its choices
// could not be read or changed.
const DASHBOARD_REFUSED: Record<string, string> = {
  memory_unavailable: 'the memory is unavailable',
  conversation_unavailable: 'the conversation cannot be opened',
  queue_unread: 'the work queue cannot be read',
  cannot_read: 'the dashboard’s file cannot be read',
  not_a_file: 'the dashboard’s file is not a regular file',
  too_large: 'the dashboard’s file is too large',
  not_choices: 'the dashboard’s file is damaged',
  newer_version: 'the dashboard’s file was saved by a newer version of Theophilus',
  // A panel of a service installed with Theophilus: one whose service is
  // unavailable has a cause beside that, which says why.
  service_unavailable: 'its service is unavailable',
  failed: 'its service reported an error',
}
const SERVICE_UNAVAILABLE: Record<string, string> = {
  no_answer: 'its service did not respond',
  key_missing: 'the key to its service is missing',
  key_refused: 'its service refused the key',
  not_understood: 'the response of its service could not be read',
  store_unavailable: 'its service cannot use its data',
}
const dashboardRefused = (f: Facts): Said => {
  const cause = f.text('reason') === 'service_unavailable' ? f.text('cause') : null
  if (cause === null) return [t(': '), why(f, DASHBOARD_REFUSED), t('.')]
  return [t(': '), Object.hasOwn(SERVICE_UNAVAILABLE, cause) ? t(SERVICE_UNAVAILABLE[cause]) : raw(cause), t('.')]
}

// Why the services installed with Theophilus are not used, and why the agent
// goes without one of them for a reply.
const MODULES_UNUSED: Record<string, string> = {
  missing: 'their list is missing',
  cannot_read: 'their list cannot be read',
  newer_version: 'their list was saved by a newer version of Theophilus',
  named_twice: 'their list has one name twice',
  no_run_dir: 'no folder is set for the agent’s run files',
}
const MODULE_MISSED: Record<string, string> = {
  no_answer: 'it did not respond',
  key_missing: 'its key is missing',
  key_refused: 'its key was refused',
  not_understood: 'its response could not be read',
  failed: 'it reported an error',
}

// Entry sentences by component, then by entry name.
const BY_PART: Record<string, Record<string, Say>> = {
  theophilus: {
    starting: (f) => [t('Startup began'), ...(f.text('version') !== null ? [t(', version '), s(f.text('version') ?? '')] : []), t('.')],
    memory_key_made: () => [t('Created the memory key on first start.')],
    conversation_key_made: () => [t('Created the conversation key on first start.')],
    memory_unavailable: () => [t('The memory is unavailable, and Theophilus runs without it.')],
    memory_start_failed: () => [t('The memory could not be started. It is tried again.')],
    memory_available: () => [t('The memory is available again.')],
    conversation_behind: () => [t('The conversation’s record could not be brought up to date. It is tried again.')],
    conversation_journal_set_aside: () => [t('Set aside a journal that does not belong to the conversation file.')],
    setting_unknown: (f) => {
      const setting = f.text('setting')
      return setting !== null ? [t('Ignored an unknown setting in the settings file: '), s(setting), t('.')] : [t('Ignored an unknown setting in the settings file.')]
    },
    modules_unused: (f) => [t('The services installed with Theophilus are not used: '), why(f, MODULES_UNUSED), t('.')],
    module_left_out: (f) => {
      const server = f.text('server')
      const reason = f.text('reason')
      return [
        ...(server !== null ? [t('Left out the service '), s(server), t(', installed with Theophilus')] : [t('Left out a service installed with Theophilus')]),
        t(reason !== null && Object.hasOwn(SKIPPED_FOR, reason) ? SKIPPED_FOR[reason] : '.'),
      ]
    },
    start_refused: (f) => [t('Theophilus did not start'), ...(f.text('error') !== null || f.outcome === null ? error(f) : [t(': '), failure(f.outcome)]), ...(f.text('errno') !== null ? [t(', '), s(f.text('errno') ?? '')] : []), t('.')],
    run_left: (f) => {
      const seconds = f.count('wait_seconds')
      return [t(`A run of the agent from before this start had not ended${seconds !== null ? ` after ${counted(seconds, 'second', 'seconds')}` : ''}.`)]
    },
    started: (f) => [t(f.count('port') !== null ? `Theophilus started, listening on port ${f.count('port')}.` : 'Theophilus started.')],
    stopping: (f) => [t('Shutdown began'), ...(f.text('signal') !== null ? [t(' on '), s(f.text('signal') ?? '')] : []), t('.')],
    stopped: (f) => [t(f.flag('in_time') === false ? 'Theophilus stopped before the reply in progress finished.' : 'Theophilus stopped.')],
  },
  api_server: {
    request: (f) => {
      const method = f.text('method')
      const route = f.text('route')
      const status = f.count('status')
      const kind = f.text('kind')
      const asked: Said = []
      if (method !== null) asked.push(s(method))
      if (method !== null && route !== null) asked.push(t(' '))
      if (route !== null) asked.push(s(route))
      return [
        ...(asked.length ? [t(`${requestLead(f)} the App’s request `), ...asked] : [t(`${requestLead(f)} a request of the App`)]),
        ...(status !== null ? [t(`: ${status}`)] : []),
        ...(kind !== null ? [t(' ('), s(kind), t(')')] : []),
        t('.'),
        ...requestEnd(f),
      ]
    },
    failed: (f) => [t('A request failed unexpectedly'), ...error(f), t('.')],
    request_failed: (f) => [t('Could not handle a request'), ...error(f), t('.')],
    file_received: (f) => [t('Received a file from the App'), ...fileSaid(f), t('.')],
    output_deleted: (f) => {
      const path = f.text('path')
      return path !== null ? [t('Deleted a file from Files at your request: '), s(path), t('.')] : [t('Deleted a file from Files at your request.')]
    },
  },
  // A panel by its ID alone, which is all the log keeps of one.
  dashboard: {
    panel_filled: (f) => {
      const dropped = f.count('dropped')
      if (f.outcome !== null) return [t('Could not fill the dashboard panel'), ...panelOf(f), ...dashboardRefused(f)]
      return [t('Filled the dashboard panel'), ...panelOf(f), ...(dropped ? [t(`, leaving out ${counted(dropped, 'item', 'items')} that did not fit`)] : []), t('.')]
    },
    order_ignored: () => [t('The saved order of the dashboard panels could not be read, so the default order is used.')],
    size_ignored: () => [t('The saved sizes of the dashboard panels could not be read, so the default sizes are used.')],
    // A panel could not be looked through for what a message with no reply
    // had answered, as a message ends or is heard, or as the server starts.
    answers_unchecked: (f) => [t('Could not check the dashboard panel'), ...panelOf(f), t(' for answers whose message has no reply'), ...(f.outcome !== null ? [t(': '), failure(f.outcome)] : []), t('.')],
    // The panels of a service installed with Theophilus: which it has, as a
    // stream of their changes is opened, that it has more than are taken, and
    // that such a stream is over.
    panels_listed: (f) => {
      const server = f.text('server')
      const count = f.count('count')
      return [
        t('Read which dashboard panels '), ...(server !== null ? [t('the service '), s(server)] : [t('a service installed with Theophilus')]),
        t(` has${count !== null ? `: ${counted(count, 'panel', 'panels')}` : ''}.`),
      ]
    },
    panels_cut: (f) => {
      const server = f.text('server')
      const count = f.count('count')
      return [
        ...(server !== null ? [t('The service '), s(server)] : [t('A service installed with Theophilus')]),
        t(` offers more dashboard panels than are taken${count !== null ? `: the first ${figure(count)} are used` : ''}.`),
      ]
    },
    panels_lost: (f) => {
      const server = f.text('server')
      return [
        ...(server !== null ? [t('The service '), s(server)] : [t('A service installed with Theophilus')]), t(' no longer tells of changes to its dashboard panels'),
        ...(f.text('reason') !== null ? [t(': '), why(f, MODULE_MISSED)] : []), t('.'),
      ]
    },
    // What such a service says of a panel, or its icon, could not be used.
    panel_left_out: (f) => [t('Left out the dashboard panel'), ...panelOf(f), t(': its definition could not be used.')],
    panel_icon_refused: (f) => [t('The dashboard panel'), ...panelOf(f), t(' has no icon of its own: the file could not be used.')],
    // What each service last had is kept, for a start at which it is down.
    saved_panels_unread: () => [t('The saved panels of the services could not be read.')],
    saved_panels_unkept: (f) => [t(`The panels of the services could not be saved${f.text('reason') === 'too_large' ? ': their file would be too large' : ''}.`)],
  },
  tool_server: {
    request: (f) => {
      const rpc = f.text('rpc') ?? f.text('method')
      const tool = f.text('tool')
      const status = f.count('status')
      const result = f.text('result')
      return [
        t(`${requestLead(f)} an MCP request`),
        ...(rpc !== null ? [t(' '), s(rpc)] : []),
        ...(tool !== null ? [t(' for '), s(tool)] : []),
        ...(status !== null ? [t(`: ${status}`)] : []),
        ...(result !== null ? [t(' ('), s(result), t(')')] : []),
        t('.'),
        ...requestEnd(f),
      ]
    },
    call_let_go: () => [t('Released a tool call because Theophilus stopped.')],
    request_failed: (f) => [t('Could not handle a request'), ...error(f), t('.')],
    file_presented: (f) => {
      const path = f.text('path')
      return path !== null ? [t('Showed you a file the agent presented: '), s(path), t('.')] : [t('Showed you a file the agent presented.')]
    },
  },
  chat_turn: {
    began: () => [t('Started replying to your message.')],
    ended: (f) => {
      if (f.outcome !== null) return [t('Stopped replying to your message: '), failure(f.outcome), t('.')]
      if (f.succeeded && f.text('cause') !== null) return [t(f.flag('created') === false ? 'Stopped before replying to your message.' : 'Ended the reply to your message before it was complete.')]
      return [t(f.succeeded ? 'Replied to your message.' : 'Ended the reply to your message, outcome unknown.')]
    },
    // What hears a panel's quotes failed, by the panel's ID: the message
    // was sent all the same.
    quotes_failed: (f) => [t('Could not pass on what your message quotes to the dashboard panel'), ...panelOf(f), ...(f.outcome !== null ? [t(': '), failure(f.outcome)] : []), t('.')],
  },
  first_words: {
    began: () => [t('Started the agent’s first message.')],
    ended: (f) => {
      if (f.outcome !== null) return [t('The agent’s first message failed: '), failure(f.outcome), t('.')]
      const created = f.flag('created')
      if (created === true) return [t('Wrote the agent’s first message.')]
      if (created === false) return [t('Skipped the first message, as the conversation had started.')]
      return [t('Ended the agent’s first message, outcome unknown.')]
    },
    'provider.submit': (f) => {
      const tokens = f.count('context_tokens')
      const window = f.count('context_window')
      return [
        t('Asked the agent for its first message, without tools'),
        ...(tokens !== null && window !== null ? [t(`. Context: ${figure(tokens)} of ${figure(window)} tokens`)] : []),
        t('.'),
      ]
    },
    'memory.record_message': (f) => [t(f.flag('created') === false ? 'Recorded the agent’s first message, already in memory.' : 'Recorded the agent’s first message.')],
  },
  naming: {
    ran: (f) => {
      if (f.succeeded === null) return [t('Checked the names, outcome unknown.')]
      if (f.outcome === null) return [t('Saved the names.')]
      const field = f.text('field')
      const which: Said = field === 'user' ? [t('your name')] : field === 'agent' ? [t('the agent name')] : field !== null ? [t('the names, field '), s(field)] : [t('the names')]
      return [t('Rejected '), ...which, t(': '), failure(f.outcome), t('.')]
    },
  },
  wrap_up: {
    ran: (f) => {
      if (f.outcome !== null) return [t('Could not close the session: '), failure(f.outcome), t('.')]
      if (f.succeeded === null) return [t('Closing the session ended, outcome unknown.')]
      const caller = f.text('caller')
      if (caller === 'api_server') return [t('Closed the session at your request.')]
      if (caller === 'scheduler') return [t('Closed the session on schedule.')]
      return [t('Closed the session.')]
    },
  },
  memory_task: {
    ran: (f) => {
      const ran = f.flag('ran')
      return [t(ran === true ? 'Ran a memory task.' : ran === false ? 'Found no memory task waiting.' : 'Checked for a memory task, outcome unknown.')]
    },
  },
  worker: {
    woken: (f) => {
      const by = f.text('by')
      if (by === 'scheduler') return [t('The Worker was woken by the Scheduler.')]
      if (by === 'api_server') return [t('The Worker was woken by the API server.')]
      return by !== null ? [t('The Worker was woken by '), s(by), t('.')] : [t('The Worker was woken.')]
    },
    attempt_failed: (f) => {
      const attempt = f.count('attempt')
      return [
        t('A memory task attempt failed'),
        ...(f.text('failure') !== null ? [t(': '), s(f.text('failure') ?? '')] : []),
        ...(attempt !== null ? [t(`, attempt ${attempt}`)] : []),
        ...limitAndExit(f).map((each) => t(`, ${each}`)),
        t('.'),
      ]
    },
    outcome_dropped: () => [t('Dropped a memory task result, as the task was no longer running.')],
    waiting: (f) => {
      const seconds = f.count('wait_seconds')
      const why = f.text('why')
      return [
        t(seconds !== null ? `The Worker waits ${counted(seconds, 'second', 'seconds')} before the next memory task` : 'The Worker waits before the next memory task'),
        ...(why === 'provider_unavailable' ? [t(', as the agent is unavailable')] : why === 'fault' ? [t(', after a fault')] : why !== null ? [t(', as '), s(why)] : []),
        t('.'),
      ]
    },
    queue_empty: () => [t('The memory task queue is empty.')],
  },
  scheduler: {
    at_start: (f) => {
      const wrapped = f.flag('wrapped')
      return [t(wrapped === true ? 'At startup, closed the session left open.' : wrapped === false ? 'At startup, found no session to close.' : 'At startup, checked for a session to close, outcome unknown.')]
    },
    at_day_start: (f) => {
      const wrapped = f.flag('wrapped')
      return [t(wrapped === true ? 'A new day began, so the open session was closed.' : wrapped === false ? 'A new day began, with no session to close.' : 'A new day began. Whether the open session was closed is unknown.')]
    },
    waited_for_turn: (f) => {
      const waited = f.count('waited_ms')
      return [t(waited !== null ? `Waited ${figure(waited)} ms for a reply to finish before closing the session.` : 'Waited for a reply to finish before closing the session.')]
    },
    rollups_requested: (f) => {
      const queued = f.count('queued')
      return [t(queued !== null ? `Requested summaries of the periods that ended: ${figure(queued)} queued.` : 'Requested summaries of the periods that ended.')]
    },
    rollup_failed: (f) => [t('Could not request a summary of '), ...period(f), ...error(f), t('.')],
    failed: (f) => [t('The Scheduler timer failed'), ...error(f), t('.')],
    forgot: (f) => {
      const count = f.count('count')
      return [t(count !== null ? `Removed ${counted(count, 'file', 'files')} that no message carries.` : 'Removed the files that no message carries.')]
    },
    forgetting_failed: (f) => [t('Could not remove the files that no message carries'), ...error(f), t('.')],
    stopped: () => [t('The Scheduler stopped while waiting for a reply to finish.')],
  },
  // A permission request may be the agent's or a subagent's, and does not
  // say which, so its sentences name neither.
  guardrails: {
    decided: (f) => {
      const answer = f.text('answer')
      const by = f.text('by')
      const lead = answer === 'allow' ? 'Allowed a request to ' : answer === 'deny' ? 'Denied a request to ' : 'Decided on a request to '
      const why: Said = by === null ? [] : Object.hasOwn(DECIDED_BY, by) ? [t(DECIDED_BY[by])] : [t(' (by '), s(by), t(')')]
      return [t(lead), ...act(f), ...why, t('.')]
    },
    waiting: (f) => [
      t('Asked you for permission to '),
      ...act(f),
      t(f.flag('run_under_setting') === true ? `, with ${quoted(SHELL_SETTING)} on.` : '.'),
    ],
    settled: (f) => {
      const by = f.text('by')
      const answer = f.text('answer')
      if (by === 'grant') return [t('Allowed by a saved permission.')]
      if (by === 'user' && answer === 'allow') return [t('You allowed it once.')]
      if (by === 'user' && answer === 'deny') return [t('You denied it.')]
      if (by === 'user' && answer === 'always') {
        const saved = f.count('saved')
        return [t(saved ? `You always allowed it, and ${counted(saved, 'permission was', 'permissions were')} saved.` : 'You always allowed it.')]
      }
      return [t('Settled'), ...(by !== null ? [t(' by '), s(by)] : []), ...(answer !== null ? [t(': '), s(answer)] : []), t('.')]
    },
    withdrawn: (f) => {
      const reason = f.text('reason')
      if (reason !== null && Object.hasOwn(WITHDRAWN, reason)) return [t(`Denied automatically because ${WITHDRAWN[reason]}.`)]
      return [t('Denied automatically because it was withdrawn'), ...(reason !== null ? [t(': '), s(reason)] : []), t('.')]
    },
    run_tools: (f) => {
      const tools = f.count('tools')
      return [t(tools !== null ? `The agent has ${counted(tools, 'tool', 'tools')}.` : 'Read the agent’s tools.')]
    },
    setting_read: (f) => {
      const on = f.flag('every_shell_command')
      if (on === true) {
        return [
          t(
            `The agent started with ${quoted(SHELL_SETTING)} on. It runs shell commands without asking, but asks you about any that built-in checks hold back, with Allow and Deny only.`,
          ),
        ]
      }
      if (on === false) return [t(`The agent started with ${quoted(SHELL_SETTING)} off.`)]
      return [t(`The agent started. Whether ${quoted(SHELL_SETTING)} was on is unknown.`)]
    },
    watcher_dropped: () => [t('Dropped a watcher of permission requests.')],
    watcher_failed: (f) => [t('A watcher of permission requests failed'), ...error(f), t('.')],
    settings_unreadable: () => [t('Could not read the settings file.')],
  },
  provider: {
    run_started: (f) => [
      t('Started the agent'),
      ...(f.text('model') !== null ? [t(' with the model '), s(f.text('model') ?? '')] : []),
      ...(f.flag('resumed') === true ? [t(', resuming the session’s conversation')] : []),
      t('.'),
    ],
    conversation_started: () => [t('Started a new conversation with the agent for the session’s first message.')],
    run_ended: (f) => {
      // A run that was ended is known by its cause, and never by what it
      // left, its exit code among it.
      const ended = endedBy(f)
      // Nobody saw how this run ended, so nothing else is said of its end.
      if (f.text('reason') === 'keeper_lost') return [...(ended !== null ? [t(`${ended} `)] : []), t('Lost track of the agent, as the process that oversees it ended first. The agent may still be running.')]
      const failed = f.count('subagents_failed')
      return [
        ...(ended !== null ? [t(ended + cutOff(f))] : finished(f)),
        ...(failed ? [t(` ${counted(failed, 'subagent', 'subagents')} failed.`)] : []),
        ...(f.flag('unfinished') === true ? [t(' Some work was left unfinished.')] : []),
        ...(f.text('reason') === 'not_listed' ? [t(' Some of what it started may still be running.')] : []),
        // The cause, or the time limit, once named, is the outcome.
        ...(f.outcome !== null && ended === null && f.count('timed_out_after') === null ? outcomeSaid(f.outcome) : []),
      ]
    },
    slow_to_start: (f) => {
      const waited = f.count('waited_ms')
      const servers = f.text('servers_seen')
      return [
        t(waited !== null ? `The agent took ${(waited / 1000).toFixed(1)} seconds to start, waiting for its MCP servers` : 'The agent was slow to start, waiting for its MCP servers'),
        ...(servers !== null ? [t('. Their states: '), s(servers)] : []),
        t('.'),
      ]
    },
    server_skipped: (f) => {
      const server = f.text('server')
      const reason = f.text('reason')
      return [
        ...(server !== null ? [t('Left out the MCP server '), s(server)] : [t('Left out an MCP server')]),
        t(reason !== null && Object.hasOwn(SKIPPED_FOR, reason) ? SKIPPED_FOR[reason] : '.'),
      ]
    },
    // Tools of one service that a run would call by one full name.
    module_operations_left_out: (f) => {
      const server = f.text('server')
      const tool = f.text('tool')
      return [
        t('Left out the tools of '), server !== null ? s(server) : t('a service installed with Theophilus'),
        ...(tool !== null ? [t(' that share the name '), s(mcpParts(tool)?.tool ?? tool)] : [t(' that share a name')]),
        t('.'),
      ]
    },
  },
  agent: {
    model_call: (f) => {
      const input = f.count('input_tokens')
      const output = f.count('output_tokens')
      return [t(input !== null && output !== null ? `Sent a prompt to the model: ${figure(input)} tokens in, ${figure(output)} out.` : 'Sent a prompt to the model.')]
    },
    // A call that names a subagent is that subagent's. Any other is the
    // agent's own.
    tool_called: (f) => [t(f.text('subagent') !== null ? 'A subagent started to ' : 'Started to '), ...act(f), t('.')],
    tool_returned: (f) => {
      const decision = f.text('decision')
      const result = f.text('result')
      return [
        t(f.text('subagent') !== null ? 'A subagent’s call to ' : 'The call to '),
        ...act(f),
        ...(result === 'ok' ? [t(' returned')] : result === 'error' ? [t(' failed')] : result !== null ? [t(' returned: '), s(result)] : [t(' ended')]),
        ...(decision === null ? [] : Object.hasOwn(DECISIONS, decision) ? [t(DECISIONS[decision])] : [t(' (decided by '), s(decision), t(')')]),
        t('.'),
      ]
    },
  },
  log: {
    opened: (f) => {
      const kept = f.count('kept')
      const oldest = f.text('oldest')
      return [t('Opened the log'), ...(kept !== null ? [t(`: ${counted(kept, 'entry', 'entries')}`)] : []), ...(oldest !== null ? [t(', from '), ...when(oldest)] : []), t('.')]
    },
    pruned: (f) => {
      const deleted = f.count('deleted')
      return [t(deleted !== null ? `Removed ${counted(deleted, 'entry', 'entries')} older than 30 days.` : 'Removed the entries older than 30 days.')]
    },
    dropped: (f) => {
      const count = f.count('count')
      const since = f.text('since')
      return [
        t(count !== null ? (count === 1 ? 'Dropped 1 entry' : `Dropped ${figure(count)} entries`) : 'Dropped entries'),
        ...(since !== null ? [t(' since '), ...when(since)] : []),
        t('.'),
      ]
    },
    refused: (f) => [t('Rejected an entry'), ...(f.text('name') !== null ? [t(', '), s(f.text('name') ?? ''), t(',')] : []), t(' with an unknown field.')],
    reset: (f) => {
      const reason = f.text('reason')
      if (reason === 'damaged') return [t('The log was damaged, so it was reset.')]
      if (reason === null) return [t('The log was reset.')]
      return [t('The log was reset: '), s(reason), t('.')]
    },
  },
}

// Entries whose sentence states their own outcome. Any other entry with an
// outcome other than "ok" has the outcome appended.
const SAYS_OUTCOME: readonly string[] = ['theophilus start_refused', 'chat_turn ended', 'chat_turn quotes_failed', 'first_words ended', 'naming ran', 'wrap_up ran', 'api_server request', 'tool_server request', 'provider run_ended', 'dashboard panel_filled', 'dashboard answers_unchecked']

interface Call {
  // What was done, without its full stop.
  done: Say
  // The same as a gerund phrase, for a failed call: "Recording your
  // message".
  doing: Say
  // A sentence of its own for a call that failed.
  failed?: Say
}

// Whether a file was found, how many there were, and what came of opening
// or deleting one in the outputs folder, each where the entry says so.
const foundOne = (f: Facts): Said => {
  const present = f.flag('present')
  return present === null ? [] : [t(present ? ': found' : ': not found')]
}
const howMany = (f: Facts): Said => (f.count('count') !== null ? [t(`: ${figure(f.count('count') ?? 0)}`)] : [])
const OUTPUT_REFUSED: Record<string, string> = { gone: 'it is no longer there', not_a_file: 'it is not a regular file', not_read: 'it cannot be read' }
const outputSaid = (f: Facts, well: string, done: string, not: string): Said => {
  const result = f.text('result')
  if (result === null || result === well) return [t(done)]
  return [t(`${not}: `), Object.hasOwn(OUTPUT_REFUSED, result) ? t(OUTPUT_REFUSED[result]) : s(result)]
}

const plainCall = (done: string, doing: string): Call => ({ done: () => [t(done)], doing: () => [t(doing)] })

// A call that turns a switch of Settings on or off, by the switch's name.
const switchCall = (setting: string): Call => ({
  done: (f) => {
    const on = f.flag('on')
    return [t(`${on === true ? 'Turned on' : on === false ? 'Turned off' : 'Changed'} ${quoted(setting)}`)]
  },
  doing: () => [t(`Changing ${quoted(setting)}`)],
})

// The agent's photo as an entry logs it: type, width and height, and size,
// each stated only when the entry has it.
const PHOTO_TYPES: Record<string, string> = { 'image/jpeg': 'JPEG', 'image/png': 'PNG', 'image/webp': 'WebP' }
const photoSaid = (f: Facts): Said => {
  const type = f.text('image_type')
  const width = f.count('width')
  const height = f.count('height')
  const bytes = f.count('bytes')
  const said: Said = []
  if (type !== null) said.push(...(Object.hasOwn(PHOTO_TYPES, type) ? [t(PHOTO_TYPES[type])] : [s(type)]))
  if (width !== null && height !== null) said.push(t(`${said.length ? ', ' : ''}${figure(width)} × ${figure(height)} pixels`))
  if (bytes !== null) said.push(t(`${said.length ? ', ' : ''}${counted(bytes, 'byte', 'bytes')}`))
  return said.length ? [t(': '), ...said] : []
}
// Why an image was refused as the agent's photo, by the entry's reason.
const PHOTO_REFUSED: Record<string, string> = {
  too_large: 'larger than 1 MB',
  not_a_photo: 'not a JPEG, PNG or WebP',
  unreadable: 'not readable whole as the type its first bytes name',
  too_many_pixels: 'more than 4,096 pixels on a side',
}

const sender = (facts: Facts, user: string, agent: string, other: string) => {
  const given = facts.text('sender')
  return given === 'user' ? user : given === 'agent' ? agent : other
}

// The caller of a User settings call, from the entry's `caller`. A known
// component is named; any other is shown as given.
const CALLERS: Record<string, string> = {
  chat_turn: 'the Chat turn',
  first_words: 'First words',
  api_server: 'the API server',
  guardrails: 'Guardrails',
  provider: 'the agent runtime',
  dashboard: 'the Dashboard',
  naming: 'Naming',
  theophilus: 'Theophilus',
  scheduler: 'the Scheduler',
  worker: 'the Worker',
  memory_task: 'the Memory task',
  tool_server: 'the Tool server',
  wrap_up: 'Wrap-up',
}
const whom = (caller: string): Said => (Object.hasOwn(CALLERS, caller) ? [t(CALLERS[caller])] : [t('the component '), s(caller)])

// Sets the case of the first letter of `said`.
function firstLetter(said: Said, capital: boolean): Said {
  const [first, ...rest] = said
  if (!first || !('text' in first)) return said
  const letter = capital ? first.text.charAt(0).toUpperCase() : first.text.charAt(0).toLowerCase()
  return [t(`${letter}${first.text.slice(1)}`), ...rest]
}

// The model a User settings call sets, by the role in the entry's `field`.
const MODEL_OF: Record<string, string> = { conversation: 'the conversation model', memory: 'the memory model', subagents: 'the subagents model' }
const modelOf = (f: Facts): Said => {
  const role = f.text('field')
  if (role === null) return [t('a model')]
  return Object.hasOwn(MODEL_OF, role) ? [t(MODEL_OF[role])] : [t('the model of '), s(role)]
}

// Sentences for calls across a port, by call name, whichever component
// made them.
const CALLS: Record<string, Call> = {
  'memory.set_parties': plainCall('Gave both names to the memory', 'Giving both names to the memory'),
  'memory.build_context': {
    done: (f) => {
      const parts = f.count('parts')
      const characters = f.count('characters')
      return [t('Built the context from the memory'), ...(parts !== null && characters !== null ? [t(`: ${counted(parts, 'part', 'parts')}, ${counted(characters, 'character', 'characters')}`)] : [])]
    },
    doing: () => [t('Building the context from the memory')],
  },
  'memory.record_message': {
    done: (f) => [
      t(sender(f, 'Recorded your message', 'Recorded the agent’s reply', 'Recorded a message')),
      ...(f.flag('created') === false ? [t(', already in memory')] : []),
    ],
    doing: (f) => [t(sender(f, 'Recording your message', 'Recording the agent’s reply', 'Recording a message'))],
  },
  // How a reply was ended is its run's entry to say.
  'memory.record_ended': {
    done: (f) => [t(f.flag('created') === false ? 'Recorded that your message has no reply' : 'Recorded the agent’s incomplete reply')],
    doing: () => [t('Recording the agent’s incomplete reply')],
  },
  'memory.read_messages': {
    done: (f) => [t('Read the session’s messages'), ...(f.count('count') !== null ? [t(`: ${figure(f.count('count') ?? 0)}`)] : [])],
    doing: () => [t('Reading the session’s messages')],
  },
  'memory.open_session': {
    done: (f) => {
      const open = f.flag('open')
      return [t(open === true ? 'Checked for an open session: one is open' : open === false ? 'Checked for an open session: none is open' : 'Checked for an open session')]
    },
    doing: () => [t('Checking for an open session')],
  },
  'memory.search_tool': plainCall('Loaded the memory search tool', 'Loading the memory search tool'),
  'memory.retrieve': {
    done: (f) => {
      const rows = f.count('rows')
      return [
        t('Searched the memory'),
        ...searchedBy(f),
        ...(rows !== null ? [t(`: ${counted(rows, 'row', 'rows')}`)] : []),
        ...(f.flag('next_page') === true ? [t(', more on the next page')] : []),
      ]
    },
    doing: (f) => [t('Searching the memory'), ...searchedBy(f)],
  },
  'memory.begin_consolidation': plainCall('Started updating memory from the session', 'Starting to update memory from the session'),
  'memory.request_rollup': {
    done: (f) => {
      const queued = f.count('queued')
      return [t('Requested a summary of '), ...period(f), ...(queued !== null ? [t(`: ${figure(queued)} queued`)] : [])]
    },
    doing: (f) => [t('Requesting a summary of '), ...period(f)],
  },
  'memory.day_start_hour': {
    done: (f) => [t(f.count('hour') !== null ? `Read the hour a day starts: ${f.count('hour')}` : 'Read the hour a day starts')],
    doing: () => [t('Reading the hour a day starts')],
  },
  'memory.recover_tasks': {
    done: (f) => {
      const recovered = f.count('recovered')
      return [t(recovered !== null ? `Recovered ${counted(recovered, 'interrupted memory task', 'interrupted memory tasks')}` : 'Recovered the interrupted memory tasks')]
    },
    doing: () => [t('Recovering interrupted memory tasks')],
  },
  'memory.next_task': {
    done: (f) => {
      if (f.count('task') === null && f.task === null) return [t('Found no memory task waiting')]
      const kind = f.text('task_kind')
      const attempt = f.count('attempt')
      return [t('Took a memory task'), ...(kind !== null ? [t(', '), s(kind)] : []), ...(attempt !== null ? [t(`, attempt ${attempt}`)] : [])]
    },
    doing: () => [t('Requesting a memory task')],
  },
  'memory.complete_task': {
    done: (f) => [t('Recorded a memory task result'), ...(f.flag('stored') === false ? [t(', storing nothing')] : [])],
    doing: () => [t('Recording a memory task result')],
  },
  'memory.fail_task': plainCall('Marked a memory task as failed', 'Marking a memory task as failed'),
  'memory.release_task': plainCall('Released a memory task for retry', 'Releasing a memory task'),
  'memory.failed_consolidations': {
    done: (f) => [t('Read the sessions whose memory update failed'), ...(f.count('count') !== null ? [t(`: ${figure(f.count('count') ?? 0)}`)] : [])],
    doing: () => [t('Reading the sessions whose memory update failed')],
  },
  'memory.consolidation_state': {
    done: (f) => {
      const wrapped = f.flag('wrapped')
      const state = f.text('result')
      if (wrapped === false) return [t('Checked the memory update of a session: the session was not closed')]
      const said = ({ done: ': done', pending: ': in progress', failed: ': failed' } as Record<string, string>)[state ?? '']
      return [t(`Checked the memory update of a session${said ?? ''}`)]
    },
    doing: () => [t('Checking the memory update of a session')],
  },
  'memory.consolidation_begun': {
    done: (f) => [t(f.flag('present') === false ? 'Checked when a session ended: no time found' : 'Read when a session ended')],
    doing: () => [t('Checking when a session ended')],
  },
  'memory.retry_consolidation': {
    done: (f) => {
      const retried = f.flag('retried')
      return [t(retried === true ? 'Retried the memory update of a session' : retried === false ? 'Found no such session to retry' : 'Asked to retry the memory update of a session')]
    },
    doing: () => [t('Retrying the memory update of a session')],
  },
  // A message's files in the memory, by whether there is one and how many.
  'memory.record_attachment': {
    done: (f) => [t(f.flag('created') === false ? 'Recorded a file in the memory, already there' : 'Recorded a file in the memory')],
    doing: () => [t('Recording a file in the memory')],
  },
  'memory.attachment': {
    done: (f) => [t('Looked up a file in the memory'), ...foundOne(f)],
    doing: () => [t('Looking up a file in the memory')],
  },
  'memory.turn_attachments': {
    done: (f) => [t('Read the files presented with the reply'), ...howMany(f)],
    doing: () => [t('Reading the files presented with the reply')],
  },
  'memory.unattached_attachments': {
    done: (f) => [t('Checked the memory for files that no message carries'), ...howMany(f)],
    doing: () => [t('Checking the memory for files that no message carries')],
  },
  'memory.forget_attachment': {
    done: (f) => [t(f.flag('removed') === false ? 'Kept a file in the memory, as a message carries it' : 'Removed a file that no message carries from the memory')],
    doing: () => [t('Removing a file that no message carries from the memory')],
  },
  'memory.close': plainCall('Closed the memory', 'Closing the memory'),
  'provider.submit': {
    done: (f) => {
      const tokens = f.count('context_tokens')
      const window = f.count('context_window')
      // One that was ended before the agent had begun was not sent, or
      // nobody knows.
      if (f.flag('started') === false) return [t('Stopped sending your message to the agent')]
      return [t('Sent your message to the agent'), ...(tokens !== null && window !== null ? [t(`. Context: ${figure(tokens)} of ${figure(window)} tokens`)] : [])]
    },
    doing: () => [t('Sending your message to the agent')],
    failed: providerFailed('Sending your message to the agent failed'),
  },
  'provider.background': {
    done: () => [t('Sent a memory task’s prompt to the agent')],
    doing: () => [t('Sending a memory task’s prompt to the agent')],
    failed: providerFailed('Sending a memory task’s prompt to the agent failed'),
  },
  // The files in the Workspace, by whether there is one, how many, and what
  // came of it: never a name or a path.
  'files.store': plainCall('Stored a file you sent', 'Storing a file you sent'),
  'files.resolve': {
    done: (f) => [t('Looked up a file in the Workspace'), ...foundOne(f)],
    doing: () => [t('Looking up a file in the Workspace')],
  },
  'files.open': {
    done: (f) => [t(f.flag('present') === false ? 'Could not open a file in the Workspace' : 'Opened a file in the Workspace')],
    doing: () => [t('Opening a file in the Workspace')],
  },
  'files.sent': plainCall('Checked whether a file is one you sent', 'Checking whether a file is one you sent'),
  'files.remove': {
    done: (f) => [t(f.flag('removed') === false ? 'Found no file you sent to delete' : 'Deleted a file you sent, which no message carries')],
    doing: () => [t('Deleting a file you sent, which no message carries')],
  },
  'files.uploads': {
    done: (f) => [t('Listed the files you sent'), ...howMany(f)],
    doing: () => [t('Listing the files you sent')],
  },
  'files.keep': plainCall('Kept a file sent with your message', 'Keeping a file sent with your message'),
  'files.clear_unfinished': {
    done: (f) => [t((f.count('deleted') ?? 0) > 0 ? `Removed unfinished uploads: ${counted(f.count('deleted') ?? 0, 'file', 'files')}` : 'Found no unfinished uploads')],
    doing: () => [t('Removing unfinished uploads')],
  },
  'files.outputs': {
    done: (f) => [t('Listed the files in the outputs folder'), ...howMany(f)],
    doing: () => [t('Listing the files in the outputs folder')],
  },
  'files.open_output': {
    done: (f) => outputSaid(f, 'opened', 'Opened a file in the outputs folder', 'Could not open a file in the outputs folder'),
    doing: () => [t('Opening a file in the outputs folder')],
  },
  'files.remove_output': {
    done: (f) => outputSaid(f, 'removed', 'Deleted a file in the outputs folder', 'Could not delete a file in the outputs folder'),
    doing: () => [t('Deleting a file in the outputs folder')],
  },
  'secret_store.read_memory_key': plainCall('Read the memory key', 'Reading the memory key'),
  'secret_store.read_conversation_key': plainCall('Read the conversation key', 'Reading the conversation key'),
  'secret_store.read_client_key': plainCall('Read the key to a service installed with Theophilus', 'Reading the key to a service installed with Theophilus'),
  'secret_store.read_host_key': plainCall('Read the key to a service installed with Theophilus', 'Reading the key to a service installed with Theophilus'),
  // A service installed with Theophilus, as a message's run looks for it.
  'module_server.reached': {
    done: (f) => [t('Reached a service installed with Theophilus'), ...(f.count('count') !== null ? [t(`: ${counted(f.count('count') ?? 0, 'tool', 'tools')}`)] : [])],
    doing: () => [t('Looking for a service installed with Theophilus')],
    failed: (f) => {
      const server = f.text('server')
      return [t('The agent has no tools of '), ...(server !== null ? [t('the service '), s(server)] : [t('a service installed with Theophilus')]), t(' for this reply: '), why(f, MODULE_MISSED), t('.')]
    },
  },
  'module_server.close': plainCall('Stopped looking for a service installed with Theophilus', 'Ending the search for a service installed with Theophilus'),
  // Its panels, as the dashboard reads one. One that could not be read is a
  // panel that was not filled, which is said there, with why.
  'panel_server.panels': plainCall('Listed the dashboard panels of a service installed with Theophilus', 'Listing the dashboard panels of a service installed with Theophilus'),
  'panel_server.read': plainCall('Read a dashboard panel of a service installed with Theophilus', 'Reading a dashboard panel of a service installed with Theophilus'),
  'panel_server.begin': plainCall('Started following the dashboard panels of a service installed with Theophilus', 'Starting to follow the dashboard panels of a service installed with Theophilus'),
  'panel_server.close': plainCall('Stopped following the dashboard panels of a service installed with Theophilus', 'Ending the connection to the dashboard panels of a service installed with Theophilus'),
  // The conversation's own record. All but the first two are logged only
  // when they fail.
  'conversation.fill': {
    done: (f) => [t('Copied the conversation from the memory'), ...(f.count('count') !== null ? [t(`: ${counted(f.count('count') ?? 0, 'message', 'messages')}`)] : [])],
    doing: () => [t('Copying the conversation from the memory')],
  },
  'conversation.bring_level': {
    done: (f) => [
      t(f.flag('created') === true ? 'Created the conversation’s own record' : 'Added what the conversation’s record lacked'),
      ...(f.count('count') !== null ? [t(`: ${counted(f.count('count') ?? 0, 'message', 'messages')}`)] : []),
    ],
    doing: () => [t('Bringing the conversation’s record up to date')],
  },
  'conversation.filled': plainCall('Opened the conversation', 'Opening the conversation'),
  'conversation.add_messages': plainCall('Added messages to the conversation', 'Adding a message to the conversation'),
  'conversation.holds': plainCall('Looked for a message in the conversation', 'Looking for a message in the conversation'),
  'conversation.count': plainCall('Counted the conversation’s messages', 'Counting the conversation’s messages'),
  'conversation.count_at': plainCall('Counted messages in the conversation', 'Counting messages in the conversation'),
  'conversation.waiting': plainCall('Read the conversation’s files not yet sent', 'Reading the conversation’s files not yet sent'),
  'conversation.add_waiting': plainCall('Added a file to the conversation', 'Adding a file to the conversation'),
  'conversation.forget_attachment': plainCall('Removed a file from the conversation', 'Removing a file from the conversation'),
  'conversation.unfinished': plainCall('Read the conversation’s memory updates', 'Reading the conversation’s memory updates'),
  'conversation.unreplied': plainCall('Checked how the agent’s last reply ended', 'Checking how the agent’s last reply ended'),
  'conversation.latest_updates': plainCall('Read the latest memory updates', 'Reading the latest memory updates'),
  'conversation.exchange': plainCall('Read a message and its reply', 'Reading a message and its reply'),
  'conversation.save_update': plainCall('Recorded a memory update in the conversation', 'Recording a memory update in the conversation'),
  'conversation.attachment': {
    done: (f) => [t('Looked up a file in the conversation'), ...foundOne(f)],
    doing: () => [t('Looking up a file in the conversation')],
  },
  'conversation.close': plainCall('Closed the conversation', 'Closing the conversation'),
  'conversation.behind': plainCall('Checked that the conversation is up to date', 'Checking that the conversation is up to date'),
  'conversation.waits_in_both': plainCall('Checked that a file was never sent', 'Checking that a file was never sent'),
  'usage_store.read': plainCall('Read the latest weekly usage', 'Reading the latest weekly usage'),
  'usage_store.save': plainCall('Saved the latest weekly usage', 'Saving the latest weekly usage'),
  'user_settings.read': plainCall('Read the settings', 'Reading the settings'),
  'user_settings.save_names': plainCall('Saved the names to the settings', 'Saving the names to the settings'),
  'user_settings.save_mcp_servers': {
    done: (f) => [t('Saved the MCP server list to the settings'), ...(f.count('servers') !== null ? [t(`: ${counted(f.count('servers') ?? 0, 'server', 'servers')}`)] : [])],
    doing: () => [t('Saving the MCP server list to the settings')],
  },
  'user_settings.save_grants': {
    done: (f) => [t('Saved the permissions to the settings'), ...(f.count('grants') !== null ? [t(`: ${counted(f.count('grants') ?? 0, 'permission', 'permissions')}`)] : [])],
    doing: () => [t('Saving the permissions to the settings')],
  },
  'user_settings.add_grants': {
    done: (f) => {
      const tool = f.text('grant_tool')
      const subject = f.text('subject')
      if (tool !== null) {
        const field = tool === 'Bash' ? 'family' : tool === 'WebFetch' ? 'host' : ['Write', 'Edit', 'Read'].includes(tool) ? 'path' : 'subject'
        return [t('Saved a permission: '), ...grantWords(subject !== null ? { tool, [field]: subject } : { tool })]
      }
      const saved = f.count('saved')
      return [t(saved !== null ? `Saved ${counted(saved, 'permission', 'permissions')}` : 'Saved permissions')]
    },
    doing: () => [t('Saving a permission')],
  },
  'user_settings.remove_grant': {
    done: (f) => {
      const removed = f.flag('removed')
      return [t(removed === true ? 'Removed a saved permission' : removed === false ? 'Found no saved permission to remove' : 'Tried to remove a saved permission, outcome unknown')]
    },
    doing: () => [t('Removing a saved permission')],
  },
  'agent_photo.read': {
    done: (f) => (f.flag('present') === false ? [t('Found no agent photo')] : [t('Read the agent photo'), ...photoSaid(f)]),
    doing: () => [t('Reading the agent photo')],
  },
  'agent_photo.save': {
    done: (f) => [t('Saved the agent photo'), ...photoSaid(f)],
    doing: () => [t('Saving the agent photo')],
    failed: (f) => {
      const reason = f.text('reason')
      if (reason === null || !Object.hasOwn(PHOTO_REFUSED, reason)) return [t('Saving the agent photo failed: '), failure(f.outcome ?? ''), t('.')]
      const bytes = f.count('bytes')
      return [t(`Rejected an image${bytes !== null ? ` of ${counted(bytes, 'byte', 'bytes')}` : ''} as the agent photo: ${PHOTO_REFUSED[reason]}.`)]
    },
  },
  'agent_photo.remove': {
    done: (f) => {
      const removed = f.flag('removed')
      return [t(removed === true ? 'Removed the agent photo' : removed === false ? 'Found no agent photo to remove' : 'Removed the agent photo, if there was one')]
    },
    doing: () => [t('Removing the agent photo')],
  },
  'dashboard.show': {
    done: (f) => {
      const on = f.flag('on')
      return [t(on === true ? 'Showed the dashboard panel' : on === false ? 'Hid the dashboard panel' : 'Changed the dashboard panel'), ...panelOf(f)]
    },
    doing: (f) => [t(f.flag('on') === false ? 'Hiding the dashboard panel' : 'Showing the dashboard panel'), ...panelOf(f)],
    failed: (f) => [t(f.flag('on') === false ? 'Could not hide the dashboard panel' : 'Could not show the dashboard panel'), ...panelOf(f), ...dashboardRefused(f)],
  },
  // Recorded only where the choices kept could not be read, and count as
  // none made.
  'dashboard.read': {
    done: (f) => [t('Could not read the saved dashboard choices'), ...(f.text('reason') !== null ? [t(' ('), why(f, DASHBOARD_REFUSED), t(')')] : []), t(', so the default panels, order and sizes are used')],
    doing: () => [t('Reading the saved dashboard choices')],
  },
  'dashboard.arrange': {
    ...plainCall('Changed the order of the dashboard panels', 'Changing the order of the dashboard panels'),
    failed: (f) => [t('Could not change the order of the dashboard panels'), ...dashboardRefused(f)],
  },
  'dashboard.resize': {
    done: (f) => [t('Changed the size of the dashboard panel'), ...panelOf(f), ...sizeOf(f)],
    doing: (f) => [t('Changing the size of the dashboard panel'), ...panelOf(f), ...sizeOf(f)],
    failed: (f) => [t('Could not change the size of the dashboard panel'), ...panelOf(f), ...dashboardRefused(f)],
  },
  // An item by its number alone. An item added has a reason where the queue
  // before it could not be read and was set aside.
  'work_queue.add': {
    done: (f) => {
      if (f.text('reason') === null) return [t(`Added ${itemOf(f)} to the work queue`)]
      return [t(`Added ${itemOf(f)} to a new work queue and kept the file of the one before, which could not be read`)]
    },
    doing: () => [t('Adding an item to the work queue')],
    failed: (f) => [t('Could not add an item to the work queue'), ...queueRefused(f)],
  },
  'work_queue.change': {
    done: (f) => [t(`Changed ${itemOf(f)} of the work queue`)],
    doing: (f) => [t(`Changing ${itemOf(f)} of the work queue`)],
    failed: (f) => [t(`Could not change ${itemOf(f)} of the work queue`), ...queueRefused(f)],
  },
  'work_queue.settle': {
    done: (f) => [t(`Settled ${itemOf(f)} of the work queue`)],
    doing: (f) => [t(`Settling ${itemOf(f)} of the work queue`)],
    failed: (f) => [t(`Could not settle ${itemOf(f)} of the work queue`), ...queueRefused(f)],
  },
  // An entry for each item the user answered for the first time, by its
  // number; and one for answers that could not be kept, which has none.
  'work_queue.answer': {
    done: (f) => [t(`Marked ${itemOf(f)} of the work queue as answered`)],
    doing: (f) => [t(`Marking ${itemOf(f)} of the work queue as answered`)],
    failed: (f) => [t('Could not mark the quoted items of the work queue as answered'), ...queueRefused(f)],
  },
  // An entry for each item that waits again, by its number; and one where
  // that could not be done, which has none. This alone of the queue's calls
  // asks the memory too, whose failure is said by what it is, since the word
  // for why is then the memory's own.
  'work_queue.wait_again': {
    done: (f) => [t(`Set ${itemOf(f)} of the work queue waiting again, as the message that answered it has no reply`)],
    doing: (f) => [t(`Setting ${itemOf(f)} of the work queue waiting again`)],
    failed: (f) => [
      t('Could not set the items of the work queue waiting again whose answers have no reply'),
      ...(Object.hasOwn(QUEUE_REFUSED, f.text('reason') ?? '') ? queueRefused(f) : [t(': '), failure(f.outcome ?? ''), t('.')]),
    ],
  },
  // Recorded only where the queue could not be read.
  'work_queue.unsettled': {
    ...plainCall('Read the open items of the work queue', 'Reading the open items of the work queue'),
    failed: (f) => [t('Could not read the open items of the work queue'), ...queueRefused(f)],
  },
  'work_queue.settled': {
    ...plainCall('Read the settled items of the work queue', 'Reading the settled items of the work queue'),
    failed: (f) => [t('Could not read the settled items of the work queue'), ...queueRefused(f)],
  },
  'user_settings.set_every_shell_command': switchCall(SHELL_SETTING),
  'user_settings.set_paced_bubbles': switchCall(PAUSE_SETTING),
  'provider.models': {
    done: (f) => [t('Read the model choices'), ...(f.count('count') !== null ? [t(`: ${counted(f.count('count') ?? 0, 'choice', 'choices')}`)] : [])],
    doing: () => [t('Reading the model choices')],
  },
  'user_settings.set_model': {
    done: (f) => [t('Set '), ...modelOf(f), t(' to '), ...(f.text('model') !== null ? [s(f.text('model') ?? '')] : [t('Default')])],
    doing: (f) => [t('Setting '), ...modelOf(f)],
  },
  'notices.announce': plainCall('Notified open Apps of a change', 'Notifying open Apps of a change'),
  // Reads who requested a session's memory update.
  'memory.consolidation_requested_by': {
    done: (f) => {
      const by = f.text('by')
      return [t(by === 'user' ? 'Read who updated the memory: you' : by === 'schedule' ? 'Read who updated the memory: automatic' : 'Read who updated the memory: not recorded')]
    },
    doing: () => [t('Reading who updated the memory')],
  },
  'user_settings.add_mcp_server': {
    done: (f) => {
      const created = f.flag('created')
      const server = f.text('server')
      if (created === false) return [t('Found another connection with the same name, so nothing was added')]
      return server !== null ? [t('Added the connection '), s(server)] : [t('Added a connection')]
    },
    doing: () => [t('Adding a connection')],
  },
  'user_settings.remove_mcp_server': {
    done: (f) => {
      const removed = f.flag('removed')
      const server = f.text('server')
      if (removed === false) return [t('Found no connection to remove')]
      return server !== null ? [t('Removed the connection '), s(server)] : [t('Removed a connection')]
    },
    doing: () => [t('Removing a connection')],
  },
  'user_settings.set_connectors': switchCall(ACCOUNT_SETTING),
}

// Why any change of the dashboard was not kept, but for a server that was not
// reached: that is so only until it answers again, and is every panel's to say.
const NOT_SAVED = {
  settings_unreadable: 'Could not save the change. The settings file cannot be read.',
  newer_version: 'The dashboard was saved by a newer version of Theophilus, and this version cannot change it.',
}

// The App's reads of the conversation, from its own record, are worded as
// the memory's of the same names.
for (const read of ['read_messages', 'open_session', 'consolidation_state', 'consolidation_begun', 'consolidation_requested_by']) {
  CALLS[`conversation.${read}`] = CALLS[`memory.${read}`]
}

export const W = {
  // The product's name, beside the App's seal at the first start.
  product: 'Theophilus',
  opening: 'Loading…',
  serverSilent: 'The server is not responding.',
  memoryDown: 'The memory is unavailable. You can read the conversation, but not send a message.',
  // While the conversation as it is shown lacks something that was recorded:
  // a message, or that a session was wrapped up.
  conversationBehind: 'Some of the conversation is not shown yet. It is saved and will appear here.',
  // The same, where adding it has failed, by the reason the server gives:
  // for one that only the user can mend, what the user does.
  conversationBehindFor: {
    disk_full: 'Some of the conversation is saved but not shown, because the disk is full. Free up disk space.',
    in_use: 'Some of the conversation is saved but not shown, because another program is using its file. Close that program.',
    no_access: 'Some of the conversation is saved but not shown, because its file cannot be accessed. Check the permissions of the file and its folder.',
    failed: 'Some of the conversation is saved but not shown, because it could not be added. Theophilus keeps trying.',
  } as Record<string, string>,
  // Why the conversation cannot be read, by the reason the server gives,
  // and for any other.
  conversationShut: {
    key_missing: 'The conversation cannot be opened. Its key is missing.',
    key_refused: 'The conversation cannot be opened. Its key file cannot be used.',
    key_or_file: 'The conversation cannot be opened. Its key does not match it, or its file is damaged. Restore the key, or move conversation.db to another folder to rebuild the conversation from the memory.',
    other_version: 'The conversation cannot be opened. A newer version of Theophilus wrote it.',
    in_use: 'The conversation cannot be opened. Close the program that is using its file.',
    no_access: 'The conversation cannot be opened. Check the permissions of its file and folder.',
  } as Record<string, string>,
  conversationShutOther: 'The conversation cannot be opened.',
  openHost: 'Theophilus does not accept this address. Open it at an address it is set up for.',
  openRefused: 'The server refused to open the conversation.',
  tryAgain: 'Retry',

  names: {
    title: 'Names',
    intro: 'Choose a name for your agent, and the name it should call you. Names can’t be changed later.',
    user: 'Your name',
    agent: 'Agent name',
    confirm: 'Continue',
    confirming: 'Saving…',
    taken: 'One of these names is already in use in the memory. Choose another.',
    // Shown beside the field whose name is taken.
    takenOne: 'This name is already in use in the memory. Choose another.',
    memory: 'Could not save the names. The memory is unavailable.',
    unreachable: 'Could not save the names. The server is not responding.',
    failed: 'Could not save the names.',
    // Placeholders, which are never values, and the sentences shown beside
    // a field left empty.
    agentExample: 'Rowan',
    userExample: 'Ines',
    agentMissing: 'Enter a name for your agent.',
    userMissing: 'Enter your name.',
  },

  // The agent's photo controls, at the first start and in the agent's
  // dialog.
  photo: {
    choose: 'Add photo',
    change: 'Change photo',
    remove: 'Remove photo',
    hint: (agent: string) => (agent ? `Optional. Without one, ${agent}’s initial is shown.` : 'Optional. Without one, the initial of your agent’s name is shown.'),
    setting: 'Uploading…',
    removing: 'Removing…',
    set: 'Photo updated.',
    removed: 'Photo removed.',
    unreadable: 'Could not read this image. Choose another.',
    refused: 'The server rejected this image. Choose another.',
    unreachable: 'Could not change the photo. The server is not responding.',
    failed: 'Could not change the photo.',
  },

  // The agent's dialog, which the agent at the top opens: the control that
  // closes it.
  agent: {
    close: 'Close',
  },

  header: {
    // What the agent at the top of the conversation is heard to be, before
    // its name and the memory's line: a button that opens its dialog.
    openAgent: 'Agent profile',
    // Accessible name of the gear button at the top of the conversation.
    // It does not include the agent's name.
    openSettings: 'Settings',
    // Accessible name of the folder button beside it, which opens the
    // Files view.
    openFiles: 'Files',
  },

  // Shown by "Update now" when the memory cannot be updated.
  newSession: {
    busy: 'A reply is in progress. Update memory after it finishes.',
    wrapping: 'The memory is already being updated.',
    memory: 'Could not update memory. The memory is unavailable.',
    unreachable: 'Could not update memory. The server is not responding.',
    failed: 'Could not update memory.',
  },

  context: {
    label: 'Context usage',
    // For screen readers only, beside the empty bar. No visible text is
    // shown without numbers.
    empty: 'No data yet',
    unknown: 'No data',
    share: (percent: number) => `${percent}%`,
    little: '<1%',
  },

  conversation: {
    label: 'Conversation',
    none: 'No messages yet.',
    newest: 'Showing the newest 1,000 messages.',
    you: 'You',
    sending: 'Sending…',
    emptyReply: 'The reply was empty.',
    // Said once to screen readers, politely, while a reply is on its way,
    // beside the three dots, which they pass over.
    replying: (agent: string) => (agent ? `${agent} is replying` : 'The agent is replying'),
    // Name of the round button with a down arrow that takes the
    // conversation back to its latest message.
    latest: 'Jump to latest',
  },

  composer: {
    label: 'Message',
    // "Message <agent>", or "Message" when the agent has no name.
    placeholder: (agent: string) => (agent ? `Message ${agent}` : 'Message'),
    send: 'Send',
    // The control in Send's place while a reply can be stopped, and why one
    // was not.
    stop: 'Stop reply',
    notStopped: 'Could not stop the reply.',
    notStoppedUnreachable: 'Could not stop the reply. The server is not responding.',
    // The model menu's line under Fable, and its foot.
    fable: 'May be billed to usage credits, depending on your plan.',
    takesEffect: 'Takes effect from the next reply.',
    // Under the model's menu, when the model chosen there was not saved.
    modelNotSaved: 'Could not change the model.',
    // The control in the box's row that chooses files.
    attach: 'Attach files',
  },

  // A message's files: in the tray above the box to type in, and in the
  // conversation, where a picture is a tile and any other file a card.
  // Every file's name stands isolated (isolated()), in every sentence and
  // every name a screen reader hears.
  files: {
    // The tray's name, as a screen reader says it.
    tray: 'Attachments',
    remove: (name: string) => `Remove ${isolated(name)}`,
    retry: (name: string) => `Retry ${isolated(name)}`,
    // An item's state, as a screen reader hears it after its name.
    item: (name: string, state: string) => `${isolated(name)}: ${state}`,
    preparing: 'Preparing',
    uploading: 'Uploading',
    arrived: 'Uploaded',
    failed: 'Not uploaded',
    // The sentences under the tray: a file the App refuses before it is
    // uploaded, and one the server refused or that could not reach it.
    tooLarge: (name: string) => `${isolated(name)} is over ${sizeWords(MOST_BYTES)}, the limit for a file.`,
    tooMany: `A message can have at most ${MOST_FILES} files.`,
    undecodable: (name: string) => `Could not read ${isolated(name)} as an image.`,
    bad_name: (name: string) => `The server does not accept the name ${isolated(name)}.`,
    too_large: (name: string) => `${isolated(name)} is too large to send.`,
    unsupported_type: (name: string) => `${isolated(name)} cannot be sent. Only images, PDFs and text files can.`,
    unreadable: (name: string) => `The server could not read ${isolated(name)}.`,
    too_many_pixels: (name: string) => `${isolated(name)} has more than 4,096 pixels on a side.`,
    unreachable: (name: string) => `Could not upload ${isolated(name)}. The server is not responding.`,
    notUploaded: (name: string) => `Could not upload ${isolated(name)}.`,
    // A message given back to the box, since the server no longer had one
    // of its files, which are uploaded again.
    expired: 'The message was not sent because one of its files had expired. Its files are uploading again.',
    // A file's card: its type and its size, side by side.
    type: (mediaType: string) => typeWords(mediaType),
    size: (bytes: number) => sizeWords(bytes),
    facts: (type: string, size: string) => `${type} · ${size}`,
    // The control of a picture in the conversation, and the viewer's
    // close control.
    view: (name: string) => `View ${isolated(name)}`,
    close: 'Close',
    // A document that could not be read to be shared, or to be drawn in
    // the reader.
    notOpened: (name: string) => `Could not open ${isolated(name)}.`,
    // The share control, by what it does on this device: the share sheet,
    // or a new tab. Its name, where it is drawn as its icon alone, and its
    // words, where it is drawn with them.
    share: (name: string) => `Share ${isolated(name)}`,
    openInTab: (name: string) => `Open ${isolated(name)} in a new tab`,
    shareWords: 'Share',
    openInTabWords: 'Open in a new tab',
  },

  // The reader, where a Markdown or text file of the conversation is drawn
  // whole: while it loads, when it could not be read, when the server has
  // no record of it or no longer its bytes, and when it is too large to
  // draw, with what the share control does in its place.
  reader: {
    // The name of the way back from the reader.
    back: 'Back to the conversation',
    loading: 'Loading…',
    missing: (name: string) => `${isolated(name)} could not be found on the server.`,
    gone: (name: string) => `${isolated(name)} is no longer on the server.`,
    tooLarge: (name: string, sharing: Sharing) =>
      `${isolated(name)} is too large to show here. ${sharing === 'share' ? 'Share it to open it in another app.' : 'Open it in a new tab instead.'}`,
  },

  // The Files view: the files the agent has written under outputs/ in the
  // Workspace, newest first, under the day each was last changed; how the
  // list stands; a file the App cannot open, by why; and deleting one,
  // which asks first, in the manner Settings asks before it removes a
  // connection.
  outputs: {
    title: 'Files',
    // The name of the way back to the conversation, and, from a file opened
    // out of the view, of the way back to it.
    back: 'Back to the conversation',
    backToFiles: 'Back to files',
    loading: 'Loading…',
    failed: 'Could not load the files.',
    empty: 'Files the agent makes for you appear here.',
    older: 'Show older files',
    olderBusy: 'Loading…',
    olderFailed: 'Could not load older files.',
    today: 'Today',
    yesterday: 'Yesterday',
    // The folder a file lies in under outputs/.
    folder: (folder: string) => `In ${isolated(folder)}`,
    // A file's type and its size, as any row says them, and the time it was last
    // changed, in a row.
    facts: (typeAndSize: string, time: string) => `${typeAndSize} · ${time}`,
    // Why a file cannot be opened here, by the server's word for it: one that
    // is gone since it was listed among them, which a panel's list may have.
    refused: {
      unsupported_type: 'Only JPEG, PNG and WebP images, PDFs and UTF-8 text files can be opened here.',
      too_large: `Too large to open here. The limit is ${sizeWords(MOST_BYTES)}, or ${sizeWords(MOST_PICTURE_BYTES)} for an image.`,
      unreadable: 'This image cannot be read, so it cannot be opened here.',
      too_many_pixels: 'This image has more than 4,096 pixels on a side, so it cannot be opened here.',
      bad_name: 'The file name contains an unsupported character, so the file cannot be opened here.',
      not_read: 'The server cannot read this file, so it cannot be opened here.',
      gone: 'No longer on the server',
    } as Record<string, string>,
    refusedOther: 'This file cannot be opened here.',
    // Deleting a file: its control's name; the question it asks, with
    // what it means; its two answers; and how it ended where it did not.
    delete: (name: string) => `Delete ${isolated(name)}`,
    deleteAsk: (name: string) => `Delete ${isolated(name)}?`,
    deleteSays: 'The file will be permanently removed from the Workspace.',
    deleteYes: 'Delete',
    deleting: 'Deleting…',
    cancel: 'Cancel',
    notDeleted: (name: string) => `Could not delete ${isolated(name)}.`,
    notDeletedUnreachable: (name: string) => `Could not delete ${isolated(name)}. The server is not responding.`,
    notAFile: (name: string) => `${isolated(name)} is not a file the App can delete.`,
  },

  // The dashboard: the words of a panel that the panel does not bring; and
  // how the dashboard, or one panel, stands where it is not drawn, by the
  // server's word for it or the App's own.
  dashboard: {
    title: 'Dashboard',
    // The name of the control that opens it, while things wait there.
    open: (waiting: number) => `Dashboard, ${figure(waiting)} for you`,
    // Of a panel that the dashboard no longer has, or no longer shows.
    gone: (title: string) => `${isolated(title)} is no longer on the dashboard.`,
    // The name of the way back to the conversation, and, from a file opened
    // out of a panel, of the way back to it.
    back: 'Back to the conversation',
    backTo: 'Back to the dashboard',
    loading: 'Loading…',
    // One panel, being read for the first time, as a screen reader hears it.
    loadingOf: (title: string) => `${isolated(title)} is loading`,
    failed: 'Could not load the dashboard.',
    failedFor: {
      unreachable: 'Could not load the dashboard. The server is not responding.',
      settings_unreadable: 'Could not load the dashboard. The settings file cannot be read.',
    } as Record<string, string>,
    empty: 'No panels are shown.',
    refresh: (title: string) => `Refresh ${isolated(title)}`,
    refreshing: 'Refreshing…',
    // Why a panel could not be filled, by the server's word for it, but for
    // a conversation that cannot be read, which conversationShut() says; and,
    // where there is none for it here, that a panel never read could not be
    // loaded, or that one read before could not be refreshed, which a tile
    // says before any cause.
    notLoaded: 'Could not load.',
    notRefreshed: 'Could not refresh.',
    notFilledFor: {
      unreachable: 'The server is not responding.',
      memory_unavailable: 'The memory is unavailable.',
      queue_unread: 'The work queue cannot be read.',
      settings_unreadable: 'The settings file cannot be read.',
    } as Record<string, string>,
    // The same of a panel of a service that is installed with the server, by the
    // server's word for the reason, with that service's title; and what to do,
    // where asking again does not help, of any reason but that of its own data,
    // of which the service says that itself.
    serviceFor: {
      no_answer: (service: string) => `${isolated(service)} is not responding.`,
      key_missing: (service: string) => `The key for ${isolated(service)} is missing.`,
      key_refused: (service: string) => `${isolated(service)} refused the key from Theophilus.`,
      not_understood: (service: string) => `The response from ${isolated(service)} could not be read.`,
      store_unavailable: (service: string) => `${isolated(service)} cannot use its data.`,
    } as Record<string, (service: string) => string>,
    serviceAdvice: 'If this continues, reinstall Theophilus. Your data is kept.',
    // Why a panel shown or hidden was not kept, but where it has gone, and why
    // the panels' order was not, which a panel it names that has gone refuses
    // whole.
    notSaved: 'Could not save the change.',
    notSavedFor: NOT_SAVED,
    notArrangedFor: { ...NOT_SAVED, unknown_panel: 'The panels have changed. Try again.' } as Record<string, string>,
    // What closes an opened panel; and where a panel's tool comes from, by
    // its kind.
    close: 'Close',
    kindOf: { 'module': 'Installed service', 'account': 'Account connector', 'connection': 'Connection', 'built-in': 'Built-in tool', 'own': 'Theophilus' },
    // A panel that was read and holds nothing.
    nothing: 'Nothing to show.',
    // The name of a status, and of when a meter's share starts again; and
    // the state of a tool that no reply has reported since the server
    // started. Its other states are the words of Connections.
    status: 'Status',
    resets: 'Resets',
    notSeen: 'Not checked yet',
    today: 'Today',
    yesterday: 'Yesterday',
    tomorrow: 'Tomorrow',
    at: (day: string, time: string) => `${day} at ${time}`,
    // How old what a panel shows is, by the time it is of.
    asOf: (time: string) => `As of ${time}`,
    // A row's facts, in one line.
    between: ' · ',
    // What the agent asks: how many questions wait for the user; what each
    // asks for, as a screen reader hears it where a mark is drawn; whose the
    // answer suggested under one is; and whose a reason with no answer is.
    // Then how one is heard as the control that answers it; that it stands
    // in the message being written; there, what its empty field says, the
    // control that takes it out, the one that opens the file it is about, and
    // that there is no room for another; that the user has answered it, which
    // the agent has yet to read; and how many are answered, after how many
    // more there are or by itself.
    forYou: (count: number) => `${figure(count)} for you`,
    asks: { answer: 'To answer:', review: 'To review:', comment: 'To comment:' },
    suggests: (agent: string) => (agent ? `${isolated(agent)} suggests:` : 'The agent suggests:'),
    says: (agent: string) => (agent ? `${isolated(agent)} says:` : 'The agent says:'),
    reply: (question: string) => `Reply: ${isolated(question)}`,
    quoted: 'In your message',
    yourAnswer: 'Your answer',
    unquote: (words: string) => `Remove ${isolated(words)}`,
    openFile: (name: string) => `Open ${isolated(name)}`,
    tooManyQuoted: (most: number) => `A message can quote at most ${figure(most)} items.`,
    answered: 'Answered',
    waitingFor: (agent: string) => (agent ? `Waiting for ${isolated(agent)}` : 'Waiting for the agent'),
    answeredCount: (count: number) => `${figure(count)} answered`,
    questionsAnswered: (count: number) => `${counted(count, 'question', 'questions')} answered`,
    // How many more there are than the rows a tile shows, by the kind of the
    // block they are of.
    moreOf: {
      list: moreItems,
      schedule: moreItems,
      questions: (count: number) => counted(count, 'more question', 'more questions'),
    },
    // A day in rows: its name over it, before its date; how a thing of it
    // stands, one that is done being heard and drawn as a mark; how many are
    // left, and how many are done, after those or by themselves; how many more
    // there are than an opened panel is given; until when the one that leads a
    // tile is under way, as that stands under it; and that every one is done,
    // over how many there are.
    dayNamed: (day: string, date: string) => `${day}, ${date}`,
    stands: { done: 'Done', now: 'Now' },
    leftCount: (count: number) => `${figure(count)} left`,
    doneCount: (count: number) => `${figure(count)} done`,
    itemsDone: (count: number) => `${counted(count, 'item', 'items')} done`,
    notGiven: (count: number) => `${counted(count, 'more item is', 'more items are')} not shown.`,
    until: (time: string) => `Until ${time}`,
    allDone: 'All done',
    itemsCount: (count: number) => counted(count, 'item', 'items'),
    // What became of a day's things while it is open, for a screen reader: of
    // one what it is, and of several how many.
    changes: {
      added: (what: string) => `Added: ${what}`,
      changed: (what: string) => `Changed: ${what}`,
      done: (what: string) => `Done: ${what}`,
      removed: (what: string) => `Removed: ${what}`,
    },
    changesCount: (count: number) => `${counted(count, 'item', 'items')} changed`,
    // The words that join a panel's own in the sentence a screen reader
    // hears of it at a glance (lib/glance.ts). They say nothing of what the
    // panel is about, so that they fit any tool's.
    spoken: {
      today: 'today',
      yesterday: 'yesterday',
      tomorrow: 'tomorrow',
      of: (name: string, value: string) => `${name}: ${value}`,
      dated: (name: string, time: string) => `${name}, ${time}`,
      next: (name: string) => `Next: ${name}`,
      more: (count: number) => `${figure(count)} more`,
      // Of a thing of a day: that it is under way, or its hour; and, in a row
      // of its own, from when to when, before what it is.
      nowUntil: (time: string) => `now, until ${time}`,
      atHour: (time: string) => `at ${time}`,
      fromTo: (from: string, to: string) => `${from} to ${to}`,
      before: (when: string) => `${when},`,
    },
    // The page's notice where several panels could not be read: that they
    // could not be refreshed, or, where one of them never was, loaded.
    notRefreshedCount: (count: number) => `${figure(count)} panels could not be refreshed.`,
    notLoadedCount: (count: number) => `${figure(count)} panels could not be loaded.`,
    // Arranging the page: what begins it and ends it, and its name meanwhile;
    // how a panel is picked, by a mouse and by touch; what moves the one
    // picked, sizes it and hides it, and where it then stands, as a screen
    // reader hears it; and what is not shown, by where it comes from.
    edit: 'Edit',
    editNamed: 'Edit dashboard',
    done: 'Done',
    saving: 'Saving…',
    pick: 'Drag a panel to move it. Click it for more.',
    pickByTouch: 'Hold a panel to drag it. Tap it for more.',
    moves: { first: 'Move to first', earlier: 'Move earlier', later: 'Move later' },
    size: 'Size',
    sizes: { small: 'Small', wide: 'Wide', tall: 'Tall' },
    hide: 'Hide',
    place: (at: number, of: number) => `${figure(at)} of ${figure(of)}`,
    notShown: 'Not shown',
    whileHidden: (agent: string) => `While a panel with questions for you is hidden, ${agent ? isolated(agent) : 'the agent'} asks new ones in the conversation.`,
    kinds: { 'module': 'Installed services', 'account': 'Account connectors', 'connection': 'Connections', 'built-in': 'Built-in tools', 'own': 'Theophilus', 'other': 'Other tools' },
    show: (title: string) => `Show ${isolated(title)}`,
  },

  // A reply that is being stopped at the user's word; and why one was ended
  // before it was whole, by the server's word for it: under what was kept of
  // it, or, where nothing was, under the message.
  ended: {
    stopping: 'Stopping…',
    kept: {
      stopped: 'This reply was stopped. Any changes the agent made remain.',
      silent: 'The agent stopped responding, so this reply is incomplete. Any changes it made remain.',
      timed_out: 'The agent reached the time limit, so this reply is incomplete. Any changes it made remain.',
      server_stopped: 'The server stopped, so this reply is incomplete. Any changes the agent made remain.',
    } as Record<string, string>,
    nothingKept: {
      stopped: 'This message was stopped before a reply. Any changes the agent made remain.',
      silent: 'The agent stopped responding, so this message has no reply. Any changes it made remain.',
      timed_out: 'The agent reached the time limit, so this message has no reply. Any changes it made remain.',
      server_stopped: 'The server stopped, so this message has no reply. Any changes the agent made remain.',
    } as Record<string, string>,
  },

  failure: {
    sendAgain: 'Resend',
    sendAsNew: 'Send as new message',
    confirmNames: 'Enter names',
    no_names: 'Enter both names before you send a message.',
    provider_unavailable: 'The agent is unavailable, so this message has no reply.',
    call_failed: 'The agent failed before replying, so this message has no reply.',
    memory_unavailable: 'The memory is unavailable, so this message was not answered.',
    conversation_unavailable: 'The conversation cannot be opened, so this message was not sent.',
    // Where the conversation may still be read, and takes no message, by
    // the reason the server gives.
    conversationNotSaved: {
      disk_full: 'The disk is full, so this message was not sent. Free up disk space, then resend.',
      in_use: 'Another program is using the conversation file, so this message was not sent. Close that program, then resend.',
      no_access: 'Theophilus cannot access the conversation file, so this message was not sent. Check the permissions of the file and its folder, then resend.',
      failed: 'The conversation could not be updated, so this message was not sent.',
    } as Record<string, string>,
    file_not_kept: 'Theophilus cannot write to the folder of this message’s files, so the message was not sent. Check the permissions of the folders under uploads in the Workspace, then resend.',
    already_sent: 'This message was already sent, so it is not sent again.',
    id_taken: 'This message’s ID is already in use, so it was not sent.',
    failed: 'Something went wrong. This message has no reply.',
    busy: 'Another reply is in progress. Send this message after it finishes.',
    wrapping_up: 'Updating memory. This message is sent again shortly.',
    too_large: 'This message is too long to send.',
    host_refused: 'The server does not accept the address the App was opened at.',
    origin_refused: 'The server rejected a request from this page’s address.',
    bad_request: 'The server could not read the message.',
    not_json: 'The message is not valid JSON, so the server rejected it.',
    request_timeout: 'The message did not reach the server in time.',
    length_required: 'The message was sent without its length, so the server rejected it.',
    unsupported_media_type: 'The message was not sent as JSON, so the server rejected it.',
    not_found: 'The server has no endpoint for messages.',
    method_not_allowed: 'The server does not allow this request method.',
    unreadable: 'Could not read the server’s response.',
    unreachable: 'The server is not responding. Resend the message once you are back online.',
    broken: 'The connection dropped before the reply arrived. Resend to get the reply, or to send the message again.',
    refusedBecause: (why: string) => `The server rejected this message: ${why}.`,
    // A message whose text or ID holds half of a surrogate pair.
    invalid_character: 'The server rejected this message: it contains an invalid character.',
    // A message refused for its model: with the model's name as the
    // model menu writes it, or without a name.
    modelUnavailable: (model: string) => `${model} is not available. Choose another model, then resend.`,
    model_unavailable: 'The model is not available. Choose another model, then resend.',
    // A message sent as new, whose files could not be uploaded again.
    filesNotUploaded: 'The message was not sent. Its files could not be uploaded again.',
  },

  request: {
    asks: 'wants to',
    // Shown beside the time left: how many more requests wait behind this
    // one.
    more: (count: number) => `${count} more waiting`,
    command: 'Command',
    file: 'File',
    page: 'URL',
    host: 'Host',
    query: 'Query',
    input: 'Input',
    // Read by screen readers before the agent's own description. On
    // screen, the agent's portrait marks it.
    agentsWords: 'Agent’s description',
    pagePrompt: 'Agent’s prompt',
    background: 'Runs in the background.',
    timeout: (seconds: number) => `Times out after ${seconds} seconds.`,
    write: 'Content',
    replace: 'Changes',
    replaceOld: 'Old text',
    replaceNew: 'New text',
    replaceAll: 'Replaces every occurrence.',
    fromLine: (line: string) => `Starts at line ${line}.`,
    lines: (count: string) => `Reads up to ${count} lines.`,
    pages: (pages: string) => `Reads pages ${pages}.`,
    onlySites: 'Allowed domains',
    notSites: 'Blocked domains',
    other: 'Other fields',
    sandbox: 'This command asks to run outside the sandbox.',
    // A shell request from a run started with SHELL_SETTING on: it still
    // needs an answer, and offers no "Always allow". The App cannot tell
    // its source: Claude Code's built-in checks, or a program the agent
    // started.
    underSetting: `${quoted(SHELL_SETTING)} is on, but this request still needs your answer. Always allow is not available for it.`,
    userinfo: 'The text before “@” in this URL is not its host.',
    ip: 'The host is an IP address, not a domain name.',
    ipHere: 'The host is an IP address of this machine.',
    differs: 'The host above is written differently in the URL.',
    noWrittenHost: 'A browser uses the host above, but no host is visible in the URL as written.',
    unreadable: 'This is not a valid URL, so no host is shown.',
    encoded: 'The host is an international domain name in its encoded form (Punycode).',
    marked: (count: number) =>
      count === 1 ? '1 hidden or non-ASCII character below is marked with its code point.' : `${count} hidden or non-ASCII characters below are marked with their code points.`,
    below: (lines: number) => `${lines === 1 ? '1 more line' : `${lines} more lines`} below. Scroll to the end to enable Allow and Always allow.`,
    endAbove: 'The end is above. Scroll back to it to enable Allow and Always allow.',
    left: (time: string) => `Expires in ${time}`,
    timeUp: 'Expired',
    deny: 'Deny',
    allow: 'Allow',
    always: 'Always allow',
    alwaysSaves: 'Always allow also saves permission for:',
    answering: 'Sending…',
    not_offered: 'Always allow is not available for this request, so nothing was saved. Allow or deny it.',
    settings_unreadable: 'Could not apply your answer. The settings file cannot be read.',
    unreachable: 'Could not send your answer. The server is not responding.',
    failed: 'Could not apply your answer.',
    // Shown under the first lines of a file write's content.
    showAll: (lines: number) => `Show all ${lines} lines`,
    // Announced once to screen readers, politely, when one minute is left.
    oneMinute: 'Expires in 1 minute',
  },

  settled: {
    youAllowed: 'You allowed it once',
    youAlways: 'You always allowed it',
    youDenied: 'You denied it',
    elsewhereAllowed: 'Allowed once on another device',
    elsewhereAlways: 'Always allowed on another device',
    elsewhereDenied: 'Denied on another device',
    byGrant: 'Allowed by a saved permission',
    saved: 'Saved',
    refused: (why: string) => `Denied automatically because ${why}`,
    timed_out: 'nobody answered in time',
    run_ending: 'the reply was being ended',
    turn_ended: 'the reply finished before an answer arrived',
    connection_closed: 'the connection closed before an answer arrived',
    stopping: 'Theophilus is stopping',
    withdrawnOther: 'it was withdrawn',
    answeredAlready: 'Already answered on another device',
    withdrawnBefore: 'Denied automatically because it was withdrawn before your answer arrived',
    unknown: 'The server no longer has this request',
    gone: 'Answered on another device, or withdrawn by the agent',
  },

  // The earlier messages, above the open session's.
  earlier: {
    // The control that loads the previous page.
    more: 'Show earlier messages',
    failed: 'Could not load earlier messages.',
    // The note between sessions, from the session's consolidation state:
    // done (by whom, when recorded) or still running. Its time is shown
    // under it, as under a message. A failed update shows the unsaved
    // session's line instead.
    keptByYou: 'Memory updated by you',
    keptAutomatically: 'Memory updated automatically',
    kept: 'Memory updated',
    taking: 'Updating memory…',
    // Accessible name of the earlier messages.
    label: 'Earlier messages',
  },

  // A memory update that failed, and its retry.
  unsaved: {
    line: (when: string) => `The memory update of ${when} failed.`,
    retry: 'Retry',
    retrying: 'Retrying…',
    retried: (when: string) => `Retrying the memory update of ${when}.`,
    unknown: 'That memory update is no longer waiting to be retried.',
    memory: 'Could not retry the memory update. The memory is unavailable.',
    unreachable: 'Could not retry the memory update. The server is not responding.',
    failed: 'Could not retry the memory update.',
  },

  settings: {
    title: 'Settings',
    // The name of the way back to the conversation, and of the one from the log
    // to Settings.
    back: 'Back to the conversation',
    backTo: 'Back to Settings',
    user: 'Your name',
    agent: 'Agent name',
    grants: 'Saved permissions',
    grantsSay: 'Requests you chose to always allow. Remove one and the agent asks again.',
    none: 'No saved permissions.',
    remove: 'Remove',
    removing: 'Removing…',
    shell: SHELL_SETTING,
    on: 'On',
    off: 'Off',
    // The warning beside the shell setting, always visible: the risk, then
    // what built-in checks still ask. `change` is shown under it.
    risk: 'The agent runs shell commands without asking. A command can read, change or send any data your account can access, and content the agent reads, such as a web page, can instruct it to run one.',
    checks: 'Built-in checks still ask before a few destructive commands, but do not catch every case.',
    change: 'Takes effect from the next reply.',
    reading: 'Loading…',
    unknown_grant: 'This permission was already removed.',
    settings_unreadable: 'Could not read the settings file.',
    unreachable: 'The server is not responding. Try again.',
    reread: 'The server did not confirm the change. This shows the current settings.',
    failed: 'Could not change the settings.',
    // Headings: the Agent and Log sections, the Permissions group (in You)
    // and the Models group (in Agent).
    agentHeading: 'Agent',
    permissionsHeading: 'Permissions',
    modelsHeading: 'Models',
    logHeading: 'Log',
    // The Models group:
    // - each role's label and line;
    // - "Default", alone or with this deployment's default model;
    // - the model a role last ran on;
    // - the line under the group, and the line under a row set to Fable;
    // - the group's states.
    modelsConversation: 'Conversation',
    modelsConversationSays: 'The agent’s replies.',
    modelsMemory: 'Memory updates',
    modelsMemorySays: 'The model that updates memory. A more capable model writes more accurate memories.',
    modelsSubagents: 'Subagents',
    modelsSubagentsSays: 'Agents that the agent starts for parts of its work.',
    modelsDefault: 'Default',
    modelsDefaultIs: (model: string) => `Default (${model})`,
    modelsLastUsed: (model: string) => `Last used: ${model}`,
    modelsTakesEffect: 'Takes effect from the next reply or memory update.',
    modelsFable: 'Fable may be billed to usage credits, depending on your plan.',
    modelsSaving: 'Saving…',
    modelsSaved: 'Saved.',
    modelsReadFailed: 'Could not load the models.',
    modelsReadUnreachable: 'Could not load the models. The server is not responding.',
    modelsReadUnreadable: 'Could not load the models. The settings file cannot be read.',
    modelsSaveFailed: 'Could not save the model.',
    modelsSaveUnreachable: 'Could not save the model. The server is not responding.',
    modelsSaveUnreadable: 'Could not save the model. The settings file cannot be read.',
    modelsUnknown: 'This model is not one of the choices.',
    // Settings has four sections, in order: Agent, Session, You and Log.
    // Each has a heading and a line describing it, the two a closed section
    // shows. Also here: the line under the context bar, and Appearance (in
    // You) with its three choices.
    agentSays: 'Who the agent is, how it replies, its models and its connections.',
    // The pause between a reply's messages (in Agent), and what it does
    // when it is on.
    pause: PAUSE_SETTING,
    pauseSays: 'Replies arrive one message at a time, as a person would send them.',
    sessionHeading: 'Session',
    sessionSays: 'How full this session’s context is.',
    // The same, where the provider reports the week's usage.
    sessionSaysUsage: 'How full this session’s context is, and your weekly usage.',
    contextResets: 'Updating memory resets the context.',
    // The week's usage, under the context, where the provider reports it.
    usage: 'Weekly usage',
    youHeading: 'You',
    youSays: 'Your name, how the App looks, and what the agent may do without asking.',
    // The Log section's line, split around the agent's name, and the line
    // used when the agent has no name.
    logSays: ['Everything ', ' and Theophilus did, kept for 30 days.'] as const,
    logSaysNoName: 'Everything the agent and Theophilus did, kept for 30 days.',
    appearance: 'Appearance',
    appearanceSystem: 'System',
    appearanceLight: 'Light',
    appearanceDark: 'Dark',
    // Shown under Appearance only while the last choice could not be
    // stored on this device.
    appearanceUnkept: 'This device could not keep the choice. It lasts until this page is closed.',
  },

  // The Connections group, in Settings' Agent section: the user's own
  // servers, the form that adds one, the servers found in the user's own
  // Claude Code, and the account's connectors. Each shows its state from
  // the agent's latest reply. The term "MCP servers" appears only in the
  // group's line, for readers who know it.
  connections: {
    heading: 'Connections',
    says: 'Programs and services the agent can use as tools, known as MCP servers.',
    reading: 'Loading…',
    none: 'No connections added.',
    // A server's type, and the lead before its environment variables'
    // names.
    program: 'Local program',
    url: 'URL',
    unknownKind: 'Unknown type',
    environment: 'Environment variables: ',
    // Under a server that no run of the agent has, since a service installed
    // with Theophilus has its name.
    notUsed: 'Not used: this name belongs to a service installed with Theophilus. Remove it, and add it again under another name.',
    // Removing a server, which asks for confirmation. `removeAsk` is split
    // around its name.
    remove: 'Remove',
    removing: 'Removing…',
    removeAsk: ['Remove ', '?'] as const,
    removeSays: 'The agent can no longer use it from the next message.',
    cancel: 'Cancel',
    removed: 'Connection removed.',
    // The add form.
    add: 'Add a connection',
    name: 'Name',
    namePlaceholder: 'recipes',
    type: 'Type',
    command: 'Command',
    commandPlaceholder: 'uvx',
    arguments: 'Arguments',
    argumentsPlaceholder: 'recipes-mcp --dir ~/Recipes',
    argumentsSays: 'Separated by spaces. Quote an argument that contains a space.',
    variables: 'Environment variables',
    variablesSays: 'Optional. One NAME=value per line. Values are stored by Theophilus and never shown again.',
    address: 'URL',
    addressPlaceholder: 'https://mcp.example.com/recipes',
    nextMessage: 'Available to the agent from the next message. Each of its tools asks your permission before its first use.',
    addButton: 'Add connection',
    adding: 'Adding…',
    added: 'Connection added.',
    // Why a server is refused, by the API server's refusal code.
    name_missing: 'Enter a name.',
    name_connector: 'A name that begins with “claude.ai” or “claude_ai” is reserved for your Claude account’s connectors.',
    name_tool_server: 'The name “theophilus” is reserved for Theophilus’s own tools.',
    name_module: 'This name is reserved for a service installed with Theophilus.',
    name_form: 'Use 1 to 64 letters, digits, hyphens or underscores, with no spaces.',
    name_taken: 'Another connection has this name.',
    command_missing: 'Enter the command that starts the program.',
    command_form: 'The command must be one line of at most 4,096 characters.',
    argsQuote: 'Close each quote in the arguments.',
    args_form: 'Use at most 256 arguments, each of at most 4,096 characters.',
    env_form: 'Each variable needs a name of letters, digits and underscores that does not start with a digit, used once.',
    envLine: (line: number) => `Line ${line} is not NAME=value, or repeats a name.`,
    url_form: 'Enter a URL that begins with https:// or http://.',
    not_offered: 'This server is no longer offered. The list now shows what is offered.',
    unknown_connection: 'This connection was already removed.',
    readFailed: 'Could not load the connections.',
    readUnreachable: 'Could not load the connections. The server is not responding.',
    readUnreadable: 'Could not load the connections. The settings file cannot be read.',
    saveFailed: 'Could not change the connections.',
    saveUnreachable: 'Could not change the connections. The server is not responding.',
    saveUnreadable: 'Could not change the connections. The settings file cannot be read.',
    // Servers found in the user's own Claude Code, which can be copied.
    foundHeading: 'Found in your Claude Code',
    foundSays: 'Servers set up in your own Claude Code. Adding one copies its environment variables too. Their values are never shown.',
    addFound: 'Add',
    // The account's connectors: the switch, its lines, and the list.
    account: ACCOUNT_SETTING,
    accountSays: 'Lets the agent use your Claude account’s connectors, such as Gmail and Google Calendar.',
    accountSlow: 'A connector that does not respond delays each reply by up to 30 seconds. Turn this off to stop the delay.',
    accountChange: 'Takes effect from the next message.',
    accountOff: 'Off. The agent uses none of your account’s connectors.',
    accountBefore: 'The connectors are listed after the agent’s next reply.',
    accountNone: 'No account connectors were available at your last message.',
    // When the agent's latest run reported them: "at 14:02", or "on Sunday
    // 13 December at 14:02".
    seenAt: (when: string) => `As of your last message, ${when}.`,
    seenToday: (time: string) => `at ${time}`,
    seenOn: (when: string) => `on ${when}`,
    // Each one's state, as the agent's latest run found it.
    connected: 'Connected',
    pending: 'Still connecting',
    failed: 'Failed',
    needsAuth: 'Needs sign-in',
    disabled: 'Turned off',
    // Where to sign in to a connector that needs its own sign-in: the line
    // before the address, then the address, drawn on a line of its own.
    signIn: 'The agent cannot sign in for you. Sign in at:',
    signInLink: 'claude.ai/customize/connectors',
    signInAddress: 'https://claude.ai/customize/connectors',
    // The toggle that lists a server's tools, labelled with their count;
    // `noTools` when it has none.
    tools: (count: number) => (count === 1 ? '1 tool' : `${count.toLocaleString('en-GB')} tools`),
    noTools: 'No tools',
    // A server's summary: its type, then its program and argument count, or
    // its URL's host. For example "Local program · uvx, 5 arguments" or
    // "URL · example.com".
    between: ' · ',
    argumentCount: (count: number) => (count === 1 ? ', 1 argument' : `, ${count.toLocaleString('en-GB')} arguments`),
    name_underscores: 'A name cannot contain two underscores in a row.',
    command_spaces: 'Put the program alone in Command, and the rest in Arguments.',
    // Shown under a user-added server that needs a sign-in.
    ownSignIn: 'Theophilus cannot sign in to this server. Remove it, or add one that takes a key instead.',
  },

  log: {
    open: 'View log',
    title: 'Log',
    back: 'Back to the conversation',
    level: 'Level',
    levels: {
      error: 'Error',
      warning: 'Warning',
      info: 'Info',
      debug: 'Debug',
    },
    partsButton: 'Components',
    partsLegend: 'Filter by component',
    everyPart: 'All',
    noPart: 'None',
    done: 'Done',
    parts: {
      conversation: 'Conversation',
      agent: 'Agent',
      permissions: 'Permissions',
      memory: 'Memory',
      scheduler: 'Scheduler',
      tool_server: 'Tool server',
      requests: 'App requests',
      dashboard: 'Dashboard',
      work_queue: 'Work queue',
      settings: 'Settings',
      theophilus: 'Theophilus',
      log: 'Log',
    },
    chips: 'Active filters',
    remove: (label: string) => `Remove filter ${label}`,
    noneChosen: 'No components selected, so no entries are shown. Select one under Components.',
    dropped: (count: number) =>
      count === 1 ? '1 entry was dropped since Theophilus started.' : `${count.toLocaleString('en-GB')} entries were dropped since Theophilus started.`,
    newer: (count: number) => (count === 1 ? '1 new entry' : `${count.toLocaleString('en-GB')} new entries`),
    moreThan: (count: number) => `More than ${count.toLocaleString('en-GB')} new entries`,
    begunAgain: 'Log reset · Show latest',
    older: 'Show older entries',
    olderBusy: 'Loading…',
    reading: 'Loading…',
    end: (when: string) => `No older entries. The log keeps 30 days, back to ${when}.`,
    endNoTime: 'No older entries. The log keeps 30 days.',
    empty: 'No entries yet.',
    emptyFiltered: 'No entries match these filters.',
    unavailable: 'The log is unavailable.',
    unreachable: 'Could not load the log. The server is not responding.',
    failed: 'Could not load the log.',
    badMessage: 'This message’s ID is not valid, so the log cannot look it up.',
    today: 'Today',
    yesterday: 'Yesterday',
    timeUnknown: 'Unknown time',
    anUnknownTime: 'an unknown time',
    levelWord: { warning: 'Warning', error: 'Error' } as Record<string, string>,
    // What went wrong in words, by the class an entry records it by, or
    // null for a word that is no class.
    failureWords,
    components: {
      theophilus: 'Theophilus',
      api_server: 'API server',
      scheduler: 'Scheduler',
      worker: 'Worker',
      tool_server: 'Tool server',
      chat_turn: 'Chat turn',
      first_words: 'First words',
      naming: 'Naming',
      wrap_up: 'Wrap-up',
      memory_task: 'Memory task',
      guardrails: 'Guardrails',
      user_settings: 'User settings',
      agent_photo: 'Agent photo',
      dashboard: 'Dashboard',
      work_queue: 'Work queue',
      memory: 'Memory',
      provider: 'Agent runtime',
      agent: 'Agent',
      log: 'Log',
    } as Record<string, string>,
    field: {
      entry: 'Entry ID',
      time: 'Time',
      timeGiven: 'Raw time',
      lastGiven: 'Raw last time',
      part: 'Component',
      name: 'Name',
      level: 'Level',
      message: 'Message ID',
      session: 'Session ID',
      task: 'Memory task',
      took: 'Duration',
      outcome: 'Outcome',
      repeated: 'Repeated',
    },
    marks: { hidden: 'hidden', masked: 'masked' },
    markSays: 'Marked by Theophilus: ',
    cut: (shown: number, total: number) => ` (showing ${shown.toLocaleString('en-GB')} of ${total.toLocaleString('en-GB')} characters)`,
    took: (milliseconds: number) => `${milliseconds.toLocaleString('en-GB')} ms`,
    repeated: (count: number, until: string | null) => (until ? `×${count.toLocaleString('en-GB')}, until ${until}` : `×${count.toLocaleString('en-GB')}`),
    yes: 'true',
    no: 'false',
    whatHappened: 'View log',
    // Accessible names of each message's log control, which include the
    // message's time.
    moreAboutMessage: (when: string, words: string) => `Details of your message from ${when}: ${words}`,
    moreAboutReply: (when: string, words: string) => `Details of the reply to your message from ${when}: ${words}`,
    forMessage: 'Log for your message',
    forMessageAt: (time: string) => `Log for your message at ${time}`,
    forMessageOf: (when: string) => `Log for your message from ${when}`,
    wholeLog: 'View full log',
    olderNotShown: 'Showing the newest 1,000 entries for this message.',
    messageNone: 'No entries for this message.',
    sentences: {
      byPart: BY_PART,
      calls: CALLS,
      saysOutcome: SAYS_OUTCOME,
      endedWith: outcomeSaid,
      // A User settings call with its caller: "Guardrails saved a
      // permission: …", or "Saving a permission for Guardrails failed: …".
      by: (caller: string, done: Said): Said => [...firstLetter(whom(caller), true), t(' '), ...firstLetter(done, false), t('.')],
      failedFor: (caller: string, doing: Said, outcome: string): Said => [...doing, t(' for '), ...whom(caller), t(' failed: '), failure(outcome), t('.')],
      failedWith: (outcome: string): Said => [t(' failed: '), failure(outcome), t('.')],
      expand,
      forWhom: (caller: string): Said => [t(' for '), ...whom(caller)],
      unknownOutcome: [t(', outcome unknown.')] as Said,
      unknown: (name: string): Said => (name ? [t('Unknown entry: '), raw(name), t('.')] : [t('Unnamed entry.')]),
    },
  },

  // The model's label in ConversationFacts, inside MessageComposer. Also the
  // memory line under the agent's name in ConversationTop: when the memory was
  // last updated, when it next is, and the "Update now" control.
  top: {
    model: 'Model',
    // Heard in place of the share of the week's bar in Settings, while there
    // is no reading to show.
    usageNone: 'No reading yet',
    // The line under the agent's name, in two halves, each as it is drawn
    // and as a screen reader hears it: "Updated 6h ago · next in 3h".
    updated: { short: 'Updated', long: 'Memory updated' },
    updatedWhen: { short: (when: string) => `Updated ${when}`, long: (when: string) => `Memory updated ${when}` },
    notYet: { short: 'Not updated yet', long: 'Memory not updated yet' },
    // While an update runs, alone, and as it is announced.
    running: 'Updating memory…',
    // The two that report a fault or ask for something name the memory to
    // the eye as well: the long form is drawn wherever it has room, and the
    // short one in the narrowest window alone.
    failed: { short: 'Update failed', long: 'Memory update failed' },
    // From half the context, in place of the first half.
    due: { short: 'Update due', long: 'Memory update due' },
    // The second half: when the next update is due, or the first, "in 3h",
    // or "at 04:00" where the server gives the hour alone; or, once an
    // update is due, when the last was.
    next: { short: (when: string) => `next ${when}`, long: (when: string) => `next update ${when}` },
    first: { short: (when: string) => `first ${when}`, long: (when: string) => `first update ${when}` },
    last: { short: (when: string) => `last ${when}`, long: (when: string) => `last updated ${when}` },
    atHour: (time: string) => `at ${time}`,
    updateNow: 'Update now',
  },

  // A time by its distance from now (lib/relative.ts), as it is drawn:
  // "6h ago" behind it and "in 3h" ahead of it. A month is "mo", since "m"
  // is the minute. A screen reader hears the browser's own long form.
  relative: {
    justNow: 'just now',
    behind: (time: string) => `${time} ago`,
    ahead: (time: string) => `in ${time}`,
    units: { minute: 'm', hour: 'h', day: 'd', week: 'w', month: 'mo', year: 'y' },
  },

  // The confirmation "Update now" shows first: heading, description (split
  // around the agent's name), when the next automatic update is, not the one
  // asked about, where that is known, "in 3 hours" or "at 04:00", and its two
  // buttons.
  update: {
    heading: 'Update memory now?',
    says: (agent: string): [string, string] =>
      agent ? ['Everything so far goes into ', '’s memory, and context usage resets.'] : ['Everything so far goes into the memory, and context usage resets.', ''],
    next: (when: string) => `The next automatic update is ${when}.`,
    go: 'Update now',
    cancel: 'Cancel',
  },

  // Shown under the agent's first message while it is the only message: a
  // line and suggested answers. Choosing one fills MessageComposer and
  // sends nothing.
  suggest: {
    label: 'Suggested answers',
    says: 'Answer in your own words, or start from one of these.',
    answers: [
      'Brief and direct. Ask me before anything you can’t undo.',
      'Warm and thorough. Explain what you’re doing as you go.',
      'Plain, like a colleague. Show me a plan before you start.',
    ],
  },
} as const

// The sentence for a word of the server's: its own among `sentences`, or
// `other`.
export const sentenceFor = (word: string, sentences: Record<string, string>, other: string): string => (Object.hasOwn(sentences, word) ? sentences[word] : other)

// Why the conversation cannot be read, by the reason the server gives, or ''
// where it gave none. The banner says it, and each panel of the dashboard
// that reads the conversation.
export const conversationShut = (reason: string): string => sentenceFor(reason, W.conversationShut, W.conversationShutOther)

// The line that says why a reply was ended, by the server's word for it: of
// one of which something was `kept`, or of a message that has none. Null for
// one that was not ended, and for a word the App does not know.
export const endedLine = (ended: string | null | undefined, kept: boolean): string | null =>
  sentenceFor(ended ?? '', kept ? W.ended.kept : W.ended.nothingKept, '') || null
