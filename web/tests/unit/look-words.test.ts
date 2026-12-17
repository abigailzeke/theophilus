// @ts-nocheck: the look tool is plain JavaScript run by Node, with no types.
// @vitest-environment node
//
// The look tool's words, from records made by hand: what a user can read
// and use, compared with no element paired, so that a page rebuilt in other
// elements and classes compares as equal while it keeps every word and
// control, each control named as an accessible name would be.

import { afterAll, describe, expect, it } from 'vitest'
import { PROPERTIES, captureOf, el, look, lookOf, page, removeFolders, styled, text, wordsOf } from './look-helpers'

afterAll(removeFolders)

const STATE = 'settings.phone.light'
const one = (record, state = STATE) => ({ states: { [state]: record } })
const p = (words) => el('p', {}, [text(words)])
const controlsIn = (result) => result.differences.filter((line) => line.startsWith('  control'))

// The controls `words` tells in a page holding `elements`, each as kind and
// name.
async function controlsOf(...elements) {
  const lines = controlsIn(await wordsOf(one(page(...elements)), one(page())))
  return lines.map((line) => /^ {2}control {2}(.+) {2}\d+ → 0$/.exec(line)[1])
}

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

describe('the words as one run', () => {
  const inline = (element) => styled(element, { display: 'inline' })
  const said = (...children) => one(page(el('p', {}, children)))

  // Chrome records the space between <b>Rowan</b> and " wants" as part of
  // the text node: with the space gone, the user reads "Rowanwants".
  it('tells two words run together when the space between them is lost', async () => {
    const result = await wordsOf(said(inline(el('b', {}, [text('Rowan')])), text(' wants to run')), said(inline(el('b', {}, [text('Rowan')])), text('wants to run')))
    expect(result.code).toBe(1)
    expect(result.differences).toEqual(['  word     "Rowan"  1 → 0', '  word     "wants"  1 → 0', '  word     "Rowanwants"  0 → 1'])
  })

  it('finds nothing when a sentence is split across elements with the same words', async () => {
    const result = await wordsOf(one(page(el('p', {}, [text('Expires in 9:30')]))), one(page(el('p', {}, [text('Expires in '), el('span', {}, [text('9:30')])]))))
    expect(result.differences).toEqual([])
  })

  it('joins the text of an inline element, or one of display contents, to its neighbours as it stands', async () => {
    const whole = said(text('Expires'))
    expect((await wordsOf(whole, said(text('Ex'), inline(el('span', {}, [text('pi')])), text('res')))).code).toBe(0)
    expect((await wordsOf(whole, said(text('Ex'), styled(el('span', {}, [text('pi')]), { display: 'contents' }), text('res')))).code).toBe(0)
  })

  it('puts a space at each boundary of an element of any other display', async () => {
    for (const display of ['block', 'inline-block', 'flex', 'list-item']) {
      const result = await wordsOf(said(text('Expires')), said(text('Ex'), styled(el('span', {}, [text('pi')]), { display }), text('res')))
      expect(result.differences, display).toEqual(['  word     "Expires"  1 → 0', '  word     "Ex"  0 → 1', '  word     "pi"  0 → 1', '  word     "res"  0 → 1'])
    }
  })

  it('puts a space at a br, and keeps a space that stands alone between inline elements', async () => {
    const result = await wordsOf(said(text('Rowan wants to run')), said(inline(el('b', {}, [text('Rowan')])), text(' '), inline(el('i', {}, [text('wants')])), text('to'), inline(el('br')), text('run')))
    expect(result.differences).toEqual(['  word     "wants"  1 → 0', '  word     "to"  1 → 0', '  word     "wantsto"  0 → 1'])
  })
})

describe('what is closed', () => {
  // Chrome records a closed select's options, and what a closed details
  // holds, with display block and visibility visible, though no user sees
  // them until they are opened.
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

  it('reads what an open details holds', async () => {
    const before = page(el('details', { open: '' }, [el('summary', {}, [text('Show all')]), el('pre', {}, [text('rm -rf build')])]))
    const after = page(el('details', { open: '' }, [el('summary', {}, [text('Show all')])]))
    expect((await wordsOf(one(before), one(after))).differences).toEqual(['  word     "rm"  1 → 0', '  word     "-rf"  1 → 0', '  word     "build"  1 → 0'])
  })

  it('counts no control a closed details holds, but for its summary', async () => {
    const closed = page(el('details', {}, [el('summary', {}, [text('More')]), el('button', {}, [text('Run')])]))
    expect(controlsIn(await wordsOf(one(closed), one(page())))).toEqual(['  control  summary "More"  1 → 0'])
  })

  it('reads no option of a select as a word', async () => {
    const select = (...names) => page(el('select', { 'aria-label': 'Model' }, names.map((name) => el('option', {}, [text(name)]))))
    expect((await wordsOf(one(select('Opus', 'Haiku')), one(select('Opus', 'Sonnet')))).code).toBe(0)
  })
})

describe('what no user sees, and a control\'s state', () => {
  // Chrome records a word at opacity 0 with display block and visibility
  // visible.
  it('leaves out a word drawn at opacity 0', async () => {
    const properties = ['display', 'visibility', 'opacity']
    const node = (tag, opacity, children = []) => ({ tag, attributes: {}, style: ['block', 'visible', opacity], box: [0, 0, 10, 10], children })
    const record = (opacity) => ({ properties, document: node('html', '1', [node('body', '1', [node('p', opacity, [text('Saved')])])]) })
    expect((await wordsOf(one(record('1')), one(record('0')))).code).toBe(1)
  })

  it('leaves out a word inside an element at opacity 0, but counts a control there', async () => {
    const faded = styled(el('div', {}, [el('section', {}, [p('Saved'), el('button', { 'aria-label': 'Undo' }, [text('Undo')])])]), { opacity: '0' })
    const result = await wordsOf(one(page(faded)), one(page()))
    expect(result.differences).toEqual(['  control  button "Undo"  1 → 0'])
  })

  it('reads a placeholder as drawn text where its control\'s value is empty', async () => {
    const field = (value) => page(el('input', { placeholder: 'Where to?' }, [], { value }))
    expect((await wordsOf(one(field('')), one(page()))).differences.filter((line) => line.startsWith('  word'))).toEqual(['  word     "Where"  1 → 0', '  word     "to?"  1 → 0'])
    expect((await wordsOf(one(field('Siena')), one(page()))).differences.filter((line) => line.startsWith('  word'))).toEqual([])
  })

  // A control is told by its kind, its name and its state.
  it('tells a checkbox ticked before and not after', async () => {
    const box = (checked) => page(el('input', { type: 'checkbox', 'aria-label': 'Allow all shell commands' }, [], { checked }))
    expect((await wordsOf(one(box(true)), one(box(false)))).code).toBe(1)
  })

  it('tells a switch turned on as the control it was gone and the control it is come', async () => {
    const shell = (on) => page(el('button', { role: 'switch', 'aria-checked': String(on) }, [text('Allow all shell commands')]))
    expect((await wordsOf(one(shell(false)), one(shell(true)))).differences).toEqual([
      '  control  switch "Allow all shell commands" not checked  1 → 0',
      '  control  switch "Allow all shell commands" checked  0 → 1',
    ])
  })

  it('tells a control with each state it has', async () => {
    expect(
      await controlsOf(
        el('input', { type: 'checkbox', 'aria-label': 'Always allow' }, [], { checked: true }),
        el('input', { type: 'radio', 'aria-label': 'Dark', 'aria-checked': 'true' }, [], { checked: false }),
        el('button', { role: 'switch', 'aria-checked': 'true' }, [text('Shell')]),
        el('button', { role: 'switch', 'aria-checked': 'false' }, [text('Connectors')]),
        el('button', { 'aria-pressed': 'true' }, [text('Bold')]),
        el('button', { 'aria-pressed': 'false' }, [text('Italic')]),
        el('button', { 'aria-expanded': 'true' }, [text('More')]),
        el('button', { 'aria-expanded': 'false' }, [text('Less')]),
        el('button', { disabled: '' }, [text('Allow')]),
        el('button', { 'aria-disabled': 'true', 'aria-expanded': 'false' }, [text('Update now')]),
        el('button', { 'aria-disabled': 'false', 'aria-checked': 'mixed' }, [text('Deny')]),
      ),
    ).toEqual([
      'input type=checkbox "Always allow" checked',
      'input type=radio "Dark" not checked',
      'switch "Shell" checked',
      'switch "Connectors" not checked',
      'button "Bold" pressed',
      'button "Italic" not pressed',
      'button "More" expanded',
      'button "Less" not expanded',
      'button "Allow" held',
      'button "Update now" not expanded, held',
      'button "Deny"',
    ])
  })
})

describe('the name of a control', () => {
  it('is the first of its sources that is not empty, in their order', async () => {
    const sources = [
      ['aria-labelledby', 'From the heading'],
      ['aria-label', 'From aria-label'],
      ['label', 'From the label'],
      ['text', 'From its text'],
      ['placeholder', 'From placeholder'],
      ['alt', 'From alt'],
      ['title', 'From title'],
      ['value', 'From value'],
    ]
    const control = (given) => {
      const attributes = { id: 'field' }
      if (given.includes('aria-labelledby')) attributes['aria-labelledby'] = 'heading'
      if (given.includes('aria-label')) attributes['aria-label'] = 'From aria-label'
      for (const name of ['placeholder', 'alt', 'title', 'value']) if (given.includes(name)) attributes[name] = `From ${name}`
      const children = given.includes('text') ? [text('From its text')] : []
      return [el('h2', { id: 'heading' }, [text('From the heading')]), ...(given.includes('label') ? [el('label', { for: 'field' }, [text('From the label')])] : []), el('button', attributes, children)]
    }
    for (const [index, [, name]] of sources.entries()) {
      const given = sources.slice(index).map(([source]) => source)
      expect(await controlsOf(...control(given))).toEqual([`button ${JSON.stringify(name)}`])
    }
  })

  it('reads aria-labelledby as the drawn text of each element it names, in the order given', async () => {
    const named = await controlsOf(
      el('span', { id: 'first' }, [text('Saved')]),
      el('span', { id: 'second' }, [el('b', {}, [text('permissions')]), text(' list')]),
      styled(el('span', { id: 'unseen' }, [text('Hidden')]), { display: 'none' }),
      el('button', { 'aria-labelledby': 'second  missing unseen first', 'aria-label': 'Not this' }, [text('Nor this')]),
    )
    expect(named).toEqual(['button "permissions list Saved"'])
  })

  it('reads a label by its for, and a label the control is inside, without the control\'s own text', async () => {
    const named = await controlsOf(
      el('label', { for: 'name' }, [text('Your name')]),
      el('input', { id: 'name', placeholder: 'Ines' }),
      el('label', {}, [el('input', { type: 'radio', value: 'light' }), text(' Light ')]),
      el('label', {}, [text('Model'), el('select', { 'aria-describedby': 'x' }, [el('option', {}, [text('Opus')])])]),
      el('label', { for: 'both' }, [text('Shell')]),
      el('label', {}, [el('button', { id: 'both', role: 'switch' }, [text('Off')]), text('commands')]),
    )
    expect(named).toEqual(['input type=text "Your name"', 'input type=radio "Light"', 'select "Model"', 'switch "Shell commands"'])
  })

  it('does not name a select by its options', async () => {
    const options = () => [el('option', { value: 'opus' }, [text('Opus')]), el('option', { value: 'haiku' }, [text('Haiku')])]
    const named = await controlsOf(el('select', { title: 'Model' }, options()), el('select', {}, options(), { value: 'haiku' }))
    expect(named).toEqual(['select "Model"', 'select "haiku"'])
  })

  it('takes a live value before the attribute, and an empty name where there is none', async () => {
    expect(await controlsOf(el('textarea', { 'aria-label': ' ', value: 'Old' }, [], { value: 'Draft' }), el('button'))).toEqual(['textarea "Draft"', 'button ""'])
  })
})

describe('the controls', () => {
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

  it('leaves out an input or select a component renders beside itself, marked aria-hidden', async () => {
    const before = page(
      el('button', { role: 'checkbox', 'aria-checked': 'true' }, [text('Always allow')]),
      el('input', { type: 'checkbox', 'aria-hidden': 'true', tabindex: '-1', name: 'always', value: 'on' }),
      el('button', { role: 'combobox' }, [text('Opus')]),
      el('select', { 'aria-hidden': 'true', tabindex: '-1', name: 'model' }, [el('option', {}, [text('Opus')])]),
      el('input', { type: 'checkbox', 'aria-hidden': 'false', 'aria-label': 'Kept' }),
    )
    expect(controlsIn(await wordsOf(one(before), one(page())))).toEqual([
      '  control  checkbox "Always allow" checked  1 → 0',
      '  control  combobox "Opus"  1 → 0',
      '  control  input type=checkbox "Kept"  1 → 0',
    ])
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
    const refused = look('words', same, unfinished)
    expect(refused.code).toBe(2)
    expect(refused.stderr).toContain(`${unfinished}: look.json does not mark it finished`)
  })

  it('refuses a capture of no states, and an --only that matches no state in either capture', async () => {
    const same = await captureOf(one(page(p('a'))))
    const nothing = await captureOf({ states: {} })
    const refused = look('words', same, nothing)
    expect(refused.code).toBe(2)
    expect(refused.stderr).toContain(`${nothing}: look.json lists no states`)
    const unmatched = look('words', same, same, '--only', 'conversaton')
    expect(unmatched.code).toBe(2)
    expect(unmatched.stderr).toContain('--only conversaton matches no state in either capture')
  })

  it('does not pass an --only that matches no state', async () => {
    const outcome = await wordsOf(one(page(p('Hello'))), one(page(p('Goodbye'))), /conversaton/).then(
      (result) => result.code,
      () => 'refused',
    )
    expect(outcome).not.toBe(0)
  })
})
