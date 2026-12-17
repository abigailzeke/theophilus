// @ts-nocheck: the look tool is plain JavaScript run by Node, with no types.
// @vitest-environment node
//
// The look tool's declared differences: a line forgives what it says and
// no more, and a path the compare prints can be pasted in as it is.

import { afterAll, describe, expect, it } from 'vitest'
import { compareOf, el, page, removeFolders, rule } from './look-review-helpers'

afterAll(removeFolders)

const STATE = 'conversation.phone.light'
const one = (record, state = STATE) => ({ states: { [state]: record } })

// An element as `make` builds it, before and after `change` alters it.
function changed(make, change) {
  const after = make()
  change(after)
  return [make(), after]
}

const recolour = (element) => (element.style[0] = 'rgb(255, 0, 0)')
const widen = (element) => (element.style[2] = '20px')

// Compares, then declares every difference by the element path the
// compare printed for it, with `property` (or the printed one).
async function pasted(before, after, property = null) {
  const first = await compareOf(before, after)
  const lines = first.differences.map((line) => {
    const [, element, printed] = /^ {2}\S+\s+(.+?) {2}([^:\s]+):/.exec(line)
    return `* ${property ?? printed} ${element}`
  })
  return compareOf(before, after, `${lines.join('\n')}\n`)
}

describe('a declared line forgives what it says', () => {
  it('forgives its property and not another on the same element', async () => {
    const [was, is] = changed(
      () => el('button', { class: 'send' }),
      (button) => {
        recolour(button)
        widen(button)
      },
    )
    const result = await compareOf(one(page(was)), one(page(is)), '* color button.send\n')
    expect(result.code).toBe(1)
    expect(result.lines.at(-1)).toBe('total: 2 differences, 1 declared, 1 not declared')
  })

  it('does not reach a sibling with another class', async () => {
    const make = () => page(el('button', { class: 'send' }), el('button', { class: 'stop' }))
    const after = make()
    after.document.children[0].children.forEach(recolour)
    const result = await compareOf(one(make()), one(after), '* color .send\n')
    expect(result.lines.at(-1)).toBe('total: 2 differences, 1 declared, 1 not declared')
  })

  it('does not reach another state', async () => {
    const [was, is] = changed(() => el('p'), recolour)
    const result = await compareOf(one(page(was)), one(page(is)), 'conversation.phone.dark color *\n')
    expect(result.code).toBe(1)
  })

  it('tells an element from its ::before', async () => {
    const make = () => el('span', {}, [], { pseudo: { '::before': ['rgb(0, 0, 0)', '0px', '0px'] } })
    const [was, is] = changed(make, (span) => (span.pseudo['::before'][0] = 'rgb(255, 0, 0)'))
    expect((await compareOf(one(page(was)), one(page(is)), '* color span\n')).code).toBe(1)
    expect((await compareOf(one(page(was)), one(page(is)), '* color span::before\n')).code).toBe(0)
  })

  it('fails on a line without its three parts', async () => {
    await expect(compareOf(one(page()), one(page()), '* color\n')).rejects.toThrow(/line 1/)
  })

  it('declares nothing from an empty file, and lists a line that matched nothing', async () => {
    const [was, is] = changed(() => el('p'), recolour)
    expect((await compareOf(one(page(was)), one(page(is)), '')).code).toBe(1)
    const unmatched = await compareOf(one(page()), one(page()), '* color .gone\n')
    expect(unmatched.code).toBe(0)
    expect(unmatched.lines).toContain('declared and not found: line 1: * color .gone')
  })

  // The compare prints a rule in an at-rule as `@media (…) › .c`, and a
  // line matches only the bare selector.
  it('takes a rule inside an at-rule as the compare prints it', async () => {
    const before = [rule('.c', [['width', '1px']], ['@media (min-width: 48rem)'])]
    const after = [rule('.c', [['width', '2px']], ['@media (min-width: 48rem)'])]
    const result = await compareOf({ rules: before }, { rules: after }, 'rules width @media (min-width: 48rem) › .c\n')
    expect(result.code).toBe(0)
  })

  // Attributes and CSS properties share the property column, so a line
  // meant for an SVG's computed width also forgives its width attribute.
  it('does not let a CSS property forgive an attribute of the same name', async () => {
    const [was, is] = changed(
      () => el('svg', { class: 'icon', width: '16' }),
      (svg) => (svg.attributes.width = '24'),
    )
    const result = await compareOf(one(page(was)), one(page(is)), '* width svg.icon\n')
    expect(result.code).toBe(1)
  })

  // The selector's tag is lower-cased, and SVG keeps its tags' case.
  it('takes the path of an SVG element with a camel-case tag as printed', async () => {
    const make = () => page(el('svg', {}, [el('defs', {}, [el('linearGradient', { id: 'fade' })])]))
    const after = make()
    after.document.children[0].children[0].children[0].children[0].attributes.x2 = '1'
    expect((await pasted(one(make()), one(after))).code).toBe(0)
  })

  // A compound in the format is [\w-] names, so the printed path of an
  // element with a Tailwind class (md:flex-row, w-1/2, px-2.5) matches
  // nothing: the rebuild on Tailwind could declare no element by its path.
  it('takes the path of an element with Tailwind classes as printed', async () => {
    const [was, is] = changed(() => el('div', { class: 'flex md:flex-row w-1/2 px-2.5' }), recolour)
    expect((await pasted(one(page(was)), one(page(is)))).code).toBe(0)
  })

  // Every path is the element's path before; a person declaring a restyle
  // writes the class it has after.
  it('matches a changed element by the classes it has after the change', async () => {
    const [was, is] = changed(
      () => el('button', { class: 'quiet' }),
      (button) => {
        button.attributes.class = 'ghost'
        recolour(button)
      },
    )
    const result = await compareOf(one(page(was)), one(page(is)), '* * button.ghost\n')
    expect(result.code).toBe(0)
  })

  // A selector the format does not take, such as one with :hover or an
  // attribute, is passed over in silence and listed as not found.
  it('refuses a selector it cannot read', async () => {
    await expect(compareOf(one(page()), one(page()), '* color button:hover\n')).rejects.toThrow()
  })
})
