// @ts-nocheck: the look tool is plain JavaScript run by Node, with no types.
// @vitest-environment node
//
// What the look tool takes out of a record, and what its rule list holds:
// nothing a user could see may be lost.

import { afterEach, describe, expect, it } from 'vitest'
import { normalise, ruleList } from '../../e2e/look-record.mjs'
import { el } from './look-review-helpers'

const withSource = (src) => normalise({ properties: [], document: el('html', {}, [el('img', { src })]) }).document.children[0].attributes.src

describe('the hash cut from built file names', () => {
  it('cuts the hash Vite gives a built file', () => {
    expect(withSource('/assets/index-CvbrG1Wc.css')).toBe('/assets/index.css')
    expect(withSource('/assets/look-tool-AbCd1234.js')).toBe('/assets/look-tool.js')
  })

  // The pattern is a hyphen and any eight word characters, so a name that
  // ends in an eight-letter word loses it, and two different files compare
  // as one.
  it('keeps a file name that ends in an eight-letter word', () => {
    expect(withSource('/assets/icon-settings.svg')).not.toBe(withSource('/assets/icon-profiles.svg'))
  })

  // Only attributes are cut. A computed url() is absolute, so it holds the
  // stub's port, which the system picks anew for every state, and the hash.
  it('cuts the origin and the hash from a url() in a computed style', () => {
    const record = { properties: ['background-image'], document: el('html', {}, [], { style: ['url("http://127.0.0.1:51234/assets/mark-AbCd1234.svg")'] }) }
    expect(normalise(record).document.style[0]).toBe('url("/assets/mark.svg")')
  })
})

describe('the rule list', () => {
  const real = globalThis.document
  afterEach(() => {
    globalThis.document = real
  })

  const sheet = (...cssRules) => {
    globalThis.document = { styleSheets: [{ cssRules }] }
    return ruleList()
  }
  const style = (selectorText, cssText) => ({ selectorText, style: { cssText }, cssText: `${selectorText} { ${cssText} }` })
  const media = (prelude, ...cssRules) => ({ cssRules, cssText: `@media ${prelude} { … }` })

  it('lists a rule with the at-rules round it', () => {
    expect(sheet(media('(min-width: 48rem)', style('.c', 'width: 1px;')))).toEqual([{ around: ['@media (min-width: 48rem)'], selector: '.c', declarations: [['width', '1px']] }])
  })

  // Chrome's CSSPropertyRule has no style and no cssRules, so the list
  // keeps only its head, `@property --tw-x`; Tailwind 4 writes one for
  // each of its variables.
  it('holds what an @property rule declares', () => {
    const property = (initial) => ({ name: '--tw-shadow-color', syntax: '"*"', inherits: false, initialValue: initial, cssText: `@property --tw-shadow-color { syntax: "*"; inherits: false; initial-value: ${initial}; }` })
    expect(sheet(property('#0000'))).not.toEqual(sheet(property('#000f')))
  })
})
