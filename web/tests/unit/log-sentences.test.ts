// @ts-nocheck: run by Node, reading files, which the App's types do not cover.
//
// A sentence for every entry listed here, each by its part and its name,
// and the fallback for an entry the App does not know, which is shown by its
// name and never hidden.

import { readFileSync } from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'
import { plain } from '../../src/lib/grants'
import { PARTS, sentenceOf, type LogEntry, type LogValue } from '../../src/lib/log'
import { W } from '../../src/lib/words'

// The server's own files, read as they are now: Vitest keeps what a test
// imports from one run to the next, and then refuses an import of a file
// outside web/ that has changed since.
const SERVER = path.resolve(__dirname, '../../../src/theophilus')
const [server, recording, apiServer, scheduler, worker, log, composition, guardrails, toolServer] = [
  'ports/log.py',
  'recording.py',
  'adapters/inbound/api_server.py',
  'adapters/inbound/scheduler.py',
  'adapters/inbound/worker.py',
  'adapters/outbound/sqlite_log.py',
  'composition.py',
  'guardrails.py',
  'tool_server.py',
].map((file) => readFileSync(path.join(SERVER, file), 'utf8'))

function entry(component: string, name: string, fields: Record<string, LogValue> = {}, outcome: string | null = null): LogEntry {
  return {
    id: 1,
    time: '2026-12-11T14:13:05.123+08:00',
    level: 'info',
    component,
    name,
    message_id: null,
    session: null,
    task: null,
    duration_ms: null,
    outcome,
    repeated: 1,
    last_time: null,
    fields: Object.entries(fields),
  }
}

const says = (component: string, name: string, fields: Record<string, LogValue> = {}, outcome: string | null = null) => plain(sentenceOf(entry(component, name, fields, outcome)))
const UNKNOWN = 'Unknown entry: '

// Every entry, as its part and its name: a call across a port under each
// part that makes it.
const LISTED: Array<[string, string]> = [
  ['theophilus', 'starting'],
  ['theophilus', 'memory_key_made'],
  ['theophilus', 'conversation_key_made'],
  ['theophilus', 'memory_unavailable'],
  ['theophilus', 'memory_start_failed'],
  ['theophilus', 'memory_available'],
  ['theophilus', 'conversation_behind'],
  ['theophilus', 'conversation_journal_set_aside'],
  ['theophilus', 'conversation.behind'],
  ['theophilus', 'conversation.waits_in_both'],
  ['theophilus', 'files.clear_unfinished'],
  ['theophilus', 'conversation.bring_level'],
  ['theophilus', 'conversation.close'],
  ['theophilus', 'setting_unknown'],
  ['theophilus', 'modules_unused'],
  ['theophilus', 'module_left_out'],
  ['theophilus', 'start_refused'],
  ['theophilus', 'run_left'],
  ['theophilus', 'memory.set_parties'],
  ['theophilus', 'started'],
  ['theophilus', 'stopping'],
  ['theophilus', 'memory.close'],
  ['theophilus', 'stopped'],
  ['theophilus', 'user_settings.read'],
  ['api_server', 'request'],
  ['api_server', 'failed'],
  ['api_server', 'request_failed'],
  ['api_server', 'file_received'],
  ['api_server', 'output_deleted'],
  ['api_server', 'files.remove_output'],
  ['api_server', 'user_settings.read'],
  ['api_server', 'memory.open_session'],
  ['api_server', 'memory.read_messages'],
  ['api_server', 'conversation.filled'],
  ['api_server', 'conversation.open_session'],
  ['api_server', 'conversation.read_messages'],
  ['api_server', 'conversation.attachment'],
  ['api_server', 'conversation.consolidation_state'],
  ['api_server', 'conversation.consolidation_begun'],
  ['api_server', 'conversation.consolidation_requested_by'],
  ['api_server', 'conversation.exchange'],
  ['api_server', 'memory.failed_consolidations'],
  ['api_server', 'memory.retry_consolidation'],
  ['chat_turn', 'began'],
  ['chat_turn', 'ended'],
  ['chat_turn', 'quotes_failed'],
  ['chat_turn', 'user_settings.read'],
  ['chat_turn', 'files.keep'],
  ['chat_turn', 'memory.open_session'],
  ['chat_turn', 'memory.build_context'],
  ['chat_turn', 'memory.record_message'],
  ['chat_turn', 'memory.record_ended'],
  ['chat_turn', 'conversation.unreplied'],
  ['chat_turn', 'memory.read_messages'],
  ['chat_turn', 'provider.submit'],
  ['naming', 'ran'],
  ['naming', 'memory.set_parties'],
  ['naming', 'memory.retrieve'],
  ['naming', 'user_settings.save_names'],
  ['naming', 'user_settings.read'],
  ['wrap_up', 'ran'],
  ['wrap_up', 'memory.begin_consolidation'],
  ['worker', 'woken'],
  ['worker', 'memory.recover_tasks'],
  ['worker', 'attempt_failed'],
  ['worker', 'outcome_dropped'],
  ['worker', 'waiting'],
  ['worker', 'queue_empty'],
  ['memory_task', 'ran'],
  ['memory_task', 'memory.next_task'],
  ['memory_task', 'memory.complete_task'],
  ['memory_task', 'memory.fail_task'],
  ['memory_task', 'memory.release_task'],
  ['memory_task', 'provider.background'],
  ['guardrails', 'decided'],
  ['guardrails', 'waiting'],
  ['guardrails', 'settled'],
  ['guardrails', 'withdrawn'],
  ['guardrails', 'run_tools'],
  ['guardrails', 'watcher_dropped'],
  ['guardrails', 'watcher_failed'],
  ['guardrails', 'settings_unreadable'],
  ['guardrails', 'user_settings.read'],
  ['guardrails', 'user_settings.add_grants'],
  ['guardrails', 'user_settings.remove_grant'],
  ['guardrails', 'user_settings.set_every_shell_command'],
  ['guardrails', 'user_settings.save_grants'],
  ['theophilus', 'user_settings.save_mcp_servers'],
  // Every call of User settings as an entry of its own part.
  ['user_settings', 'user_settings.read'],
  ['user_settings', 'user_settings.save_names'],
  ['user_settings', 'user_settings.save_mcp_servers'],
  ['user_settings', 'user_settings.save_grants'],
  ['user_settings', 'user_settings.add_grants'],
  ['user_settings', 'user_settings.remove_grant'],
  ['user_settings', 'user_settings.set_every_shell_command'],
  ['user_settings', 'user_settings.set_paced_bubbles'],
  ['dashboard', 'panel_filled'],
  ['dashboard', 'order_ignored'],
  ['dashboard', 'size_ignored'],
  ['dashboard', 'answers_unchecked'],
  ['dashboard', 'panels_listed'],
  ['dashboard', 'panels_cut'],
  ['dashboard', 'panels_lost'],
  ['dashboard', 'panel_left_out'],
  ['dashboard', 'panel_icon_refused'],
  ['dashboard', 'saved_panels_unread'],
  ['dashboard', 'saved_panels_unkept'],
  ['dashboard', 'dashboard.show'],
  ['dashboard', 'dashboard.read'],
  ['dashboard', 'dashboard.arrange'],
  ['dashboard', 'dashboard.resize'],
  ['dashboard', 'user_settings.read'],
  ['dashboard', 'memory.open_session'],
  ['dashboard', 'conversation.latest_updates'],
  ['work_queue', 'work_queue.add'],
  ['work_queue', 'work_queue.change'],
  ['work_queue', 'work_queue.settle'],
  ['work_queue', 'work_queue.answer'],
  ['work_queue', 'work_queue.wait_again'],
  ['work_queue', 'work_queue.unsettled'],
  ['work_queue', 'work_queue.settled'],
  ['scheduler', 'at_start'],
  ['scheduler', 'at_day_start'],
  ['scheduler', 'waited_for_turn'],
  ['scheduler', 'rollups_requested'],
  ['scheduler', 'rollup_failed'],
  ['scheduler', 'failed'],
  ['scheduler', 'stopped'],
  ['scheduler', 'memory.read_messages'],
  ['scheduler', 'memory.open_session'],
  ['scheduler', 'memory.request_rollup'],
  ['scheduler', 'memory.day_start_hour'],
  ['tool_server', 'request'],
  ['tool_server', 'call_let_go'],
  ['tool_server', 'request_failed'],
  ['tool_server', 'file_presented'],
  ['tool_server', 'memory.search_tool'],
  ['tool_server', 'memory.retrieve'],
  ['provider', 'run_started'],
  ['provider', 'conversation_started'],
  ['provider', 'run_ended'],
  ['provider', 'module_operations_left_out'],
  ['provider', 'user_settings.read'],
  ['agent', 'model_call'],
  ['agent', 'tool_called'],
  ['agent', 'tool_returned'],
  ['memory', 'secret_store.read_memory_key'],
  ['memory', 'secret_store.read_conversation_key'],
  ['provider', 'secret_store.read_client_key'],
  ['provider', 'module_server.reached'],
  ['provider', 'module_server.close'],
  ['dashboard', 'secret_store.read_host_key'],
  ['dashboard', 'panel_server.panels'],
  ['dashboard', 'panel_server.read'],
  ['dashboard', 'panel_server.begin'],
  ['dashboard', 'panel_server.close'],
  ['memory', 'conversation.fill'],
  ['memory', 'conversation.add_messages'],
  ['memory', 'conversation.holds'],
  ['memory', 'conversation.count'],
  ['memory', 'conversation.count_at'],
  ['memory', 'conversation.waiting'],
  ['memory', 'conversation.add_waiting'],
  ['memory', 'conversation.forget_attachment'],
  ['memory', 'conversation.unfinished'],
  ['memory', 'conversation.save_update'],
  ['theophilus', 'usage_store.read'],
  ['theophilus', 'usage_store.save'],
  ['log', 'opened'],
  ['log', 'pruned'],
  ['log', 'dropped'],
  ['log', 'refused'],
  ['log', 'reset'],
]

describe('a sentence for every entry of the design', () => {
  for (const [component, name] of LISTED) {
    it(`says ${component} · ${name} in a whole sentence of its own`, () => {
      const bare = says(component, name)
      expect(bare.startsWith(UNKNOWN)).toBe(false)
      expect(bare).toMatch(/^[A-Z0-9].*\.$/)
      // A call that failed says so, by its outcome's kind.
      const failed = says(component, name, {}, 'SessionClosed')
      expect(failed.startsWith(UNKNOWN)).toBe(false)
      expect(failed).toMatch(/\.$/)
      expect(failed).toContain('the session is closed')
    })
  }

  it('says the design’s examples', () => {
    expect(says('chat_turn', 'memory.record_message', { sender: 'user', created: true }, 'ok')).toBe('Recorded your message.')
    expect(says('chat_turn', 'memory.record_message', { sender: 'agent', created: true }, 'ok')).toBe('Recorded the agent’s reply.')
    expect(says('chat_turn', 'ended', {}, 'ok')).toBe('Replied to your message.')
    expect(says('chat_turn', 'ended', { cause: 'stopped', created: true }, 'ok')).toBe('Ended the reply to your message before it was complete.')
    expect(says('chat_turn', 'ended', { cause: 'stopped', created: false }, 'ok')).toBe('Stopped before replying to your message.')
    expect(says('chat_turn', 'memory.record_ended', { cause: 'stopped', created: true }, 'ok')).toBe('Recorded the agent’s incomplete reply.')
    expect(says('chat_turn', 'memory.record_ended', { cause: 'stopped', created: false }, 'ok')).toBe('Recorded that your message has no reply.')
    expect(says('tool_server', 'memory.retrieve', { key: 'entity', next_page: false, rows: 7 }, 'ok')).toBe('Searched the memory by name: 7 rows.')
    expect(says('chat_turn', 'provider.submit', { exit_code: 1 }, 'CallFailed')).toBe('Sending your message to the agent failed: exit code 1.')
    expect(says('guardrails', 'waiting', { tool: 'Write', path: '/Users/sample/itinerary.md' })).toBe('Asked you for permission to write /Users/sample/itinerary.md.')
    expect(says('agent', 'tool_called', { tool: 'Bash', command: 'git status' })).toBe('Started to run the shell command git status.')
  })

  it('says what the agent did by its tool, and what the log keeps of it alone', () => {
    expect(says('agent', 'tool_called', { tool: 'WebFetch', host: 'www.trenitalia.com' })).toBe('Started to fetch a page from www.trenitalia.com.')
    expect(says('agent', 'tool_called', { tool: 'WebSearch' })).toBe('Started to search the web.')
    expect(says('agent', 'tool_called', { tool: 'mcp__calendar__list_events' })).toBe('Started to use the tool list_events of the server calendar.')
    expect(says('agent', 'tool_called', { tool: 'mcp__theophilus__search_memory', key: 'words' })).toBe('Started to search the memory by keywords.')
    expect(says('agent', 'tool_returned', { tool: 'Bash', result: 'error', decision: 'user_reject' })).toBe('The call to run a shell command failed (denied).')
    expect(says('guardrails', 'decided', { tool: 'Bash', command: 'git push', by: 'grant', answer: 'allow' })).toBe('Allowed a request to run the shell command git push (saved permission).')
    expect(says('guardrails', 'decided', { tool: 'Read', path: '/etc/hosts', by: 'too_many', answer: 'deny' })).toBe('Denied a request to read /etc/hosts (too many requests waiting).')
    expect(says('guardrails', 'settled', { by: 'user', answer: 'always', saved: 2 })).toBe('You always allowed it, and 2 permissions were saved.')
    expect(says('guardrails', 'withdrawn', { reason: 'timed_out' })).toBe('Denied automatically because nobody answered in time.')
    expect(says('guardrails', 'user_settings.add_grants', { saved: 1, grant_tool: 'Bash', subject: 'git' }, 'ok')).toBe('Saved a permission: every command that runs git, with any arguments.')
    expect(says('api_server', 'request', { method: 'POST', route: '/api/messages', status: 409, kind: 'busy' })).toBe('Answered the App’s request POST /api/messages: 409 (busy).')
    expect(says('log', 'dropped', { count: 3 })).toBe('Dropped 3 entries.')
    expect(says('theophilus', 'run_left', { wait_seconds: 15 })).toBe('A run of the agent from before this start had not ended after 15 seconds.')
  })

  it('says of the dashboard which panel, by its ID, and never what it holds', () => {
    expect(says('dashboard', 'dashboard.show', { caller: 'api_server', panel: 'usage', on: true }, 'ok')).toBe('The API server showed the dashboard panel usage.')
    expect(says('dashboard', 'dashboard.show', { caller: 'api_server', panel: 'connection:fares', on: false }, 'ok')).toBe('The API server hid the dashboard panel connection:fares.')
    expect(says('dashboard', 'dashboard.show', { caller: 'api_server', panel: 'usage', on: false, reason: 'newer_version' }, 'ChoiceRefused')).toBe('Could not hide the dashboard panel usage: the dashboard’s file was saved by a newer version of Theophilus.')
    expect(says('dashboard', 'dashboard.read', { caller: 'api_server', reason: 'not_choices' }, 'ok')).toBe('The API server could not read the saved dashboard choices (the dashboard’s file is damaged), so the default panels, order and sizes are used.')
    expect(says('dashboard', 'panel_filled', { panel: 'files', dropped: 0 }, 'ok')).toBe('Filled the dashboard panel files.')
    expect(says('dashboard', 'panel_filled', { panel: 'files', dropped: 1 }, 'ok')).toBe('Filled the dashboard panel files, leaving out 1 item that did not fit.')
    expect(says('dashboard', 'panel_filled', { panel: 'memory', reason: 'memory_unavailable' }, 'NotFilled')).toBe('Could not fill the dashboard panel memory: the memory is unavailable.')
    expect(says('dashboard', 'user_settings.read', {}, 'ok')).toBe('Read the settings.')
    expect(says('user_settings', 'user_settings.read', { caller: 'dashboard' }, 'ok')).toBe('The Dashboard read the settings.')
  })

  it('says of the dashboard that its panels’ order was changed, or was not', () => {
    expect(says('dashboard', 'dashboard.arrange', { caller: 'api_server', count: 4 }, 'ok')).toBe('The API server changed the order of the dashboard panels.')
    expect(says('dashboard', 'dashboard.arrange', { caller: 'api_server', count: 4, reason: 'newer_version' }, 'ChoiceRefused')).toBe('Could not change the order of the dashboard panels: the dashboard’s file was saved by a newer version of Theophilus.')
    expect(says('dashboard', 'order_ignored')).toBe('The saved order of the dashboard panels could not be read, so the default order is used.')
  })

  it('says of the dashboard which panel was given which size, or was not', () => {
    expect(says('dashboard', 'dashboard.resize', { caller: 'api_server', panel: 'usage', size: 'wide' }, 'ok')).toBe('The API server changed the size of the dashboard panel usage to wide.')
    expect(says('dashboard', 'dashboard.resize', { caller: 'api_server', panel: 'usage' }, 'ok')).toBe('The API server changed the size of the dashboard panel usage.')
    expect(says('dashboard', 'dashboard.resize', { panel: 'usage', size: 'wide' })).toBe('Changing the size of the dashboard panel usage to wide, outcome unknown.')
    expect(says('dashboard', 'dashboard.resize', { caller: 'api_server', panel: 'usage', size: 'wide', reason: 'newer_version' }, 'ChoiceRefused')).toBe('Could not change the size of the dashboard panel usage: the dashboard’s file was saved by a newer version of Theophilus.')
    expect(says('dashboard', 'size_ignored')).toBe('The saved sizes of the dashboard panels could not be read, so the default sizes are used.')
  })

  it('says of a panel that it did not hear a quote, and of one that it could not be checked, each as what it is', () => {
    expect(says('chat_turn', 'quotes_failed', { panel: 'files' }, 'KeyError')).toBe('Could not pass on what your message quotes to the dashboard panel files: an unexpected error.')
    expect(says('dashboard', 'answers_unchecked', { panel: 'queue' }, 'MemoryUnavailable')).toBe('Could not check the dashboard panel queue for answers whose message has no reply: the memory is unavailable.')
  })

  it('says of the dashboard why, in words, for each reason the server gives, and by the reason or the outcome itself for any other', () => {
    const reasons = {
      cannot_read: 'the dashboard’s file cannot be read',
      not_a_file: 'the dashboard’s file is not a regular file',
      too_large: 'the dashboard’s file is too large',
      not_choices: 'the dashboard’s file is damaged',
      newer_version: 'the dashboard’s file was saved by a newer version of Theophilus',
      memory_unavailable: 'the memory is unavailable',
      conversation_unavailable: 'the conversation cannot be opened',
      queue_unread: 'the work queue cannot be read',
      constructor: 'constructor',
    }
    for (const [reason, words] of Object.entries(reasons)) {
      expect(says('dashboard', 'dashboard.show', { panel: 'usage', on: true, reason }, 'ChoiceRefused')).toBe(`Could not show the dashboard panel usage: ${words}.`)
      expect(says('dashboard', 'dashboard.arrange', { count: 4, reason }, 'ChoiceRefused')).toBe(`Could not change the order of the dashboard panels: ${words}.`)
      expect(says('dashboard', 'dashboard.resize', { panel: 'usage', size: 'tall', reason }, 'ChoiceRefused')).toBe(`Could not change the size of the dashboard panel usage: ${words}.`)
      expect(says('dashboard', 'dashboard.read', { reason }, 'ok')).toBe(`Could not read the saved dashboard choices (${words}), so the default panels, order and sizes are used.`)
      expect(says('dashboard', 'panel_filled', { panel: 'usage', reason }, 'NotFilled')).toBe(`Could not fill the dashboard panel usage: ${words}.`)
    }
    expect(says('dashboard', 'dashboard.show', { panel: 'usage', on: false }, 'OSError')).toBe('Could not hide the dashboard panel usage: the system reported an error.')
    expect(says('dashboard', 'panel_filled', { panel: 'usage' }, 'KeyError')).toBe('Could not fill the dashboard panel usage: an unexpected error.')
  })

  it('says of the work queue which item, by its number, and what was done, or why it was not', () => {
    const agent = { caller: 'tool_server' }
    expect(says('work_queue', 'work_queue.add', { ...agent, item: 14 }, 'ok')).toBe('The Tool server added item 14 to the work queue.')
    expect(says('work_queue', 'work_queue.add', { ...agent, item: 1, reason: 'not_a_queue' }, 'ok')).toBe('The Tool server added item 1 to a new work queue and kept the file of the one before, which could not be read.')
    expect(says('work_queue', 'work_queue.change', { ...agent, item: 14 }, 'ok')).toBe('The Tool server changed item 14 of the work queue.')
    expect(says('work_queue', 'work_queue.settle', { ...agent, item: 14 }, 'ok')).toBe('The Tool server settled item 14 of the work queue.')
    expect(says('work_queue', 'work_queue.add', { ...agent, reason: 'full' }, 'QueueRefused')).toBe('Could not add an item to the work queue: it holds as many open items as it can.')
    expect(says('work_queue', 'work_queue.change', { ...agent, item: 9, reason: 'no_item' }, 'QueueRefused')).toBe('Could not change item 9 of the work queue: no open item has that number.')
    expect(says('work_queue', 'work_queue.settle', { ...agent, item: 9, reason: 'no_item' }, 'QueueRefused')).toBe('Could not settle item 9 of the work queue: no open item has that number.')
    expect(says('work_queue', 'work_queue.answer', { caller: 'chat_turn', item: 14 }, 'ok')).toBe('The Chat turn marked item 14 of the work queue as answered.')
    expect(says('work_queue', 'work_queue.answer', { caller: 'chat_turn', reason: 'not_a_queue' }, 'QueueUnread')).toBe('Could not mark the quoted items of the work queue as answered: its file is damaged.')
    expect(says('work_queue', 'work_queue.answer', { caller: 'chat_turn', reason: 'cannot_write', errno: 'ENOSPC' }, 'OSError')).toBe('Could not mark the quoted items of the work queue as answered: its file could not be saved.')
    // An item waits again as a message ends or is heard, which is the Chat
    // turn's doing, or as the server starts, when none runs.
    expect(says('work_queue', 'work_queue.wait_again', { caller: 'chat_turn', item: 14 }, 'ok')).toBe('The Chat turn set item 14 of the work queue waiting again, as the message that answered it has no reply.')
    expect(says('work_queue', 'work_queue.wait_again', { caller: 'theophilus', item: 14 }, 'ok')).toBe('Theophilus set item 14 of the work queue waiting again, as the message that answered it has no reply.')
    expect(says('work_queue', 'work_queue.wait_again', { caller: 'chat_turn', reason: 'cannot_write', errno: 'ENOSPC' }, 'OSError')).toBe('Could not set the items of the work queue waiting again whose answers have no reply: its file could not be saved.')
    expect(says('work_queue', 'work_queue.wait_again', { caller: 'chat_turn', reason: 'database_failed' }, 'MemoryUnavailable')).toBe('Could not set the items of the work queue waiting again whose answers have no reply: the memory is unavailable.')
    expect(says('work_queue', 'work_queue.unsettled', { caller: 'dashboard', reason: 'newer_version' }, 'QueueUnread')).toBe('Could not read the open items of the work queue: its file was saved by a newer version of Theophilus.')
    expect(says('work_queue', 'work_queue.settled', { ...agent, reason: 'constructor' }, 'QueueUnread')).toBe('Could not read the settled items of the work queue: constructor.')
    // A change that could not be written, as on a full disk.
    expect(says('work_queue', 'work_queue.add', { ...agent, reason: 'cannot_write', errno: 'ENOSPC' }, 'OSError')).toBe('Could not add an item to the work queue: its file could not be saved.')
    expect(says('work_queue', 'work_queue.settle', { ...agent, item: 9, reason: 'cannot_write', errno: 'EIO' }, 'OSError')).toBe('Could not settle item 9 of the work queue: its file could not be saved.')
    expect(says('work_queue', 'work_queue.add', agent, 'OSError')).toBe('Could not add an item to the work queue: the system reported an error.')
  })

  // What the server's own tables name, so that an entry added to any of them
  // has a sentence here. A call is an entry of its caller's part, or of the
  // table's own where the table says so.
  it('has a sentence for each call of the server’s that is logged, in every one of its tables', () => {
    // Those that are logged alike stand in one list, and not each by itself.
    const listed = (members) => [...members.matchAll(/for name in \(([^)]*)\)/g)].flatMap(([, list]) => [...list.matchAll(/"(\w+)"/g)])
    const tables = [...recording.matchAll(/^\w+ = Table\(\w+, "(\w+)"([\s\S]*?)^\}(, own=True)?\)/gm)].map(([, part, members, own]) => ({ part, own, names: [...members.matchAll(/^ {4}"(\w+)": Member\(/gm), ...listed(members)].map(([, name]) => `${part}.${name}`) }))
    expect(tables.length).toBe(recording.split(' = Table(').length - 1)
    expect(tables.map(({ part }) => part)).toEqual(expect.arrayContaining(['memory', 'files', 'dashboard', 'work_queue']))
    expect(tables.flatMap(({ names }) => names)).toContain('conversation.exchange')
    expect(tables.filter(({ names }) => !names.length)).toEqual([])
    expect(tables.flatMap(({ part, own, names }) => names.filter((name) => says(own ? part : 'api_server', name).startsWith(UNKNOWN)))).toEqual([])
  })

  // An entry of no call is in no table: recording.py records it by its part,
  // in quotes or by a constant of its own, and its name. The one record of
  // another shape is the tables'.
  it('has a sentence for each entry of recording.py’s that is no call', () => {
    const constants = new Map([...recording.matchAll(/^(\w+_PART) = "(\w+)"$/gm)].map(([, name, part]) => [name, part]))
    const entries = [...recording.matchAll(/self\.record\((?:"(\w+)"|(\w+_PART)), "(\w+)"/g)].map(([, part, constant, name]) => [part ?? constants.get(constant) ?? constant, name])
    expect(entries.length).toBe(recording.split('self.record(').length - 2)
    expect(recording).toContain('self.record(component, table.entry(name)')
    expect(entries).toContainEqual(['dashboard', 'order_ignored'])
    expect(entries).toContainEqual(['dashboard', 'size_ignored'])
    expect(entries.filter(([part, name]) => says(part, name).startsWith(UNKNOWN))).toEqual([])
  })

  // The parts that record entries of their own, each by its name alone; and
  // the composition root, which records Theophilus's.
  it.each([
    ['guardrails', guardrails, 5],
    ['tool_server', toolServer, 3],
    ['scheduler', scheduler, 9],
    ['worker', worker, 4],
    ['api_server', apiServer, 5],
    ['log', log, 5],
    ['theophilus', composition, 7],
  ])('has a sentence for each entry that %s records of its own', (part, source, least) => {
    const call = part === 'theophilus' ? /\.record\("theophilus", "(\w+)"/g : /(?:\b_?record|_own)\(\s*(?:self\.api, |api, )?"(\w+)",/g
    const names = [...source.matchAll(call)].map(([, name]) => name)
    expect(new Set(names).size).toBeGreaterThanOrEqual(least)
    expect(names.filter((name) => says(part, name).startsWith(UNKNOWN))).toEqual([])
  })

  it('has a component of its own for every component of the server’s log, which the filter offers in one part', () => {
    const components = [...(server.match(/^COMPONENTS = frozenset\(\{([^}]*)\}\)/m)?.[1] ?? '').matchAll(/"(\w+)"/g)].map(([, name]) => name)
    expect(components.length).toBeGreaterThan(15)
    expect(PARTS.flatMap((part) => [...part.components]).sort()).toEqual([...components].sort())
    expect(components.filter((name) => !Object.hasOwn(W.log.components, name))).toEqual([])
  })

  it('says why a panel of a service installed with Theophilus could not be filled, by the word for why it is unavailable', () => {
    const unfilled = (fields: Record<string, string>) => says('dashboard', 'panel_filled', { panel: 'almanac.tides', ...fields }, 'NotFilled')
    const because = (cause: string) => unfilled({ reason: 'service_unavailable', cause })
    expect(['no_answer', 'key_missing', 'key_refused', 'not_understood', 'store_unavailable', 'odd', 'constructor'].map(because)).toEqual([
      'Could not fill the dashboard panel almanac.tides: its service did not respond.',
      'Could not fill the dashboard panel almanac.tides: the key to its service is missing.',
      'Could not fill the dashboard panel almanac.tides: its service refused the key.',
      'Could not fill the dashboard panel almanac.tides: the response of its service could not be read.',
      'Could not fill the dashboard panel almanac.tides: its service cannot use its data.',
      'Could not fill the dashboard panel almanac.tides: odd.',
      'Could not fill the dashboard panel almanac.tides: constructor.',
    ])
    expect(unfilled({ reason: 'failed' })).toBe('Could not fill the dashboard panel almanac.tides: its service reported an error.')
    expect(unfilled({ reason: 'service_unavailable' })).toBe('Could not fill the dashboard panel almanac.tides: its service is unavailable.')
    // What is beside any other reason is not said.
    expect(unfilled({ reason: 'conversation_unavailable', cause: 'key_missing' })).toBe('Could not fill the dashboard panel almanac.tides: the conversation cannot be opened.')
    expect(says('dashboard', 'panel_filled', { reason: 'service_unavailable', cause: 'no_answer' }, 'NotFilled')).toBe('Could not fill the dashboard panel: its service did not respond.')
  })

  it('says how the panels of a service installed with Theophilus are followed, by its name, and why they are no longer', () => {
    const listed = (fields: Record<string, LogValue>) => says('dashboard', 'panels_listed', fields)
    expect(listed({ server: 'almanac', count: 2 })).toBe('Read which dashboard panels the service almanac has: 2 panels.')
    expect(listed({ server: 'almanac', count: 1 })).toBe('Read which dashboard panels the service almanac has: 1 panel.')
    expect(listed({ server: 'almanac', count: 0 })).toBe('Read which dashboard panels the service almanac has: 0 panels.')
    expect(listed({ server: 'almanac' })).toBe('Read which dashboard panels the service almanac has.')
    expect(listed({ count: 2 })).toBe('Read which dashboard panels a service installed with Theophilus has: 2 panels.')
    const cut = (fields: Record<string, LogValue>) => says('dashboard', 'panels_cut', fields)
    expect(cut({ server: 'almanac', count: 20 })).toBe('The service almanac offers more dashboard panels than are taken: the first 20 are used.')
    expect(cut({ server: 'almanac' })).toBe('The service almanac offers more dashboard panels than are taken.')
    expect(cut({ count: 20 })).toBe('A service installed with Theophilus offers more dashboard panels than are taken: the first 20 are used.')
    const lost = (fields: Record<string, LogValue>) => says('dashboard', 'panels_lost', fields)
    expect(['no_answer', 'key_missing', 'key_refused', 'not_understood', 'failed', 'odd'].map((reason) => lost({ server: 'almanac', reason }))).toEqual([
      'The service almanac no longer tells of changes to its dashboard panels: it did not respond.',
      'The service almanac no longer tells of changes to its dashboard panels: its key is missing.',
      'The service almanac no longer tells of changes to its dashboard panels: its key was refused.',
      'The service almanac no longer tells of changes to its dashboard panels: its response could not be read.',
      'The service almanac no longer tells of changes to its dashboard panels: it reported an error.',
      'The service almanac no longer tells of changes to its dashboard panels: odd.',
    ])
    expect(lost({ server: 'almanac' })).toBe('The service almanac no longer tells of changes to its dashboard panels.')
    expect(lost({ reason: 'no_answer' })).toBe('A service installed with Theophilus no longer tells of changes to its dashboard panels: it did not respond.')
  })

  it('says what of such a panel could not be used, by the panel’s ID', () => {
    const panel = 'almanac.tides'
    expect(says('dashboard', 'panel_left_out', { panel })).toBe('Left out the dashboard panel almanac.tides: its definition could not be used.')
    expect(says('dashboard', 'panel_left_out')).toBe('Left out the dashboard panel: its definition could not be used.')
    expect(says('dashboard', 'panel_icon_refused', { panel })).toBe('The dashboard panel almanac.tides has no icon of its own: the file could not be used.')
    expect(says('dashboard', 'panel_icon_refused')).toBe('The dashboard panel has no icon of its own: the file could not be used.')
    // Whatever the reason, which an opened entry shows.
    for (const reason of ['cannot_read', 'not_a_file', 'too_large', 'not_panels', 'newer_version', 'odd']) expect(says('dashboard', 'saved_panels_unread', { reason })).toBe('The saved panels of the services could not be read.')
    expect(says('dashboard', 'saved_panels_unread')).toBe('The saved panels of the services could not be read.')
    expect(says('dashboard', 'saved_panels_unkept', { reason: 'cannot_write', errno: 'ENOSPC' })).toBe('The panels of the services could not be saved.')
    expect(says('dashboard', 'saved_panels_unkept')).toBe('The panels of the services could not be saved.')
    expect(says('dashboard', 'saved_panels_unkept', { reason: 'too_large' })).toBe('The panels of the services could not be saved: their file would be too large.')
  })

  it('says what a subagent did as the agent’s own, and that a subagent did it', () => {
    const subagent = 'a017d18d857cef832'
    expect(says('agent', 'tool_called', { tool: 'Bash', call: 'toolu_1', subagent, command: 'git status' })).toBe('A subagent started to run the shell command git status.')
    expect(says('agent', 'tool_returned', { tool: 'Bash', call: 'toolu_1', subagent, result: 'ok', decision: 'config' })).toBe(
      'A subagent’s call to run a shell command returned (allowed by built-in rules).',
    )
    expect(says('agent', 'tool_returned', { tool: 'WebFetch', call: 'toolu_1', subagent, result: 'error' })).toBe('A subagent’s call to fetch a page failed.')
  })

  // A permission request names no agent, so nor does its sentence: it may
  // be a subagent's.
  it('says a permission request without saying whose it was', () => {
    const asked = { tool: 'Bash', call: 'toolu_1', command: 'git push' }
    const said = [
      says('guardrails', 'waiting', asked),
      says('guardrails', 'waiting', { ...asked, run_under_setting: true }),
      ...['own_tool', 'not_callable', 'module', 'module_refused', 'outputs', 'grant', 'stopped', 'unreadable', 'no_turn', 'too_many', 'timed_out', 'run_ending'].flatMap((by) =>
        ['allow', 'deny', 'odd'].map((answer) => says('guardrails', 'decided', { ...asked, by, answer })),
      ),
      ...['user', 'grant', 'odd'].map((by) => says('guardrails', 'settled', { by, answer: 'allow' })),
      ...['timed_out', 'turn_ended', 'connection_closed', 'stopping', 'run_ending', 'odd'].map((reason) => says('guardrails', 'withdrawn', { reason })),
    ]
    expect(said.filter((sentence) => /\bagent/i.test(sentence))).toEqual([])
    expect(said.slice(0, 2)).toEqual([
      'Asked you for permission to run the shell command git push.',
      'Asked you for permission to run the shell command git push, with “Allow all shell commands” on.',
    ])
    expect(says('guardrails', 'decided', { ...asked, answer: 'odd' })).toBe('Decided on a request to run the shell command git push.')
    expect(says('guardrails', 'decided', { tool: 'mcp__theophilus__approve', by: 'not_callable', answer: 'deny' })).toBe(
      'Denied a request to use the tool approve of the server theophilus (a Theophilus tool that cannot be called).',
    )
    expect(says('guardrails', 'withdrawn', { reason: 'connection_closed' })).toBe('Denied automatically because the connection closed before an answer arrived.')
    expect(says('guardrails', 'withdrawn', { reason: 'run_ending' })).toBe('Denied automatically because the reply was being ended.')
    expect(says('guardrails', 'decided', { ...asked, by: 'run_ending', answer: 'deny' })).toBe('Denied a request to run the shell command git push (the reply was being ended).')
    // The conversation gives each reason in the same words.
    for (const reason of ['timed_out', 'turn_ended', 'connection_closed', 'stopping', 'run_ending'] as const) expect(says('guardrails', 'withdrawn', { reason })).toBe(`${W.settled.refused(W.settled[reason])}.`)
  })

  it('says a request for a tool of a service installed with Theophilus by two words of its own, one where it was allowed and one where it was not', () => {
    const asked = { tool: 'mcp__lamp__fill', call: 'toolu_1' }
    expect(says('guardrails', 'decided', { ...asked, by: 'module', answer: 'allow' })).toBe('Allowed a request to use the tool fill of the server lamp (a service installed with Theophilus).')
    expect(says('guardrails', 'decided', { ...asked, by: 'module_refused', answer: 'deny' })).toBe('Denied a request to use the tool fill of the server lamp (its caller cannot make this change).')
  })

  it('says of a service installed with Theophilus that the agent goes without it, and why, by the reason itself where it is another', () => {
    const missed = (reason: string) => says('provider', 'module_server.reached', { server: 'lamp', reason }, 'ModuleUnavailable')
    expect(['no_answer', 'key_missing', 'key_refused', 'not_understood', 'odd'].map(missed)).toEqual([
      'The agent has no tools of the service lamp for this reply: it did not respond.',
      'The agent has no tools of the service lamp for this reply: its key is missing.',
      'The agent has no tools of the service lamp for this reply: its key was refused.',
      'The agent has no tools of the service lamp for this reply: its response could not be read.',
      'The agent has no tools of the service lamp for this reply: odd.',
    ])
    expect(says('provider', 'module_server.reached', { count: 5 }, 'ok')).toBe('Reached a service installed with Theophilus: 5 tools.')
  })

  it('says what was done with the panels of a service installed with Theophilus, and with its two keys, and never which panel', () => {
    const said = (name: string) => says('dashboard', name, {}, 'ok')
    expect(['panels', 'read', 'begin', 'close'].map((name) => said(`panel_server.${name}`))).toEqual([
      'Listed the dashboard panels of a service installed with Theophilus.',
      'Read a dashboard panel of a service installed with Theophilus.',
      'Started following the dashboard panels of a service installed with Theophilus.',
      'Stopped following the dashboard panels of a service installed with Theophilus.',
    ])
    expect(says('dashboard', 'panel_server.close', {}, 'OSError')).toBe('Ending the connection to the dashboard panels of a service installed with Theophilus failed: the system reported an error.')
    expect(says('dashboard', 'panel_server.read', { reason: 'no_answer' }, 'PanelsUnavailable')).toBe('Reading a dashboard panel of a service installed with Theophilus failed: the dashboard panels of an installed service cannot be read.')
    for (const name of ['read_client_key', 'read_host_key']) expect(said(`secret_store.${name}`)).toBe('Read the key to a service installed with Theophilus.')
  })

  it('says why the services installed with Theophilus are not used, or one of them', () => {
    const unused = (reason: string) => says('theophilus', 'modules_unused', { reason })
    expect(['missing', 'cannot_read', 'newer_version', 'named_twice', 'no_run_dir', 'odd'].map(unused)).toEqual([
      'The services installed with Theophilus are not used: their list is missing.',
      'The services installed with Theophilus are not used: their list cannot be read.',
      'The services installed with Theophilus are not used: their list was saved by a newer version of Theophilus.',
      'The services installed with Theophilus are not used: their list has one name twice.',
      'The services installed with Theophilus are not used: no folder is set for the agent’s run files.',
      'The services installed with Theophilus are not used: odd.',
    ])
    expect(says('theophilus', 'module_left_out', { server: 'q__w', reason: 'named_with_two_underscores' })).toBe('Left out the service q__w, installed with Theophilus: a name with two underscores in a row can give its tools another server’s names.')
    expect(says('theophilus', 'module_left_out', { reason: 'no_name' })).toBe('Left out a service installed with Theophilus: its name is missing or invalid.')
    expect(says('theophilus', 'module_left_out', { server: 'lamp', reason: 'no_path' })).toBe('Left out the service lamp, installed with Theophilus: the path to its keys is invalid.')
  })

  it('says which tools of such a service are left out, by the name that they share', () => {
    const left = (fields: Record<string, string>) => says('provider', 'module_operations_left_out', { ...fields, reason: 'named_twice' })
    expect(left({ server: 'lamp', tool: 'mcp__lamp__read_oil' })).toBe('Left out the tools of lamp that share the name read_oil.')
    expect(left({ server: 'lamp', tool: 'read_oil' })).toBe('Left out the tools of lamp that share the name read_oil.')
    expect(left({})).toBe('Left out the tools of a service installed with Theophilus that share a name.')
  })

  it('says a call of a subagent whose ID could not be kept as a subagent’s', () => {
    expect(says('agent', 'tool_called', { tool: 'Bash', call: 'toolu_1', subagent: 'unknown', command: 'git status' })).toBe(
      'A subagent started to run the shell command git status.',
    )
    expect(says('agent', 'tool_returned', { tool: 'Bash', call: 'toolu_1', subagent: 'unknown', result: 'ok' })).toBe('A subagent’s call to run a shell command returned.')
  })

  it('says a subagent the agent started as one', () => {
    expect(says('agent', 'tool_called', { tool: 'Agent', call: 'toolu_1' })).toBe('Started to run a subagent.')
    expect(says('agent', 'tool_returned', { tool: 'Agent', call: 'toolu_1', result: 'ok' })).toBe('The call to run a subagent returned.')
  })

  it('names the time limit that stopped a run before the exit code it left', () => {
    const cut = { timed_out_after: 600, exit_code: 143 }
    expect(says('provider', 'run_ended', { ...cut, subagents: 1, unfinished: true }, 'TimedOut')).toBe(
      'The agent timed out after 600 seconds, exit code 143. Some work was left unfinished.',
    )
    expect(says('chat_turn', 'provider.submit', cut, 'TimedOut')).toBe('Sending your message to the agent failed: timed out after 600 seconds, exit code 143.')
    expect(says('chat_turn', 'ended', {}, 'TimedOut')).toBe('Stopped replying to your message: the agent reached the time limit.')
    expect(says('worker', 'attempt_failed', { failure: 'call_failed', attempt: 2, timed_out_after: 300, exit_code: 143 })).toBe(
      'A memory task attempt failed: call_failed, attempt 2, timed out after 300 seconds, exit code 143.',
    )
    // With one of the two, as it was.
    expect(says('chat_turn', 'provider.submit', { exit_code: 1 }, 'CallFailed')).toBe('Sending your message to the agent failed: exit code 1.')
    expect(says('memory_task', 'provider.background', { timed_out_after: 300 }, 'TimedOut')).toBe(
      'Sending a memory task’s prompt to the agent failed: timed out after 300 seconds.',
    )
    expect(says('provider', 'run_ended', { turns: 1, exit_code: 1 }, 'CallFailed')).toBe('The agent finished after 1 turn, exit code 1. Outcome: the agent stopped with an error.')
  })

  // A run that was ended is known by its cause, so nothing it left is said
  // beside it, its exit code among them, but what may be running still.
  it.each([
    ['stopped', {}, 'The agent was stopped at your request.'],
    ['silent', { silent_after: 900 }, 'The agent was stopped after 900 seconds of silence.'],
    ['timed_out', { timed_out_after: 3600 }, 'The agent timed out after 3,600 seconds.'],
    ['server_stopped', {}, 'The agent was stopped because Theophilus was stopping.'],
  ])('says of a run ended by %s why, alone and beside what may be left of it', (cause, limit, said) => {
    const left = { cause, ...limit, exit_code: 0, turns: 2, denials: 0, subtype: 'error_during_execution', terminal_reason: 'aborted_tools' }
    expect(says('provider', 'run_ended', { cause, ...limit }, 'Ended')).toBe(said)
    expect(says('provider', 'run_ended', left, 'Ended')).toBe(said)
    expect(says('provider', 'run_ended', { ...left, unfinished: true, subagents_failed: 1 }, 'Ended')).toBe(`${said} 1 subagent failed. Some work was left unfinished.`)
    expect(says('provider', 'run_ended', { ...left, reason: 'not_listed' }, 'Ended')).toBe(`${said} Some of what it started may still be running.`)
    expect(says('provider', 'run_ended', { cause, ...limit, reason: 'keeper_lost' }, 'Ended')).toBe(`${said} Lost track of the agent, as the process that oversees it ended first. The agent may still be running.`)
  })

  // The agent was not there to be stopped: the message waited for its turn,
  // or Claude Code was still starting.
  it('says of a message that was ended before the agent began that it was, and not that the agent was stopped', () => {
    const unbegun = (cause: string, more = {}) => says('provider', 'run_ended', { cause, ...more }, 'EndedBeforeStart')
    expect(unbegun('stopped')).toBe('The message was stopped at your request before the agent began.')
    expect(unbegun('stopped', { exit_code: 130 })).toBe('The message was stopped at your request before the agent began.')
    expect(unbegun('server_stopped')).toBe('The message was stopped before the agent began, because Theophilus was stopping.')
    expect(W.log.failureWords('EndedBeforeStart')).toBe('the message was stopped before the agent began')
    expect(says('chat_turn', 'provider.submit', { cause: 'stopped', started: false }, 'ok')).toBe('Stopped sending your message to the agent.')
    expect(says('chat_turn', 'provider.submit', { cause: 'stopped' }, 'ok')).toBe('Sent your message to the agent.')
  })

  // The agent was running when it reached the limit, whether it had begun or
  // not, so the server tells the two apart in none of these.
  it.each([
    ['silent', { silent_after: 900 }, 'The agent was stopped after 900 seconds of silence.'],
    ['timed_out', { timed_out_after: 3600 }, 'The agent timed out after 3,600 seconds.'],
  ])('says of the limit %s that the agent was stopped by it, in the run, in its outcome and in the call', (cause, limit, said) => {
    expect(says('provider', 'run_ended', { cause, ...limit, exit_code: 143 }, 'Ended')).toBe(said)
    expect(W.log.failureWords('Ended')).toBe('the agent was stopped before it finished')
    expect(says('chat_turn', 'provider.submit', { cause }, 'ok')).toBe('Sent your message to the agent.')
  })

  it('says of the call whose run was ended why it came to nothing, and never its exit code, which is 0 after a gentle end', () => {
    expect(says('chat_turn', 'provider.submit', { reason: 'stopped', exit_code: 0 }, 'Ended')).toBe('Sending your message to the agent failed: the agent was stopped before it finished.')
    expect(says('chat_turn', 'provider.submit', { reason: 'timed_out', timed_out_after: 3600, exit_code: 0 }, 'Ended')).toBe('Sending your message to the agent failed: timed out after 3,600 seconds.')
    expect(says('chat_turn', 'ended', {}, 'Ended')).toBe('Stopped replying to your message: the agent was stopped before it finished.')
  })

  it('says how many calls a run that was ended cut off, right after why, and nothing where none was', () => {
    const cut = (count: number | null, more = {}) => says('provider', 'run_ended', { cause: 'stopped', ...(count === null ? {} : { cut: count }), ...more }, 'Ended')
    expect(cut(1)).toBe('The agent was stopped at your request. 1 tool call was cut off, and may be half done.')
    expect(cut(2, { subagents_failed: 1, unfinished: true })).toBe(
      'The agent was stopped at your request. 2 tool calls were cut off, and may be half done. 1 subagent failed. Some work was left unfinished.',
    )
    for (const none of [null, 0]) expect(cut(none)).toBe('The agent was stopped at your request.')
  })

  it('says of a limit that the log did not keep, and of a cause it does not know, no more than it knows', () => {
    expect(says('provider', 'run_ended', { cause: 'silent' }, 'Ended')).toBe('The agent was stopped after a silence.')
    expect(says('provider', 'run_ended', { cause: 'timed_out' }, 'Ended')).toBe('The agent timed out.')
    expect(says('provider', 'run_ended', { cause: 'constructor', exit_code: 1 }, 'Ended')).toBe('The agent was stopped before it finished.')
  })

  it('says that a run whose keeper was lost may still be at work, and not how it ended', () => {
    expect(says('provider', 'run_ended', { reason: 'keeper_lost' }, 'CallFailed')).toBe('Lost track of the agent, as the process that oversees it ended first. The agent may still be running.')
    expect(says('provider', 'run_ended', { exit_code: 137 }, 'CallFailed')).toBe('The agent finished, exit code 137. Outcome: the agent stopped with an error.')
  })

  it('says that some of what a run started may still be running, where not all of it could be listed', () => {
    expect(says('provider', 'run_ended', { timed_out_after: 600, reason: 'not_listed' }, 'TimedOut')).toBe('The agent timed out after 600 seconds. Some of what it started may still be running.')
  })

  it('says when the agent finished with work unfinished, or with a subagent that failed', () => {
    const ended = { subtype: 'success', turns: 3, denials: 0, exit_code: 0, subagents: 2 }
    expect(says('provider', 'run_ended', ended, 'ok')).toBe('The agent finished after 3 turns, exit code 0.')
    expect(says('provider', 'run_ended', { ...ended, unfinished: true }, 'ok')).toBe('The agent finished after 3 turns, exit code 0. Some work was left unfinished.')
    expect(says('provider', 'run_ended', { ...ended, subagents_failed: 1 }, 'ok')).toBe('The agent finished after 3 turns, exit code 0. 1 subagent failed.')
    expect(says('provider', 'run_ended', { ...ended, subagents_failed: 2, unfinished: true }, 'ok')).toBe(
      'The agent finished after 3 turns, exit code 0. 2 subagents failed. Some work was left unfinished.',
    )
  })

  it('says what was done to the conversation’s own record, and the App’s reads of it as the memory’s', () => {
    expect(says('memory', 'conversation.fill', { count: 1240 }, 'ok')).toBe('Copied the conversation from the memory: 1,240 messages.')
    expect(says('theophilus', 'conversation.bring_level', { created: true, count: 1240 }, 'ok')).toBe('Created the conversation’s own record: 1,240 messages.')
    expect(says('theophilus', 'conversation.bring_level', { created: false, count: 1 }, 'ok')).toBe('Added what the conversation’s record lacked: 1 message.')
    expect(says('memory', 'conversation.add_messages', { reason: 'disk_full' }, 'ConversationUnavailable')).toBe('Adding a message to the conversation failed: the conversation file cannot be read or saved.')
    expect(says('theophilus', 'conversation_behind', { error: 'KeyError' }, 'KeyError')).toBe('The conversation’s record could not be brought up to date. It is tried again. Outcome: an unexpected error.')
    expect(says('api_server', 'conversation.read_messages', { count: 12 }, 'ok')).toBe(says('api_server', 'memory.read_messages', { count: 12 }, 'ok'))
    expect([true, false].map((present) => says('api_server', 'conversation.attachment', { present }, 'ok'))).toEqual(['Looked up a file in the conversation: found.', 'Looked up a file in the conversation: not found.'])
  })

  it('says how many uploads that were cut off a start removed', () => {
    expect(says('theophilus', 'files.clear_unfinished', { deleted: 1 }, 'ok')).toBe('Removed unfinished uploads: 1 file.')
    expect(says('theophilus', 'files.clear_unfinished', { deleted: 2 }, 'ok')).toBe('Removed unfinished uploads: 2 files.')
    expect(says('theophilus', 'files.clear_unfinished', { deleted: 0 }, 'ok')).toBe('Found no unfinished uploads.')
  })

  it('says a setting of the settings file that the server does not know by its key, and never by what it holds', () => {
    expect(says('theophilus', 'setting_unknown', { setting: 'theme' })).toBe('Ignored an unknown setting in the settings file: theme.')
    expect(says('theophilus', 'setting_unknown')).toBe('Ignored an unknown setting in the settings file.')
  })

  it('says a file received from the App by its type, its pixels where it is a picture, and its size, and never its name', () => {
    expect(says('api_server', 'file_received', { media_type: 'image/jpeg', bytes: 812345, width: 2576, height: 1932 })).toBe('Received a file from the App: JPEG image, 2,576 × 1,932 pixels, 812,345 bytes.')
    expect(says('api_server', 'file_received', { media_type: 'text/markdown', bytes: 2048 })).toBe('Received a file from the App: Markdown, 2,048 bytes.')
    expect(says('api_server', 'file_received', { media_type: 'application/pdf', bytes: 1 })).toBe('Received a file from the App: PDF, 1 byte.')
    expect(says('api_server', 'file_received', { media_type: 'application/x-made-up', bytes: 3 })).toBe('Received a file from the App: application/x-made-up, 3 bytes.')
    expect(says('api_server', 'file_received')).toBe('Received a file from the App.')
  })

  it('says what was done with the files of messages, in the memory and in the Workspace, by whether there was one, how many, and what came of it', () => {
    const done = (name: string, fields: Record<string, LogValue> = {}) => says('api_server', name, fields, 'ok')
    expect([done('memory.record_attachment', { created: true }), done('memory.record_attachment', { created: false })]).toEqual(['Recorded a file in the memory.', 'Recorded a file in the memory, already there.'])
    expect([done('memory.attachment', { present: true }), done('memory.attachment', { present: false }), done('memory.attachment')]).toEqual(['Looked up a file in the memory: found.', 'Looked up a file in the memory: not found.', 'Looked up a file in the memory.'])
    expect(done('memory.turn_attachments', { count: 2 })).toBe('Read the files presented with the reply: 2.')
    expect(done('memory.unattached_attachments', { count: 0 })).toBe('Checked the memory for files that no message carries: 0.')
    expect([done('memory.forget_attachment', { removed: true }), done('memory.forget_attachment', { removed: false })]).toEqual(['Removed a file that no message carries from the memory.', 'Kept a file in the memory, as a message carries it.'])
    expect([done('files.store'), done('files.sent')]).toEqual(['Stored a file you sent.', 'Checked whether a file is one you sent.'])
    expect([done('files.resolve', { present: true }), done('files.resolve', { present: false })]).toEqual(['Looked up a file in the Workspace: found.', 'Looked up a file in the Workspace: not found.'])
    expect([done('files.open', { present: true }), done('files.open', { present: false })]).toEqual(['Opened a file in the Workspace.', 'Could not open a file in the Workspace.'])
    expect([done('files.remove', { removed: true }), done('files.remove', { removed: false })]).toEqual(['Deleted a file you sent, which no message carries.', 'Found no file you sent to delete.'])
    expect([done('files.uploads', { count: 3 }), done('files.outputs', { count: 1200 })]).toEqual(['Listed the files you sent: 3.', 'Listed the files in the outputs folder: 1,200.'])
    expect(['opened', 'gone', 'not_a_file', 'not_read', 'odd'].map((result) => done('files.open_output', { result }))).toEqual([
      'Opened a file in the outputs folder.',
      ...['it is no longer there', 'it is not a regular file', 'it cannot be read', 'odd'].map((why) => `Could not open a file in the outputs folder: ${why}.`),
    ])
    expect([done('files.remove_output', { result: 'removed' }), done('files.remove_output', { result: 'gone' })]).toEqual(['Deleted a file in the outputs folder.', 'Could not delete a file in the outputs folder: it is no longer there.'])
    expect(says('api_server', 'files.store', {}, 'FileRefused')).toBe('Storing a file you sent failed: the file is not supported.')
    expect([says('scheduler', 'forgot', { count: 1 }), says('scheduler', 'forgot', { count: 4 })]).toEqual(['Removed 1 file that no message carries.', 'Removed 4 files that no message carries.'])
    expect(says('scheduler', 'forgetting_failed', { error: 'OSError' })).toBe('Could not remove the files that no message carries: the system reported an error.')
  })

  it('says a file deleted from Files by its path in the Workspace, and nothing of it where the entry has none', () => {
    expect(says('api_server', 'output_deleted', { path: 'outputs/week/plan.md' })).toBe('Deleted a file from Files at your request: outputs/week/plan.md.')
    expect(says('api_server', 'output_deleted')).toBe('Deleted a file from Files at your request.')
  })

  it('says the call that deletes a file in the outputs folder by what came of it, and never by the file', () => {
    const done = (name: string, fields: Record<string, LogValue> = {}) => says('api_server', name, fields, 'ok')
    expect([done('files.remove_output', { result: 'removed' }), done('files.remove_output', { result: 'gone' })]).toEqual(['Deleted a file in the outputs folder.', 'Could not delete a file in the outputs folder: it is no longer there.'])
    expect(says('api_server', 'files.remove_output', {}, 'PermissionError')).toBe('Deleting a file in the outputs folder failed: access was denied.')
  })

  it('says a file the agent presented by its path in the Workspace, and the call that presented it by the path it was given', () => {
    expect(says('tool_server', 'file_presented', { path: 'outputs/kestrel-notes.md' })).toBe('Showed you a file the agent presented: outputs/kestrel-notes.md.')
    expect(says('tool_server', 'file_presented')).toBe('Showed you a file the agent presented.')
    expect(says('agent', 'tool_called', { tool: 'mcp__theophilus__present_file', path: '/workspace/outputs/kestrel-notes.md' })).toBe(
      'Started to show you /workspace/outputs/kestrel-notes.md.',
    )
    expect(says('agent', 'tool_called', { tool: 'mcp__theophilus__present_file' })).toBe('Started to show you a file.')
    expect(says('guardrails', 'decided', { tool: 'mcp__theophilus__present_file', path: 'outputs/a.md', by: 'own_tool', answer: 'allow' })).toBe(
      'Allowed a request to show you outputs/a.md (one of Theophilus’s own tools).',
    )
  })

  it('says a write allowed in the Workspace’s outputs folder by a word of its own', () => {
    expect(says('guardrails', 'decided', { tool: 'Write', path: '/workspace/outputs/plan.md', by: 'outputs', answer: 'allow' })).toBe(
      'Allowed a request to write /workspace/outputs/plan.md (in the Workspace’s outputs folder).',
    )
    expect(says('guardrails', 'decided', { tool: 'Edit', path: '/workspace/outputs/plan.md', by: 'outputs', answer: 'allow' })).toBe(
      'Allowed a request to edit /workspace/outputs/plan.md (in the Workspace’s outputs folder).',
    )
  })

  it('says a call across a port that failed by what it was doing and the kind of what went wrong', () => {
    expect(says('chat_turn', 'memory.record_message', { sender: 'user' }, 'SessionClosed')).toBe('Recording your message failed: the session is closed.')
    expect(says('chat_turn', 'ended', {}, 'NoNames')).toBe('Stopped replying to your message: the names are not confirmed yet.')
    expect(says('agent', 'model_call', {}, 'Odd')).toBe('Sent a prompt to the model. Outcome: an unexpected error.')
  })
})

describe('what an entry does not give, said as unknown', () => {
  // A missing field is said as unknown,
  // never as its usual value; and so is a call's missing outcome.
  it('says a call with no outcome as unknown, never as done', () => {
    expect(says('chat_turn', 'memory.record_message', { sender: 'user' })).toBe('Recording your message, outcome unknown.')
    expect(says('user_settings', 'user_settings.set_every_shell_command', { caller: 'guardrails', on: true })).toBe(
      'Changing “Allow all shell commands” for Guardrails, outcome unknown.',
    )
    expect(says('chat_turn', 'ended')).toBe('Ended the reply to your message, outcome unknown.')
    expect(says('naming', 'ran')).toBe('Checked the names, outcome unknown.')
    expect(says('wrap_up', 'ran')).toBe('Closing the session ended, outcome unknown.')
  })

  it('says each flag and word the entry does not give as unknown, and each it gives as it is', () => {
    expect(says('agent', 'tool_returned', { tool: 'Bash' })).toBe('The call to run a shell command ended.')
    expect(says('agent', 'tool_returned', { tool: 'Bash', result: 'ok' })).toBe('The call to run a shell command returned.')
    expect(says('agent', 'tool_returned', { tool: 'Bash', result: 'odd' })).toBe('The call to run a shell command returned: odd.')
    expect(says('log', 'reset')).toBe('The log was reset.')
    expect(says('scheduler', 'at_start')).toBe('At startup, checked for a session to close, outcome unknown.')
    expect(says('scheduler', 'at_start', { wrapped: false })).toBe('At startup, found no session to close.')
    expect(says('scheduler', 'at_day_start')).toBe('A new day began. Whether the open session was closed is unknown.')
    expect(says('memory_task', 'ran')).toBe('Checked for a memory task, outcome unknown.')
    expect(says('memory_task', 'ran', { ran: true })).toBe('Ran a memory task.')
    expect(says('guardrails', 'user_settings.remove_grant', {}, 'ok')).toBe('Tried to remove a saved permission, outcome unknown.')
    expect(says('guardrails', 'user_settings.remove_grant', { removed: false }, 'ok')).toBe('Found no saved permission to remove.')
  })
})

describe('a request, by its outcome', () => {
  // From the server as built: a request's entry carries an outcome taken
  // from its status, ok, refused or failed.
  it('says a request answered, refused or failed', () => {
    expect(says('api_server', 'request', { method: 'GET', route: '/api/messages', status: 200 }, 'ok')).toBe('Answered the App’s request GET /api/messages: 200.')
    expect(says('api_server', 'request', { method: 'POST', route: '/api/messages', status: 409, kind: 'busy' }, 'refused')).toBe('Rejected the App’s request POST /api/messages: 409 (busy).')
    expect(says('api_server', 'request', { method: 'POST', route: '/api/messages', status: 500, kind: 'failed' }, 'failed')).toBe('Failed to answer the App’s request POST /api/messages: 500 (failed).')
    expect(says('tool_server', 'request', { rpc: 'tools/call', tool: 'search_memory', status: 400 }, 'refused')).toBe('Rejected an MCP request tools/call for search_memory: 400.')
    // It names no agent, since a call may be a subagent's.
    expect(says('tool_server', 'request', { rpc: 'tools/call', tool: 'queue_item', status: 200, result: 'from_subagent' }, 'ok')).toBe('Answered an MCP request tools/call for queue_item: 200 (from_subagent).')
    expect(says('tool_server', 'call_let_go')).toBe('Released a tool call because Theophilus stopped.')
    expect(says('api_server', 'request', { method: 'GET', route: '/x', status: 200 }, 'odd')).toBe('Answered the App’s request GET /x: 200. Outcome: odd.')
  })
})

describe('a call of User settings, as an entry of its own part with its caller', () => {
  // Every call of User settings is an
  // entry of the component user_settings, with caller naming who made it.
  it('says who changed what', () => {
    expect(says('user_settings', 'user_settings.set_every_shell_command', { caller: 'guardrails', on: true }, 'ok')).toBe('Guardrails turned on “Allow all shell commands”.')
    expect(says('user_settings', 'user_settings.set_paced_bubbles', { caller: 'api_server', on: false }, 'ok')).toBe('The API server turned off “Pause between messages”.')
    expect(says('user_settings', 'user_settings.set_paced_bubbles', { caller: 'api_server', on: true }, 'ok')).toBe('The API server turned on “Pause between messages”.')
    expect(says('user_settings', 'user_settings.save_names', { caller: 'naming' }, 'ok')).toBe('Naming saved the names to the settings.')
    expect(says('user_settings', 'user_settings.add_grants', { caller: 'guardrails', saved: 1, grant_tool: 'Bash', subject: 'git' }, 'ok')).toBe(
      'Guardrails saved a permission: every command that runs git, with any arguments.',
    )
    expect(says('user_settings', 'user_settings.read', { caller: 'chat_turn' }, 'ok')).toBe('The Chat turn read the settings.')
    expect(says('user_settings', 'user_settings.remove_grant', { caller: 'api_server', removed: true }, 'ok')).toBe('The API server removed a saved permission.')
  })

  it('says a caller it does not know by what the entry says, and a call that failed with its caller', () => {
    const words = sentenceOf(entry('user_settings', 'user_settings.read', { caller: 'odd<b>' }, 'ok'))
    expect(plain(words)).toBe('The component odd<b> read the settings.')
    expect(words).toContainEqual({ subject: 'odd<b>' })
    expect(says('user_settings', 'user_settings.add_grants', { caller: 'guardrails' }, 'SettingsUnreadable')).toBe('Saving a permission for Guardrails failed: the settings file cannot be read.')
  })

  it('says no caller where the entry gives none', () => {
    expect(says('user_settings', 'user_settings.save_names', {}, 'ok')).toBe('Saved the names to the settings.')
  })
})

describe('an entry the App does not know', () => {
  it('is shown by its name, which is a subject drawn with its characters made visible', () => {
    const words = sentenceOf(entry('agent', 'compacted'))
    expect(plain(words)).toBe(`${UNKNOWN}compacted.`)
    expect(words).toContainEqual({ subject: 'compacted' })
  })

  it('is so under a part the App does not know, with a name a part of its knows', () => {
    expect(says('evil', 'began')).toBe(`${UNKNOWN}began.`)
    expect(says('', '')).toBe('Unnamed entry.')
  })

  it('is so when its part or its name is a member of every object', () => {
    for (const [component, name] of [
      ['constructor', 'name'],
      ['__proto__', 'toString'],
      ['agent', 'constructor'],
      ['agent', '__proto__'],
      ['toString', 'hasOwnProperty'],
      ['log', 'valueOf'],
    ]) {
      expect(says(component, name)).toBe(`${UNKNOWN}${name}.`)
    }
  })
})
