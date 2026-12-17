// @ts-nocheck: the look tool is plain JavaScript run by Node, with no types.
// @vitest-environment node
//
// The look tool's compare, attacked with records built by hand: what a
// user would see change must not compare as equal, and a capture that is
// not whole must not pass.

import { writeFile } from 'node:fs/promises'
import path from 'node:path'
import { afterAll, describe, expect, it } from 'vitest'
import { captureOf, compareFolders, compareOf, el, page, removeFolders, rule, text } from './look-review-helpers'

afterAll(removeFolders)

const list = (...items) => page(el('ul', { class: 'items' }, items.map((item) => el('li', { class: 'item' }, [text(item)]))))
const one = (record) => ({ states: { 'list.phone.light': record } })

describe('the compare sees what a user would see', () => {
  it('reports a text changed, added and removed', async () => {
    const changed = await compareOf(one(page(el('p', {}, [text('a')]))), one(page(el('p', {}, [text('b')]))))
    const added = await compareOf(one(page(el('p', {}, []))), one(page(el('p', {}, [text('b')]))))
    const removed = await compareOf(one(page(el('p', {}, [text('a')]))), one(page(el('p', {}, []))))
    for (const result of [changed, added, removed]) {
      expect(result.code).toBe(1)
      expect(result.differences.join('\n')).toContain('#text')
    }
  })

  it('reports an attribute changed', async () => {
    const result = await compareOf(one(page(el('button', { 'aria-pressed': 'false' }))), one(page(el('button', { 'aria-pressed': 'true' }))))
    expect(result.differences).toEqual([expect.stringContaining('aria-pressed: "false" → "true"')])
  })

  it('reports a ::before that appears and one that goes', async () => {
    const drawn = el('span', {}, [], { pseudo: { '::before': ['rgb(0, 0, 0)', '0px', '0px'] } })
    const appears = await compareOf(one(page(el('span'))), one(page(drawn)))
    const goes = await compareOf(one(page(drawn)), one(page(el('span'))))
    expect(appears.differences).toEqual([expect.stringMatching(/span::before {2}#element: "absent" → "present"/)])
    expect(goes.differences).toEqual([expect.stringMatching(/span::before {2}#element: "present" → "absent"/)])
  })

  it('reports a value, a checked state and the focus', async () => {
    const before = page(el('input', { id: 'a' }, [], { value: 'x' }), el('input', { id: 'b', type: 'checkbox' }, [], { checked: false, focus: true }))
    const after = page(el('input', { id: 'a' }, [], { value: 'y', focus: true }), el('input', { id: 'b', type: 'checkbox' }, [], { checked: true }))
    const result = await compareOf(one(before), one(after))
    const said = result.differences.join('\n')
    for (const field of ['#value', '#checked', '#focus: true → (none)', '#focus: (none) → true']) expect(said).toContain(field)
  })

  it('reports a box moved by a sixty-fourth of a pixel', async () => {
    const moved = el('div')
    moved.box[0] += 1 / 64
    const result = await compareOf(one(page(el('div'))), one(page(moved)))
    expect(result.differences).toEqual([expect.stringContaining('box ')])
  })

  it('reports a state captured on one side only', async () => {
    const result = await compareOf(one(page()), { states: {} })
    expect(result.code).toBe(1)
    expect(result.differences).toEqual([expect.stringContaining('state  captured → absent')])
  })

  it('reports an element put in among identical siblings, one taken out, and two swapped', async () => {
    for (const [was, is] of [
      [list('a', 'b', 'c'), list('a', 'x', 'b', 'c')],
      [list('a', 'b', 'c'), list('a', 'c')],
      [list('a', 'b', 'c'), list('a', 'c', 'b')],
    ]) {
      expect((await compareOf(one(was), one(is))).code).toBe(1)
    }
  })

  // Children are paired by tag and id alone, so among siblings with the
  // same tag and no id, one put in is paired with the one that was in its
  // place, and every sibling after it is told as changed.
  it('tells one element put in among identical siblings as one difference, at its own place', async () => {
    const result = await compareOf(one(list('a', 'b', 'c', 'd', 'e')), one(list('a', 'b', 'x', 'c', 'd', 'e')))
    expect(result.differences).toEqual([expect.stringMatching(/li\.item:nth-child\(3\) {2}#element: "absent" → "present"/)])
  })

  it('reports a rule added, removed, moved, and changed inside an at-rule', async () => {
    const rules = [rule('.a', [['color', 'red']]), rule('.b', [['color', 'blue']]), rule('.c', [['width', '1px']], ['@media (min-width: 48rem)'])]
    const cases = [
      [...rules, rule('.d', [['color', 'green']])],
      rules.slice(1),
      [rules[1], rules[0], rules[2]],
      [rules[0], rules[1], rule('.c', [['width', '2px']], ['@media (min-width: 48rem)'])],
    ]
    for (const after of cases) {
      const result = await compareOf({ rules }, { rules: after })
      expect(result.code).toBe(1)
      expect(result.lines).toContain('rules: 1 difference')
    }
  })

  it('reports a rule that moved and changed as moved as well as changed', async () => {
    const before = [rule('.a', [['color', 'red']]), rule('.b', [['color', 'blue']]), rule('.c', [['color', 'green']])]
    const after = [before[1], before[2], rule('.a', [['color', 'black']])]
    const result = await compareOf({ rules: before }, { rules: after })
    expect(result.differences.join('\n')).toMatch(/rule 1 → rule 3/)
  })
})

describe('the compare fails loudly', () => {
  it('fails on a folder that does not exist', async () => {
    const real = await captureOf()
    await expect(compareFolders(real, path.join(real, 'missing'))).rejects.toThrow()
  })

  it('fails on a record that will not decompress', async () => {
    const before = await captureOf(one(page()))
    const after = await captureOf(one(page()))
    await writeFile(path.join(after, 'list.phone.light.json.br'), 'not brotli')
    await expect(compareFolders(before, after)).rejects.toThrow()
  })

  it('refuses a folder with nothing captured', async () => {
    const empty = await captureOf({ look: false, rules: null })
    await expect(compareFolders(empty, empty)).rejects.toThrow()
  })

  // look.json and rules.json.br are written before the first state, and
  // nothing marks a capture finished, so two captures that died at their
  // first state, or at the same later one, compare as equal.
  it('does not pass two captures that stopped before their first state', async () => {
    const before = await captureOf({ rules: [rule('.a', [['color', 'red']])] })
    const after = await captureOf({ rules: [rule('.a', [['color', 'red']])] })
    const outcome = await compareFolders(before, after).then(
      (result) => result.code,
      () => 'refused',
    )
    expect(outcome).not.toBe(0)
  })

  it('names the missing rule list of a capture that died before it', async () => {
    const before = await captureOf({ ...one(page()), rules: null })
    const after = await captureOf(one(page()))
    await expect(compareFolders(before, after)).rejects.toThrow(/rules/)
  })
})
