// The differences a change expects, for `look.mjs compare --declare`, in a
// file a person writes, one to a line:
//
//   <state> <property> <element>
//
//   *.dark          color                  .composer-send
//   conversation.*  box                    *
//   *               border-top-left-radius main.names > form.names-form
//   rules           border-radius          .composer
//
// - state: a state's name, or a pattern in which * stands for any run of
//   characters; `rules` is the build's rule list, which * also covers.
// - property: a CSS property; an attribute; box; #text, #value, #checked
//   or #focus; #element, for an element come or gone; or * for any.
// - element: the rest of the line. For a state, a selector of tags, #ids,
//   .classes and :nth-child(n), joined by spaces or >, and ended by
//   ::before, ::after or ::placeholder for those, as the compare prints an
//   element; for the rule list, a rule's selector as the compare prints
//   it; or * for any element, rule or state.
//
// Blank lines, and lines that begin with #, are passed over.

import { readFile } from 'node:fs/promises'

export async function readDeclarations(file) {
  const lines = (await readFile(file, 'utf8')).split('\n')
  return lines.flatMap((line, index) => {
    const text = line.trim()
    if (!text || text.startsWith('#')) return []
    const [, state, property, element] = /^(\S+)\s+(\S+)\s+(.+)$/.exec(text) ?? []
    if (!element) throw new Error(`${file}, line ${index + 1}: write <state> <property> <element>`)
    return [{ line: index + 1, text, state: pattern(state), property, element, selector: parseSelector(element) }]
  })
}

// Whether a declaration expects a difference the compare found.
export function expects(declaration, difference) {
  if (!declaration.state.test(difference.state)) return false
  if (declaration.property !== '*' && declaration.property !== difference.property) return false
  if (declaration.element === '*') return true
  if (difference.kind === 'rule') return namesRule(declaration.element, difference.rule)
  return Boolean(difference.chain && declaration.selector && selects(declaration.selector, difference.chain, difference.pseudo))
}

// A rule is named by its selector.
function namesRule(selector, rule) {
  return selector === rule.selector
}

function pattern(text) {
  const escaped = text.split('*').map((part) => part.replace(/[.+?^${}()|[\]\\]/g, '\\$&'))
  return new RegExp(`^${escaped.join('.*')}$`)
}

const COMPOUND = /^(\*|[a-z][\w-]*)?((?:#[\w-]+|\.[\w-]+|:nth-child\(\d+\))*)(::(?:before|after|placeholder))?$/i

// The steps of a selector, outermost first, each with the combinator that
// joins it to the one before; null for one the format does not take.
function parseSelector(text) {
  const steps = []
  let combinator = ' '
  for (const part of text.replace(/\s*>\s*/g, ' > ').trim().split(/\s+/)) {
    if (part === '>') {
      combinator = '>'
      continue
    }
    const found = COMPOUND.exec(part)
    if (!found) return null
    const simple = found[2].match(/#[\w-]+|\.[\w-]+|:nth-child\(\d+\)/g) ?? []
    const nth = simple.find((each) => each.startsWith(':'))
    steps.push({
      combinator,
      tag: found[1] && found[1] !== '*' ? found[1].toLowerCase() : null,
      id: simple.find((each) => each.startsWith('#'))?.slice(1) ?? null,
      classes: simple.filter((each) => each.startsWith('.')).map((each) => each.slice(1)),
      nth: nth ? Number(nth.slice(':nth-child('.length, -1)) : null,
      pseudo: found[3] ?? null,
    })
    combinator = ' '
  }
  return steps.length ? steps : null
}

// Whether the selector's steps select the element at the end of `chain`,
// the element's steps from the root, or its pseudo-element `pseudo`.
function selects(steps, chain, pseudo) {
  if (steps.at(-1).pseudo !== (pseudo ?? null)) return false
  const fits = (step, node) =>
    (!step.tag || step.tag === node.tag) && (!step.id || step.id === node.id) && step.classes.every((name) => node.classes.includes(name)) && (!step.nth || step.nth === node.nth)
  const from = (step, node) => {
    if (!fits(steps[step], chain[node])) return false
    if (step === 0) return true
    if (steps[step].combinator === '>') return node > 0 && from(step - 1, node - 1)
    for (let above = node - 1; above >= 0; above -= 1) if (from(step - 1, above)) return true
    return false
  }
  return from(steps.length - 1, chain.length - 1)
}
