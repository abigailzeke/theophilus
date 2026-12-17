// @ts-nocheck: the look tool is plain JavaScript run by Node, with no types.
// @vitest-environment node
//
// The look tool's declared differences: a line forgives what it says and
// no more, a path the compare prints can be pasted in as it is, a line
// that forgives nothing fails, and one the format cannot read is refused.

import { afterAll, describe, expect, it } from 'vitest'
import { captureOf, compareOf, declareFileOf, el, look, page, removeFolders, rule, styled, text } from './look-helpers'

afterAll(removeFolders)

const STATE = 'conversation.phone.light'
const one = (record, state = STATE) => ({ states: { [state]: record } })
const ruled = (rules) => ({ ...one(page()), rules })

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

  // A line that matches nothing fails the compare, by ruling 3.
  it('declares nothing from an empty file, and fails on a line that matched nothing', async () => {
    const [was, is] = changed(() => el('p'), recolour)
    expect((await compareOf(one(page(was)), one(page(is)), '')).code).toBe(1)
    const unmatched = await compareOf(one(page()), one(page()), '* color .gone\n')
    expect(unmatched.code).toBe(1)
    expect(unmatched.lines).toContain('declared and not found: line 1: * color .gone')
  })

  it('takes a rule inside an at-rule as the compare prints it', async () => {
    const before = [rule('.c', [['width', '1px']], ['@media (min-width: 48rem)'])]
    const after = [rule('.c', [['width', '2px']], ['@media (min-width: 48rem)'])]
    const result = await compareOf(ruled(before), ruled(after), 'rules width @media (min-width: 48rem) › .c\n')
    expect(result.code).toBe(0)
  })

  it('does not let a CSS property forgive an attribute of the same name', async () => {
    const [was, is] = changed(
      () => el('svg', { class: 'icon', width: '16' }),
      (svg) => (svg.attributes.width = '24'),
    )
    const result = await compareOf(one(page(was)), one(page(is)), '* width svg.icon\n')
    expect(result.code).toBe(1)
    expect((await compareOf(one(page(was)), one(page(is)), '* [width] svg.icon\n')).code).toBe(0)
  })

  it('takes the path of an SVG element with a camel-case tag as printed', async () => {
    const make = () => page(el('svg', {}, [el('defs', {}, [el('linearGradient', { id: 'fade' })])]))
    const after = make()
    after.document.children[0].children[0].children[0].children[0].attributes.x2 = '1'
    expect((await pasted(one(make()), one(after))).code).toBe(0)
    expect((await compareOf(one(make()), one(after), '* [x2] lineargradient\n')).code).toBe(1)
  })

  it('takes the path of an element with Tailwind classes as printed', async () => {
    const [was, is] = changed(() => el('div', { class: 'flex md:flex-row w-1/2 px-2.5' }), recolour)
    expect((await pasted(one(page(was)), one(page(is)))).code).toBe(0)
  })

  it('takes the path of an element with any class or id, escaped as CSS.escape would', async () => {
    const classes = 'md:flex-row w-1/2 px-2.5 [&>svg]:size-4 data-[state=open]:bg-x'
    const [was, is] = changed(() => el('div', { id: '1st', class: classes }), recolour)
    const first = await compareOf(one(page(was)), one(page(is)))
    expect(first.differences[0]).toContain('div#\\31 st.md\\:flex-row.w-1\\/2.px-2\\.5.\\[\\&\\>svg\\]\\:size-4.data-\\[state\\=open\\]\\:bg-x  color')
    expect((await pasted(one(page(was)), one(page(is)))).code).toBe(0)
  })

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

  it('matches a changed element by the classes it had before, and not by others', async () => {
    const [was, is] = changed(
      () => el('button', { class: 'quiet' }),
      (button) => {
        button.attributes.class = 'ghost'
        recolour(button)
      },
    )
    expect((await compareOf(one(page(was)), one(page(is)), '* * button.quiet\n')).code).toBe(0)
    const neither = await compareOf(one(page(was)), one(page(is)), '* * button.loud\n')
    expect(neither.code).toBe(1)
    expect(neither.lines).toContain('declared and not found: line 1: * * button.loud')
  })

  it('names an element by an attribute, with or without a value', async () => {
    const make = () => page(el('div', { 'data-slot': 'card' }, [el('p', { class: 'line' }, [text('a')])]))
    const after = make()
    recolour(after.document.children[0].children[0].children[0])
    for (const selector of ['[data-slot] > p', 'div[data-slot=card] p', 'div[data-slot="card"] > p.line', "[ data-slot = 'card' ] p"]) {
      expect((await compareOf(one(make()), one(after), `* color ${selector}\n`)).code).toBe(0)
    }
    expect((await compareOf(one(make()), one(after), '* color [data-slot=sheet] > p\n')).code).toBe(1)
  })

  // A rule's selector alone names it in any at-rules; with them, only there.
  it('narrows a rule line by the at-rules it gives', async () => {
    const at = (width) => [rule('.c', [['width', width]]), rule('.c', [['width', width]], ['@media (min-width: 48rem)'])]
    const narrowed = await compareOf(ruled(at('1px')), ruled(at('2px')), 'rules width @media (min-width: 48rem) › .c\n')
    expect(narrowed.lines.at(-1)).toBe('total: 2 differences, 1 declared, 1 not declared')
    const bare = await compareOf(ruled(at('1px')), ruled(at('2px')), 'rules width .c\n')
    expect(bare.code).toBe(0)
  })

  it('forgives a state come or gone only by #state or by * * *', async () => {
    const [was, is] = [{ states: { [STATE]: page(), 'settings.phone.light': page() } }, one(page())]
    expect((await compareOf(was, is, 'settings.* #state *\n')).code).toBe(0)
    expect((await compareOf(was, is, '* * *\n')).code).toBe(0)
    expect((await compareOf(was, is, 'settings.* * *\n')).code).toBe(1)
    expect((await compareOf(was, is, '*.light * *\n')).code).toBe(1)
    expect((await compareOf(was, is, 'settings.* #state body\n')).code).toBe(1)
  })

  it('counts a line as found when an earlier line already forgave its difference', async () => {
    const [was, is] = changed(() => el('p'), recolour)
    const result = await compareOf(one(page(was)), one(page(is)), '* color p\n* * *\n')
    expect(result.code).toBe(0)
    expect(result.lines.join('\n')).not.toContain('declared and not found')
  })
})

describe('a declared :nth-child, matched only where the element is printed from', () => {
  const list = (...words) => page(el('ul', { class: 'items' }, words.map((word) => el('li', { class: 'item' }, [text(word)]))))
  const itemsOf = (record) => record.document.children[0].children[0].children

  // The path printed for c is li.item:nth-child(3), its place before. After
  // an item put in at the top, b stands third, which does not fit b, whose
  // place is read before too.
  it('forgives only the element its pasted path was printed for', async () => {
    const before = list('a', 'b', 'c')
    const after = list('x', 'a', 'b', 'c')
    const [, , b, c] = after.document.children[0].children[0].children
    styled(b, { color: 'rgb(255, 0, 0)' })
    styled(c, { color: 'rgb(255, 0, 0)' })
    const printed = (await compareOf(one(before), one(after))).differences.find((line) => line.includes('nth-child(3)') && line.includes('color'))
    expect(printed).toBeDefined()
    const result = await compareOf(one(before), one(after), '* color html > body > ul.items > li.item:nth-child(3)\n')
    expect(result.lines.at(-1)).toBe('total: 3 differences, 1 declared, 2 not declared')
  })

  it('does not fit a pair by its place after', async () => {
    const after = list('x', 'a', 'b', 'c')
    recolour(itemsOf(after)[3])
    const result = await compareOf(one(list('a', 'b', 'c')), one(after), '* color li.item:nth-child(4)\n')
    expect(result.lines.at(-1)).toBe('declared and not found: line 1: * color li.item:nth-child(4)')
  })

  it('fits an element gone by its place before, and not the one that stands there after', async () => {
    const after = list('a', 'c')
    recolour(itemsOf(after)[1])
    const result = await compareOf(one(list('a', 'b', 'c')), one(after), '* * li.item:nth-child(2)\n')
    expect(result.differences).toEqual([
      '  dom    html > body > ul.items > li.item:nth-child(2)  #element: "present" → "absent"  [declared, line 1]',
      '  style  html > body > ul.items > li.item:nth-child(3)  color: "rgb(0, 0, 0)" → "rgb(255, 0, 0)"',
    ])
  })

  it('fits an element come by its place after, and not the one that stood there before', async () => {
    const after = list('a', 'x', 'b', 'c')
    recolour(itemsOf(after)[3])
    const result = await compareOf(one(list('a', 'b', 'c')), one(after), '* * li.item:nth-child(4)\n* * li.item:nth-child(2)\n')
    expect(result.differences).toEqual([
      '  dom    html > body > ul.items > li.item:nth-child(2)  #element: "absent" → "present"  [declared, line 2]',
      '  style  html > body > ul.items > li.item:nth-child(3)  color: "rgb(0, 0, 0)" → "rgb(255, 0, 0)"',
    ])
    expect(result.lines.at(-1)).toBe('declared and not found: line 1: * * li.item:nth-child(4)')
  })
})

describe('a line the format cannot read is refused', () => {
  it('refuses a selector it cannot read', async () => {
    await expect(compareOf(one(page()), one(page()), '* color button:hover\n')).rejects.toThrow()
  })

  it('names the file and the line, and ends 2 on the command line', async () => {
    const capture = await captureOf(one(page()))
    const file = await declareFileOf('# expected\n* color p\n* color a + b\n')
    const result = look('compare', capture, capture, '--declare', file)
    expect(result.code).toBe(2)
    expect(result.stderr).toContain(`${file}, line 3: cannot read "a + b"`)
    expect(result.stdout).toBe('')
  })

  it('takes a rule line whose selector is not one the format reads', async () => {
    const before = [rule(':root', [['--x', '1']]), rule('.a:hover, .b', [['color', 'red']])]
    const after = [rule(':root', [['--x', '2']]), rule('.a:hover, .b', [['color', 'blue']])]
    const result = await compareOf(ruled(before), ruled(after), 'rules --x :root\nrules color .a:hover, .b\n')
    expect(result.code).toBe(0)
  })
})
