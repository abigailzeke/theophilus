// @ts-nocheck: the look tool is plain JavaScript run by Node, with no types.
// @vitest-environment node
//
// The look tool after its two mends, attacked again with records made by
// hand: the two passes of the pairing, a path that fits before or after, a
// capture that set out to record nothing, and what `words` miscounts or
// cannot see. Where a record holds what Chrome records, that was checked
// in headless Chrome 159 with look-record.mjs's snapshot().

import { describe, expect, it, afterAll } from 'vitest'
import { el, page, removeFolders, text, wordsOf } from './look-helpers'

afterAll(removeFolders)

const STATE = 'conversation.phone.light'
const one = (record, state = STATE) => ({ states: { [state]: record } })
const items = (className, words) => page(el('ul', { class: 'items' }, words.map((word) => el('li', { class: className }, [text(word)]))))
const p = (...children) => el('p', {}, children)

describe('words', () => {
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
