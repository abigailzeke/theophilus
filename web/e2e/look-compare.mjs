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
// the capture after.

import { readdir, readFile } from 'node:fs/promises'
import path from 'node:path'
import zlib from 'node:zlib'
import { expects, readDeclarations } from './look-declare.mjs'

const RECORD = '.json.br'

// Prints the differences, and returns 1 when any is not declared, else 0.
export async function compare(before, after, declareFile) {
  const declarations = declareFile ? await readDeclarations(declareFile) : []
  await sameChrome(before, after)
  const states = [...new Set([...(await statesIn(before)), ...(await statesIn(after))])].sort()
  const differences = []
  for (const state of states) differences.push(...stateDifferences(state, await readRecord(before, state), await readRecord(after, state)))
  differences.push(...ruleDifferences(await readRecord(before, 'rules'), await readRecord(after, 'rules')))
  for (const difference of differences) difference.declared = declarations.find((declaration) => expects(declaration, difference)) ?? null
  report([...states, 'rules'], differences, declarations)
  return differences.some((difference) => !difference.declared) ? 1 : 0
}

function stateDifferences(state, before, after) {
  if (before && after) return recordDifferences(state, before, after)
  return [{ state, kind: 'state', property: null, before: before ? 'captured' : 'absent', after: after ? 'captured' : 'absent' }]
}

function recordDifferences(state, before, after) {
  const found = []
  const alike = likenesses(before.document, after.document)
  const properties = [...new Set([...before.properties, ...after.properties])]
  const at = (record) => new Map(record.properties.map((name, index) => [name, index]))
  const [beforeAt, afterAt] = [at(before), at(after)]
  const add = (kind, chain, pseudo, property, was, is) => found.push({ state, kind, chain, pseudo, element: pathOf(chain, pseudo), property, before: was, after: is })

  function styles(chain, pseudo, was, is) {
    for (const name of properties) {
      const [old, now] = [was[beforeAt.get(name)], is[afterAt.get(name)]]
      if (old !== now) add('style', chain, pseudo, name, old, now)
    }
  }

  function pair(was, is, chain) {
    for (const name of union(Object.keys(was.attributes), Object.keys(is.attributes))) {
      if (was.attributes[name] !== is.attributes[name]) add('dom', chain, null, name, was.attributes[name], is.attributes[name])
    }
    for (const field of ['value', 'checked', 'focus']) {
      if (was[field] !== is[field]) add('dom', chain, null, `#${field}`, was[field], is[field])
    }
    styles(chain, null, was.style, is.style)
    for (const pseudo of union(Object.keys(was.pseudo ?? {}), Object.keys(is.pseudo ?? {}))) {
      const [old, now] = [was.pseudo?.[pseudo], is.pseudo?.[pseudo]]
      if (old && now) styles(chain, pseudo, old, now)
      else add('dom', chain, pseudo, '#element', old ? 'present' : 'absent', now ? 'present' : 'absent')
    }
    if (was.box.some((value, index) => value !== is.box[index])) add('box', chain, null, 'box', was.box.join(', '), is.box.join(', '))
    children(was, is, chain)
  }

  function children(was, is, chain) {
    const [old, now] = [stepsOf(was.children), stepsOf(is.children)]
    for (const [i, j] of pairChildren(was.children, is.children, alike)) {
      const [a, b] = [was.children[i], is.children[j]]
      if (a && b) {
        if (a.tag) pair(a, b, [...chain, old[i]])
        else if (a.text !== b.text) add('dom', chain, null, '#text', a.text, b.text)
      } else if ((a ?? b).tag) {
        add('dom', [...chain, a ? old[i] : now[j]], null, '#element', a ? 'present' : 'absent', b ? 'present' : 'absent')
      } else {
        add('dom', chain, null, '#text', a?.text, b?.text)
      }
    }
  }

  pair(before.document, after.document, stepsOf([before.document]))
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

function ruleDifferences(before, after) {
  const key = (rule) => JSON.stringify([rule.around, rule.selector, rule.declarations])
  const place = (rule) => JSON.stringify([rule.around, rule.selector])
  const went = []
  const came = []
  for (const [i, j] of align(before.map(key), after.map(key))) {
    if (j === undefined) went.push(i)
    else if (i === undefined) came.push(j)
  }
  const found = []
  const add = (rule, property, was, is) =>
    found.push({ state: 'rules', kind: 'rule', selector: rule.selector, element: [...rule.around, rule.selector].join(' › '), property, before: was, after: is })
  const take = (from, fits) => {
    const index = from.findIndex(fits)
    return index < 0 ? undefined : from.splice(index, 1)[0]
  }
  for (const i of [...went]) {
    const j = take(came, (each) => key(after[each]) === key(before[i]))
    if (j === undefined) continue
    went.splice(went.indexOf(i), 1)
    add(before[i], null, `rule ${i + 1}`, `rule ${j + 1}`)
  }
  for (const i of [...went]) {
    const j = take(came, (each) => place(after[each]) === place(before[i]))
    if (j === undefined) continue
    went.splice(went.indexOf(i), 1)
    const [was, is] = [new Map(before[i].declarations), new Map(after[j].declarations)]
    for (const name of union([...was.keys()], [...is.keys()])) if (was.get(name) !== is.get(name)) add(before[i], name, was.get(name), is.get(name))
  }
  for (const i of went) add(before[i], null, `rule ${i + 1} ${body(before[i])}`, undefined)
  for (const j of came) add(after[j], null, undefined, `rule ${j + 1} ${body(after[j])}`)
  return found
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

// The step of each element child for its path: its tag, id, classes, and
// its place among the elements beside it, which the path names only where
// another beside it has the same tag, id and classes.
function stepsOf(nodes) {
  const elements = nodes.filter((node) => node.tag)
  const label = (node) => `${node.tag}${node.attributes.id ? `#${node.attributes.id}` : ''}${(node.attributes.class ?? '').split(/\s+/).filter(Boolean).map((name) => `.${name}`).join('')}`
  const labels = elements.map(label)
  return nodes.map((node) => {
    if (!node.tag) return null
    const nth = elements.indexOf(node) + 1
    const same = labels.filter((each) => each === label(node)).length > 1
    return {
      tag: node.tag,
      id: node.attributes.id ?? null,
      classes: (node.attributes.class ?? '').split(/\s+/).filter(Boolean),
      nth,
      label: same ? `${label(node)}:nth-child(${nth})` : label(node),
    }
  })
}

function pathOf(chain, pseudo) {
  return chain.map((step) => step.label).join(' > ') + (pseudo ?? '')
}

function union(a, b) {
  return [...new Set([...a, ...b])]
}

function report(groups, differences, declarations) {
  for (const group of groups) {
    const own = differences.filter((difference) => difference.state === group)
    const declared = own.filter((difference) => difference.declared).length
    console.log(`${group}: ${count(own.length)}${declared ? `, ${declared} declared` : ''}`)
    for (const difference of own) console.log(`  ${line(difference)}${difference.declared ? `  [declared, line ${difference.declared.line}]` : ''}`)
  }
  const declared = differences.filter((difference) => difference.declared).length
  console.log(`total: ${count(differences.length)}, ${declared} declared, ${differences.length - declared} not declared`)
  for (const declaration of declarations) {
    if (!differences.some((difference) => difference.declared === declaration)) console.log(`declared and not found: line ${declaration.line}: ${declaration.text}`)
  }
}

const count = (number) => `${number} ${number === 1 ? 'difference' : 'differences'}`
const shown = (value) => (value === undefined || value === null ? '(none)' : JSON.stringify(value))

function line(difference) {
  const { kind, element, property, before, after } = difference
  if (kind === 'state') return `state  ${before} → ${after}`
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
