// The look tool's compare: every difference between two captures. A state
// captured in one and not the other; in a state's DOM, an element or a
// text come or gone, or an attribute, a text or a control's state changed;
// an element's computed style, property by property; its box; and in the
// rule list, a rule moved, come, gone, or a declaration changed.
//
// The two documents are walked together from the root, and the children of
// each pair of elements are paired in two passes: first those alike all
// the way down, in all but style and box; then, in each gap between two
// such pairs, those of the same tag and id. So an element put in, taken out
// or moved is one difference at its own place, and the rest are still
// compared with their own. Every difference of a pair is told at the
// element's path in the capture before; an element come, at its path in
// the capture after. A path is a CSS selector, and an attribute is told as
// [name].

import { readdir, readFile } from 'node:fs/promises'
import path from 'node:path'
import zlib from 'node:zlib'
import { expects, readDeclarations } from './look-declare.mjs'
import { cssEscape, fits } from './look-selector.mjs'

const RECORD = '.json.br'

// Prints the differences, and returns 1 when any is not declared or a
// declared line expects none, else 0.
export async function compare(before, after, declareFile) {
  const declarations = declareFile ? await readDeclarations(declareFile) : []
  await sameChrome(before, after)
  const states = union(await statesIn(before), await statesIn(after)).sort()
  const differences = []
  for (const state of states) differences.push(...stateDifferences(state, await readRecord(before, state), await readRecord(after, state)))
  differences.push(...ruleDifferences(await readRecord(before, 'rules'), await readRecord(after, 'rules')))
  for (const difference of differences) difference.declared = declarations.find((declaration) => expects(declaration, difference)) ?? null
  const stale = declarations.filter((declaration) => !differences.some((difference) => expects(declaration, difference)))
  report([...states, 'rules'], differences, stale)
  return differences.some((difference) => !difference.declared) || stale.length ? 1 : 0
}

function stateDifferences(state, before, after) {
  if (before && after) return recordDifferences(state, before, after)
  return [{ state, kind: 'state', property: '#state', before: before ? 'captured' : 'absent', after: after ? 'captured' : 'absent' }]
}

// Each difference holds its chains, the element's steps from the root in
// the capture before and in the capture after, null where it is not there.
function recordDifferences(state, before, after) {
  const found = []
  const alike = likenesses(before.document, after.document)
  const properties = union(before.properties, after.properties)
  const [beforeAt, afterAt] = [positions(before.properties), positions(after.properties)]
  const add = (kind, chains, pseudo, property, was, is) =>
    found.push({ state, kind, chains, pseudo, element: pathOf(chains[0] ?? chains[1], pseudo), property, before: was, after: is })

  function styles(chains, pseudo, was, is) {
    for (const name of properties) {
      const [old, now] = [was[beforeAt.get(name)], is[afterAt.get(name)]]
      if (old !== now) add('style', chains, pseudo, name, old, now)
    }
  }

  function pair(was, is, chains) {
    for (const name of union(Object.keys(was.attributes), Object.keys(is.attributes))) {
      if (was.attributes[name] !== is.attributes[name]) add('dom', chains, null, `[${name}]`, was.attributes[name], is.attributes[name])
    }
    for (const field of ['value', 'checked', 'focus']) {
      if (was[field] !== is[field]) add('dom', chains, null, `#${field}`, was[field], is[field])
    }
    styles(chains, null, was.style, is.style)
    for (const pseudo of union(Object.keys(was.pseudo ?? {}), Object.keys(is.pseudo ?? {}))) {
      const [old, now] = [was.pseudo?.[pseudo], is.pseudo?.[pseudo]]
      if (old && now) styles(chains, pseudo, old, now)
      else add('dom', chains, pseudo, '#element', old ? 'present' : 'absent', now ? 'present' : 'absent')
    }
    if (was.box.some((value, index) => value !== is.box[index])) add('box', chains, null, 'box', was.box.join(', '), is.box.join(', '))
    children(was, is, chains)
  }

  function children(was, is, chains) {
    const [beforeChain, afterChain] = chains
    const [beforeSteps, afterSteps] = [stepsOf(was.children), stepsOf(is.children)]
    for (const [i, j] of pairChildren(was.children, is.children, alike)) {
      const [a, b] = [was.children[i], is.children[j]]
      if (!(a ?? b).tag) {
        if (a?.text !== b?.text) add('dom', chains, null, '#text', a?.text, b?.text)
        continue
      }
      const childChains = [a ? [...beforeChain, beforeSteps.get(a)] : null, b ? [...afterChain, afterSteps.get(b)] : null]
      if (a && b) pair(a, b, childChains)
      else add('dom', childChains, null, '#element', a ? 'present' : 'absent', b ? 'present' : 'absent')
    }
  }

  const root = (record) => [stepsOf([record.document]).get(record.document)]
  pair(before.document, after.document, [root(before), root(after)])
  return found
}

// A number for each node of the documents, the same for two nodes alike all
// the way down: in tag, attributes, text, value, checked state and focus,
// theirs and those of every node inside them.
function likenesses(...documents) {
  const numbers = new Map()
  const of = new Map()
  const element = (node) => [node.tag, Object.entries(node.attributes).sort(([a], [b]) => (a < b ? -1 : 1)), node.value, node.checked, node.focus, node.children.map(visit)]
  const visit = (node) => {
    const signature = JSON.stringify(node.tag ? element(node) : node.text)
    if (!numbers.has(signature)) numbers.set(signature, numbers.size)
    of.set(node, numbers.get(signature))
    return numbers.get(signature)
  }
  documents.forEach(visit)
  return (node) => of.get(node)
}

// The children of a pair, paired in two passes: the longest common
// subsequence by likeness, then, in each gap between two of its pairs, the
// longest common subsequence by tag and id.
function pairChildren(before, after, alike) {
  const pairs = []
  let gap = []
  for (const [i, j] of align(before.map(alike), after.map(alike))) {
    if (i === undefined || j === undefined) {
      gap.push([i, j])
    } else {
      pairs.push(...pairGap(gap, before, after), [i, j])
      gap = []
    }
  }
  return [...pairs, ...pairGap(gap, before, after)]
}

function pairGap(gap, before, after) {
  const was = gap.flatMap(([i]) => (i === undefined ? [] : [i]))
  const is = gap.flatMap(([, j]) => (j === undefined ? [] : [j]))
  const tagAndId = (node) => (node.tag ? `${node.tag}#${node.attributes.id ?? ''}` : '#text')
  return align(
    was.map((i) => tagAndId(before[i])),
    is.map((j) => tagAndId(after[j])),
  ).map(([i, j]) => [was[i], is[j]])
}

// The rule lists' differences, step by step: the rules of each list not in
// the other whole and in order; of those, a rule in both, which moved; then
// a rule with the same at-rules and selector in both, whose declarations
// changed; and the rest, gone or come. A rule that moved and changed is
// told as changed.
function ruleDifferences(before, after) {
  const keys = (key) => [before.map(key), after.map(key)]
  const [wholes, places] = [keys((rule) => JSON.stringify([rule.around, rule.selector, rule.declarations])), keys((rule) => JSON.stringify([rule.around, rule.selector]))]
  const aligned = align(...wholes)
  const went = aligned.flatMap(([i, j]) => (j === undefined ? [i] : []))
  const came = aligned.flatMap(([i, j]) => (i === undefined ? [j] : []))
  const moved = matchUp(went, came, (i, j) => wholes[0][i] === wholes[1][j])
  const changed = matchUp(moved.left, moved.right, (i, j) => places[0][i] === places[1][j])
  return [
    ...moved.pairs.map(([i, j]) => ruleDifference(before[i], null, `rule ${i + 1}`, `rule ${j + 1}`)),
    ...changed.pairs.flatMap(([i, j]) => declarationChanges(before[i], after[j])),
    ...changed.left.map((i) => ruleDifference(before[i], null, `rule ${i + 1} ${body(before[i])}`, undefined)),
    ...changed.right.map((j) => ruleDifference(after[j], null, undefined, `rule ${j + 1} ${body(after[j])}`)),
  ]
}

// Each of `left`, in order, paired with the first of `right` it fits that
// no earlier one took; and what is left of each.
function matchUp(left, right, fit) {
  const taken = new Set()
  const pairs = []
  for (const i of left) {
    const j = right.find((each) => !taken.has(each) && fit(i, each))
    if (j === undefined) continue
    taken.add(j)
    pairs.push([i, j])
  }
  const paired = new Set(pairs.map(([i]) => i))
  return { pairs, left: left.filter((i) => !paired.has(i)), right: right.filter((j) => !taken.has(j)) }
}

function declarationChanges(was, is) {
  const [old, now] = [new Map(was.declarations), new Map(is.declarations)]
  return union([...old.keys()], [...now.keys()])
    .filter((name) => old.get(name) !== now.get(name))
    .map((name) => ruleDifference(was, name, old.get(name), now.get(name)))
}

function ruleDifference(rule, property, was, is) {
  return { state: 'rules', kind: 'rule', rule, element: [...rule.around, rule.selector].join(' › '), property, before: was, after: is }
}

function body(rule) {
  return `{ ${rule.declarations.map(([name, value]) => `${name}: ${value}`).join('; ')} }`
}

// Two sequences of keys in order, each pair [i, j] of a key kept in both,
// [i, undefined] of one only in `a`, [undefined, j] of one only in `b`:
// their longest common subsequence.
function align(a, b) {
  const width = b.length + 1
  const longest = new Uint32Array((a.length + 1) * width)
  for (let i = a.length - 1; i >= 0; i -= 1) {
    for (let j = b.length - 1; j >= 0; j -= 1) {
      longest[i * width + j] = a[i] === b[j] ? longest[(i + 1) * width + j + 1] + 1 : Math.max(longest[(i + 1) * width + j], longest[i * width + j + 1])
    }
  }
  const pairs = []
  let [i, j] = [0, 0]
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) pairs.push([i++, j++])
    else if (j === b.length || (i < a.length && longest[(i + 1) * width + j] >= longest[i * width + j + 1])) pairs.push([i++, undefined])
    else pairs.push([undefined, j++])
  }
  return pairs
}

// The step of each element among `nodes` for its path: its tag,
// attributes, classes and place among the elements beside it, and its
// label, which names the place only where its tag, id and classes would
// select another beside it too.
function stepsOf(nodes) {
  const elements = nodes.filter((node) => node.tag)
  const steps = elements.map((node, index) => ({ tag: node.tag, attributes: node.attributes, classes: classesOf(node), nth: index + 1 }))
  return new Map(elements.map((node, index) => [node, labelled(steps[index], steps)]))
}

function labelled(step, siblings) {
  const id = step.attributes.id
  const named = { tag: step.tag, classes: step.classes, attributes: id ? [{ name: 'id', value: id }] : [], nth: null }
  const label = `${step.tag}${id ? `#${cssEscape(id)}` : ''}${step.classes.map((name) => `.${cssEscape(name)}`).join('')}`
  const shared = siblings.some((other) => other !== step && fits(named, other))
  return { ...step, label: shared ? `${label}:nth-child(${step.nth})` : label }
}

const classesOf = (node) => (node.attributes.class ?? '').split(/\s+/).filter(Boolean)

function pathOf(chain, pseudo) {
  return chain.map((step) => step.label).join(' > ') + (pseudo ?? '')
}

function positions(names) {
  return new Map(names.map((name, index) => [name, index]))
}

function union(a, b) {
  return [...new Set([...a, ...b])]
}

function report(groups, differences, stale) {
  for (const group of groups) {
    const own = differences.filter((difference) => difference.state === group)
    const declared = own.filter((difference) => difference.declared).length
    console.log(`${group}: ${count(own.length)}${declared ? `, ${declared} declared` : ''}`)
    for (const difference of own) console.log(`  ${line(difference)}${difference.declared ? `  [declared, line ${difference.declared.line}]` : ''}`)
  }
  const declared = differences.filter((difference) => difference.declared).length
  console.log(`total: ${count(differences.length)}, ${declared} declared, ${differences.length - declared} not declared`)
  for (const declaration of stale) console.log(`declared and not found: line ${declaration.line}: ${declaration.text}`)
}

const count = (number) => `${number} ${number === 1 ? 'difference' : 'differences'}`
const shown = (value) => (value === undefined || value === null ? '(none)' : JSON.stringify(value))

function line(difference) {
  const { kind, element, property, before, after } = difference
  if (kind === 'state') return `state  ${property}: ${before} → ${after}`
  if (kind === 'box') return `box    ${element}  ${before} → ${after}`
  if (kind === 'rule' && property === null) return `rule   ${element}  ${before ?? '(none)'} → ${after ?? '(none)'}`
  return `${kind.padEnd(5)}  ${element}  ${property}: ${shown(before)} → ${shown(after)}`
}

async function statesIn(folder) {
  const names = (await readdir(folder)).filter((name) => name.endsWith(RECORD)).map((name) => name.slice(0, -RECORD.length))
  return names.filter((name) => name !== 'rules')
}

async function readRecord(folder, name) {
  try {
    return JSON.parse(zlib.brotliDecompressSync(await readFile(path.join(folder, `${name}${RECORD}`))))
  } catch (error) {
    if (error.code === 'ENOENT') return null
    throw error
  }
}

async function sameChrome(before, after) {
  const versions = await Promise.all([before, after].map(async (folder) => JSON.parse(await readFile(path.join(folder, 'look.json'), 'utf8')).chrome))
  if (versions[0] !== versions[1]) console.log(`note: the two captures were drawn by different versions of Chrome, ${versions[0]} and ${versions[1]}`)
}
