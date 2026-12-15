import { describe, expect, it } from 'vitest'
import { buildEntries } from '../../src/lib/conversation'
import { describe as describeRequest, encodedHost, otherFields, splitUrl, writtenParts } from '../../src/lib/requests'
import type { Note, Pending } from '../../src/lib/store'
import { request } from './fake'

describe('a request in plain words', () => {
  it('has a headline from the tool', () => {
    const asks = (tool: string, input: unknown = {}) =>
      describeRequest({ ...request('r1'), tool, input })
        .asks.map((piece) => ('text' in piece ? piece.text : `<${piece.subject}>`))
        .join('')
    expect(asks('Bash')).toBe('run a shell command')
    expect(asks('Write')).toBe('write a file')
    expect(asks('Edit')).toBe('edit a file')
    expect(asks('Read')).toBe('read a file')
    expect(asks('WebFetch')).toBe('fetch a page')
    expect(asks('WebSearch')).toBe('search the web')
    expect(asks('mcp__calendar__list_events')).toBe('use the tool <list_events> of the server <calendar>')
    expect(asks('Teleport')).toBe('use the tool <Teleport>')
  })

  it('shows every field it does not show in its own place', () => {
    const shell = { ...request('r1'), input: { command: 'ls', dangerouslyDisableSandbox: true } }
    expect(otherFields(shell)).toEqual([['dangerouslyDisableSandbox', 'true']])
  })

  it('cuts a URL so that its host stands out, as a browser reads it', () => {
    expect(writtenParts('https://example.com:8443/a?b#c')).toEqual({
      start: 'https://',
      userinfo: '',
      host: 'example.com',
      port: ':8443',
      rest: '/a?b#c',
    })
    expect(splitUrl('https://bank.example@evil.test/login')?.host).toBe('evil.test')
    expect(splitUrl('https://bank.example@evil.test/login')?.written?.userinfo).toBe('bank.example@')
    expect(splitUrl('http://evil.test\\@good.example/')?.host).toBe('evil.test')
    expect(splitUrl('http://[::1]:8080/')?.host).toBe('[::1]')
    expect(encodedHost('xn--80ak6aa92e.com')).toBe(true)
  })

  it('reads the host as a browser does, and says when that is not the host as written', () => {
    expect(splitUrl('https://Fares.Example.com/x')).toMatchObject({ host: 'fares.example.com', differs: false, ip: false })
    expect(splitUrl('https://%65vil.example/')).toMatchObject({ host: 'evil.example', differs: true })
    expect(splitUrl('https:evil.example/path')).toMatchObject({ host: 'evil.example', written: null, differs: true })
    expect(splitUrl('https://ex\u0430mple.com/')).toMatchObject({ host: 'xn--exmple-4nf.com', differs: true })
    expect(splitUrl('http://2130706433:8000/')).toMatchObject({ host: '127.0.0.1', ip: true, loopback: true, differs: true })
    expect(splitUrl('http://93.184.215.14/')).toMatchObject({ ip: true, loopback: false, differs: false })
    expect(splitUrl('http://[::1]/')).toMatchObject({ ip: true, loopback: true })
    expect(splitUrl('not an address')).toBeNull()
    expect(splitUrl('mailto:someone@example.com')).toBeNull()
    expect(encodedHost('example.com')).toBe(false)
  })
})

function pending(id: string, status: Pending['status'], reply = ''): Pending {
  return { key: `k${id}`, id, text: `text ${id}`, status, reply, failure: status === 'failed' ? { sentence: 'Failed.', action: 'send_again' } : null, afterWrapUp: false, waits: 0 }
}

describe('the conversation as it is drawn', () => {
  it('puts a failure on the server’s copy of the message, and a line after its message', () => {
    const note: Note = { key: 'n1', after: 'a', code: 'you_denied', lead: 'Denied', doing: [], thing: null, saved: [], request: 'r1', refused: false }
    const entries = buildEntries(
      [
        { id: 'a', sender: 'user', text: 'text a', time: '' },
        { id: 'b', sender: 'user', text: 'text b', time: '' },
        { id: null, sender: 'agent', text: 'reply b', time: '' },
      ],
      [pending('a', 'failed'), pending('c', 'streaming', 'so far')],
      [note],
    )
    expect(entries.map((entry) => entry.type)).toEqual(['user', 'note', 'user', 'agent', 'user', 'agent'])
    expect(entries[0]).toMatchObject({ text: 'text a', failure: { action: 'send_again' } })
    expect(entries[2]).toMatchObject({ text: 'text b', failure: null })
    expect(entries[5]).toMatchObject({ text: 'so far', streaming: true })
  })
})
