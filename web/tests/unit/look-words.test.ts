// @ts-nocheck: the look tool is plain JavaScript run by Node, with no types.
// @vitest-environment node
//
// The look tool's words, from records made by hand: what a user can read
// and use, compared with no element paired, so that a page rebuilt in other
// elements and classes compares as equal while it keeps every word and
// control.

import { afterAll, describe, expect, it } from 'vitest'
import { PROPERTIES, captureOf, el, look, lookOf, page, removeFolders, styled, text, wordsOf } from './look-helpers'

afterAll(removeFolders)

const STATE = 'settings.phone.light'
const one = (record, state = STATE) => ({ states: { [state]: record } })
const p = (words) => el('p', {}, [text(words)])
const controlsIn = (result) => result.differences.filter((line) => line.startsWith('  control'))

describe('the words', () => {
  it('finds nothing between two pages with the same words in other elements', async () => {
    const before = page(el('div', { class: 'old' }, [text('\n    '), p('Settings'), el('span', {}, [text('  Your   name ')])]))
    const after = page(el('section', { class: 'flex gap-2' }, [el('h1', {}, [text('Settings')]), el('label', {}, [text('Your name')])]))
    const result = await wordsOf(one(before), one(after))
    expect(result.code).toBe(0)
    expect(result.lines).toEqual([`${STATE}: 0 differences`, 'total: 0 differences'])
  })

  it('tells a word gone and a word come', async () => {
    const result = await wordsOf(one(page(p('Save'))), one(page(p('Keep'))))
    expect(result.code).toBe(1)
    expect(result.differences).toEqual(['  word     "Save"  1 → 0', '  word     "Keep"  0 → 1'])
    expect(result.lines).toContain(`${STATE}: 2 differences`)
  })

  it('counts a word used twice before and once after as one difference', async () => {
    const result = await wordsOf(one(page(p('Hello'), p('Hello'))), one(page(p('Hello'))))
    expect(result.differences).toEqual(['  word     "Hello"  2 → 1'])
    expect(result.lines.at(-1)).toBe('total: 1 difference')
  })

  it('leaves out a word hidden by display: none in a parent', async () => {
    const hidden = styled(el('div', {}, [el('p', {}, [text('Secret')])]), { display: 'none' })
    expect((await wordsOf(one(page(hidden, p('Shown'))), one(page(p('Shown'))))).code).toBe(0)
    const shown = await wordsOf(one(page(hidden)), one(page(p('Secret'))))
    expect(shown.differences).toEqual(['  word     "Secret"  0 → 1'])
  })

  it('leaves out a word in an element that is not visible, and keeps one in a visible element inside it', async () => {
    const hidden = styled(el('div', {}, [text('Ghost'), el('span', {}, [text('Seen')])]), { visibility: 'hidden' })
    const result = await wordsOf(one(page(hidden)), one(page()))
    expect(result.differences).toEqual(['  word     "Seen"  1 → 0'])
  })

  it('leaves out the words in head, script, style and template', async () => {
    const head = el('head', {}, [el('title', {}, [text('Theophilus')])])
    const body = el('body', {}, [el('script', {}, [text('start()')]), el('style', {}, [text('p { color: red }')]), el('template', {}, [p('Later')])])
    const result = await wordsOf(one({ properties: PROPERTIES, document: el('html', {}, [head, body]) }), one(page()))
    expect(result.code).toBe(0)
  })
})

describe('the controls', () => {
  it('names a control by the first of its six sources that is not empty', async () => {
    const controls = page(
      el('button', { 'aria-label': 'Close', title: 'Shut' }, [text('×')]),
      el('button', { title: 'Send it' }, [styled(el('span', {}, [text('Hidden')]), { display: 'none' }), el('span', {}, [text(' Send ')])]),
      el('input', { placeholder: 'Search', title: 'Find' }),
      el('input', { type: 'image', alt: 'Go', title: 'Go there' }),
      el('a', { href: '/home', title: 'Home' }),
      el('input', { type: 'submit', value: 'Save' }),
      el('textarea', { 'aria-label': ' ' }, [], { value: 'Draft' }),
      el('button'),
    )
    expect(controlsIn(await wordsOf(one(controls), one(page())))).toEqual([
      '  control  button "Close"  1 → 0',
      '  control  button "Send"  1 → 0',
      '  control  input type=text "Search"  1 → 0',
      '  control  input type=image "Go"  1 → 0',
      '  control  a "Home"  1 → 0',
      '  control  input type=submit "Save"  1 → 0',
      '  control  textarea "Draft"  1 → 0',
      '  control  button ""  1 → 0',
    ])
  })

  it('tells a control by its role, or else its tag, with an input type', async () => {
    const controls = page(
      el('div', { role: 'tab' }, [text('Session')]),
      el('button', { role: 'switch', 'aria-label': 'Dark' }),
      el('input', { type: 'CHECKBOX', 'aria-label': 'Always allow' }),
      el('select', { 'aria-label': 'Model' }, [el('option', {}, [text('Opus')])]),
      el('summary', {}, [text('More')]),
      el('li', { role: 'menuitem' }, [text('Copy')]),
    )
    expect(controlsIn(await wordsOf(one(controls), one(page())))).toEqual([
      '  control  tab "Session"  1 → 0',
      '  control  switch "Dark"  1 → 0',
      '  control  input type=checkbox "Always allow"  1 → 0',
      '  control  select "Model"  1 → 0',
      '  control  summary "More"  1 → 0',
      '  control  menuitem "Copy"  1 → 0',
    ])
  })

  it('leaves out what is not a control, and a control not drawn', async () => {
    const before = page(
      el('a', {}, [text('Plain')]),
      el('input', { type: 'hidden', value: 'x' }),
      el('div', { role: 'presentation' }, [text('Look')]),
      styled(el('button', {}, [text('Gone')]), { display: 'none' }),
      styled(el('button', {}, [text('Ghost')]), { visibility: 'hidden' }),
    )
    expect(controlsIn(await wordsOf(one(before), one(page())))).toEqual([])
  })

  it('tells a control gone where its words stay', async () => {
    const result = await wordsOf(one(page(el('button', {}, [text('Send')]))), one(page(el('span', {}, [text('Send')]))))
    expect(result.differences).toEqual(['  control  button "Send"  1 → 0'])
  })
})

describe('the states words reads', () => {
  it('tells a state on one side only in one line, as one difference', async () => {
    const result = await wordsOf({ states: { [STATE]: page(p('a')), 'settings.phone.dark': page(p('a')) } }, one(page(p('a'))))
    expect(result.code).toBe(1)
    expect(result.lines).toEqual(['settings.phone.dark: 1 difference', '  state    captured → absent', `${STATE}: 0 differences`, 'total: 1 difference'])
  })

  it('keeps the states --only matches', async () => {
    const before = { states: { [STATE]: page(p('a')), 'log.phone.light': page(p('b')) } }
    const after = { states: { [STATE]: page(p('a')), 'log.phone.light': page(p('c')) } }
    const result = await wordsOf(before, after, /^settings\./)
    expect(result.code).toBe(0)
    expect(result.lines).toEqual([`${STATE}: 0 differences`, 'total: 0 differences'])
  })

  it('ends 0, 1 and 2 on the command line, refusing a capture that is not finished', async () => {
    const same = await captureOf(one(page(p('a'))))
    const other = await captureOf(one(page(p('b'))))
    const unfinished = await captureOf({ ...one(page(p('a'))), look: lookOf([STATE], { finished: false }) })
    expect(look('words', same, same).code).toBe(0)
    expect(look('words', same, other).code).toBe(1)
    expect(look('words', same, other, '--only', 'nothing').code).toBe(0)
    const refused = look('words', same, unfinished)
    expect(refused.code).toBe(2)
    expect(refused.stderr).toContain(`${unfinished}: look.json does not mark it finished`)
  })
})
