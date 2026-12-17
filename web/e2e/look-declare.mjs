// The differences a change expects, for `look.mjs compare --declare`, in a
// file a person writes, one to a line:
//
//   <state> <property> <element>
//
//   *.dark          color                  .composer-send
//   conversation.*  box                    *
//   *               border-top-left-radius main.names > form.names-form
//   *               [aria-expanded]        div.md\:flex-row > button[data-slot=trigger]
//   settings.*      #state                 *
//   rules           border-radius          @media (min-width: 48rem) › .composer
//
// - state: a state's name, or a pattern in which * stands for any run of
//   characters; `rules` is the build's rule list, which * also covers.
// - property: a CSS property; an attribute, in brackets, as [width]; box;
//   #text, #value, #checked or #focus; #element, for an element come or
//   gone; #state, for a state captured in one capture and not the other,
//   with * for its element; or * for any of these but #state.
// - element: the rest of the line, or * for any element, rule or state.
//   - On a line whose state is `rules`: a rule's selector, which names the
//     rule in any at-rules or none, or its path as the compare prints it,
//     the at-rules round it and its selector joined by ›.
//   - On any other line: a CSS selector, as the compare prints an
//     element's path. Its steps are joined by spaces or >. A step begins
//     with a tag, in the case it was recorded in, or *, or neither, and
//     goes on with any of #id, .class, [name], [name="value"] (quotes
//     optional for a plain word) and :nth-child(n); the last step may end
//     in a pseudo-element, such as ::before. Ids, classes, names and
//     values take CSS escapes, as in .w-1\/2. It names an element that it
//     selects as it was before or as it is after, but its :nth-child is
//     matched only where the compare prints the element from: before, or
//     after for an element come. Where the state pattern also covers
//     `rules`, it names a rule with this selector too, in any at-rules.
//
// `* * *` expects every difference, a state come or gone and the rule list
// among them. A line that expects no difference fails the compare. A
// selector the format cannot read is refused, by its file and line, before
// anything is compared.
//
// Blank lines, and lines that begin with #, are passed over.

import { readFile } from 'node:fs/promises'
import { Refusal } from './look-refusal.mjs'
import { parseSelector, selects } from './look-selector.mjs'

const RULES = 'rules'
const ANY = '*'

export async function readDeclarations(file) {
  const lines = (await readText(file)).split('\n')
  return lines.flatMap((line, index) => {
    const text = line.trim()
    if (!text || text.startsWith('#')) return []
    try {
      return [declaration(text, index + 1)]
    } catch (error) {
      throw new Refusal(`${file}, line ${index + 1}: ${error.message}`)
    }
  })
}

async function readText(file) {
  try {
    return await readFile(file, 'utf8')
  } catch (error) {
    throw new Refusal(`${file} cannot be read: ${error.message}`)
  }
}

function declaration(text, line) {
  const [, state, property, element] = /^(\S+)\s+(\S+)\s+(.+)$/.exec(text) ?? []
  if (!element) throw new Error('write <state> <property> <element>')
  const everything = state === ANY && property === ANY && element === ANY
  return { line, text, everything, state: pattern(state), property, element: subject(element, state) }
}

// What a line's element names: anything, for *; on a `rules` line, a rule,
// by its selector and the at-rules it gives; on any other line, the
// elements its selector selects, and a rule with that selector anywhere.
function subject(text, state) {
  if (text === ANY) return { any: true }
  const parts = text.split(' › ')
  if (state === RULES) return { rule: { around: parts.length > 1 ? parts.slice(0, -1) : null, selector: parts.at(-1) } }
  return { rule: { around: null, selector: text }, selector: parseSelector(text) }
}

function pattern(text) {
  const escaped = text.split('*').map((part) => part.replace(/[.+?^${}()|[\]\\]/g, '\\$&'))
  return new RegExp(`^${escaped.join('.*')}$`)
}

// Whether a declaration expects a difference the compare found.
export function expects(declaration, difference) {
  if (declaration.everything) return true
  return declaration.state.test(difference.state) && namesProperty(declaration.property, difference.property) && namesSubject(declaration.element, difference)
}

function namesProperty(declared, property) {
  return declared === property || (declared === ANY && property !== '#state')
}

function namesSubject(subject, difference) {
  if (subject.any) return true
  if (difference.kind === 'rule') return namesRule(subject.rule, difference.rule)
  if (difference.kind === 'state') return false
  const printed = difference.chains[0] ?? difference.chains[1]
  return Boolean(subject.selector) && difference.chains.some((chain) => chain && selects(subject.selector, chain, difference.pseudo, printed))
}

// A rule is named by its selector, and by the at-rules round it where the
// line gives them.
function namesRule(named, rule) {
  if (named.selector !== rule.selector) return false
  return named.around === null || (named.around.length === rule.around.length && named.around.every((each, index) => each === rule.around[index]))
}
