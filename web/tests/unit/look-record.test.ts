// @ts-nocheck: the look tool is plain JavaScript run by Node, with no types.
// @vitest-environment node
//
// What the look tool cuts from the addresses in a record and its rule
// list, and what its rule list holds: nothing a user could see may be
// lost, and nothing that differs between two captures of one build may be
// kept.

import { afterEach, describe, expect, it } from 'vitest'
import { addressCutter, cutRecordAddresses, cutRuleAddresses, ruleList, unhashedNames } from '../../e2e/look-record.mjs'
import { el, text } from './look-helpers'

// The stub's origin for one state, and the built App's assets folder, as
// a capture reads them.
const ORIGIN = 'http://127.0.0.1:51234'
const ASSETS = ['index-CvbrG1Wc.css', 'look-tool-AbCd1234.js', 'mark-AbCd1234.svg', 'font-Ef56Gh78.woff2', 'icon-settings.svg', 'icon-profiles.svg', 'photo-AAAA1111.png', 'photo-BBBB2222.png', 'plain.txt']
const cut = addressCutter(ORIGIN, unhashedNames(ASSETS))

const withSource = (src) => cutRecordAddresses({ properties: [], document: el('html', {}, [el('img', { src })]) }, cut).document.children[0].attributes.src

describe('the hash cut from built file names', () => {
  it('cuts the hash Vite gives a built file', () => {
    expect(withSource('/assets/index-CvbrG1Wc.css')).toBe('/assets/index.css')
    expect(withSource('/assets/look-tool-AbCd1234.js')).toBe('/assets/look-tool.js')
  })

  // Two files whose names end in an eight-letter word would both come to
  // icon.svg, so both keep their names.
  it('keeps a file name that ends in an eight-letter word', () => {
    expect(withSource('/assets/icon-settings.svg')).not.toBe(withSource('/assets/icon-profiles.svg'))
  })

  it('keeps the hashes of two built files that would come to one name', () => {
    expect(withSource('/assets/photo-AAAA1111.png')).toBe('/assets/photo-AAAA1111.png')
    expect(withSource('/assets/photo-BBBB2222.png')).toBe('/assets/photo-BBBB2222.png')
  })

  it('cuts nothing from a name that is not in the assets folder, or from another site’s', () => {
    expect(withSource('/assets/other-AbCd1234.svg')).toBe('/assets/other-AbCd1234.svg')
    expect(withSource('https://example.com/assets/mark-AbCd1234.svg')).toBe('https://example.com/assets/mark-AbCd1234.svg')
    expect(withSource('/public/assets/mark-AbCd1234.svg')).toBe('/public/assets/mark-AbCd1234.svg')
  })

  it('maps only the names that carry a hash', () => {
    expect(unhashedNames(ASSETS)).toEqual(
      new Map([
        ['index-CvbrG1Wc.css', 'index.css'],
        ['look-tool-AbCd1234.js', 'look-tool.js'],
        ['mark-AbCd1234.svg', 'mark.svg'],
        ['font-Ef56Gh78.woff2', 'font.woff2'],
      ]),
    )
  })

  // A computed url() is absolute, so it holds the stub's port, which the
  // system picks anew for every state, and the hash.
  it('cuts the origin and the hash from a url() in a computed style', () => {
    const record = { properties: ['background-image'], document: el('html', {}, [], { style: ['url("http://127.0.0.1:51234/assets/mark-AbCd1234.svg")'] }) }
    expect(cutRecordAddresses(record, cut).document.style[0]).toBe('url("/assets/mark.svg")')
  })

  it('cuts them from an attribute and a pseudo-element’s style too', () => {
    const image = 'url("http://127.0.0.1:51234/assets/mark-AbCd1234.svg")'
    const record = {
      properties: ['background-image'],
      document: el('html', {}, [el('a', { href: `${ORIGIN}/assets/mark-AbCd1234.svg` }, [], { style: ['none'], pseudo: { '::before': [image], '::marker': [image] } })], { style: ['none'] }),
    }
    const [link] = cutRecordAddresses(record, cut).document.children
    expect(link.attributes.href).toBe('/assets/mark.svg')
    expect(link.pseudo).toEqual({ '::before': ['url("/assets/mark.svg")'], '::marker': ['url("/assets/mark.svg")'] })
  })

  it('cuts them from the rule list’s values', () => {
    const rules = [{ around: [], selector: '@font-face', declarations: [['src', 'url("/assets/font-Ef56Gh78.woff2") format("woff2")']] }]
    expect(cutRuleAddresses(rules, cut)).toEqual([{ around: [], selector: '@font-face', declarations: [['src', 'url("/assets/font.woff2") format("woff2")']] }])
  })

  it('cuts the stub origin from a text the page shows', () => {
    const record = { properties: [], document: el('html', {}, [el('p', {}, [text('Open http://127.0.0.1:51234 on your phone')])]) }
    const shown = cutRecordAddresses(record, addressCutter('http://127.0.0.1:51234', new Map()))
    expect(shown.document.children[0].children[0].text).toBe('Open  on your phone')
  })

  it('cuts them from a text and from a control’s value', () => {
    const shown = `Saved as ${ORIGIN}/assets/mark-AbCd1234.svg`
    const record = { properties: [], document: el('html', {}, [el('p', {}, [text(shown)]), el('input', { type: 'url' }, [], { value: `${ORIGIN}/assets/index-CvbrG1Wc.css` })]) }
    const [paragraph, field] = cutRecordAddresses(record, cut).document.children
    expect(paragraph.children[0].text).toBe('Saved as /assets/mark.svg')
    expect(field.value).toBe('/assets/index.css')
  })

  it('leaves a text with no address as it was', () => {
    expect(cut('rgb(0, 0, 0)')).toBe('rgb(0, 0, 0)')
    expect(cut('calc(100% - 2px)')).toBe('calc(100% - 2px)')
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
  const statement = (cssText) => ({ cssText })

  it('lists a rule with the at-rules round it', () => {
    expect(sheet(media('(min-width: 48rem)', style('.c', 'width: 1px;')))).toEqual([{ around: ['@media (min-width: 48rem)'], selector: '.c', declarations: [['width', '1px']] }])
  })

  // Chrome's CSSPropertyRule has no style and no cssRules; what it declares
  // is in its text. Tailwind 4 writes one for each of its variables.
  it('holds what an @property rule declares', () => {
    const property = (initial) => ({ name: '--tw-shadow-color', syntax: '"*"', inherits: false, initialValue: initial, cssText: `@property --tw-shadow-color { syntax: "*"; inherits: false; initial-value: ${initial}; }` })
    expect(sheet(property('#0000'))).not.toEqual(sheet(property('#000f')))
    expect(sheet(property('#0000'))).toEqual([
      {
        around: [],
        selector: '@property --tw-shadow-color',
        declarations: [
          ['syntax', '"*"'],
          ['inherits', 'false'],
          ['initial-value', '#0000'],
        ],
      },
    ])
  })

  it('lists a statement whole, with no declarations', () => {
    expect(sheet(statement('@layer theme, base, components, utilities;'), statement('@import url("/assets/x.css");'))).toEqual([
      { around: [], selector: '@layer theme, base, components, utilities;', declarations: [] },
      { around: [], selector: '@import url("/assets/x.css");', declarations: [] },
    ])
  })
})
