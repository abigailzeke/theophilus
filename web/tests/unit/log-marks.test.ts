// Theophilus's own marks in the value of any field the log keeps, a
// command, a path and a host among them, told apart from the agent's text:
// each mask is U+E000, a token, U+E001, and is drawn in the App's own words
// and face; either character anywhere else is only a character, drawn as
// its code point.

import { createApp, h, nextTick } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import LogEntryRow from '../../src/components/LogEntryRow.vue'
import { plain } from '../../src/lib/grants'
import { sentenceOf, type LogEntry, type LogValue } from '../../src/lib/log'
import { marksIn } from '../../src/lib/logtext'
import { markedSaid } from '../../src/lib/words'
import { settle } from './kit-mount'

const mask = (token: string) => `${token}`

function entry(fields: Record<string, LogValue>): LogEntry {
  return {
    id: 1,
    time: '2026-12-11T14:13:05.123+08:00',
    level: 'info',
    component: 'agent',
    name: 'tool_called',
    message_id: null,
    session: null,
    task: null,
    duration_ms: null,
    outcome: null,
    repeated: 1,
    last_time: null,
    fields: Object.entries(fields),
  }
}

afterEach(() => {
  document.body.innerHTML = ''
})

describe('a command’s marks, read', () => {
  it('says each token in the App’s own words, and a token it does not know as masked', () => {
    expect(markedSaid(`export TOKEN=${mask('hidden')} && git commit -m "${mask('chars:55')}" ${mask('lines:3')} ${mask('lines:1')} ${mask('more:840')} ${mask('chars:1')}`)).toEqual([
      { subject: 'export TOKEN=' },
      { mark: 'hidden' },
      { subject: ' && git commit -m "' },
      { mark: '55 characters' },
      { subject: '" ' },
      { mark: '3 lines' },
      { subject: ' ' },
      { mark: '1 line' },
      { subject: ' ' },
      { mark: '840 more characters' },
      { subject: ' ' },
      { mark: '1 character' },
    ])
    for (const token of ['sealed', '', 'chars:', 'chars:-1', 'lines:x', 'more:1e3', 'HIDDEN', 'hidden ']) {
      expect(markedSaid(`a ${mask(token)} b`)).toEqual([{ subject: 'a ' }, { mark: 'masked' }, { subject: ' b' }])
    }
  })

  it('reads either character alone, unpaired or in the wrong order as text', () => {
    for (const command of ['ls  -la', 'ls  -la', 'ls hidden -la', 'ls hidden', `ls ${'x'.repeat(65)}`]) {
      expect(marksIn(command)).toEqual([{ text: command }])
    }
    // An opening character inside a pair begins the pair afresh.
    expect(marksIn('a b hidden c')).toEqual([{ text: 'a b ' }, { token: 'hidden' }, { text: ' c' }])
  })

  it('tells a masked command from the same words written by the agent', () => {
    const masked = sentenceOf(entry({ tool: 'Bash', command: `export TOKEN=${mask('hidden')}` }))
    const written = sentenceOf(entry({ tool: 'Bash', command: 'export TOKEN=<hidden>' }))
    expect(masked).toContainEqual({ mark: 'hidden' })
    expect(written).not.toContainEqual({ mark: 'hidden' })
    expect(plain(masked)).not.toBe(plain(written))
  })

  it('reads a mark in the value of any field, a path and a host among them', () => {
    const read = sentenceOf(entry({ tool: 'Read', path: `/Users/${mask('hidden')}/.ssh/id_ed25519` }))
    expect(plain(read)).toBe('Started to read /Users/‹hidden›/.ssh/id_ed25519.')
    expect(read.filter((piece) => !('text' in piece))).toEqual([{ subject: '/Users/' }, { mark: 'hidden' }, { subject: '/.ssh/id_ed25519' }])
    expect(sentenceOf(entry({ tool: 'WebFetch', host: `${mask('hidden')}.example.com` }))).toContainEqual({ mark: 'hidden' })
  })

  it('reads no mark in an entry’s own outcome or name, which are no field', () => {
    const odd = { ...entry({}), component: 'agent', name: `x${mask('hidden')}`, outcome: `E${mask('hidden')}` }
    expect(sentenceOf(odd)).toEqual([{ text: 'Unknown entry: ' }, { subject: odd.name }, { text: '.' }])
    const failed = { ...entry({ sender: 'user' }), component: 'chat_turn', name: 'memory.record_message', outcome: `E${mask('hidden')}` }
    expect(sentenceOf(failed)).not.toContainEqual({ mark: 'hidden' })
  })
})

describe('a command’s marks, drawn', () => {
  it('draws each mark in the App’s face, outside the value’s code, in the row and in its opened field; and a stray character as its code point', async () => {
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp({
      render: () =>
        h('ol', [
          h(LogEntryRow, { entry: entry({ tool: 'Bash', command: `export TOKEN=${mask('hidden')} && echo "<hidden>" ${mask('more:12')}` }) }),
          h(LogEntryRow, { entry: { ...entry({ tool: 'Read', path: `/w/odd${mask('hidden')}` }), id: 2 } }),
        ]),
    })
    app.mount(root)
    await nextTick()
    for (const head of root.querySelectorAll<HTMLButtonElement>('[data-testid=log-entry-row] button')) head.click()
    await settle()
    const [command, path] = [...root.querySelectorAll('[data-testid=log-entry-row]')]
    const words = (box: Element) => [...box.querySelectorAll('[data-testid=theo-mark]')].map((mark) => mark.lastChild?.textContent)
    const says = command.querySelector('[data-testid=entry-says]') as Element
    const field = [...command.querySelectorAll('[data-testid=entry-fields] dt')].find((term) => term.textContent?.trim() === 'command')?.nextElementSibling as Element
    const seen = {
      says: words(says),
      field: words(field),
      inCode: command.querySelectorAll('code [data-testid=theo-mark]').length,
      written: says.textContent?.includes('echo "<hidden>"'),
      pathMarks: path.querySelectorAll('[data-testid=theo-mark]').length,
      pathCodes: [...path.querySelectorAll('[data-testid=mark-hidden]')].map((mark) => mark.textContent),
      raw: /[]/.test(root.textContent ?? ''),
    }
    app.unmount()
    expect(seen).toEqual({
      says: ['hidden', '12 more characters'],
      field: ['hidden', '12 more characters'],
      inCode: 0,
      written: true,
      // A mark in a path too, in the sentence and in the opened field, and
      // the stray character before it as its code point.
      pathMarks: 2,
      pathCodes: ['U+E000', 'U+E000'],
      raw: false,
    })
  })
})
