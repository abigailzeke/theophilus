// @ts-nocheck: the look tool is plain JavaScript run by Node, with no types.
// @vitest-environment node
//
// The look tool after its two mends, attacked again with records made by
// hand: the two passes of the pairing, a path that fits before or after, a
// capture that set out to record nothing, and what `words` miscounts or
// cannot see. Where a record holds what Chrome records, that was checked
// in headless Chrome 159 with look-record.mjs's snapshot().

import { describe, expect, it, afterAll } from 'vitest'
import { heldDate } from '../../e2e/look-clock.mjs'
import { addressCutter, cutRecordAddresses } from '../../e2e/look-record.mjs'
import { compareOf, el, page, removeFolders, styled, text, wordsOf } from './look-helpers'

afterAll(removeFolders)

const STATE = 'conversation.phone.light'
const one = (record, state = STATE) => ({ states: { [state]: record } })
const items = (className, words) => page(el('ul', { class: 'items' }, words.map((word) => el('li', { class: className }, [text(word)]))))
const p = (...children) => el('p', {}, children)

describe('the pairing, in two passes', () => {
  // A slice that restyles a list by a class on every item, and adds one,
  // leaves no item alike all the way down, so the whole list is paired by
  // tag alone, as before the mend, and every item after the new one is
  // told as its neighbour's text.
  it('tells one item put in among items whose class all changed as one item come', async () => {
    const result = await compareOf(one(items('item', ['a', 'b', 'c', 'd', 'e'])), one(items('row', ['a', 'b', 'x', 'c', 'd', 'e'])))
    expect(result.differences.filter((line) => line.includes('#text'))).toEqual([])
    expect(result.differences.filter((line) => line.includes('#element'))).toHaveLength(1)
  })
})

describe('a declared line that fits before or after', () => {
  // The path printed for c is li.item:nth-child(3), its place before. After
  // an item put in at the top, b stands third, so the same line fits b by
  // its place after and forgives b's change too.
  it('forgives only the element its pasted path was printed for', async () => {
    const before = items('item', ['a', 'b', 'c'])
    const after = items('item', ['x', 'a', 'b', 'c'])
    const [, , b, c] = after.document.children[0].children[0].children
    styled(b, { color: 'rgb(255, 0, 0)' })
    styled(c, { color: 'rgb(255, 0, 0)' })
    const printed = (await compareOf(one(before), one(after))).differences.find((line) => line.includes('nth-child(3)') && line.includes('color'))
    expect(printed).toBeDefined()
    const result = await compareOf(one(before), one(after), '* color html > body > ul.items > li.item:nth-child(3)\n')
    expect(result.lines.at(-1)).toBe('total: 3 differences, 1 declared, 2 not declared')
  })
})

describe('a capture that set out to record nothing', () => {
  // A misspelt --only gives a capture of no state, marked finished: two of
  // them compare as no difference.
  it('is not passed by the compare', async () => {
    const empty = { states: {} }
    const outcome = await compareOf(empty, empty).then(
      (result) => result.code,
      () => 'refused',
    )
    expect(outcome).not.toBe(0)
  })

  it('is not passed by words, nor is an --only that matches no state', async () => {
    const outcome = await wordsOf(one(page(p(text('Hello')))), one(page(p(text('Goodbye')))), /conversaton/).then(
      (result) => result.code,
      () => 'refused',
    )
    expect(outcome).not.toBe(0)
  })
})

describe('words', () => {
  // Chrome records the space between <b>Rowan</b> and " wants" as part of
  // the text node, which words trims: with the space gone, the user reads
  // "Rowanwants", and words finds nothing.
  it('tells two words run together when the space between them is lost', async () => {
    const result = await wordsOf(one(page(p(el('b', {}, [text('Rowan')]), text(' wants to run')))), one(page(p(el('b', {}, [text('Rowan')]), text('wants to run')))))
    expect(result.code).toBe(1)
  })

  // A rebuild that sets part of a sentence in an element of its own keeps
  // every word a user reads, and words tells three differences.
  it('finds nothing when a sentence is split across elements with the same words', async () => {
    const result = await wordsOf(one(page(p(text('Expires in 9:30')))), one(page(p(text('Expires in '), el('span', {}, [text('9:30')])))))
    expect(result.differences).toEqual([])
  })

  // Chrome records a closed select's options, and what a closed details
  // holds, with display block and visibility visible, so words counts as
  // read what no user sees: a rebuilt select that keeps its options out of
  // the page until opened is told as five words lost.
  it('leaves out the options of a closed select', async () => {
    const options = ['Default', 'Fable', 'Opus'].map((name) => el('option', { value: name.toLowerCase() }, [text(name)]))
    const before = page(el('select', { 'aria-label': 'Model' }, options, { value: 'opus' }))
    const after = page(el('button', { role: 'combobox', 'aria-label': 'Model' }, [el('span', {}, [text('Opus')])]))
    const result = await wordsOf(one(before), one(after))
    expect(result.differences.filter((line) => /word {5}"(Default|Fable)"/.test(line))).toEqual([])
  })

  it('leaves out what a closed details holds', async () => {
    const before = page(el('details', {}, [el('summary', {}, [text('Show all')]), el('pre', {}, [text('rm -rf build')])]))
    const after = page(el('details', {}, [el('summary', {}, [text('Show all')])]))
    expect((await wordsOf(one(before), one(after))).code).toBe(0)
  })

  // A control is told by its kind and name only, so a switch turned off,
  // or a button disabled, is no difference.
  it('tells a checkbox ticked before and not after', async () => {
    const box = (checked) => page(el('input', { type: 'checkbox', 'aria-label': 'Allow all shell commands' }, [], { checked }))
    expect((await wordsOf(one(box(true)), one(box(false)))).code).toBe(1)
  })

  // Drawn is read from display and visibility only: a word at opacity 0 is
  // still read.
  it('leaves out a word drawn at opacity 0', async () => {
    const properties = ['display', 'visibility', 'opacity']
    const node = (tag, opacity, children = []) => ({ tag, attributes: {}, style: ['block', 'visible', opacity], box: [0, 0, 10, 10], children })
    const record = (opacity) => ({ properties, document: node('html', '1', [node('body', '1', [node('p', opacity, [text('Saved')])])]) })
    expect((await wordsOf(one(record('1')), one(record('0')))).code).toBe(1)
  })
})

describe('what a capture cuts and holds', () => {
  // Only attributes and styles are cut: a text that shows the App's own
  // address holds the stub's port, which differs in every state.
  it('cuts the stub origin from a text the page shows', () => {
    const record = { properties: [], document: el('html', {}, [el('p', {}, [text('Open http://127.0.0.1:51234 on your phone')])]) }
    const cut = cutRecordAddresses(record, addressCutter('http://127.0.0.1:51234', new Map()))
    expect(cut.document.children[0].children[0].text).toBe('Open  on your phone')
  })

  // The held Date shares the real one's prototype, whose constructor is
  // the real Date, so `date.constructor === Date` is false in the page.
  it('makes dates whose constructor is the held Date', () => {
    const Held = heldDate(Date, Date.parse('2026-12-09T12:00:00Z'), false)
    expect(new Held().constructor).toBe(Held)
  })
})
