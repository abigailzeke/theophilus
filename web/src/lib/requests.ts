// Describes a permission request in plain words: what the agent asks to
// do, from the tool, and what it acts on, from the input as received.

import type { PermissionRequest } from './api'
import { mcpParts, type Words } from './grants'

// How long, in milliseconds, a request's answer buttons stay inert after
// the shown request changes (one appears, or replaces another), so a press
// meant for what was there before answers nothing.
export const INERT_MS = 700

// Element IDs. The headline labels the dialog (aria-labelledby), and the
// thing the request acts on describes it (aria-describedby).
export const HEADLINE_ID = 'request-headline'
export const THING_ID = 'request-thing'

export type RequestKind = 'shell' | 'write' | 'edit' | 'read' | 'fetch' | 'search' | 'mcp' | 'unknown'

export interface Described {
  kind: RequestKind
  // What the agent asks to do, after "asks to": "run a shell command".
  asks: Words
  // The same as a gerund phrase, for the note left once the request is
  // settled: "running a shell command".
  doing: Words
  // What the request acts on, as one string: the command, path, URL or
  // query, or null for a tool with no such field.
  thing: string | null
}

export function inputOf(request: PermissionRequest): Record<string, unknown> {
  const input = request.input
  return input !== null && typeof input === 'object' && !Array.isArray(input) ? (input as Record<string, unknown>) : {}
}

export function text(input: Record<string, unknown>, field: string): string | null {
  return typeof input[field] === 'string' ? (input[field] as string) : null
}

export function describe(request: PermissionRequest): Described {
  const input = inputOf(request)
  switch (request.tool) {
    case 'Bash':
      return { kind: 'shell', asks: [{ text: 'run a shell command' }], doing: [{ text: 'running a shell command' }], thing: text(input, 'command') }
    case 'Write':
      return { kind: 'write', asks: [{ text: 'write a file' }], doing: [{ text: 'writing a file' }], thing: text(input, 'file_path') }
    case 'Edit':
      return { kind: 'edit', asks: [{ text: 'edit a file' }], doing: [{ text: 'editing a file' }], thing: text(input, 'file_path') }
    case 'Read':
      return { kind: 'read', asks: [{ text: 'read a file' }], doing: [{ text: 'reading a file' }], thing: text(input, 'file_path') }
    case 'WebFetch':
      return { kind: 'fetch', asks: [{ text: 'fetch a page' }], doing: [{ text: 'fetching a page' }], thing: text(input, 'url') }
    case 'WebSearch':
      return { kind: 'search', asks: [{ text: 'search the web' }], doing: [{ text: 'searching the web' }], thing: text(input, 'query') }
  }
  const mcp = mcpParts(request.tool)
  if (mcp) {
    return {
      kind: 'mcp',
      asks: [{ text: 'use the tool ' }, { subject: mcp.tool }, { text: ' of the server ' }, { subject: mcp.server }],
      doing: [{ text: 'using the tool ' }, { subject: mcp.tool }, { text: ' of the server ' }, { subject: mcp.server }],
      thing: null,
    }
  }
  return {
    kind: 'unknown',
    asks: [{ text: 'use the tool ' }, { subject: request.tool }],
    doing: [{ text: 'using the tool ' }, { subject: request.tool }],
    thing: null,
  }
}

// Per tool, the input fields that have their own place in the request
// view. Any other field is shown under "Other fields", so nothing in a
// request is hidden.
export const SHOWN_FIELDS: Record<string, readonly string[]> = {
  Bash: ['command', 'description', 'run_in_background', 'timeout'],
  Write: ['file_path', 'content'],
  Edit: ['file_path', 'old_string', 'new_string', 'replace_all'],
  Read: ['file_path', 'offset', 'limit', 'pages'],
  WebFetch: ['url', 'prompt'],
  WebSearch: ['query', 'allowed_domains', 'blocked_domains'],
}

export function otherFields(request: PermissionRequest): Array<[string, string]> {
  const shown = SHOWN_FIELDS[request.tool]
  if (!shown) return []
  return Object.entries(inputOf(request))
    .filter(([field]) => !shown.includes(field))
    .map(([field, value]) => [field, typeof value === 'string' ? value : JSON.stringify(value)])
}

// A URL as written, split so its host can stand out. The authority ends
// at the first /, ?, # or backslash; the userinfo, if any, ends at its
// last @. writtenParts() returns null when there is no authority.
export interface WrittenParts {
  start: string
  userinfo: string
  host: string
  port: string
  rest: string
}

export function writtenParts(url: string): WrittenParts | null {
  const found = /^([A-Za-z][A-Za-z0-9+.-]*:\/\/)([^/?#\\]*)([\s\S]*)$/.exec(url)
  if (!found) return null
  const [, start, authority, rest] = found
  const at = authority.lastIndexOf('@')
  const userinfo = at >= 0 ? authority.slice(0, at + 1) : ''
  const hostPort = authority.slice(at + 1)
  let host = hostPort
  let port = ''
  if (hostPort.startsWith('[')) {
    const close = hostPort.indexOf(']')
    if (close >= 0) {
      host = hostPort.slice(0, close + 1)
      port = hostPort.slice(close + 1)
    }
  } else {
    const colon = hostPort.lastIndexOf(':')
    if (colon >= 0) {
      host = hostPort.slice(0, colon)
      port = hostPort.slice(colon)
    }
  }
  return { start, userinfo, host, port, rest }
}

// A URL's host as the browser's URL parser reads it, which is the host the
// page would come from:
// - differs: it is not the host as written, ignoring case;
// - ip: it is an IP address;
// - loopback: that address is this machine's own.
// splitUrl() returns null when URL cannot parse it with a host.
export interface UrlParts {
  host: string
  written: WrittenParts | null
  differs: boolean
  ip: boolean
  loopback: boolean
}

export function splitUrl(url: string): UrlParts | null {
  let host: string
  try {
    host = new URL(url).hostname
  } catch {
    return null
  }
  if (!host) return null
  const written = writtenParts(url)
  const ipv4 = /^\d{1,3}(\.\d{1,3}){3}$/.test(host)
  const ipv6 = host.startsWith('[')
  return {
    host,
    written,
    differs: written === null || written.host.toLowerCase() !== host,
    ip: ipv4 || ipv6,
    loopback: (ipv4 && host.startsWith('127.')) || host === '[::1]',
  }
}

// Whether a host has a Punycode label (xn--), which can encode letters of
// any script.
export function encodedHost(host: string): boolean {
  return host.split('.').some((label) => label.toLowerCase().startsWith('xn--'))
}

// A file write's content as the request first shows it: the first
// PREVIEW_LINES lines, and the total line count for "Show all". A trailing
// line feed does not start a line of its own, as an editor counts lines.
export const PREVIEW_LINES = 4

export interface Preview {
  first: string
  lines: number
}

export function preview(text: string): Preview {
  const lines = text.replace(/\n$/, '').split('\n')
  return { first: lines.slice(0, PREVIEW_LINES).join('\n'), lines: lines.length }
}
