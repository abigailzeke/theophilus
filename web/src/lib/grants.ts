// Describes a grant in words, both for what "Always allow" would save and
// for a saved grant in Settings. The words come from the grant alone (its
// tool and subject), never from the request.

import type { Grant } from './api'
import { browserHost } from './hosts'

// Pieces of text. A subject is shown with its characters made visible.
export type Words = Array<{ text: string } | { subject: string }>

// Words that may also hold a Theophilus mark, as in a logged command. A
// mark holds the App's words for what was hidden, never the agent's text.
export type Said = Array<Words[number] | { mark: string }>

// Splits an external MCP tool's full name, mcp__<server>__<tool>. Returns
// null for any other name.
export function mcpParts(name: string): { server: string; tool: string } | null {
  if (!name.startsWith('mcp__')) return null
  const rest = name.slice(5)
  const split = rest.indexOf('__')
  if (split <= 0 || split + 2 >= rest.length) return null
  return { server: rest.slice(0, split), tool: rest.slice(split + 2) }
}

export function grantWords(grant: Grant): Words {
  const subject = (field: 'family' | 'path' | 'host'): string | null =>
    typeof grant[field] === 'string' ? (grant[field] as string) : null
  const family = subject('family')
  const path = subject('path')
  const host = subject('host')
  if (grant.tool === 'Bash' && family !== null) {
    return [{ text: 'every command that runs ' }, { subject: family }, { text: ', with any arguments' }]
  }
  if (grant.tool === 'Write' && path !== null) return [{ text: 'writing to the file ' }, { subject: path }]
  if (grant.tool === 'Edit' && path !== null) return [{ text: 'editing the file ' }, { subject: path }]
  if (grant.tool === 'Read' && path !== null) return [{ text: 'reading the file ' }, { subject: path }]
  if (grant.tool === 'WebFetch' && host !== null) {
    // When a browser reads the host differently from how it is written,
    // show both.
    const read = browserHost(host)
    if (read === null) return [{ text: 'fetching any page from ' }, { subject: host }, { text: ', which a browser cannot read as a host' }]
    if (read !== host.toLowerCase()) {
      return [{ text: 'fetching any page from ' }, { subject: host }, { text: ', which a browser reads as ' }, { subject: read }]
    }
    return [{ text: 'fetching any page from ' }, { subject: host }]
  }
  if (grant.tool === 'WebSearch' && family === null && path === null && host === null) {
    return [{ text: 'searching the web, for any query' }]
  }
  const mcp = mcpParts(grant.tool)
  if (mcp && family === null && path === null && host === null) {
    return [
      { text: 'using the tool ' },
      { subject: mcp.tool },
      { text: ' of the server ' },
      { subject: mcp.server },
      { text: ', with any input' },
    ]
  }
  // A grant of an unknown shape: its tool and every field.
  const words: Words = [{ text: 'using the tool ' }, { subject: String(grant.tool) }]
  for (const [field, value] of Object.entries(grant)) {
    if (field === 'id' || field === 'tool') continue
    words.push({ text: `, with ${field} ` }, { subject: typeof value === 'string' ? value : JSON.stringify(value) })
  }
  return words
}

// Several grants' words as one list: "A; B; and C".
export function joined(each: Words[]): Words {
  const words: Words = []
  each.forEach((one, index) => {
    if (index > 0) words.push({ text: index === each.length - 1 ? '; and ' : '; ' })
    words.push(...one)
  })
  return words
}

// Words as plain text. A mark is written in single angle quotes (‹ ›),
// which no ASCII text can be mistaken for.
export function plain(words: Said): string {
  return words.map((piece) => ('text' in piece ? piece.text : 'subject' in piece ? piece.subject : `‹${piece.mark}›`)).join('')
}
