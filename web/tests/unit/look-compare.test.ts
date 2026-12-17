// @ts-nocheck: the look tool is plain JavaScript run by Node, with no types.
// @vitest-environment node
//
// The look tool's compare, attacked with records built by hand: what a
// user would see change must not compare as equal, a change must be told
// once and at its own place, and a capture that is not whole must not pass.

import { writeFile } from 'node:fs/promises'
import path from 'node:path'
import { afterAll, describe, expect, it } from 'vitest'
import { captureOf, compareFolders, compareOf, el, look, lookOf, page, removeFolders, rule, text } from './look-helpers'

afterAll(removeFolders)

const STATE = 'list.phone.light'
const items = (className, words) => page(el('ul', { class: 'items' }, words.map((word) => el('li', { class: className }, [text(word)]))))
const list = (...items) => page(el('ul', { class: 'items' }, items.map((item) => el('li', { class: 'item' }, [text(item)]))))
const one = (record) => ({ states: { [STATE]: record } })
const ruled = (rules) => ({ ...one(page()), rules })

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

  it('reports an attribute changed, by its name in brackets', async () => {
    const result = await compareOf(one(page(el('button', { 'aria-pressed': 'false' }))), one(page(el('button', { 'aria-pressed': 'true' }))))
    expect(result.differences).toEqual([expect.stringContaining('[aria-pressed]: "false" → "true"')])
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

  it('reports a state captured on one side only, as #state', async () => {
    const result = await compareOf(one(page()), { states: { 'list.desktop.light': page() } })
    expect(result.code).toBe(1)
    expect(result.differences).toEqual(['  state  #state: absent → captured', '  state  #state: captured → absent'])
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

  it('reports a rule added, removed, moved, and changed inside an at-rule', async () => {
    const rules = [rule('.a', [['color', 'red']]), rule('.b', [['color', 'blue']]), rule('.c', [['width', '1px']], ['@media (min-width: 48rem)'])]
    const cases = [
      [...rules, rule('.d', [['color', 'green']])],
      rules.slice(1),
      [rules[1], rules[0], rules[2]],
      [rules[0], rules[1], rule('.c', [['width', '2px']], ['@media (min-width: 48rem)'])],
    ]
    for (const after of cases) {
      const result = await compareOf(ruled(rules), ruled(after))
      expect(result.code).toBe(1)
      expect(result.lines).toContain('rules: 1 difference')
    }
  })

  // Finding 8 was ruled to be left as it is.
  it('reports a rule that moved and changed as changed', async () => {
    const before = [rule('.a', [['color', 'red']]), rule('.b', [['color', 'blue']]), rule('.c', [['color', 'green']])]
    const after = [before[1], before[2], rule('.a', [['color', 'black']])]
    const result = await compareOf(ruled(before), ruled(after))
    expect(result.differences).toEqual(['  rule   .a  color: "red" → "black"'])
  })
})

describe('the compare pairs children in two passes', () => {
  it('tells one element put in among identical siblings as one difference, at its own place', async () => {
    const result = await compareOf(one(list('a', 'b', 'c', 'd', 'e')), one(list('a', 'b', 'x', 'c', 'd', 'e')))
    expect(result.differences).toEqual([expect.stringMatching(/li\.item:nth-child\(3\) {2}#element: "absent" → "present"/)])
  })

  it('pairs an element changed among identical siblings by its tag, in the second pass', async () => {
    const result = await compareOf(one(list('a', 'b', 'c', 'd', 'e')), one(list('a', 'b', 'x', 'd', 'e')))
    expect(result.differences).toEqual(['  dom    html > body > ul.items > li.item:nth-child(3)  #text: "c" → "x"'])
  })

  it('tells two siblings swapped as one gone and one come, with nothing inside them', async () => {
    const result = await compareOf(one(list('a', 'b', 'c', 'd')), one(list('a', 'c', 'b', 'd')))
    expect(result.differences).toHaveLength(2)
    expect(result.differences.join('\n')).not.toContain('#text')
    expect(result.differences).toEqual(
      expect.arrayContaining([expect.stringContaining('#element: "present" → "absent"'), expect.stringContaining('#element: "absent" → "present"')]),
    )
  })

  it('tells a subtree moved as one gone and one come', async () => {
    const card = (title, ...items) => el('div', { class: 'card' }, [el('h2', {}, [text(title)]), el('ul', {}, items.map((item) => el('li', {}, [text(item)])))])
    const before = page(card('One', 'a', 'b'), card('Two', 'c', 'd'), card('Three', 'e'))
    const after = page(card('Two', 'c', 'd'), card('One', 'a', 'b'), card('Three', 'e'))
    const result = await compareOf(one(before), one(after))
    expect(result.differences).toEqual([
      '  dom    html > body > div.card:nth-child(1)  #element: "present" → "absent"',
      '  dom    html > body > div.card:nth-child(2)  #element: "absent" → "present"',
    ])
  })

  it('still compares a pair alike all the way down for its style and box', async () => {
    const after = list('a', 'b', 'x', 'c')
    const c = after.document.children[0].children[0].children[3]
    c.style[0] = 'rgb(255, 0, 0)'
    c.box[1] = 30
    const result = await compareOf(one(list('a', 'b', 'c')), one(after))
    expect(result.differences).toEqual([
      expect.stringContaining('li.item:nth-child(3)  #element: "absent" → "present"'),
      expect.stringContaining('li.item:nth-child(3)  color: "rgb(0, 0, 0)" → "rgb(255, 0, 0)"'),
      '  box    html > body > ul.items > li.item:nth-child(3)  0, 0, 10, 10 → 0, 30, 10, 10',
    ])
  })

  // A slice that restyles a list by a class on every item leaves no item
  // alike in its class, which the first pass leaves out of the likeness.
  it('tells one item put in among items whose class all changed as one item come', async () => {
    const result = await compareOf(one(items('item', ['a', 'b', 'c', 'd', 'e'])), one(items('row', ['a', 'b', 'x', 'c', 'd', 'e'])))
    expect(result.differences.filter((line) => line.includes('#text'))).toEqual([])
    expect(result.differences.filter((line) => line.includes('#element'))).toHaveLength(1)
  })

  it('tells one item taken out, or moved, among items whose class all changed, at its own place', async () => {
    const before = one(items('item', ['a', 'b', 'c', 'd', 'e']))
    const out = await compareOf(before, one(items('row', ['a', 'b', 'd', 'e'])))
    const moved = await compareOf(before, one(items('row', ['a', 'c', 'd', 'b', 'e'])))
    expect(out.differences.filter((line) => !line.includes('[class]'))).toEqual(['  dom    html > body > ul.items > li.item:nth-child(3)  #element: "present" → "absent"'])
    expect(out.differences.filter((line) => line.includes('[class]'))).toHaveLength(4)
    expect(moved.differences.filter((line) => !line.includes('[class]'))).toEqual([
      '  dom    html > body > ul.items > li.item:nth-child(2)  #element: "present" → "absent"',
      '  dom    html > body > ul.items > li.row:nth-child(4)  #element: "absent" → "present"',
    ])
  })

  it('names a sibling by its place where its classes would select another too', async () => {
    const before = page(el('p', { class: 'note' }), el('p', { class: 'note wide' }))
    const after = page(el('p', { class: 'note' }, [text('new')]), el('p', { class: 'note wide' }))
    const result = await compareOf(one(before), one(after))
    expect(result.differences).toEqual([expect.stringContaining('html > body > p.note:nth-child(1)  #text')])
  })
})

describe('the compare fails loudly', () => {
  it('fails on a folder that does not exist', async () => {
    const real = await captureOf(one(page()))
    await expect(compareFolders(real, path.join(real, 'missing'))).rejects.toThrow(/no look\.json/)
  })

  it('fails on a record that will not decompress, naming it', async () => {
    const before = await captureOf(one(page()))
    const after = await captureOf(one(page()))
    await writeFile(path.join(after, `${STATE}.json.br`), 'not brotli')
    await expect(compareFolders(before, after)).rejects.toThrow(`${STATE}.json.br cannot be read`)
  })

  it('refuses a folder with nothing captured', async () => {
    const empty = await captureOf({ look: false, rules: null })
    await expect(compareFolders(empty, empty)).rejects.toThrow()
  })

  // A capture names the states it set out to record, and is marked
  // finished only once the last is recorded.
  it('does not pass two captures that stopped before their first state', async () => {
    const stopped = { rules: [rule('.a', [['color', 'red']])], look: lookOf([STATE], { finished: false }) }
    const [before, after] = [await captureOf(stopped), await captureOf(stopped)]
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

describe('the compare refuses a capture that is not whole', () => {
  it('refuses a capture with every record but not marked finished, by its folder', async () => {
    const whole = await captureOf(one(page()))
    const unfinished = await captureOf({ ...one(page()), look: lookOf([STATE], { finished: false }) })
    await expect(compareFolders(whole, unfinished)).rejects.toThrow(`${unfinished}: look.json does not mark it finished`)
  })

  it('refuses a capture whose records are not its states, saying which', async () => {
    const whole = await captureOf(one(page()))
    const short = await captureOf({ ...one(page()), look: lookOf([STATE, 'list.desktop.light']) })
    const over = await captureOf({ states: { [STATE]: page(), 'list.desktop.light': page() }, look: lookOf([STATE]) })
    await expect(compareFolders(whole, short)).rejects.toThrow(`${short}: no record of list.desktop.light`)
    await expect(compareFolders(over, whole)).rejects.toThrow(`${over}: a record of list.desktop.light, not among its states`)
  })

  it('compares two finished captures with different states, a state in one only being a difference', async () => {
    const result = await compareOf(one(page()), { states: { [STATE]: page(), 'list.desktop.light': page() } })
    expect(result.code).toBe(1)
    expect(result.lines).toEqual(expect.arrayContaining(['list.desktop.light: 1 difference', `${STATE}: 0 differences`]))
  })

  it('refuses a capture of no states, by its folder', async () => {
    const whole = await captureOf(one(page()))
    const nothing = await captureOf({ states: {} })
    await expect(compareFolders(whole, nothing)).rejects.toThrow(`${nothing}: look.json lists no states`)
    expect(look('compare', nothing, nothing).code).toBe(2)
  })

  // A misspelt --only gives a capture of no state.
  it('does not pass two captures of no states', async () => {
    const empty = { states: {} }
    const outcome = await compareOf(empty, empty).then(
      (result) => result.code,
      () => 'refused',
    )
    expect(outcome).not.toBe(0)
  })

  it('ends 2 on the command line, naming the folder and what is wrong', async () => {
    const whole = await captureOf(one(page()))
    const unfinished = await captureOf({ ...one(page()), look: lookOf([STATE], { finished: false }) })
    const result = look('compare', whole, unfinished)
    expect(result.code).toBe(2)
    expect(result.stderr).toContain(`${unfinished}: look.json does not mark it finished`)
    expect(look('compare', whole, whole).code).toBe(0)
  })

  it('ends 2 on a command line it does not take', () => {
    for (const args of [[], ['compare', 'a'], ['compare', 'a', 'b', '--only', 'x'], ['words', 'a', 'b', '--declare', 'x'], ['look', 'a', 'b']]) {
      const result = look(...args)
      expect(result.code).toBe(2)
      expect(result.stderr).toContain('usage: look.mjs capture')
    }
  })
})
