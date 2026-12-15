import { describe, expect, it } from 'vitest'
import type { Grant } from '../../src/lib/api'
import { grantWords, joined, mcpParts, plain } from '../../src/lib/grants'

// A grant's words as the App shows them in a list: with a capital and a
// full stop.
function grantSentence(grant: Grant): string {
  const text = plain(grantWords(grant))
  return `${text.charAt(0).toUpperCase()}${text.slice(1)}.`
}

describe('a grant said in words', () => {
  it('says a family of shell commands', () => {
    expect(grantSentence({ tool: 'Bash', family: 'git' })).toBe('Every command that runs git, with any arguments.')
    expect(grantSentence({ id: 'f'.repeat(32), tool: 'Bash', family: '/usr/bin/git' })).toBe(
      'Every command that runs /usr/bin/git, with any arguments.',
    )
  })

  it('says a file written, changed or read, at one path', () => {
    expect(grantSentence({ tool: 'Write', path: '/work/plan.md' })).toBe('Writing to the file /work/plan.md.')
    expect(grantSentence({ tool: 'Edit', path: '/work/plan.md' })).toBe('Editing the file /work/plan.md.')
    expect(grantSentence({ tool: 'Read', path: '/etc/hosts' })).toBe('Reading the file /etc/hosts.')
  })

  it('says a host fetched from', () => {
    expect(grantSentence({ tool: 'WebFetch', host: 'example.com' })).toBe('Fetching any page from example.com.')
  })

  it('says the web search', () => {
    expect(grantSentence({ tool: 'WebSearch' })).toBe('Searching the web, for any query.')
  })

  it('says a tool of a named server', () => {
    expect(grantSentence({ tool: 'mcp__calendar__list_events' })).toBe(
      'Using the tool list_events of the server calendar, with any input.',
    )
    expect(mcpParts('mcp__calendar__list_events')).toEqual({ server: 'calendar', tool: 'list_events' })
  })

  it('says a grant of a shape it does not know with every field', () => {
    expect(grantSentence({ tool: 'Fly', destination: 'moon' })).toBe('Using the tool Fly, with destination moon.')
  })

  it('keeps each subject apart, so that its characters are made visible', () => {
    expect(grantWords({ tool: 'Write', path: '/ex\u0430mple' })).toEqual([{ text: 'writing to the file ' }, { subject: '/ex\u0430mple' }])
  })

  it('says beside a host the host a browser reads, when that is not as written', () => {
    expect(grantWords({ tool: 'WebFetch', host: 'ex\u0430mple.com' })).toEqual([
      { text: 'fetching any page from ' },
      { subject: 'ex\u0430mple.com' },
      { text: ', which a browser reads as ' },
      { subject: 'xn--exmple-4nf.com' },
    ])
    expect(grantSentence({ tool: 'WebFetch', host: '0x7f.1' })).toBe('Fetching any page from 0x7f.1, which a browser reads as 127.0.0.1.')
    expect(grantSentence({ tool: 'WebFetch', host: 'a b' })).toBe('Fetching any page from a b, which a browser cannot read as a host.')
  })

  it('says all of them when there are several', () => {
    const git = grantWords({ tool: 'Bash', family: 'git' })
    const npm = grantWords({ tool: 'Bash', family: 'npm' })
    const host = grantWords({ tool: 'WebFetch', host: 'example.com' })
    expect(plain(joined([git]))).toBe('every command that runs git, with any arguments')
    expect(plain(joined([git, npm, host]))).toBe(
      'every command that runs git, with any arguments; every command that runs npm, with any arguments; and fetching any page from example.com',
    )
  })
})
