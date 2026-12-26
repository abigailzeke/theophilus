// @ts-nocheck: run by Node, reading files, which the App's types do not cover.
// @vitest-environment node
//
// The code every panel of the dashboard is drawn from names no panel the
// server ships, by its ID or by its title, and no tool, so that a tool
// added tomorrow is drawn as those are. It fails on the day somebody writes
// a panel's own by hand, in a file that is here or in a new one.
//
// The code is found and not listed: each file under src that imports the
// dashboard, a glance or the marks, or that draws a panel as a tile or
// opened, each component those draw with, and each helper of lib/ that any
// of them runs, and those it runs in turn, but for lib/words.ts, whose words
// are every view's and name each panel.
// It is read as the compilers read it, a component's template among it, so
// that no comment counts and no string is passed over but the path of an
// import, which is no branch on a panel though a module may have the name of
// one, as lib/context.ts has: every name and every literal of it, a name in
// capitals by the words it is made of. Of a helper, whose own names may be
// a panel's, as contextShare is, it is read for its literals and its keys,
// by which it would tell one panel from another. The one
// place where the words of the marks stand, which are also the IDs of
// panels, is the table of lib/panel-mark.ts, which nothing else may take a
// word out of, but for the table of their icons in PanelMark.vue, which is
// held to have a row for each mark and for nothing else.

import { readdirSync, readFileSync } from 'node:fs'
import path from 'node:path'
import ts from 'typescript'
import { compileTemplate, parse } from 'vue/compiler-sfc'
import { describe, expect, it } from 'vitest'
import { MARKS } from '../../src/lib/panel-mark'

const ROOT = path.resolve(__dirname, '../..')
const SERVER = path.resolve(ROOT, '../src/theophilus')
const filesOf = (folder) => readdirSync(path.join(ROOT, folder), { withFileTypes: true }).flatMap((entry) => (entry.isDirectory() ? filesOf(`${folder}/${entry.name}`) : [`${folder}/${entry.name}`]))
const SRC = new Map(filesOf('src').filter((file) => /\.(ts|vue)$/.test(file)).map((file) => [file, readFileSync(path.join(ROOT, file), 'utf8')]))

// The names of the panels that ship, and the kinds a tool's ID begins with.
const { panels } = JSON.parse(readFileSync(path.join(SERVER, 'panel_definitions.json'), 'utf8'))
const NAMES = panels.flatMap(({ id, title }) => [id, title])
const registry = readFileSync(path.join(SERVER, 'tool_registry.py'), 'utf8')
const KINDS = registry.match(/^KINDS = \(([^)]*)\)/m)[1].split(',').map((name) => registry.match(new RegExp(`^${name.trim()} = "(.*)"$`, 'm'))[1])

const titleOf = (id) => panels.find((panel) => panel.id === id).title

// What every panel is drawn from.
const DASHBOARD = 'src/lib/dashboard.ts'
const TABLE = 'src/lib/panel-mark.ts'
const ROOTS = [DASHBOARD, 'src/lib/glance.ts', 'src/lib/panel-glance.ts', TABLE]
// What a panel is drawn as, a tile, opened, or its blocks: what draws with
// one of these draws a panel, whatever else it imports.
const DRAWN_AS = ['src/components/PanelTile.vue', 'src/components/PanelDialog.vue', 'src/components/DashboardBlock.vue']
const ICONS = 'src/components/PanelMark.vue'
// The table of icons, its rows apart.
const ROWS = /^(const ICONS: Record<Mark, Component> = \{)([^}]*)\}/m

// A file as the compilers have it: its script, and its template's.
function codeOf(file, source) {
  if (!file.endsWith('.vue')) return source
  const { script, scriptSetup, template } = parse(source, { filename: file }).descriptor
  const drawn = template ? compileTemplate({ source: template.content, filename: file, id: file, compilerOptions: { comments: false } }).code : ''
  return [script?.content, scriptSetup?.content, drawn].filter(Boolean).join('\n')
}

// Whether an import or an export is of types alone, which run nothing.
const isOfTypes = ({ isTypeOnly, importClause }) => {
  const named = importClause?.namedBindings
  return Boolean(isTypeOnly || importClause?.isTypeOnly || (importClause && !importClause.name && named && ts.isNamedImports(named) && named.elements.length && named.elements.every((each) => each.isTypeOnly)))
}
const hasKey = (node) => ts.isPropertyAssignment(node) || ts.isShorthandPropertyAssignment(node) || ts.isMethodDeclaration(node) || ts.isAccessor(node) || ts.isEnumMember(node)

// What a file imports, as it writes it, and which of it it runs; and its
// names, those of them that are keys, and its literals. Each is read once
// for all the tests here, by its name and the whole of its source, since a
// test changes a file or two and is given every other as it stands.
const READ = new Map()
function readOf(file, source) {
  const given = `${file}\n${source}`
  if (!READ.has(given)) READ.set(given, readAnew(file, source))
  return READ.get(given)
}
function readAnew(file, source) {
  const found = { imports: [], run: [], names: [], keys: [], literals: [] }
  const visit = (node) => {
    const isPath = ts.isStringLiteralLike(node) && (ts.isImportDeclaration(node.parent) || ts.isExportDeclaration(node.parent) || (ts.isCallExpression(node.parent) && node.parent.expression.kind === ts.SyntaxKind.ImportKeyword))
    if (isPath) {
      found.imports.push(node.text)
      if (!isOfTypes(node.parent)) found.run.push(node.text)
    } else if (ts.isIdentifier(node) || ts.isPrivateIdentifier(node)) {
      found.names.push(node.text)
      if (hasKey(node.parent) && node.parent.name === node) found.keys.push(node.text)
    }
    else if (ts.isStringLiteralLike(node) || ts.isTemplateHead(node) || ts.isTemplateMiddleOrTemplateTail(node) || ts.isRegularExpressionLiteral(node) || ts.isJsxText(node)) found.literals.push(node.text)
    ts.forEachChild(node, visit)
  }
  visit(ts.createSourceFile(`${file}.ts`, codeOf(file, source), ts.ScriptTarget.Latest, true))
  return found
}

// The file an import leads to, among `files`, or undefined.
function ledTo(files, from, given) {
  if (!/^[.@]\.?\//.test(given)) return undefined
  const base = given.startsWith('@/') ? `src/${given.slice(2)}` : path.posix.join(path.posix.dirname(from), given)
  return [base, `${base}.ts`, `${base}/index.ts`].find((file) => files.has(file))
}

// The App's words, which no import is followed into.
const WORDS = 'src/lib/words.ts'

// The files every panel is drawn from, among `files`, each with whether it
// is only a helper of theirs.
function drawnFrom(files) {
  const read = new Map([...files].map(([file, source]) => [file, readOf(file, source)]))
  const leads = (file, given = 'imports') => read.get(file)[given].map((each) => ledTo(files, file, each)).filter(Boolean)
  const found = new Set(ROOTS)
  for (const file of files.keys()) if (leads(file).some((to) => ROOTS.includes(to) || DRAWN_AS.includes(to))) found.add(file)
  for (const file of found) for (const to of leads(file)) if (to.startsWith('src/components/')) found.add(to)
  const helpers = new Set(found)
  for (const file of helpers) for (const to of leads(file, 'run')) if (to.startsWith('src/lib/') && to !== WORDS) helpers.add(to)
  return [...helpers].map((file) => [file, read.get(file), !found.has(file)])
}

// A name by the words it is made of: MemoryTile, MEMORY_TILE, memory-tile.
const wordsOf = (text) => ` ${text.replace(/([a-z0-9])([A-Z])/g, '$1 $2').toLowerCase().split(/[^\p{L}\p{N}]+/u).join(' ')} `
const FORBIDDEN = [...new Set(NAMES.map(wordsOf))]

// What the code every panel is drawn from says of one panel or one tool,
// each by its file and the name or the literal.
function saidOfOne(given) {
  const files = new Map(given).set(ICONS, given.get(ICONS).replace(ROWS, '$1}'))
  const table = files.get(TABLE)
  const cut = new Map(files).set(TABLE, table.replace(/^export const MARKS = \[[^\]]*\]/m, 'export const MARKS = []'))
  return drawnFrom(cut).flatMap(([file, { names, keys, literals }, isHelper]) => {
    const said = [...(isHelper ? keys : [path.basename(file).replace(/\.\w+$/, ''), ...names]), ...literals].filter((text) => FORBIDDEN.some((name) => wordsOf(text).includes(name)))
    const ofATool = literals.filter((text) => KINDS.some((kind) => text.toLowerCase().startsWith(`${kind}:`)))
    const outOfTheTable = file === TABLE ? [] : names.filter((name) => name === 'MARKS')
    return [...said, ...ofATool, ...outOfTheTable].map((text) => `${file}: ${text}`)
  })
}

describe('the code every panel is drawn from', () => {
  it('names no panel the server ships, and no tool', () => {
    expect([NAMES.length > 7, KINDS]).toEqual([true, ['built-in', 'own', 'module', 'connection', 'account']])
    expect(saidOfOne(SRC)).toEqual([])
  })

  it('is found by what it imports: the four it all comes from, what takes from them or draws a panel, and the components those draw with', () => {
    const found = drawnFrom(SRC).map(([file]) => file)
    expect(found).toEqual(expect.arrayContaining([...ROOTS, ...DRAWN_AS, ...['TileLead', 'PanelMark'].map((name) => `src/components/${name}.vue`), ...['block', 'monogram', 'picture', 'skeleton'].flatMap((part) => filesOf(`src/components/ui/${part}`))]))
    expect(found).not.toContain('src/lib/words.ts')
  })

  it('has a row of the table of icons for each mark, and none for anything else', () => {
    const rows = ROWS.exec(SRC.get(ICONS))[2].trim().split(/,\s*/).filter(Boolean)
    expect(rows.map((row) => /^(\w+): \w+$/.exec(row)?.[1])).toEqual([...MARKS])
  })

  // Each a file nobody has written yet, or a line in one that is here.
  const tile = (script, template = '<p />') => `<script setup lang="ts">\nimport type { Glance } from '../lib/glance'\nconst props = defineProps<{ glance: Glance; id: string }>()\n${script}\n</script>\n<template>${template}</template>`
  it.each([
    ['a new tile, by a panel’s ID', 'src/components/Tile.vue', tile(`const ring = props.id === '${NAMES[0]}'`), NAMES[0]],
    ['a new tile’s template, by its title', 'src/components/Tile.vue', tile('', `<p v-if="glance.title === '${NAMES[1]}'" />`), NAMES[1]],
    ['a title of two words in another case', 'src/components/Tile.vue', tile(`const own = props.glance.title.toUpperCase() === '${titleOf('files').toUpperCase()}'`), titleOf('files').toUpperCase()],
    ['code after two strokes in a string', 'src/components/Tile.vue', tile(`const [site, own] = ['//', props.id === '${NAMES[2]}']`), NAMES[2]],
    ['a component named for a panel', `src/components/${NAMES[3]}Tile.vue`, tile(''), `${NAMES[3]}Tile`],
    ['a tool’s ID', 'src/components/Tile.vue', tile("const mail = props.id === 'account:claude.ai Gmail'"), 'account:claude.ai Gmail'],
    ['the beginning of a tool’s ID', 'src/components/Tile.vue', tile('const mail = (name: string) => props.id === `connection:${name}`'), 'connection:'],
    ['a word taken out of the table', 'src/components/Tile.vue', `<script setup lang="ts">\nimport { MARKS } from '../lib/panel-mark'\nconst own = MARKS[1]\n</script>`, 'MARKS'],
    ['a constant beside the table', TABLE, `${SRC.get(TABLE)}\nexport const ${NAMES[2].toUpperCase()} = MARKS[1]\n`, NAMES[2].toUpperCase()],
    ['a mark asked for by its word beside the icons', ICONS, SRC.get(ICONS).replace('const props =', `const isOwn = (mark: Mark) => mark === '${NAMES[2]}'\nconst props =`), NAMES[2]],
    ['a view that draws panels as tiles, and imports nothing else of them', 'src/components/BoardView.vue', `<script setup lang="ts">\nimport PanelTile from './PanelTile.vue'\n</script>\n<template><PanelTile v-for="panel in panels" :size="panel.id === '${NAMES[0]}' ? 'tall' : 'small'" /></template>`, NAMES[0]],
    ['a view that draws one opened, by its blocks, and imports nothing else of it', 'src/components/PanelView.vue', `<script setup lang="ts">\nimport DashboardBlock from '@/components/DashboardBlock.vue'\nconst isLast = (panel: { title: string }) => panel.title === '${NAMES[1]}'\n</script>\n<template><DashboardBlock /></template>`, NAMES[1]],
    ['a view that opens one whole, and imports nothing else of it', 'src/components/PanelsView.vue', `<script setup lang="ts">\nimport PanelDialog from './PanelDialog.vue'\n</script>\n<template><PanelDialog v-if="opened" :panel="opened" :takes-replies="opened.id === '${NAMES[0]}'" /></template>`, NAMES[0]],
    ['a part that takes only what every small surface takes', 'src/lib/folded.ts', `import { usePanelGlance } from './panel-glance'\nexport const isFolded = (id: string) => id === '${NAMES[2]}' && Boolean(usePanelGlance)`, NAMES[2]],
    ['a line of the tile itself', 'src/components/PanelTile.vue', SRC.get('src/components/PanelTile.vue').replace('const props =', `const isLit = (title: string) => title === '${NAMES[3]}'\nconst props =`), NAMES[3]],
    ['a line of the glance itself', 'src/lib/glance.ts', `${SRC.get('src/lib/glance.ts')}\nexport const isLit = (title: string) => title === '${NAMES[3]}'\n`, NAMES[3]],
  ])('would be found out by %s', (_, file, source, said) => {
    expect(saidOfOne(new Map(SRC).set(file, source))).toContain(`${file}: ${said}`)
  })

  // Two of these files take a share's words from lib/context.ts.
  it.each(['src/lib/glance.ts', 'src/components/DashboardBlock.vue'])('may import from a module that has a panel’s name, as %s does, and a branch on that name is found out in it', (file) => {
    const taken = /^import \{[^}]*\} from '\.\.?\/(?:lib\/)?context'$/m
    expect([NAMES.includes('context'), taken.test(SRC.get(file))]).toEqual([true, true])
    const withLine = (line) => saidOfOne(new Map(SRC).set(file, SRC.get(file).replace(taken, (found) => `${found}\n${line}`)))
    expect(withLine('')).toEqual([])
    for (const line of ["const isOwn = (id: string) => id === 'context'", 'const isOwn = (title: string) => title === "Context"', 'const own: Record<string, number> = { context: 1 }']) {
      expect(withLine(line)).toEqual([expect.stringMatching(new RegExp(`^${file}: context$`, 'i'))])
    }
  })

  // Each a helper that a file above runs, or one that such a helper runs.
  it('is followed into the helpers of lib that it runs, and theirs, but not into the App’s words', () => {
    const helpers = drawnFrom(SRC).flatMap(([file, , isHelper]) => (isHelper ? [file] : []))
    expect(helpers).toEqual(expect.arrayContaining(['context', 'moments', 'when', 'paths', 'meter', 'utils'].map((name) => `src/lib/${name}.ts`)))
    // The dashboard takes a type from it, and runs none of it.
    expect(helpers).not.toContain('src/lib/api.ts')
  })
  const asked = "export const isOwn = (id: string) => id === 'context'"
  it.each([
    ['a branch', 'src/lib/context.ts', asked, 'context'],
    ['a case', 'src/lib/moments.ts', `export function widthOf(title: string) {\n  switch (title) {\n    case '${titleOf('files')}':\n      return 2\n    default:\n      return 1\n  }\n}`, titleOf('files')],
    ['a table by the panels’ IDs', 'src/lib/when.ts', 'export const WIDTHS: Record<string, number> = { memory: 2 }', 'memory'],
    ['an enumeration', 'src/lib/paths.ts', 'export enum Width { usage = 2 }', 'usage'],
    ['the beginning of a tool’s ID', 'src/lib/utils.ts', "export const isAdded = (id: string) => id.startsWith('connection:')", 'connection:'],
  ])('would be found out by %s in a helper of lib', (_, file, line, said) => {
    expect(saidOfOne(new Map(SRC).set(file, `${SRC.get(file)}\n${line}\n`))).toContain(`${file}: ${said}`)
  })

  it('would be found out by a new helper that the glance runs, and not by one it takes a type of', () => {
    const glance = SRC.get('src/lib/glance.ts')
    const taking = (words) => saidOfOne(new Map(SRC).set('src/lib/own.ts', `${asked}\nexport type Own = string\n`).set('src/lib/glance.ts', `${words}\n${glance}`))
    for (const words of ["import { isOwn } from './own'", "import { isOwn, type Own } from './own'", "export { isOwn } from './own'", "import './own'"]) expect(taking(words)).toEqual(['src/lib/own.ts: context'])
    for (const words of ["import type { Own } from './own'", "import { type Own } from './own'", "export type { Own } from './own'"]) expect(taking(words)).toEqual([])
  })

  it('may name one in a comment, and a component drawn with is read as well', () => {
    const words = `/* ${NAMES[1]} */ // ${NAMES[0]}`
    expect(saidOfOne(new Map(SRC).set('src/components/Tile.vue', tile(words, `<!-- ${NAMES[2]} --><p />`)))).toEqual([])
    const files = new Map(SRC).set('src/components/Tile.vue', tile("import Ring from './Ring.vue'", '<Ring />')).set('src/components/Ring.vue', `<template><p title="${NAMES[4]}" /></template>`)
    expect(saidOfOne(files)).toEqual([`src/components/Ring.vue: ${NAMES[4]}`])
  })
})
