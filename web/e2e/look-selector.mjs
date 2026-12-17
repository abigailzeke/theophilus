// The selectors of the look tool: the compare prints an element's path as
// one, and a declare file names elements by one. A selector is steps joined
// by a space or >. A step begins with a tag (in the case it was recorded
// in), *, or neither, and goes on with any of #id, .class, [name],
// [name="value"] (quotes optional for a plain word) and :nth-child(n); the
// last step may end in a pseudo-element, such as ::before. Names and
// values carry CSS escapes.

// A name as CSS.escape gives it, so that any id or class can stand in a
// selector.
export function cssEscape(name) {
  const characters = [...name]
  const escaped = characters.map((character, index) => {
    const code = character.codePointAt(0)
    const digit = /\d/.test(character)
    if (code === 0) return '�'
    if (code <= 0x1f || code === 0x7f || (index === 0 && digit) || (index === 1 && digit && characters[0] === '-')) return `\\${code.toString(16)} `
    if (index === 0 && character === '-' && characters.length === 1) return '\\-'
    if (code >= 0x80 || /[\w-]/.test(character)) return character
    return `\\${character}`
  })
  return escaped.join('')
}

// The steps of a selector, outermost first, each with the combinator that
// joins it to the one before. Throws, saying where, at anything else.
export function parseSelector(text) {
  const reader = new Reader(text)
  const steps = [{ combinator: ' ', ...compound(reader) }]
  while (!reader.done()) {
    const spaced = reader.skipSpace()
    if (reader.done()) break
    const combinator = reader.take('>') ? '>' : ' '
    if (combinator === ' ' && !spaced) reader.fail('a space or >')
    reader.skipSpace()
    steps.push({ combinator, ...compound(reader) })
  }
  if (steps.slice(0, -1).some((step) => step.pseudo)) throw new Error(`cannot read "${text}": a pseudo-element ends the last step only`)
  return steps
}

// Whether the steps select the element at the end of `chain`, its steps
// from the root, or its pseudo-element `pseudo`. Each step of a chain has
// the element's tag, attributes, classes and place among its siblings.
// A place is read from `places`, a chain as long as `chain`: the same
// element's steps in another capture.
export function selects(steps, chain, pseudo, places = chain) {
  if (steps.at(-1).pseudo !== (pseudo ?? null)) return false
  const from = (step, node) => {
    if (!fits(steps[step], chain[node], places[node])) return false
    if (step === 0) return true
    if (steps[step].combinator === '>') return node > 0 && from(step - 1, node - 1)
    for (let above = node - 1; above >= 0; above -= 1) if (from(step - 1, above)) return true
    return false
  }
  return from(steps.length - 1, chain.length - 1)
}

// Whether one step fits one element's step, its place read from `place`.
export function fits(step, node, place = node) {
  return (
    (!step.tag || step.tag === node.tag) &&
    step.classes.every((name) => node.classes.includes(name)) &&
    step.attributes.every(({ name, value }) => Object.hasOwn(node.attributes, name) && (value === null || node.attributes[name] === value)) &&
    (!step.nth || step.nth === place.nth)
  )
}

// One step: its tag, classes, attributes (an #id among them, as [id]), place
// and pseudo-element, each null or empty where the step does not name it.
function compound(reader) {
  const step = { tag: null, classes: [], attributes: [], nth: null, pseudo: null }
  const start = reader.at
  if (!reader.take('*') && reader.atName()) step.tag = reader.name()
  while (!step.pseudo) {
    if (reader.take('#')) step.attributes.push({ name: 'id', value: reader.name() })
    else if (reader.take('.')) step.classes.push(reader.name())
    else if (reader.take('[')) step.attributes.push(attribute(reader))
    else if (reader.take(':nth-child(')) step.nth = reader.number(')')
    else if (reader.take('::')) step.pseudo = `::${reader.name()}`
    else break
  }
  if (reader.at === start) reader.fail('a tag, *, #id, .class, [attribute], :nth-child(n) or a pseudo-element')
  return step
}

function attribute(reader) {
  reader.skipSpace()
  const name = reader.name()
  reader.skipSpace()
  let value = null
  if (reader.take('=')) {
    reader.skipSpace()
    value = reader.atQuote() ? reader.quoted() : reader.name()
    reader.skipSpace()
  }
  reader.expect(']')
  return { name, value }
}

const SPACE = /[ \t\n\r\f]/
const NAME = /[\w-]/

// A selector read one character at a time, with CSS's escapes and quotes.
class Reader {
  constructor(text) {
    this.text = text
    this.at = 0
  }

  done() {
    return this.at >= this.text.length
  }

  next() {
    return this.done() ? '' : String.fromCodePoint(this.text.codePointAt(this.at))
  }

  take(expected) {
    if (!this.text.startsWith(expected, this.at)) return false
    this.at += expected.length
    return true
  }

  expect(expected) {
    if (!this.take(expected)) this.fail(`"${expected}"`)
  }

  skipSpace() {
    const start = this.at
    while (SPACE.test(this.next())) this.at += 1
    return this.at > start
  }

  atName() {
    const next = this.next()
    return next === '\\' || NAME.test(next) || next.codePointAt(0) >= 0x80
  }

  atQuote() {
    return this.next() === '"' || this.next() === "'"
  }

  name() {
    let name = ''
    while (!this.done() && this.atName()) name += this.next() === '\\' ? this.escape() : this.character()
    if (!name) this.fail('a name')
    return name
  }

  quoted() {
    const quote = this.character()
    let value = ''
    while (!this.done() && this.next() !== quote) value += this.next() === '\\' ? this.escape() : this.character()
    this.expect(quote)
    return value
  }

  number(end) {
    const digits = /^\d+/.exec(this.text.slice(this.at))?.[0]
    if (!digits) this.fail('a number')
    this.at += digits.length
    this.expect(end)
    return Number(digits)
  }

  character() {
    const character = this.next()
    this.at += character.length
    return character
  }

  // A backslash and the character it stands for: up to six hex digits and
  // one white space after them, or any other character but a line's end.
  escape() {
    this.at += 1
    const hex = /^[\da-f]{1,6}/i.exec(this.text.slice(this.at))?.[0]
    if (!hex) {
      if (this.done() || /[\n\r\f]/.test(this.next())) this.fail('an escaped character')
      return this.character()
    }
    this.at += hex.length
    if (SPACE.test(this.next())) this.at += 1
    const code = parseInt(hex, 16)
    return code === 0 || (code >= 0xd800 && code <= 0xdfff) || code > 0x10ffff ? '�' : String.fromCodePoint(code)
  }

  fail(expected) {
    throw new Error(`cannot read "${this.text}" at character ${this.at + 1}: expected ${expected}`)
  }
}
