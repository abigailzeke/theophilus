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
// The drawn text of an element is one run, as look-reading.mjs reads it.

import { squeeze } from './look-reading.mjs'

const SOURCES = [
  (control, page) => idsIn(control.attributes['aria-labelledby']).map((id) => page.reading.runOf(page.byId.get(id))).join(' '),
  (control) => control.attributes['aria-label'],
  (control, page) => page.labelsOf(control).map((label) => page.reading.runOf(label, control)).join(' '),
  (control, page) => (control.tag === 'select' ? '' : page.reading.runOf(control)),
  (control) => control.attributes.placeholder,
  (control) => control.attributes.alt,
  (control) => control.attributes.title,
  (control) => control.value ?? control.attributes.value,
]

// A function that names a control of `document`, whose drawn text is read
// by `reading`.
export function namer(document, reading) {
  const page = new Page(document, reading)
  return (control) => SOURCES.map((source) => squeeze(source(control, page) ?? '')).find(Boolean) ?? ''
}

const idsIn = (value) => (value ?? '').split(/\s+/).filter(Boolean)

// A record's document, read once: the first element with each id, the
// labels in the order of the document, and each node's parent.
class Page {
  constructor(document, reading) {
    this.reading = reading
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
}
