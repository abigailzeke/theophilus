// Every string of a log entry is hostile text: a row draws each, closed
// and opened, by VisibleText alone, as text, with every hidden character
// and every character outside ASCII marked, and never as HTML, a link or a
// style.

import { createApp, h, nextTick } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import LogEntryRow from '../../src/components/LogEntryRow.vue'
import type { LogEntry } from '../../src/lib/log'
import { settle } from './kit-mount'

// Markup, a link, a right-to-left override, a zero-width joiner, a line
// feed, an escape and a Cyrillic letter, in one string.
const EVIL = '<img src=x onerror=alert(1)><a href="javascript:alert(1)">go</a>\u202egnp.sh\u200d\n\u001b[2Jex\u0430mple'
const MARKUP = '<img src=x onerror=alert(1)><a href="javascript:alert(1)">go</a>'
const HIDDEN = /[\u202e\u200d\u001b]/

function mount(entry: LogEntry) {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp({ render: () => h('ol', [h(LogEntryRow, { entry })]) })
  app.mount(root)
  return { root, app }
}

afterEach(() => {
  document.body.innerHTML = ''
})

// The App's own elements and attributes, which any element of a row may
// carry.
const ALLOWED_TAGS = new Set(['DIV', 'OL', 'LI', 'BUTTON', 'SPAN', 'CODE', 'TIME', 'BR', 'DL', 'DT', 'DD'])
const ALLOWED_ATTRIBUTES = new Set(['class', 'data-testid', 'title', 'type', 'aria-expanded', 'datetime'])
// What the kit draws besides, each only where it draws it: its chevron, an
// svg with its path, the head's own child and hidden from a screen reader; its parts' names and
// states on the row, its head and its badge; the head's tie to what it
// opens; and an opened row's fields, with their id and their style.
const CHEVRON = '[data-testid=entry-head] > svg[data-slot=collapsible-chevron][aria-hidden=true]'
const KIT: Array<[string, string[]]> = [
  [CHEVRON, ['data-slot', 'aria-hidden', 'xmlns', 'width', 'height', 'viewBox', 'fill', 'stroke', 'stroke-width', 'stroke-linecap', 'stroke-linejoin']],
  [`${CHEVRON} > path`, ['d']],
  ['[data-testid=log-entry-row]', ['data-slot', 'data-state']],
  ['[data-testid=entry-head]', ['data-slot', 'data-state', 'aria-controls']],
  ['[data-testid=entry-level][data-slot=badge]', ['data-slot', 'data-variant']],
  ['[data-testid=entry-fields]', ['data-slot', 'data-state', 'id', 'style']],
]
const kitDraws = (element: Element) => element.matches(CHEVRON) || element.matches(`${CHEVRON} > path`)
const kitAllows = (element: Element) => KIT.filter(([where]) => element.matches(where)).flatMap(([, names]) => names)
// The one style the row carries: the size the kit's collapsible measures
// of what it opened, as two properties of its own.
const MEASURED = /^(\s*--reka-collapsible-content-(height|width):\s*[\d.]+px;)+$/

// Whatever the row drew: only the App's own elements and attributes, and
// the kit's where it draws them, with no style but what opened measured; no
// hidden character as itself, the markup as text, and each string's marks.
function drawn(root: HTMLElement) {
  const elements = [...root.querySelectorAll('*')]
  return {
    tags: [...new Set(elements.filter((element) => !ALLOWED_TAGS.has(element.tagName) && !kitDraws(element)).map((element) => element.tagName))],
    attributes: [...new Set(elements.flatMap((element) => element.getAttributeNames().filter((name) => !ALLOWED_ATTRIBUTES.has(name) && !kitAllows(element).includes(name))))],
    styles: elements.filter((element) => element.hasAttribute('style') && !(element.matches('[data-testid=entry-fields]') && MEASURED.test(element.getAttribute('style') ?? ''))).length,
    hidden: HIDDEN.test(root.textContent ?? ''),
    markup: (root.textContent ?? '').split(MARKUP).length - 1,
    overrides: [...root.querySelectorAll('[data-testid=mark-hidden]')].filter((mark) => mark.textContent === 'U+202E').length,
    joiners: [...root.querySelectorAll('[data-testid=mark-hidden]')].filter((mark) => mark.textContent === 'U+200D').length,
    escapes: [...root.querySelectorAll('[data-testid=mark-hidden]')].filter((mark) => mark.textContent === 'U+001B').length,
    cyrillic: [...root.querySelectorAll('[data-testid=foreign-code]')].filter((mark) => mark.textContent === 'U+0430').length,
  }
}

describe('a hostile string in every field of an entry', () => {
  // Every string member, and a field's name and value, all hostile.
  const hostile: LogEntry = {
    id: 9,
    time: EVIL,
    level: EVIL,
    component: EVIL,
    name: EVIL,
    message_id: EVIL,
    session: EVIL,
    task: 4,
    duration_ms: 12,
    outcome: EVIL,
    repeated: 3,
    last_time: EVIL,
    fields: [
      [EVIL, EVIL],
      ['command', EVIL],
      ['path', EVIL],
      ['host', EVIL],
      ['tool', EVIL],
      ['rows', 7],
      ['open', true],
    ],
  }

  it('is drawn as text, with its marks, in the row closed', async () => {
    const { root, app } = mount(hostile)
    await nextTick()
    const seen = drawn(root)
    app.unmount()
    // Closed, the row shows the level, the part and the sentence, which
    // says the entry by its name; its time, which is no time, is said as
    // an unknown time.
    expect(seen).toMatchObject({ tags: [], attributes: [], styles: 0, hidden: false, markup: 3, overrides: 3, joiners: 3, escapes: 3, cyrillic: 3 })
  })

  it('is drawn as text, with its marks, in every field of the row opened', async () => {
    const { root, app } = mount(hostile)
    await nextTick()
    ;(root.querySelector('[data-testid=log-entry-row] button') as HTMLButtonElement).click()
    await settle()
    const fields = root.querySelector('[data-testid=entry-fields]')
    expect(fields).not.toBeNull()
    const values = [...(fields as Element).querySelectorAll('dd')].map((value) => value.textContent)
    const seen = drawn(root)
    app.unmount()
    // Opened, it shows besides: the time as given, the part, the name,
    // the level, the message, the session, the outcome, the last repeat as
    // given, a field's name, and the values of five fields: fourteen more.
    expect(seen).toMatchObject({ tags: [], attributes: [], styles: 0, hidden: false, markup: 17, overrides: 17, joiners: 17, escapes: 17, cyrillic: 17 })
    expect(values).toContain('7')
    expect(values).toContain('true')
  })

  it('in a sentence of a part the App knows, is a subject drawn the same way', async () => {
    const entries: LogEntry[] = [
      { ...hostile, component: 'agent', name: 'tool_called', level: 'info', outcome: null, time: '2026-12-11T14:13:05.123+08:00', last_time: null, repeated: 1, fields: [['tool', 'Bash'], ['command', EVIL]] },
      { ...hostile, component: 'guardrails', name: 'waiting', level: 'info', outcome: null, time: '2026-12-11T14:13:05.123+08:00', last_time: null, repeated: 1, fields: [['tool', 'Write'], ['path', EVIL]] },
      { ...hostile, component: 'agent', name: 'tool_called', level: 'warning', outcome: null, time: '2026-12-11T14:13:05.123+08:00', last_time: null, repeated: 1, fields: [['tool', 'WebFetch'], ['host', EVIL]] },
      { ...hostile, component: 'agent', name: 'tool_called', level: 'error', outcome: null, time: '2026-12-11T14:13:05.123+08:00', last_time: null, repeated: 1, fields: [['tool', `mcp__${EVIL}__x`]] },
    ]
    for (const entry of entries) {
      const { root, app } = mount(entry)
      await nextTick()
      const says = root.querySelector('[data-testid=entry-says]') as HTMLElement
      const seen = drawn(says)
      const subjects = says.querySelectorAll('[data-testid=subject]').length
      const datetime = root.querySelector('time')?.getAttribute('datetime')
      app.unmount()
      expect(seen).toMatchObject({ tags: [], attributes: [], hidden: false, markup: 1, overrides: 1, joiners: 1, escapes: 1, cyrillic: 1 })
      expect(subjects).toBeGreaterThan(0)
      // The time's attribute is the App's own reading of the time, never
      // the entry's string.
      expect(datetime).toBe('2026-12-11T06:13:05.123Z')
    }
  })

  // The row draws an svg and an id of its own, the kit's chevron in its head
  // and an opened row's fields, which drawn() allows there alone: a hostile
  // string dressed as that chevron, an svg with its data-slot, hidden, with
  // an id, a role and a style, in the sentence, the part, a field's name and
  // a field's value, is still only text, and the only drawing is the head's.
  it('carries no svg, id or style of its own through the sentence, the part, a field’s name or a field’s value', async () => {
    const SVG = '<svg id="theo-evil" role="img" data-slot="collapsible-chevron" aria-hidden="true" style="position:fixed;inset:0"><path d="M0 0h9"/></svg>'
    const { root, app } = mount({ ...hostile, time: '2026-12-11T14:13:05.123+08:00', level: 'info', component: SVG, name: SVG, message_id: null, session: null, outcome: null, repeated: 1, last_time: null, fields: [[SVG, SVG]] })
    await nextTick()
    const read = () => ({
      drawings: [...root.querySelectorAll('svg')].filter((svg) => !svg.matches(CHEVRON)).length,
      evil: root.querySelector('#theo-evil') !== null,
      styled: [...root.querySelectorAll('[style]')].filter((element) => !(element.matches('[data-testid=entry-fields]') && MEASURED.test(element.getAttribute('style') ?? ''))).length,
      asText: (root.textContent ?? '').split(SVG).length - 1,
    })
    const closed = read()
    ;(root.querySelector('[data-testid=entry-head]') as HTMLButtonElement).click()
    await settle()
    const opened = read()
    app.unmount()
    // Closed: the part and the sentence, which says the entry by its name.
    // Opened besides: the part, the name, and the field's name and value.
    expect({ closed, opened }).toEqual({
      closed: { drawings: 0, evil: false, styled: 0, asText: 2 },
      opened: { drawings: 0, evil: false, styled: 0, asText: 6 },
    })
  })

  it('says a warning and an error by a word, not by colour alone', async () => {
    for (const [level, word] of [['warning', 'Warning'], ['error', 'Error']]) {
      const { root, app } = mount({ ...hostile, level, component: 'agent', name: 'model_call', time: '2026-12-11T14:13:05.123+08:00', fields: [] })
      await nextTick()
      const shown = root.querySelector('[data-testid=entry-level]')?.textContent
      app.unmount()
      expect(shown).toBe(word)
    }
  })
})
