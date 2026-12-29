// The Connections group's data:
// - shapeConnections() and shapeSeen() shape the untrusted JSON of
//   GET /api/connections and GET /api/mcp-servers: the user's own servers,
//   the account's connectors and the servers found in Claude Code;
// - splitArguments() and readEnvironment() parse the form's arguments and
//   environment variables;
// - nameProblem(), commandSpaces() and urlProblem() check the form as the
//   server does, so the form can say what is wrong before it sends. The
//   server checks everything again;
// - connectorName() and stateWord() write an account connector's name and
//   a state the App has no words for, as the group draws them.

// What the server reports about a server besides its name and kind: for a
// local program, the command's last path component and the argument count;
// for a URL, its scheme and host. Never an argument, path, port, header or
// value, since any of them can hold a key.
export interface Summary {
  command: string | null
  arguments: number | null
  scheme: string | null
  host: string | null
}

// A user-added server, with the names of a program's environment
// variables, and why no run of the agent has it, by the server's word, or null
// for one that a run has.
export interface OwnServer extends Summary {
  name: string
  kind: 'program' | 'url' | null
  env: string[]
  leftOut: string | null
}

// A server found in Claude Code's own configuration, which can be copied.
export interface FoundServer extends Summary {
  name: string
  kind: 'program' | 'url'
}

export interface ConnectionsState {
  servers: OwnServer[]
  // `on`: whether the account's connectors are on. `chosen`: the user's
  // own choice, or null if none. `deployment`: the deployment's default.
  connectors: { on: boolean; chosen: boolean | null; deployment: boolean }
  // Null when no Claude Code configuration is named, or it cannot be read.
  found: FoundServer[] | null
}

// A server reported by the agent's latest run as it started.
export interface SeenServer {
  name: string
  status: string | null
  from: 'tool_server' | 'module' | 'server_list' | 'account' | 'other'
  // Tool names as the server gives them, or null when the run reported
  // none.
  tools: string[] | null
}

export interface Seen {
  servers: SeenServer[]
  seenAt: string | null
  // Whether that run had the account's connectors on, or null when not
  // known.
  connectors: boolean | null
}

const object = (value: unknown): Record<string, unknown> | null =>
  value !== null && typeof value === 'object' && !Array.isArray(value) ? (value as Record<string, unknown>) : null
const text = (value: unknown): string | null => (typeof value === 'string' ? value : null)
const texts = (value: unknown): string[] => (Array.isArray(value) ? value.filter((each): each is string => typeof each === 'string') : [])
const flag = (value: unknown): boolean | null => (typeof value === 'boolean' ? value : null)
const kindOf = (value: unknown): 'program' | 'url' | null => (value === 'program' || value === 'url' ? value : null)
const count = (value: unknown): number | null => (typeof value === 'number' && Number.isInteger(value) && value >= 0 ? value : null)
const summary = (server: Record<string, unknown>): Summary => ({
  command: text(server.command),
  arguments: count(server.arguments),
  scheme: text(server.scheme),
  host: text(server.host),
})

export function shapeConnections(raw: unknown): ConnectionsState | null {
  const given = object(raw)
  const switched = object(given?.connectors)
  if (!given || !switched || !Array.isArray(given.servers)) return null
  const servers: OwnServer[] = []
  for (const each of given.servers) {
    const server = object(each)
    const name = text(server?.name)
    if (!server || name === null) continue
    servers.push({ name, kind: kindOf(server.kind), ...summary(server), env: texts(server.env), leftOut: text(server.left_out) })
  }
  let found: FoundServer[] | null = null
  if (Array.isArray(given.found)) {
    found = []
    for (const each of given.found) {
      const server = object(each)
      const name = text(server?.name)
      const kind = kindOf(server?.kind)
      if (server && name !== null && kind !== null) found.push({ name, kind, ...summary(server) })
    }
  }
  const deployment = flag(switched.deployment) ?? true
  return {
    servers,
    connectors: { on: flag(switched.on) ?? deployment, chosen: flag(switched.chosen), deployment },
    found,
  }
}

const FROM = new Set(['tool_server', 'module', 'server_list', 'account', 'other'])

export function shapeSeen(raw: unknown): Seen | null {
  const given = object(raw)
  if (!given || !Array.isArray(given.servers)) return null
  const servers: SeenServer[] = []
  for (const each of given.servers) {
    const server = object(each)
    const name = text(server?.name)
    const from = text(server?.from)
    if (!server || name === null) continue
    servers.push({
      name,
      status: text(server.status),
      from: from !== null && FROM.has(from) ? (from as SeenServer['from']) : 'other',
      tools: Array.isArray(server.tools) ? texts(server.tools) : null,
    })
  }
  return { servers, seenAt: text(given.seen_at), connectors: flag(given.connectors) }
}

// Splits one line of arguments as a shell splits words: at whitespace,
// except inside single or double quotes or after a backslash. Nothing is
// expanded. Returns null when a quote is left open.
export function splitArguments(line: string): string[] | null {
  const words: string[] = []
  let word = ''
  let started = false
  let quote: '"' | "'" | null = null
  for (let at = 0; at < line.length; at += 1) {
    const char = line[at]
    if (quote) {
      if (char === quote) quote = null
      else if (char === '\\' && quote === '"' && (line[at + 1] === '"' || line[at + 1] === '\\')) word += line[++at]
      else word += char
    } else if (char === '"' || char === "'") {
      quote = char
      started = true
    } else if (char === '\\' && at + 1 < line.length) {
      word += line[++at]
      started = true
    } else if (/\s/.test(char)) {
      if (started) words.push(word)
      word = ''
      started = false
    } else {
      word += char
      started = true
    }
  }
  if (quote) return null
  if (started) words.push(word)
  return words
}

// A valid environment variable name.
const VARIABLE = /^[A-Za-z_][A-Za-z0-9_]*$/

// Parses environment variables, one NAME=value per line. The value is
// everything after the first "="; name and value are trimmed, so
// "KEY = abc" gives "abc". Empty lines are skipped. A malformed line, or a
// name given twice, returns only that line's number, so its value is never
// echoed back.
export function readEnvironment(lines: string): { env: Record<string, string> } | { line: number } {
  const env: Record<string, string> = {}
  const all = lines.split(/\r?\n/)
  for (let index = 0; index < all.length; index += 1) {
    const line = all[index]
    if (!line.trim()) continue
    const at = line.indexOf('=')
    const name = at > 0 ? line.slice(0, at).trim() : ''
    if (!VARIABLE.test(name) || Object.hasOwn(env, name)) return { line: index + 1 }
    env[name] = line.slice(at + 1).trim()
  }
  return { env }
}

// A server's name as Claude Code writes it in tool names: every character
// other than letters, digits, "_" and "-" becomes "_".
export const toolNameOf = (name: string): string => name.replace(/[^A-Za-z0-9_-]/g, '_')

// Why a name cannot be used for a new server, as the refusal code the
// server would return, or null. Checked in order:
// - name_missing: the name is empty;
// - name_connector, name_tool_server, name_underscores: checked on the
//   name as Claude Code writes it in tool names (toolNameOf), trimmed and
//   case-insensitive. It must not begin with "claude_ai" as a connector's
//   does, be "theophilus", or contain "__";
// - name_form: 1 to 64 letters, digits, hyphens or underscores;
// - name_taken: another server has it, trimmed and case-insensitive.
export type NameProblem = 'name_missing' | 'name_connector' | 'name_tool_server' | 'name_underscores' | 'name_form' | 'name_taken'
export function nameProblem(name: string, taken: readonly string[]): NameProblem | null {
  const trimmed = name.trim().toLowerCase()
  if (!trimmed) return 'name_missing'
  const folded = toolNameOf(name.trim()).toLowerCase()
  if (folded.startsWith('claude_ai')) return 'name_connector'
  if (folded === 'theophilus') return 'name_tool_server'
  if (folded.includes('__')) return 'name_underscores'
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(name)) return 'name_form'
  if (taken.some((each) => each.trim().toLowerCase() === trimmed)) return 'name_taken'
  return null
}

// Whether a command seems to hold more than the program: it contains
// whitespace and is not an absolute path, which may contain spaces. Claude
// Code runs the command as given, without splitting it.
export function commandSpaces(command: string): boolean {
  const trimmed = command.trim()
  return /\s/.test(trimmed) && !trimmed.startsWith('/')
}

// Whether the form refuses a URL. It takes https:// or http://, a host,
// and no whitespace.
export function urlProblem(url: string): boolean {
  if (!/^https?:\/\/[^\s/?#]/i.test(url) || /\s/.test(url)) return true
  try {
    return !new URL(url).hostname
  } catch {
    return true
  }
}

// What Claude Code writes before each of the account's connectors' names.
const CONNECTOR_LEAD = 'claude.ai '

// An account connector's name as its group draws it, under a heading that
// says whose they are: without Claude Code's leading "claude.ai ", so
// "claude.ai Gmail" is "Gmail". A name with nothing after it is drawn
// whole. Only the drawing changes: the name itself is kept for every other
// use.
export function connectorName(name: string): string {
  const drawn = name.startsWith(CONNECTOR_LEAD) ? name.slice(CONNECTOR_LEAD.length) : name
  return drawn.trim() ? drawn : name
}

// A state of Claude Code's that the App has no words for, as it is drawn
// beside the App's own: with its first letter in capitals, so "restarting"
// is "Restarting".
export function stateWord(state: string): string {
  return `${state.charAt(0).toUpperCase()}${state.slice(1)}`
}
