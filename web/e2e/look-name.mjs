// A control's name in the look tool's words, read as an accessible name
// would be: the first of these that is not empty, its white space made one
// space and its ends trimmed.
//
// 1. aria-labelledby: the drawn text of the elements it names by id, in the
//    order given, joined by a space.
// 2. aria-label.
// 3. Its labels: each label whose for is the control's id, and each label
//    the control is inside, in the order of the document, as their drawn
//    text without the control's own, joined by a space.
// 4. Its own drawn text, but not a select's, whose options are not its name.
// 5. placeholder, alt, title, and value, the live value where the record
//    holds one, in that order.
//
// The drawn text of an element is the text of the drawn text nodes inside
// it, joined by a space.

const SOURCES = [
  (control, page) => idsIn(control.attributes['aria-labelledby']).map((id) => page.textOf(page.byId.get(id))).join(' '),
  (control) => control.attributes['aria-label'],
  (control, page) => page.labelsOf(control).map((label) => page.textOf(label, control)).join(' '),
  (control, page) => (control.tag === 'select' ? '' : page.textOf(control)),
  (control) => control.attributes.placeholder,
  (control) => control.attributes.alt,
  (control) => control.attributes.title,
  (control) => control.value ?? control.attributes.value,
]

// A function that names a control of `document`, whose drawn text nodes
// are those in `drawn`.
export function namer(document, drawn) {
  const page = new Page(document, drawn)
  return (control) => SOURCES.map((source) => squeeze(source(control, page) ?? '')).find(Boolean) ?? ''
}

export const squeeze = (text) => text.replace(/\s+/g, ' ').trim()

const idsIn = (value) => (value ?? '').split(/\s+/).filter(Boolean)

// A record's document, read once: the first element with each id, the
// labels in the order of the document, and each node's parent.
class Page {
  constructor(document, drawn) {
    this.drawn = drawn
    this.byId = new Map()
    this.labels = []
    this.parents = new Map()
    this.read(document)
  }

  read(element) {
    const { id } = element.attributes
    if (id && !this.byId.has(id)) this.byId.set(id, element)
    if (element.tag === 'label') this.labels.push(element)
    for (const child of element.children) {
      this.parents.set(child, element)
      if (child.tag) this.read(child)
    }
  }

  labelsOf(control) {
    const around = new Set(this.ancestorsOf(control))
    const { id } = control.attributes
    return this.labels.filter((label) => (id && label.attributes.for === id) || around.has(label))
  }

  ancestorsOf(node) {
    const found = []
    for (let above = this.parents.get(node); above; above = this.parents.get(above)) found.push(above)
    return found
  }

  // The drawn text inside `element`, but for any inside `leaving`; none
  // where there is no element.
  textOf(element, leaving = null) {
    const texts = []
    const walk = (node) => {
      if (node === leaving) return
      if (node.tag) node.children.forEach(walk)
      else if (this.drawn.has(node)) texts.push(node.text)
    }
    if (element) walk(element)
    return texts.join(' ')
  }
}
