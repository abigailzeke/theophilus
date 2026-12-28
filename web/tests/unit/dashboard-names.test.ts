// @ts-nocheck: run by Node, reading files, which the App's types do not cover.
// @vitest-environment node
//
// The code every panel of the dashboard is drawn from names no panel the
// server ships, by its ID or by its title, and no tool, so that a tool
// added tomorrow is drawn as those are. It fails on the day somebody writes
// a panel's own by hand, in a file that is here or in a new one.
//
// The code is found and not listed: each file under src that imports the
// dashboard, a glance or the marks, that reads the App's one dashboard
// (src/dashboard.ts), from there or from a file that hands it on, that draws a
// panel as a tile or opened, or that knows one by the ID its tile carries, as
// a class or a query by data-panel does, each component those draw with, and
// each helper of lib/ that any of them runs, and those it runs in turn. A file
// that takes no more of the one dashboard than how many things wait reads no
// panel, and is not among them: so the App itself, which has a view named as a
// panel is, may give the message box's button its number, and take nothing
// else.
//
// Two things are every view's, and are read for this code's part in them. Of
// the App's words, lib/words.ts, that is the dashboard's own, each other that
// this code takes, and what those are made of: a sentence may name a panel, as
// one that says why it could not be filled does, and a table by the panels'
// names, or a branch on one, may not. Of the stylesheets it is all, since a rule
// can draw one tile unlike the others by what each carries of its panel. In both
// only a whole name counts, an ID or a title.
//
// The code is read as the compilers read it, a component's template among it, so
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
//
// A word may be a panel's ID and stand there for something else, as a message
// has files too. Each such word is in a table here, by its file and by how often
// it stands there, with why it is innocent, and what is found is held to that
// table whole: no file is passed over, so that one more of the same word in the
// same file is found out, and so is one that has gone.

import { readdirSync, readFileSync } from 'node:fs'
import path from 'node:path'
import ts from 'typescript'
import { compileTemplate, parse } from 'vue/compiler-sfc'
import { describe, expect, it } from 'vitest'
import { MARKS } from '../../src/lib/panel-mark'

const ROOT = path.resolve(__dirname, '../..')
const SERVER = path.resolve(ROOT, '../src/theophilus')
const filesOf = (folder) => readdirSync(path.join(ROOT, folder), { withFileTypes: true }).flatMap((entry) => (entry.isDirectory() ? filesOf(`${folder}/${entry.name}`) : [`${folder}/${entry.name}`]))
const SRC = new Map(filesOf('src').filter((file) => /\.(ts|vue|css)$/.test(file)).map((file) => [file, readFileSync(path.join(ROOT, file), 'utf8')]))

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
// The App's one dashboard, and what of it says nothing of any panel: how many
// things wait in them all.
const ONE = 'src/dashboard.ts'
const NUMBER = 'dashboard.state.waiting'
// What a panel is drawn as, a tile, opened, or its blocks: what draws with
// one of these draws a panel, whatever else it imports.
const DRAWN_AS = ['src/components/PanelTile.vue', 'src/components/PanelDialog.vue', 'src/components/DashboardBlock.vue']
// What a tile carries of its panel, where a string gives it or asks for its
// value, in a selector or in a class of Tailwind's own, and not for any tile.
const CARRIED = /data-(?:panel|\[panel)(?![\w\]-])/
const ICONS = 'src/components/PanelMark.vue'
// The table of icons, its rows apart.
const ROWS = /^(const ICONS: Record<Mark, Component> = \{)([^}]*)\}/m

// The words found that tell no panel from another, each as it stands in its file
// and as often as it does.
const INNOCENT = [
  { file: 'src/lib/files.ts', said: '/api/files/', times: 1, why: 'the route that serves a file of a message' },
  { file: 'src/lib/files.ts', said: 'files', times: 2, why: 'the field of a message that holds its files: left out of its type, and put back once they are shaped' },
  { file: 'src/lib/open.ts', said: 'files', times: 2, why: 'the field that the browser’s own canShare() and share() ask for' },
]

// A file as the compilers have it: its script, and its template's.
function codeOf(file, source) {
  if (!file.endsWith('.vue')) return source
  const { script, scriptSetup, template } = parse(source, { filename: file }).descriptor
  const drawn = template ? compileTemplate({ source: template.content, filename: file, id: file, compilerOptions: { comments: false } }).code : ''
  return [script?.content, scriptSetup?.content, drawn].filter(Boolean).join('\n')
}

// Whether a file knows a panel by the ID its tile carries.
const knowsATile = ({ names, literals }) => literals.some((text) => CARRIED.test(text)) || (names.includes('dataset') && [...names, ...literals].includes('panel'))

// Whether an import or an export is of types alone, which run nothing.
const isOfTypes = ({ isTypeOnly, importClause }) => {
  const named = importClause?.namedBindings
  return Boolean(isTypeOnly || importClause?.isTypeOnly || (importClause && !importClause.name && named && ts.isNamedImports(named) && named.elements.length && named.elements.every((each) => each.isTypeOnly)))
}
const hasKey = (node) => ts.isPropertyAssignment(node) || ts.isShorthandPropertyAssignment(node) || ts.isMethodDeclaration(node) || ts.isAccessor(node) || ts.isEnumMember(node)

// The members an identifier is followed by where it stands for a name of the
// file's own, a template's behind its context, as `W.dashboard.title` has two;
// or null where it is no such name, but a member or a key of something else, or
// the name as it is imported.
function membersOf(node) {
  const { parent } = node
  const isMember = ts.isPropertyAccessExpression(parent) && parent.name === node
  if (ts.isImportSpecifier(parent) || ts.isImportClause(parent) || (isMember && parent.expression.getText() !== '_ctx') || (hasKey(parent) && parent.name === node && !ts.isShorthandPropertyAssignment(parent))) return null
  const members = []
  for (let at = isMember ? parent : node; ts.isPropertyAccessExpression(at.parent) && at.parent.expression === at; at = at.parent) members.push(at.parent.name.text)
  return members
}

// What a file imports, as it writes it, and which of it it runs; what it takes
// of each, by the name it has there and the members it reads of it, or by an
// asterisk where it takes the whole; and its names, those of them that are
// keys, and its literals. Each is read once
// for all the tests here, by its name and the whole of its source, since a
// test changes a file or two and is given every other as it stands.
const READ = new Map()
function readOf(file, source) {
  const given = `${file}\n${source}`
  if (!READ.has(given)) READ.set(given, readAnew(file, source))
  return READ.get(given)
}
function readAnew(file, source) {
  const found = { imports: [], run: [], taken: [], names: [], keys: [], literals: [] }
  const own = new Map()
  const visit = (node) => {
    const isPath = ts.isStringLiteralLike(node) && (ts.isImportDeclaration(node.parent) || ts.isExportDeclaration(node.parent) || (ts.isCallExpression(node.parent) && node.parent.expression.kind === ts.SyntaxKind.ImportKeyword))
    if (isPath) {
      found.imports.push(node.text)
      if (!isOfTypes(node.parent)) found.run.push(node.text)
      if (!ts.isImportDeclaration(node.parent)) found.taken.push([node.text, '*'])
    } else if (ts.isImportSpecifier(node)) {
      own.set(node.name.text, [node.parent.parent.parent.moduleSpecifier.text, (node.propertyName ?? node.name).text])
    } else if (ts.isNamespaceImport(node)) {
      found.taken.push([node.parent.parent.moduleSpecifier.text, '*'])
    } else if (ts.isIdentifier(node) || ts.isPrivateIdentifier(node)) {
      found.names.push(node.text)
      if (hasKey(node.parent) && node.parent.name === node) found.keys.push(node.text)
      if (ts.isImportClause(node.parent)) own.set(node.text, [node.parent.parent.moduleSpecifier.text, 'default'])
      const members = own.has(node.text) ? membersOf(node) : null
      if (members) found.taken.push([own.get(node.text)[0], [own.get(node.text)[1], ...members].join('.')])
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
const isStyle = (file) => file.endsWith('.css')

// The files every panel is drawn from, among `files`, each with whether it
// is only a helper of theirs.
function drawnFrom(files) {
  const read = new Map([...files].filter(([file]) => !isStyle(file)).map(([file, source]) => [file, readOf(file, source)]))
  // The one dashboard is taken from its own file, or from one that takes it and
  // may hand it on, under whatever name; of a component only by a name, since
  // what it is by itself is no dashboard.
  const handing = new Set([ONE])
  const takesAPanel = (file) => read.get(file).taken.some(([given, what]) => {
    const from = ledTo(files, file, given)
    return handing.has(from) && !`${what}.`.startsWith(`${NUMBER}.`) && !(from.endsWith('.vue') && /^(?:\*|default)(?:\.|$)/.test(what))
  })
  for (const file of handing) for (const other of read.keys()) if (takesAPanel(other)) handing.add(other)
  const leads = (file, given = 'imports') => read.get(file)[given].map((each) => ledTo(files, file, each)).filter(Boolean)
  const found = new Set(ROOTS)
  for (const file of read.keys()) if (handing.has(file) || knowsATile(read.get(file)) || leads(file).some((to) => ROOTS.includes(to) || DRAWN_AS.includes(to))) found.add(file)
  for (const file of found) for (const to of leads(file)) if (to.startsWith('src/components/')) found.add(to)
  const helpers = new Set(found)
  for (const file of helpers) for (const to of leads(file, 'run')) if (to.startsWith('src/lib/') && to !== WORDS) helpers.add(to)
  return [...helpers].map((file) => [file, read.get(file), !found.has(file)])
}

// A name by the words it is made of: MemoryTile, MEMORY_TILE, memory-tile.
const wordsOf = (text) => ` ${text.replace(/([a-z0-9])([A-Z])/g, '$1 $2').toLowerCase().split(/[^\p{L}\p{N}]+/u).join(' ')} `
const FORBIDDEN = [...new Set(NAMES.map(wordsOf))]
const isName = (text) => FORBIDDEN.includes(wordsOf(text))
const isOfATool = (text) => KINDS.some((kind) => text.toLowerCase().startsWith(`${kind}:`))

// The keys and the literals of the dashboard's entry of the App's words, of each
// other that the code in `drawn` takes, and of whatever at the top of that file
// they are made of.
function wordsTakenBy(drawn, files) {
  const top = new Map()
  const words = ts.createSourceFile(WORDS, files.get(WORDS), ts.ScriptTarget.Latest, true)
  for (const statement of words.statements) {
    if (ts.isVariableStatement(statement)) for (const each of statement.declarationList.declarations) top.set(each.name.text, each)
    else if (statement.name) top.set(statement.name.text, statement)
  }
  // What stands at the top under a name, or as far into it as the members lead.
  const partOf = (what) => {
    const [name, ...members] = what.split('.')
    let part = top.get(name)
    for (const member of members) {
      const table = part?.initializer && ts.skipOuterExpressions(part.initializer)
      const found = table && ts.isObjectLiteralExpression(table) && table.properties.find((each) => each.name?.text === member)
      if (!found) break
      part = found
    }
    return part
  }
  const said = []
  const read = new Set()
  const visit = (node) => {
    if (ts.isStringLiteralLike(node) || (ts.isIdentifier(node) && hasKey(node.parent) && node.parent.name === node)) said.push(node.text)
    const members = ts.isIdentifier(node) && top.has(node.text) ? membersOf(node) : null
    if (members) follow([node.text, ...members].join('.'))
    ts.forEachChild(node, visit)
  }
  const follow = (what) => {
    const part = partOf(what)
    if (!part || read.has(part)) return
    read.add(part)
    visit(part)
  }
  follow('W.dashboard')
  for (const [file, { taken }] of drawn) for (const [given, what] of taken) if (ledTo(files, file, given) === WORDS) follow(what === '*' ? 'W' : what)
  return said
}

// The names and the strings of a stylesheet, its comments apart, or of a
// selector.
const styled = (source) => source.replace(/\/\*[\s\S]*?\*\//g, ' ').match(/"[^"\n]*"|'[^'\n]*'|[\w-]+/g).map((each) => each.replace(/^["']|["']$/g, ''))

// The words in the code every panel is drawn from that are of one panel or one
// tool, or innocent, each by its file and the name or the literal.
function foundIn(given) {
  const files = new Map(given).set(ICONS, given.get(ICONS).replace(ROWS, '$1}'))
  const table = files.get(TABLE)
  const cut = new Map(files).set(TABLE, table.replace(/^export const MARKS = \[[^\]]*\]/m, 'export const MARKS = []'))
  const drawn = drawnFrom(cut)
  const ofEveryView = [[WORDS, wordsTakenBy(drawn, files)], ...[...files].filter(([file]) => isStyle(file)).map(([file, source]) => [file, styled(source)])]
  const byName = ofEveryView.flatMap(([file, said]) => said.filter((text) => isName(text) || isOfATool(text)).map((text) => `${file}: ${text}`))
  const inCode = drawn.flatMap(([file, { names, keys, literals }, isHelper]) => {
    const said = [...(isHelper ? keys : [path.basename(file).replace(/\.\w+$/, ''), ...names]), ...literals].filter((text) => FORBIDDEN.some((name) => wordsOf(text).includes(name)))
    const ofATool = literals.flatMap((text) => (CARRIED.test(text) ? styled(text) : [text])).filter(isOfATool)
    const outOfTheTable = file === TABLE ? [] : names.filter((name) => name === 'MARKS')
    return [...said, ...ofATool, ...outOfTheTable].map((text) => `${file}: ${text}`)
  })
  return [...inCode, ...byName]
}

// What that code says of one panel or one tool: each that is found beyond the
// table of the innocent, and each of those that is found no more.
function saidOfOne(given) {
  const found = foundIn(given)
  const timesOf = (said, among = found) => among.filter((each) => each === said).length
  const innocent = new Map(INNOCENT.map(({ file, said, times }) => [`${file}: ${said}`, times]))
  return [
    ...found.filter((said, at) => timesOf(said, found.slice(0, at)) >= (innocent.get(said) ?? 0)),
    ...[...innocent].flatMap(([said, times]) => Array(Math.max(0, times - timesOf(said))).fill(`${said}, no more`)),
  ]
}

describe('the code every panel is drawn from', () => {
  it('names no panel the server ships, and no tool', () => {
    expect([NAMES.length > 7, KINDS]).toEqual([true, ['built-in', 'own', 'module', 'connection', 'account']])
    expect(saidOfOne(SRC)).toEqual([])
  })

  it('has of words that are a panel’s and innocent those of the table, as often as it says and with why, and no other', () => {
    expect(foundIn(SRC).toSorted()).toEqual(INNOCENT.flatMap(({ file, said, times }) => Array(times).fill(`${file}: ${said}`)).toSorted())
    expect(INNOCENT.filter(({ why }) => !why)).toEqual([])
  })

  // One more of the same word in a file that the table has, and one in a file
  // that it has not.
  it.each(['src/lib/open.ts', 'src/lib/files.ts', 'src/components/DashboardBlock.vue'])('would be found out by a branch on an ID that is innocent elsewhere, in %s', (file) => {
    const line = "const isOwn = (id: string) => id === 'files'\n"
    const source = SRC.get(file)
    const added = file.endsWith('.vue') ? source.replace('const props =', () => `${line}const props =`) : `${source}\n${line}`
    expect(added).not.toBe(source)
    expect(saidOfOne(new Map(SRC).set(file, added))).toEqual([`${file}: files`])
  })

  it('is found out where an innocent word has gone, so that the table lets nothing stand in its place', () => {
    const file = 'src/lib/files.ts'
    const without = SRC.get(file).replace('/api/files/', '/api/kept/')
    expect(without).not.toBe(SRC.get(file))
    expect(saidOfOne(new Map(SRC).set(file, without))).toEqual([`${file}: /api/files/, no more`])
  })

  it('is found by what it imports: the four it all comes from, what takes from them or draws a panel, and the components those draw with', () => {
    const found = drawnFrom(SRC).map(([file]) => file)
    expect(found).toEqual(expect.arrayContaining([...ROOTS, ...DRAWN_AS, ...['TileLead', 'PanelMark'].map((name) => `src/components/${name}.vue`), ...['block', 'monogram', 'picture', 'skeleton'].flatMap((part) => filesOf(`src/components/ui/${part}`))]))
    expect(found).toEqual(expect.arrayContaining([ONE, 'src/components/DashboardView.vue']))
    // The App gives the button its number, and takes nothing else.
    expect([...found].filter((file) => ['src/lib/words.ts', 'src/App.vue'].includes(file))).toEqual([])
    expect(readOf('src/App.vue', SRC.get('src/App.vue')).taken.filter(([given]) => given === './dashboard')).toEqual([['./dashboard', NUMBER]])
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

  // Each a line in a file that is here, `line` in the place of `there`.
  const ofWaiting = ':waiting="dashboard.state.waiting"'
  const script = '<script setup lang="ts">\n'
  it.each([
    ['the App, for its button’s number, by a panel’s ID', 'src/App.vue', ofWaiting, `:waiting="dashboard.state.panels.find((panel) => panel.id === '${NAMES[0]}')?.count ?? 0"`, NAMES[0]],
    ['the App, which takes the panels beside the number', 'src/App.vue', script, `${script}import { dashboard as one } from './dashboard'\nconst own = one.state.panels.some(({ title }) => title === '${NAMES[1]}')\n`, NAMES[1]],
    ['a view that takes the one dashboard, by a panel’s title', 'src/components/SettingsPanel.vue', script, `${script}import { dashboard } from '../dashboard'\nconst own = dashboard.state.panels.find((panel) => panel.title === '${titleOf('usage')}')\n`, titleOf('usage')],
    ['a view that takes it whole', 'src/components/LogScreen.vue', script, `${script}import * as one from '../dashboard'\nconst own = (id: string) => id === '${NAMES[0]}' && one\n`, NAMES[0]],
    ['a class of the App’s, by the ID a tile carries', 'src/App.vue', '<DashboardView ', `<DashboardView class="[&_[data-panel=${NAMES[0]}]]:opacity-50" `, `[&_[data-panel=${NAMES[0]}]]:opacity-50`],
    ['a class of Tailwind’s own for what an element carries', 'src/components/SettingsPanel.vue', '<template>\n', `<template>\n  <i class="**:data-[panel=${NAMES[2]}]:opacity-50" />\n`, `**:data-[panel=${NAMES[2]}]:opacity-50`],
    ['a query of the App’s, by the same', 'src/App.vue', script, `${script}const own = () => document.querySelector('[data-panel=${NAMES[0]}]')\n`, `[data-panel=${NAMES[0]}]`],
    ['a query of a helper’s, by the beginning of a tool’s ID', 'src/lib/motion.ts', /$/, "\nexport const added = () => document.querySelectorAll(\"[data-panel^='connection:']\")\n", 'connection:'],
    ['a branch on what a tile carries', 'src/components/LogScreen.vue', script, `${script}const isOwn = (tile: HTMLElement) => tile.dataset.panel === '${NAMES[0]}'\n`, NAMES[0]],
    ['a branch on it, asked for by its name', 'src/components/LogScreen.vue', script, `${script}const isOwn = (tile: Element) => tile.getAttribute('data-panel') === '${NAMES[0]}'\n`, NAMES[0]],
    ['a rule of the theme’s, by the ID a tile carries', 'src/theme.css', /$/, `\n[data-panel=${NAMES[0]}] {\n  opacity: 0.5;\n}\n`, NAMES[0]],
    ['a rule by a title, in quotes', 'src/main.css', /$/, `\n[aria-label='${titleOf('files')}'] {\n  opacity: 0.5;\n}\n`, titleOf('files')],
    ['a rule by the beginning of a tool’s ID', 'src/theme.css', /$/, "\n[data-panel^='connection:'] {\n  opacity: 0.5;\n}\n", 'connection:'],
    ['a table of the dashboard’s words by a panel’s ID', WORDS, "    nothing: 'Nothing to show.',\n", `    nothing: 'Nothing to show.',\n    nothingIn: { ${NAMES[0]}: 'All done.' } as Record<string, string>,\n`, NAMES[0]],
    ['a table beside them that they are made of', WORDS, 'const NOT_SAVED = {', `const NOT_SAVED = {\n  '${titleOf('files')}': 'Could not save the list.',`, titleOf('files')],
    ['a branch in a sentence of theirs', WORDS, 'gone: (title: string) => `', `gone: (title: string) => title === '${NAMES[1]}' ? 'All done.' : \``, NAMES[1]],
  ])('would be found out by %s', (_, file, there, line, said) => {
    const source = SRC.get(file).replace(there, () => line)
    expect(source).not.toBe(SRC.get(file))
    expect(saidOfOne(new Map(SRC).set(file, source))).toContain(`${file}: ${said}`)
  })

  // Each a new file that takes the one dashboard and hands it on, and how the App
  // then takes it.
  it.each([
    ['as it is', "export { dashboard } from './dashboard'", "import { dashboard as one } from './handed'"],
    ['whole', "export * from './dashboard'", "import { dashboard as one } from './handed'"],
    ['under another name', "import { dashboard } from './dashboard'\nexport { dashboard as own }", "import { own as one } from './handed'"],
    ['by itself', "import { dashboard } from './dashboard'\nexport default dashboard", "import one from './handed'"],
    ['in a function', "import { dashboard } from './dashboard'\nexport const useOne = () => dashboard", "import { useOne } from './handed'\nconst one = useOne()"],
    ['to a file that hands it on in turn', "export * from './again'", "import * as all from './handed'\nconst one = all.dashboard"],
  ])('would be found out by the App where a file hands it the one dashboard, %s', (_, handed, taking) => {
    const files = new Map(SRC).set('src/handed.ts', handed).set('src/again.ts', "export { dashboard } from './dashboard'")
    expect(saidOfOne(files)).toEqual([])
    const own = `${script}${taking}\nconst own = one.state.panels.some(({ id }) => id === '${NAMES[0]}')\n`
    expect(saidOfOne(files.set('src/App.vue', SRC.get('src/App.vue').replace(script, () => own)))).toContain(`src/App.vue: ${NAMES[0]}`)
  })

  it('leaves alone a file that is handed no more than how many things wait, one that asks for any tile and one that has the dashboard’s view', () => {
    const lines = ["const first = () => document.querySelector('[data-panel]')", 'const board = ref<InstanceType<typeof DashboardView> | null>(null)', "const later = () => import('./components/DashboardView.vue')"]
    const app = SRC.get('src/App.vue').replace("from './dashboard'", "from './handed'").replace(script, () => `${script}${lines.join('\n')}\n`)
    for (const line of ["from './handed'", ...lines]) expect(app).toContain(line)
    expect(saidOfOne(new Map(SRC).set('src/handed.ts', "export { dashboard } from './dashboard'").set('src/App.vue', app))).toEqual([])
  })

  it('leaves a sentence that names a panel, another view’s table by such a name and a comment in a stylesheet alone', () => {
    const files = new Map(SRC)
      .set(WORDS, SRC.get(WORDS).replace("    nothing: 'Nothing to show.',\n", `$&    unread: 'The ${NAMES[1].toLowerCase()} cannot be read.',\n`).replace('  suggest: {\n', `$&    own: { ${NAMES[0]}: 'Ask for one.' },\n`))
      .set('src/theme.css', `${SRC.get('src/theme.css')}\n/* ${NAMES[0]} */\n`)
    expect([files.get(WORDS).includes('unread:'), files.get(WORDS).includes(`own: { ${NAMES[0]}: 'Ask`)]).toEqual([true, true])
    expect(saidOfOne(files)).toEqual([])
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
    expect(helpers).toEqual(expect.arrayContaining(['context', 'moments', 'when', 'paths', 'meter', 'utils', 'open', 'outputs', 'files', 'file-words'].map((name) => `src/lib/${name}.ts`)))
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
