// The log the stub keeps for the end-to-end test: entries of every part,
// over three days up to now, as the server gives them (docs/theophilus.md,
// 8.2). Among them: a damaged log begun again, which is the oldest the log
// keeps; entries dropped; a folded row; more than two pages of the agent's;
// a message's whole turn, stamped with a message ID that needs
// percent-encoding; and hostile text in a command, a path, a host, a tool's
// name, a part and a name.

// A time as the server writes it: in its own zone, with the offset, to
// the millisecond. The stub's zone is eight hours ahead of UTC.
export function serverTime(milliseconds) {
  return `${new Date(milliseconds + 8 * 3600 * 1000).toISOString().slice(0, 23)}+08:00`
}

// The message of the conversation whose turn the log holds whole.
export const ODD_ID = 'm 1/?#%\u00e9&x=1'

// A command that hides a right-to-left override, a Cyrillic letter in a
// host, a path with a zero-width joiner and a line feed, and an External
// tool's name that holds markup.
export const HOSTILE = {
  command: 'cat notes\u202etxt.sh && curl -s https://ex\u0430mple.com/x',
  path: '/Users/sample/Workspace/itin\u200derary\n.md',
  host: 'tr\u0435nitalia.com',
  tool: 'mcp__evil<img src=x onerror=alert(1)>__run<script>alert(1)</script>',
  component: '\u202erotcartsid',
  name: 'rewired<i>x</i>',
  // A command as the server writes it after masking, each mask of its own
  // between U+E000 and U+E001, one of them with a token the App does not
  // know; one the agent wrote with the same words as the masks; and a
  // path with a stray U+E000, which is only a character.
  masked: 'export TOKEN=\ue000hidden\ue001 && git commit -m "\ue000chars:55\ue001" && cat > notes.md <<\'EOF\' \ue000lines:3\ue001 \ue000sealed\ue001 && echo done \ue000more:840\ue001',
  written: 'echo "<hidden>" "<55 characters>" "<3 more lines>"',
  stray: '/Users/sample/odd\ue000name.txt',
  // A path in which the server masked a part, as it may in any bounded
  // text.
  markedPath: '/Users/sample/\ue000hidden\ue001/.ssh/id_ed25519',
}

function entry(at, component, name, level, extra = {}) {
  return {
    at,
    component,
    name,
    level,
    message_id: null,
    session: null,
    task: null,
    duration_ms: null,
    outcome: 'ok',
    repeated: 1,
    last_time: null,
    fields: {},
    ...extra,
  }
}

const COMMANDS = ['git status', 'npm test', 'ls -la ~/Workspace', 'git log --oneline -5', 'make lint', 'python3 plan.py --days 5']

// The entries, oldest first, without their IDs.
export function logEntries(now) {
  const minute = 60 * 1000
  const day = 24 * 60 * minute
  const start = now - 2 * day - 6 * 60 * minute
  const list = []
  // The log begun again after damage: what it keeps begins here.
  list.push(entry(start, 'log', 'reset', 'error', { outcome: null, fields: { reason: 'damaged' } }))
  list.push(entry(start + 10, 'log', 'opened', 'info', { outcome: null, fields: { kept: 0 } }))
  list.push(entry(start + 20, 'theophilus', 'starting', 'info', { outcome: null, fields: { version: '1.0.0', connectors: false } }))
  list.push(entry(start + 30, 'memory', 'secret_store.read_memory_key', 'info', { duration_ms: 2 }))
  list.push(entry(start + 40, 'theophilus', 'memory.set_parties', 'info', { duration_ms: 4 }))
  list.push(entry(start + 50, 'theophilus', 'started', 'info', { outcome: null, fields: { address: '127.0.0.1', port: 8765, tool_server_port: 8766, app_files: true, names_saved: true } }))
  list.push(entry(start + 60, 'scheduler', 'at_start', 'info', { outcome: null, fields: { wrapped: false } }))
  list.push(entry(start + 70, 'worker', 'memory.recover_tasks', 'info', { duration_ms: 3, fields: { recovered: 0 } }))

  // A hundred and ten messages over the days since, each its own turn.
  const turns = 110
  const span = now - 20 * minute - (start + minute)
  for (let index = 0; index < turns; index += 1) {
    const at = start + minute + Math.floor((span * index) / turns)
    const id = `0f${String(index).padStart(30, '0')}`
    const session = 's-2026-12'
    const stamp = { message_id: id, session }
    const command = COMMANDS[index % COMMANDS.length]
    list.push(entry(at, 'chat_turn', 'began', 'debug', { ...stamp, outcome: null }))
    list.push(entry(at + 5, 'chat_turn', 'memory.record_message', 'info', { ...stamp, duration_ms: 3, fields: { sender: 'user', created: true } }))
    list.push(entry(at + 10, 'provider', 'run_started', 'debug', { ...stamp, outcome: null, fields: { model: 'model-1', resumed: index > 0, tools: 23 } }))
    list.push(entry(at + 900, 'agent', 'model_call', 'debug', { ...stamp, outcome: null, fields: { input_tokens: 4210 + index, output_tokens: 88, stop_reason: 'tool_use' } }))
    list.push(entry(at + 1000, 'agent', 'tool_called', 'info', { ...stamp, outcome: null, fields: { tool: 'Bash', call: `toolu_${index}`, command } }))
    list.push(entry(at + 1010, 'guardrails', 'decided', 'info', { ...stamp, outcome: null, fields: { by: 'grant', answer: 'allow', call: `toolu_${index}`, tool: 'Bash', command } }))
    list.push(entry(at + 1600, 'agent', 'tool_returned', 'debug', { ...stamp, outcome: null, duration_ms: 600, fields: { tool: 'Bash', call: `toolu_${index}`, result: 'ok', decision: 'user_temporary' } }))
    list.push(entry(at + 2400, 'provider', 'run_ended', 'info', { ...stamp, outcome: null, duration_ms: 2390, fields: { subtype: 'success', turns: 2, denials: 0 } }))
    list.push(entry(at + 2410, 'chat_turn', 'provider.submit', 'info', { ...stamp, duration_ms: 2400, fields: { context_tokens: 18000 + index * 10, context_window: 1000000 } }))
    list.push(entry(at + 2420, 'chat_turn', 'memory.record_message', 'info', { ...stamp, duration_ms: 2, fields: { sender: 'agent', created: true } }))
    list.push(entry(at + 2430, 'chat_turn', 'ended', 'info', { ...stamp, duration_ms: 2430 }))
    list.push(entry(at + 2440, 'api_server', 'request', 'info', { ...stamp, outcome: 'ok', duration_ms: 2440, fields: { method: 'POST', route: '/api/messages', status: 200, kind: 'reply' } }))
    if (index % 9 === 4) {
      list.push(entry(at + 3000, 'api_server', 'request', 'warning', { ...stamp, outcome: 'refused', duration_ms: 1, fields: { method: 'POST', route: '/api/messages', status: 409, kind: 'busy' } }))
    }
    if (index % 13 === 6) {
      list.push(entry(at + 3100, 'chat_turn', 'provider.submit', 'error', { ...stamp, outcome: 'CallFailed', duration_ms: 900, fields: { exit_code: 1 } }))
    }
  }

  // The memory's work after a session, the Scheduler's day, settings.
  const night = now - day + 2 * 60 * minute
  list.push(entry(night, 'scheduler', 'at_day_start', 'info', { outcome: null, fields: { wrapped: true } }))
  list.push(entry(night + 10, 'wrap_up', 'ran', 'info', { session: 's-2026-11', duration_ms: 40, fields: { caller: 'scheduler' } }))
  list.push(entry(night + 20, 'wrap_up', 'memory.begin_consolidation', 'info', { session: 's-2026-11', duration_ms: 12 }))
  list.push(entry(night + 30, 'worker', 'woken', 'debug', { outcome: null, fields: { by: 'scheduler' } }))
  list.push(entry(night + 40, 'memory_task', 'memory.next_task', 'info', { task: 41, duration_ms: 3, fields: { task: 41, task_kind: 'extract', attempt: 1 } }))
  list.push(entry(night + 50, 'memory_task', 'provider.background', 'info', { task: 41, duration_ms: 8000, fields: { input_tokens: 2000, output_tokens: 300 } }))
  list.push(entry(night + 8100, 'worker', 'attempt_failed', 'warning', { task: 42, outcome: null, fields: { task: 42, task_kind: 'decide', attempt: 2, failure: 'call_failed', exit_code: 1, error: 'CallFailed' } }))
  list.push(entry(night + 8200, 'memory_task', 'memory.complete_task', 'info', { task: 41, duration_ms: 9, fields: { task: 41, stored: true } }))
  list.push(entry(night + 8300, 'memory_task', 'ran', 'info', { task: 41, duration_ms: 8300, fields: { ran: true } }))
  list.push(entry(night + 8400, 'worker', 'queue_empty', 'debug', { outcome: null }))
  list.push(entry(night + 8500, 'scheduler', 'rollups_requested', 'info', { outcome: null, fields: { queued: 1 } }))
  list.push(entry(night + 9000, 'log', 'pruned', 'debug', { outcome: null, fields: { deleted: 1240, older_than: serverTime(night - 30 * day) } }))
  list.push(entry(night + 9100, 'naming', 'ran', 'info', { duration_ms: 30, fields: {} }))
  // A call of User settings is an entry of the part user_settings, with
  // caller naming the part that made it.
  list.push(entry(night + 9105, 'user_settings', 'user_settings.read', 'debug', { duration_ms: 1, fields: { caller: 'naming', names_saved: false, servers: 0, grants: 0, every_shell_command: false } }))
  list.push(entry(night + 9110, 'user_settings', 'user_settings.save_names', 'info', { duration_ms: 2, fields: { caller: 'naming' } }))
  list.push(entry(night + 9200, 'user_settings', 'user_settings.add_grants', 'info', { duration_ms: 2, fields: { caller: 'guardrails', saved: 1, grant_tool: 'Bash', subject: 'git' } }))
  list.push(entry(night + 9250, 'user_settings', 'user_settings.set_every_shell_command', 'info', { duration_ms: 2, fields: { caller: 'guardrails', on: true } }))
  list.push(entry(night + 9300, 'tool_server', 'request', 'info', { outcome: 'ok', duration_ms: 3, fields: { method: 'POST', rpc: 'tools/call', status: 200, tool: 'search_memory', result: 'rows' } }))
  list.push(entry(night + 9310, 'tool_server', 'memory.retrieve', 'info', { duration_ms: 2, fields: { key: 'entity', next_page: false, rows: 7 } }))
  list.push(entry(night + 9400, 'tool_server', 'request_failed', 'error', { outcome: null, fields: { error: 'BrokenPipeError' } }))
  list.push(entry(night + 9500, 'log', 'dropped', 'warning', { outcome: null, fields: { count: 3, since: serverTime(night) } }))

  // The App's check of the waiting requests, folded: 240 times in the
  // twelve minutes up to ten minutes ago.
  list.push(entry(now - 22 * minute, 'api_server', 'request', 'debug', { outcome: 'ok', duration_ms: 1, repeated: 240, last_time: serverTime(now - 10 * minute), fields: { method: 'GET', route: '/api/permissions', status: 200 } }))

  // The message of the conversation, its turn whole, a few minutes ago.
  const turn = now - 6 * minute
  const stamp = { message_id: ODD_ID, session: 's-2026-12' }
  list.push(entry(turn, 'chat_turn', 'began', 'debug', { ...stamp, outcome: null }))
  list.push(entry(turn + 5, 'chat_turn', 'memory.build_context', 'debug', { ...stamp, duration_ms: 4, fields: { parts: 5, characters: 12340 } }))
  list.push(entry(turn + 10, 'chat_turn', 'memory.record_message', 'info', { ...stamp, duration_ms: 3, fields: { sender: 'user', created: true } }))
  list.push(entry(turn + 20, 'provider', 'run_started', 'debug', { ...stamp, outcome: null, fields: { model: 'model-1', resumed: true, tools: 23 } }))
  list.push(entry(turn + 900, 'agent', 'tool_called', 'info', { ...stamp, outcome: null, fields: { tool: 'Bash', call: 'toolu_odd1', command: HOSTILE.command } }))
  list.push(entry(turn + 910, 'guardrails', 'waiting', 'info', { ...stamp, outcome: null, fields: { request: 'r-odd1', call: 'toolu_odd1', tool: 'Bash', command: HOSTILE.command, offered: 1, seconds_left: 570 } }))
  list.push(entry(turn + 9000, 'guardrails', 'settled', 'info', { ...stamp, outcome: null, fields: { request: 'r-odd1', answer: 'deny', by: 'user', saved: 0 } }))
  list.push(entry(turn + 9010, 'agent', 'tool_returned', 'warning', { ...stamp, outcome: null, duration_ms: 8110, fields: { tool: 'Bash', call: 'toolu_odd1', result: 'error', decision: 'user_reject' } }))
  list.push(entry(turn + 9500, 'agent', 'tool_called', 'info', { ...stamp, outcome: null, fields: { tool: 'Write', call: 'toolu_odd2', path: HOSTILE.path } }))
  list.push(entry(turn + 9510, 'guardrails', 'decided', 'warning', { ...stamp, outcome: null, fields: { by: 'timed_out', answer: 'deny', call: 'toolu_odd2', tool: 'Write', path: HOSTILE.path } }))
  list.push(entry(turn + 9600, 'agent', 'tool_called', 'info', { ...stamp, outcome: null, fields: { tool: 'WebFetch', call: 'toolu_odd3', host: HOSTILE.host } }))
  list.push(entry(turn + 9700, 'agent', 'tool_called', 'info', { ...stamp, outcome: null, fields: { tool: HOSTILE.tool, call: 'toolu_odd4' } }))
  list.push(entry(turn + 9710, 'agent', 'tool_called', 'info', { ...stamp, outcome: null, fields: { tool: 'Bash', call: 'toolu_odd5', command: HOSTILE.masked } }))
  list.push(entry(turn + 9720, 'agent', 'tool_called', 'info', { ...stamp, outcome: null, fields: { tool: 'Bash', call: 'toolu_odd6', command: HOSTILE.written } }))
  list.push(entry(turn + 9730, 'agent', 'tool_called', 'info', { ...stamp, outcome: null, fields: { tool: 'Read', call: 'toolu_odd7', path: HOSTILE.stray } }))
  list.push(entry(turn + 9740, 'agent', 'tool_called', 'info', { ...stamp, outcome: null, fields: { tool: 'Read', call: 'toolu_odd8', path: HOSTILE.markedPath } }))
  list.push(entry(turn + 9800, 'tool_server', 'memory.retrieve', 'info', { ...stamp, duration_ms: 2, fields: { key: 'date', next_page: true, rows: 12 } }))
  list.push(entry(turn + 12000, 'provider', 'run_ended', 'info', { ...stamp, outcome: null, duration_ms: 11980, fields: { subtype: 'success', turns: 4, denials: 2 } }))
  list.push(entry(turn + 12010, 'chat_turn', 'memory.record_message', 'info', { ...stamp, duration_ms: 2, fields: { sender: 'agent', created: true } }))
  list.push(entry(turn + 12020, 'chat_turn', 'ended', 'info', { ...stamp, duration_ms: 12020 }))
  list.push(entry(turn + 12030, 'api_server', 'request', 'info', { ...stamp, outcome: 'ok', duration_ms: 12030, fields: { method: 'POST', route: '/api/messages', status: 200, kind: 'reply' } }))
  // An entry of a part and a name the App does not know.
  list.push(entry(turn + 13000, HOSTILE.component, HOSTILE.name, 'warning', { outcome: null, fields: { count: 2 } }))

  return list.sort((a, b) => a.at - b.at)
}
