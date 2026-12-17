// The look tool's words: what a user can read and use, compared between two
// finished captures with no element paired, for a screen rebuilt with a
// new DOM. For each state in both it tells the words and the controls in
// one capture and not the other, counted, so that a word used twice before
// and once after is one difference.
//
// - A word is the text of a drawn text node, its runs of white space made
//   one space and its ends trimmed; an empty one is left out. A text node
//   is drawn unless it is inside head, script, style or template, or
//   inside an element whose display is none, or the element it is in is
//   not visible.
// - A control is a drawn a with an href, button, input but for
//   type=hidden, select, textarea or summary, or a drawn element with one
//   of the ROLES; but not an input or select marked aria-hidden="true" on
//   itself, such as the native field a component renders beside its own
//   control for a form, hidden from sight and from assistive technology.
//   A control is told as its role, or else its tag, with an input's type;
//   and its name, as look-name.mjs reads it.

import { openCapture } from './look-folder.mjs'
import { namer, squeeze } from './look-name.mjs'
import { Refusal } from './look-refusal.mjs'

const NOT_DRAWN = ['head', 'script', 'style', 'template']
const CONTROLS = ['button', 'select', 'textarea', 'summary']
const NATIVE_FIELDS = ['input', 'select']
const ROLES = ['button', 'link', 'checkbox', 'radio', 'switch', 'tab', 'menuitem', 'menuitemradio', 'menuitemcheckbox', 'option', 'combobox', 'textbox', 'slider']

// Prints the differences, and returns 1 when there is any, else 0. `only`
// keeps the states whose names it matches, and is refused where it matches
// none.
export async function words(before, after, only = /./) {
  const [was, is] = await Promise.all([openCapture(before), openCapture(after)])
  const states = [...new Set([...was.states, ...is.states])].filter((state) => only.test(state)).sort()
  if (!states.length) throw new Refusal(`--only ${only.source} matches no state in either capture`)
  let total = 0
  for (const state of states) {
    const lines = await stateDifferences(state, was, is)
    const number = lines.reduce((sum, line) => sum + line.count, 0)
    total += number
    console.log(`${state}: ${count(number)}`)
    for (const line of lines) console.log(`  ${line.text}`)
  }
  console.log(`total: ${count(total)}`)
  return total ? 1 : 0
}

async function stateDifferences(state, was, is) {
  const [before, after] = [was.states.includes(state), is.states.includes(state)]
  if (!before || !after) return [{ count: 1, text: `state    ${before ? 'captured' : 'absent'} → ${after ? 'captured' : 'absent'}` }]
  const [old, now] = [readable(await was.record(state)), readable(await is.record(state))]
  return [...counted('word', old.words, now.words), ...counted('control', old.controls, now.controls)]
}

// Each item whose count differs between the two lists, told with both
// counts, as many differences as the counts are apart.
function counted(kind, before, after) {
  const [old, now] = [tally(before), tally(after)]
  return [...new Set([...old.keys(), ...now.keys()])]
    .filter((item) => old.get(item) !== now.get(item))
    .map((item) => {
      const [was, is] = [old.get(item) ?? 0, now.get(item) ?? 0]
      return { count: Math.abs(was - is), text: `${kind.padEnd(7)}  ${item}  ${was} → ${is}` }
    })
}

function tally(items) {
  const counts = new Map()
  for (const item of items) counts.set(item, (counts.get(item) ?? 0) + 1)
  return counts
}

// A state's words and controls, in the order of its document, each told as
// it prints.
function readable(record) {
  const drawn = [...drawnNodes(record.document, styleReader(record.properties))]
  const nameOf = namer(record.document, new Set(drawn))
  return {
    words: drawn.filter((node) => !node.tag).map((node) => JSON.stringify(squeeze(node.text))),
    controls: drawn.filter((node) => node.tag && isControl(node)).map((node) => `${kindOf(node)} ${JSON.stringify(nameOf(node))}`),
  }
}

// The drawn elements and the drawn text nodes with words in them, under
// `element` and the element itself, in the order of the document.
function* drawnNodes(element, styleOf) {
  if (NOT_DRAWN.includes(element.tag) || styleOf(element, 'display') === 'none') return
  const visible = styleOf(element, 'visibility') === 'visible'
  if (visible) yield element
  for (const child of element.children) {
    if (child.tag) yield* drawnNodes(child, styleOf)
    else if (visible && squeeze(child.text)) yield child
  }
}

function isControl(node) {
  const { tag, attributes } = node
  if (NATIVE_FIELDS.includes(tag) && attributes['aria-hidden'] === 'true') return false
  if (ROLES.includes(attributes.role)) return true
  if (tag === 'a') return Object.hasOwn(attributes, 'href')
  if (tag === 'input') return inputType(node) !== 'hidden'
  return CONTROLS.includes(tag)
}

function kindOf(node) {
  if (node.attributes.role) return node.attributes.role
  return node.tag === 'input' ? `input type=${inputType(node)}` : node.tag
}

const inputType = (node) => (node.attributes.type ?? 'text').toLowerCase()

function styleReader(properties) {
  const at = new Map(properties.map((name, index) => [name, index]))
  return (element, name) => element.style[at.get(name)]
}

const count = (number) => `${number} ${number === 1 ? 'difference' : 'differences'}`
