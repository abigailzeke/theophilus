// What a user can read in a record, for the look tool's words: the
// elements laid out and drawn, and the drawn text of the page, or of any
// element, as one run.
//
// - An element is laid out unless it is head, script, style or template,
//   or inside one, or its display or an ancestor's is none, or it is
//   inside a select, whose options show only once it is opened, or inside
//   a details without open, but for that details' summary. It is drawn
//   where it is laid out and its visibility is visible.
// - A text node is drawn where the element it is in is drawn and neither
//   that element nor any above it has an opacity of 0. The placeholder of
//   an input or a textarea is drawn text on the same terms, where the
//   control's value is empty.
// - The drawn text of an element is its drawn text nodes and placeholders
//   in the order of the document, joined as they stand, with a space put
//   in at each boundary of an element laid out whose display is anything
//   but inline or contents, and at each br; then its white space made one
//   space and its ends trimmed.

const NOT_LAID_OUT = ['head', 'script', 'style', 'template']
const FLOWING = ['inline', 'contents']
const WITH_PLACEHOLDERS = ['input', 'textarea']

export class Reading {
  constructor(record) {
    const at = new Map(record.properties.map((name, index) => [name, index]))
    this.styleOf = (element, name) => element.style[at.get(name)]
    this.laidOut = new Set()
    this.drawn = new Set()
    this.placeholders = new Map()
    this.read(record.document, false)
  }

  // Reads an element, `faded` where one above it has an opacity of 0.
  read(element, faded) {
    if (NOT_LAID_OUT.includes(element.tag) || this.styleOf(element, 'display') === 'none') return
    this.laidOut.add(element)
    const visible = this.styleOf(element, 'visibility') === 'visible'
    const fades = faded || Number(this.styleOf(element, 'opacity')) === 0
    const showsText = visible && !fades
    if (visible) this.drawn.add(element)
    if (showsText && placeholderShown(element)) this.placeholders.set(element, element.attributes.placeholder)
    for (const child of shownChildren(element)) {
      if (child.tag) this.read(child, fades)
      else if (showsText) this.drawn.add(child)
    }
  }

  // The drawn elements, in the order of the document.
  drawnElements() {
    return [...this.drawn].filter((node) => node.tag)
  }

  // The drawn text of `element`, with what is inside `leaving` left out;
  // none where there is no element.
  runOf(element, leaving = null) {
    const pieces = []
    const walk = (node) => {
      if (!node.tag) {
        if (this.drawn.has(node)) pieces.push(node.text)
        return
      }
      if (!this.laidOut.has(node)) return
      const boundary = node.tag === 'br' || !FLOWING.includes(this.styleOf(node, 'display'))
      if (boundary) pieces.push(' ')
      if (node !== leaving) {
        if (this.placeholders.has(node)) pieces.push(this.placeholders.get(node))
        node.children.forEach(walk)
      }
      if (boundary) pieces.push(' ')
    }
    if (element) walk(element)
    return squeeze(pieces.join(''))
  }
}

function shownChildren(element) {
  if (element.tag === 'select') return []
  if (element.tag !== 'details' || Object.hasOwn(element.attributes, 'open')) return element.children
  const summary = element.children.find((child) => child.tag === 'summary')
  return summary ? [summary] : []
}

function placeholderShown(element) {
  const value = element.value ?? element.attributes.value ?? ''
  return WITH_PLACEHOLDERS.includes(element.tag) && Boolean(element.attributes.placeholder) && value === ''
}

export const squeeze = (text) => text.replace(/\s+/g, ' ').trim()
