// @ts-nocheck: the look tool is plain JavaScript run by Node, with no types.
// @vitest-environment node
//
// The look tool's selectors: every name escaped as CSS.escape would, read
// back as it was, every part of the format read, and anything else
// refused, saying where.

import { describe, expect, it } from 'vitest'
import { cssEscape, parseSelector, selects } from '../../e2e/look-selector.mjs'

const NAMES = {
  'md:flex-row': 'md\\:flex-row',
  'w-1/2': 'w-1\\/2',
  'px-2.5': 'px-2\\.5',
  '[&>svg]:size-4': '\\[\\&\\>svg\\]\\:size-4',
  'data-[state=open]:bg-x': 'data-\\[state\\=open\\]\\:bg-x',
  '2xl:p-4': '\\32 xl\\:p-4',
  '-1': '-\\31 ',
  '-': '\\-',
  '--tw': '--tw',
  'café': 'café',
  'a\u0001b': 'a\\1 b',
  'a b': 'a\\ b',
}

// A chain of steps from the root, each element given as [tag, attributes].
function chainOf(...elements) {
  return elements.map(([tag, attributes = {}], index) => ({ tag, attributes, classes: (attributes.class ?? '').split(' ').filter(Boolean), nth: index + 1 }))
}

describe('a name in a selector', () => {
  it('is escaped as CSS.escape would escape it', () => {
    for (const [name, escaped] of Object.entries(NAMES)) expect(cssEscape(name)).toBe(escaped)
    expect(cssEscape('a\u0000b')).toBe('a�b')
  })

  it('is read back as it was, as a class, an id, and before what follows it', () => {
    for (const name of Object.keys(NAMES)) {
      const [first, second] = parseSelector(`div.${cssEscape(name)} > p#${cssEscape(name)}:nth-child(2)`)
      expect(first.classes).toEqual([name])
      expect(second.attributes).toEqual([{ name: 'id', value: name }])
      expect(second.nth).toBe(2)
    }
  })

  it('takes a hex escape of up to six digits, ended by one white space or by the seventh character', () => {
    expect(parseSelector('.\\31 23')[0].classes).toEqual(['123'])
    expect(parseSelector('.\\00003123')[0].classes).toEqual(['123'])
    expect(parseSelector('.\\31  span')[1].tag).toBe('span')
  })
})

describe('the parts of a selector', () => {
  it('reads each part of a step', () => {
    expect(parseSelector('linearGradient#fade.a.b[data-slot][role=tab][aria-label="Close it"][title=\'x\']:nth-child(3)::before')).toEqual([
      {
        combinator: ' ',
        tag: 'linearGradient',
        classes: ['a', 'b'],
        attributes: [
          { name: 'id', value: 'fade' },
          { name: 'data-slot', value: null },
          { name: 'role', value: 'tab' },
          { name: 'aria-label', value: 'Close it' },
          { name: 'title', value: 'x' },
        ],
        nth: 3,
        pseudo: '::before',
      },
    ])
  })

  it('reads a universal step, and a step of classes alone', () => {
    expect(parseSelector('* > .a').map(({ tag, classes }) => [tag, classes])).toEqual([
      [null, []],
      [null, ['a']],
    ])
  })

  it('reads steps joined by spaces and by >, with or without spaces round it', () => {
    for (const text of ['main > ul li', 'main>ul li', 'main  >  ul   li']) {
      expect(parseSelector(text).map(({ combinator, tag }) => `${combinator}${tag}`)).toEqual([' main', '>ul', ' li'])
    }
  })

  it('refuses what the format does not take, saying where', () => {
    for (const [text, at] of [
      ['button:hover', 7],
      ['a + b', 3],
      ['a ~ b', 3],
      ['a, b', 2],
      ['[a^=b]', 3],
      ['[a="b', 6],
      ['li:nth-child(2n+1)', 15],
      ['.', 2],
      ['a\\', 3],
      ['#', 2],
    ]) {
      expect(() => parseSelector(text), text).toThrow(`cannot read "${text}" at character ${at}`)
    }
  })

  it('refuses a pseudo-element anywhere but at the end', () => {
    expect(() => parseSelector('span::before > b')).toThrow('a pseudo-element ends the last step only')
    expect(() => parseSelector('span::before:hover')).toThrow('at character 13')
  })
})

describe('what a selector selects', () => {
  const chain = chainOf(['html'], ['body'], ['main', { class: 'page wide' }], ['svg', { 'data-slot': 'icon', width: '16' }], ['linearGradient', { id: 'fade' }])

  it('selects by tag in the case it was recorded in', () => {
    expect(selects(parseSelector('linearGradient'), chain)).toBe(true)
    expect(selects(parseSelector('lineargradient'), chain)).toBe(false)
  })

  it('selects by descendant and by child', () => {
    expect(selects(parseSelector('main linearGradient'), chain)).toBe(true)
    expect(selects(parseSelector('main > linearGradient'), chain)).toBe(false)
    expect(selects(parseSelector('main.wide > svg > #fade'), chain)).toBe(true)
  })

  it('selects by an attribute, there or equal', () => {
    expect(selects(parseSelector('[data-slot] > *'), chain)).toBe(true)
    expect(selects(parseSelector('[data-slot=icon] > *'), chain)).toBe(true)
    expect(selects(parseSelector('[data-slot=logo] > *'), chain)).toBe(false)
    expect(selects(parseSelector('[toString] > *'), chain)).toBe(false)
  })

  it('selects an element or its pseudo-element, not both', () => {
    expect(selects(parseSelector('#fade::before'), chain, '::before')).toBe(true)
    expect(selects(parseSelector('#fade'), chain, '::before')).toBe(false)
    expect(selects(parseSelector('#fade::before'), chain)).toBe(false)
  })
})
