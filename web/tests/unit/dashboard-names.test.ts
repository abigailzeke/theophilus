// @ts-nocheck: run by Node, reading files, which the App's types do not cover.
// @vitest-environment node
//
// The App names no panel the server ships, by its ID or by its title, and no
// tool, so that a tool added tomorrow is drawn as those are. It fails on the day
// somebody writes a panel's own by hand, in a file that is here or in a new one.
// Every file under src is read, in one of two ways.
//
// What every panel is drawn from is found and not listed: each file that
// imports the dashboard, a glance or the marks, that draws a panel as a tile or
// opened, or that knows one by the ID its tile carries, as a class or a query by
// data-panel does, each component those draw with, and each helper of lib/ that
// any of them runs, and those it runs in turn. No name, no key and no literal of
// it holds a panel's name among its words, a name in capitals by the words it is
// made of. Of a helper, whose own names may be a panel's, as contextShare is, it
// is read for its literals and its keys, by which it would tell one panel from
// another.
//
// Every other file may know which panel a thing is of as well, by the thing it
// quotes, by what another file hands it or by what it asks the server, and has
// views and fields of its own that are named as panels are. It is read for its
// literals, its patterns and its keys, and there only a whole name counts. So a
// sentence may name a panel, in the App's words (lib/words.ts) as anywhere, and a
// table by the panels' names, or a branch on one, may not. The stylesheets are
// read so too, since a rule can draw one tile unlike the others by what each
// carries of its panel.
//
// In both a panel is also found by how its name begins, three letters of it or
// more, where a text is asked for that: by startsWith and the others of
// SEARCHES, by a pattern, or as what a selector asks of an attribute, by any
// operator, in a string and in a stylesheet. What a selector asks so, and the
// name of a class in a stylesheet, is found where it holds a panel's name among
// other words too, as .tile-queue does; and of a selector that is cut in two
// strings, whichever of them has the value, or the beginning of it.
//
// These pass it, and all but the last are as easily written by chance:
// - in a file that no panel is drawn from, a member that has a panel's name,
//   asked for as byId.memory is or taken out as ({ queue }) does; a name made of
//   one, the file's own too, as usageTile and QueueTile.vue are; and one among
//   other words in a string that asks for no attribute, as in the class
//   tile-queue, in a template or a query, or in 'queue:3';
// - in any file, the beginning of a name that is held in a constant, as in
//   startsWith(OWN), or cut and compared, as by slice(); a pattern that parts its
//   first three letters, as /[Qq]ueue/ does; and its end or its middle, as in
//   endsWith('agents');
// - in a stylesheet, a class named by the beginning of one, as .subagent-row is,
//   and an ID or a property that holds one among other words, as --queue-ink;
// - in any, what says no name: one put together from pieces of which none is a
//   name or such a beginning, one given by its letters' codes or known by its
//   length, a tool's kind without its colon, and a tile told by its position.
//
// The code is read as the compilers read it, a component's template among it, so
// that no comment counts and no string is passed over but the path of an
// import, which is no branch on a panel though a module may have the name of
// one, as lib/context.ts has. The one place where the words of the marks stand,
// which are also the IDs of panels, is the table of lib/panel-mark.ts, which
// nothing else may take a word out of, but for the table of their icons in
// PanelMark.vue, which is held to have a row for each mark and for nothing else.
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
// and as often as it does. What a template gives a component stands twice where
// it changes, since the compiler lists it once more, among what to look at.
const INNOCENT = [
  { file: 'src/App.vue', said: 'files', times: 11, why: 'the view of the agent’s files, and the reader opened from there' },
  { file: 'src/App.vue', said: 'context', times: 2, why: 'the numbers of the context window, given to Settings' },
  { file: 'src/components/ConversationView.vue', said: 'files', times: 8, why: 'the files of a message, given to what draws them' },
  { file: 'src/components/ConversationView.vue', said: 'Files', times: 1, why: 'the browser’s own word for files among what is dragged' },
  { file: 'src/components/FilesView.vue', said: 'files', times: 1, why: 'the handle of the list of the agent’s files' },
  { file: 'src/components/MessageComposer.vue', said: 'Files', times: 1, why: 'the browser’s own word for files among what is dragged' },
  { file: 'src/components/ModelsGroup.vue', said: 'memory', times: 1, why: 'the memory’s model, by its role' },
  { file: 'src/components/ModelsGroup.vue', said: 'subagents', times: 1, why: 'the subagents’ model, by its role' },
  { file: 'src/lib/api.ts', said: 'files', times: 1, why: 'the field of a message that is sent which names its files' },
  { file: 'src/lib/api.ts', said: 'memory', times: 1, why: 'the call that reads when the memory is updated' },
  { file: 'src/lib/api.ts', said: 'usage', times: 1, why: 'the call that reads the account’s usage' },
  { file: 'src/lib/conversation.ts', said: 'files', times: 1, why: 'the field of an entry of the conversation that holds its files' },
  { file: 'src/lib/drop.ts', said: 'Files', times: 1, why: 'the browser’s own word for files among what is dragged' },
  { file: 'src/lib/files.ts', said: '/api/files/', times: 1, why: 'the route that serves a file of a message' },
  { file: 'src/lib/files.ts', said: 'files', times: 2, why: 'the field of a message that holds its files: left out of its type, and put back once they are shaped' },
  { file: 'src/lib/live.ts', said: 'memory', times: 2, why: 'the notice that the memory has changed: what it has read again, and that it is held back' },
  { file: 'src/lib/live.ts', said: 'queue', times: 1, why: 'the notice that the work queue has changed' },
  { file: 'src/lib/live.ts', said: 'subagents', times: 2, why: 'the notice of a subagent’s step: what it has read again, and how long that may wait' },
  { file: 'src/lib/live.ts', said: 'usage', times: 6, why: 'the store’s read of the account’s usage' },
  { file: 'src/lib/log.ts', said: 'memory', times: 2, why: 'a part of the log, and a component of the server’s in it' },
  { file: 'src/lib/log.ts', said: 'work_queue', times: 3, why: 'a part of the log, and the component of the server’s that it is' },
  { file: 'src/lib/models.ts', said: 'memory', times: 1, why: 'the memory’s model, by its role' },
  { file: 'src/lib/models.ts', said: 'subagents', times: 1, why: 'the subagents’ model, by its role' },
  { file: 'src/lib/open.ts', said: 'files', times: 2, why: 'the field that the browser’s own canShare() and share() ask for' },
  { file: 'src/lib/store.ts', said: 'files', times: 4, why: 'the field of a message that holds its files' },
  { file: 'src/lib/store.ts', said: 'context', times: 1, why: 'the numbers of the context window' },
  { file: 'src/lib/store.ts', said: 'memory', times: 1, why: 'when the memory was updated and will be' },
  { file: 'src/lib/store.ts', said: 'usage', times: 6, why: 'the account’s usage, and the read of it' },
  { file: 'src/lib/words.ts', said: 'context', times: 1, why: 'the words under the context’s bar in Settings' },
  { file: 'src/lib/words.ts', said: 'files', times: 3, why: 'the words of a message’s files, and in two of the log’s sentences what is counted' },
  { file: 'src/lib/words.ts', said: 'Files', times: 2, why: 'the name of the Files view, and of the button that opens it' },
  { file: 'src/lib/words.ts', said: 'memory', times: 6, why: 'the memory’s model, by its role; that the memory is unavailable, of the names, of an update and of a retry; and in the log a part and a component' },
  { file: 'src/lib/words.ts', said: 'Memory', times: 2, why: 'the log’s names for that part and that component' },
  { file: 'src/lib/words.ts', said: 'subagents', times: 2, why: 'the subagents’ model, by its role, and in a sentence of the log what is counted' },
  { file: 'src/lib/words.ts', said: 'Subagents', times: 1, why: 'the name of their model’s row in Settings' },
  { file: 'src/lib/words.ts', said: 'usage', times: 1, why: 'the name of the week’s usage in Settings' },
  { file: 'src/lib/words.ts', said: 'work_queue', times: 2, why: 'a part of the log, and a component of the server’s in it' },
  { file: 'src/lib/words.ts', said: 'Work queue', times: 2, why: 'the log’s names for those two' },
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

// What asks whether a text begins another, ends it or stands in it, and those of
// them that take the text for a pattern.
const SEARCHES = ['startsWith', 'endsWith', 'includes', 'indexOf', 'search', 'match', 'RegExp']
const BY_PATTERN = ['search', 'match', 'RegExp']

// Which of them a literal is given to, by itself or as a part of what is given;
// or undefined.
function searchOf(node) {
  const { parent } = node
  if ((ts.isCallExpression(parent) || ts.isNewExpression(parent)) && parent.arguments?.includes(node)) {
    const { text } = parent.expression.name ?? parent.expression
    return SEARCHES.find((name) => name === text)
  }
  return ts.isExpression(parent) || ts.isTemplateSpan(parent) ? searchOf(parent) : undefined
}

// The words a pattern looks for, its marks apart.
const PATTERN_MARKS = /\\[a-z]|\(\?(?:<?[=!]|<\w+>|:)|[\\^$|()?*+{}[\]./]/gi
const lookedFor = (pattern) => pattern.split(PATTERN_MARKS).map((each) => each.trim())

// What a selector asks of an attribute, by any operator: each value in a text,
// as far as it goes there, where the selector is cut in two and the text is one
// of its halves.
const VALUES = /\[[\w-]+\s*[~|^$*]?=\s*(?:"([^"]*)|'([^']*)|([^\]\s"']+))|^(?:[^[\]]*=)?\s*["']?([^[\]="']+)["']?(?:\s+[is])?\s*\]/gi
const valuesOf = (text) => [...text.matchAll(VALUES)].map((found) => found.slice(1).find((each) => each !== undefined))

// What a file imports, as it writes it, and which of it it runs; its names, those
// of them that are keys, and its literals; those of its literals by which it
// looks for a panel's name or the beginning of one; and each tool's ID that it
// has, or the beginning of one. Each is read once for all the tests here, by its
// name and the whole of its source, since a test changes a file or two and is
// given every other as it stands.
const READ = new Map()
function readOf(file, source) {
  const given = `${file}\n${source}`
  if (!READ.has(given)) READ.set(given, readAnew(file, source))
  return READ.get(given)
}
function readAnew(file, source) {
  const found = { imports: [], run: [], names: [], keys: [], literals: [], looking: [], ofATool: [] }
  const visit = (node) => {
    const isPath = ts.isStringLiteralLike(node) && (ts.isImportDeclaration(node.parent) || ts.isExportDeclaration(node.parent) || (ts.isCallExpression(node.parent) && node.parent.expression.kind === ts.SyntaxKind.ImportKeyword))
    if (isPath) {
      found.imports.push(node.text)
      if (!isOfTypes(node.parent)) found.run.push(node.text)
    } else if (ts.isIdentifier(node) || ts.isPrivateIdentifier(node)) {
      found.names.push(node.text)
      if (hasKey(node.parent) && node.parent.name === node) found.keys.push(node.text)
    } else if (ts.isStringLiteralLike(node) || ts.isTemplateHead(node) || ts.isTemplateMiddleOrTemplateTail(node) || ts.isRegularExpressionLiteral(node) || ts.isJsxText(node)) {
      const { text } = node
      const search = ts.isRegularExpressionLiteral(node) ? 'RegExp' : searchOf(node)
      const pattern = ts.isRegularExpressionLiteral(node) ? text.slice(1, text.lastIndexOf('/')) : text
      const sought = BY_PATTERN.includes(search) ? lookedFor(pattern) : search ? [text] : []
      const values = valuesOf(text)
      found.literals.push(text)
      if (sought.some(isBeginning) || values.some(isAskedOfOne)) found.looking.push(text)
      found.ofATool.push(...new Set([text, ...sought, ...values].filter(isOfATool)))
    }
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
  const leads = (file, given = 'imports') => read.get(file)[given].map((each) => ledTo(files, file, each)).filter(Boolean)
  const found = new Set(ROOTS)
  for (const file of read.keys()) if (knowsATile(read.get(file)) || leads(file).some((to) => ROOTS.includes(to) || DRAWN_AS.includes(to))) found.add(file)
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

// Whether a text is the beginning of a panel's ID or title, of three letters or
// more, or the whole of one between marks.
const isBeginning = (text) => /(?:\P{L}*\p{L}){3}/u.test(text) && (NAMES.some((name) => name.toLowerCase().startsWith(text.toLowerCase())) || FORBIDDEN.includes(` ${wordsOf(text).trim()} `))
const holdsAName = (text) => FORBIDDEN.some((name) => wordsOf(text).includes(name))
// Whether what a selector asks of an attribute tells one panel from another.
const isAskedOfOne = (value) => holdsAName(value) || isBeginning(value)

// The names and the strings of a stylesheet, those that are a panel's name or a
// tool's, and those by which it asks for one among other words: what it asks of
// an attribute, and a class.
function foundInStyle(source) {
  const style = source.replace(/\/\*[\s\S]*?\*\//g, ' ')
  const said = style.match(/"[^"\n]*"|'[^'\n]*'|[\w-]+/g).map((each) => each.replace(/^["']|["']$/g, ''))
  const classes = [...style.matchAll(/\.([\w-]+)/g)].map(([, name]) => name)
  return [...said.filter((text) => isName(text) || isOfATool(text)), ...[...valuesOf(style).filter(isAskedOfOne), ...classes.filter(holdsAName)].filter((text) => !isName(text))]
}

// The words of the code of a file that are of one panel or one tool, or
// innocent: `isHelper` says of a file that every panel is drawn from whether it
// is only a helper, and nothing of any other.
function foundInCode(file, { names, keys, literals, looking, ofATool }, isHelper) {
  const isOfOne = isHelper === undefined ? isName : holdsAName
  const named = isHelper === false ? [path.basename(file).replace(/\.\w+$/, ''), ...names] : keys
  const outOfTheTable = file === TABLE ? [] : names.filter((name) => name === 'MARKS')
  return [...[...named, ...literals].filter(isOfOne), ...looking.filter((text) => !isOfOne(text)), ...ofATool, ...outOfTheTable]
}

// The words in the App that are of one panel or one tool, or innocent, each by
// its file and the name or the literal.
function foundIn(given) {
  const files = new Map(given)
    .set(ICONS, given.get(ICONS).replace(ROWS, '$1}'))
    .set(TABLE, given.get(TABLE).replace(/^export const MARKS = \[[^\]]*\]/m, 'export const MARKS = []'))
  const drawn = new Map(drawnFrom(files).map(([file, , isHelper]) => [file, isHelper]))
  return [...files].flatMap(([file, source]) => (isStyle(file) ? foundInStyle(source) : foundInCode(file, readOf(file, source), drawn.get(file))).map((text) => `${file}: ${text}`))
}

// What the App says of one panel or one tool: each that is found beyond the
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

describe('the App', () => {
  it('names no panel the server ships, and no tool', () => {
    expect([NAMES.length > 7, KINDS]).toEqual([true, ['built-in', 'own', 'module', 'connection', 'account']])
    expect(saidOfOne(SRC)).toEqual([])
  })

  it('has of words that are a panel’s and innocent those of the table, as often as it says and with why, and no other', () => {
    expect(foundIn(SRC).toSorted()).toEqual(INNOCENT.flatMap(({ file, said, times }) => Array(times).fill(`${file}: ${said}`)).toSorted())
    expect(INNOCENT.filter(({ why }) => !why)).toEqual([])
  })

  // What a line is put after in a component.
  const script = '<script setup lang="ts">\n'

  // One more of the same word in a file that the table has, and one in a file
  // that it has not.
  it.each(['src/lib/open.ts', 'src/lib/files.ts', 'src/App.vue', 'src/components/DashboardBlock.vue'])('would be found out by a branch on an ID that is innocent elsewhere, in %s', (file) => {
    const line = "const isOwn = (id: string) => id === 'files'\n"
    const source = SRC.get(file)
    const added = file.endsWith('.vue') ? source.replace(script, () => `${script}${line}`) : `${source}\n${line}`
    expect(added).not.toBe(source)
    expect(saidOfOne(new Map(SRC).set(file, added))).toEqual([`${file}: files`])
  })

  it.each([
    ['src/lib/files.ts', '/api/files/', '/api/kept/', '/api/files/'],
    ['src/App.vue', "view.value = 'files'", "view.value = 'listed'", 'files'],
  ])('is found out where an innocent word has gone, so that the table lets nothing stand in its place, in %s', (file, there, instead, said) => {
    const without = SRC.get(file).replace(there, instead)
    expect(without).not.toBe(SRC.get(file))
    expect(saidOfOne(new Map(SRC).set(file, without))).toEqual([`${file}: ${said}, no more`])
  })

  it('has what every panel is drawn from found by what it imports: the four it all comes from, what takes from them or draws a panel, and the components those draw with', () => {
    const found = drawnFrom(SRC).map(([file]) => file)
    expect(found).toEqual(expect.arrayContaining([...ROOTS, ...DRAWN_AS, ...['TileLead', 'PanelMark'].map((name) => `src/components/${name}.vue`), ...['block', 'monogram', 'picture', 'skeleton'].flatMap((part) => filesOf(`src/components/ui/${part}`))]))
    expect(found).toEqual(expect.arrayContaining(['src/dashboard.ts', 'src/components/DashboardView.vue']))
    // Each of these has a view, or words, named as a panel is.
    expect(found.filter((file) => [WORDS, 'src/App.vue'].includes(file))).toEqual([])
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
    const files = new Map(SRC).set(file, source)
    expect(saidOfOne(files)).toContain(`${file}: ${said}`)
    expect(drawnFrom(files).map(([each]) => each)).toContain(file)
  })

  // Each a line in a file that is here, `line` in the place of `there`.
  const ofWaiting = ':waiting="dashboard.state.waiting"'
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
    ['a name made of a panel’s, beside what a tile carries', 'src/components/LogScreen.vue', script, `${script}const usageTile = (tile: HTMLElement) => tile.dataset.panel\n`, 'usageTile'],
    ['a rule of the theme’s, by the ID a tile carries', 'src/theme.css', /$/, `\n[data-panel=${NAMES[0]}] {\n  opacity: 0.5;\n}\n`, NAMES[0]],
    ['a rule by a title, in quotes', 'src/main.css', /$/, `\n[aria-label='${titleOf('files')}'] {\n  opacity: 0.5;\n}\n`, titleOf('files')],
    ['a rule by the beginning of a tool’s ID', 'src/theme.css', /$/, "\n[data-panel^='connection:'] {\n  opacity: 0.5;\n}\n", 'connection:'],
    ['a table of the dashboard’s words by a panel’s ID', WORDS, "    nothing: 'Nothing to show.',\n", `    nothing: 'Nothing to show.',\n    nothingIn: { ${NAMES[0]}: 'All done.' } as Record<string, string>,\n`, NAMES[0]],
    ['a table beside them that they are made of', WORDS, 'const NOT_SAVED = {', `const NOT_SAVED = {\n  '${titleOf('files')}': 'Could not save the list.',`, titleOf('files')],
    ['a branch in a sentence of theirs', WORDS, 'gone: (title: string) => `', `gone: (title: string) => title === '${NAMES[1]}' ? 'All done.' : \``, NAMES[1]],
    ['a table of another view’s words by a panel’s ID', WORDS, '  suggest: {\n', `  suggest: {\n    own: { ${NAMES[0]}: 'Ask for one.' },\n`, NAMES[0]],
    ['a pattern in the App’s words', WORDS, /$/, '\nexport const isOwn = (id: string) => /^queue$/.test(id)\n', '/^queue$/'],
    ['a branch on whose a thing is that is quoted', 'src/components/QuotedItem.vue', script, `${script}const isOwn = (item: Quoted) => item.panel === 'memory'\n`, 'memory'],
    ['a class by whose it is', 'src/components/QuotedItem.vue', 'class="flex min-w-0 flex-col"', `:class="['flex min-w-0 flex-col', item.panel === 'memory' && 'opacity-50']"`, 'memory'],
    ['a branch on a panel’s ID in the message box', 'src/components/MessageComposer.vue', script, `${script}const isOwn = (id: string) => id === 'queue'\n`, 'queue'],
    ['a branch on one in the store', 'src/lib/store.ts', /$/, "\nexport const isOwn = (id: string) => id === 'usage'\n", 'usage'],
    ['a branch on one in what hears the notices', 'src/lib/live.ts', /$/, "\nexport const isOwn = (id: string) => id === 'subagents'\n", 'subagents'],
    ['a table by the panels’ titles in what hears the notices', 'src/lib/live.ts', /$/, "\nexport const WAITS: Record<string, number> = { Subagents: 1000 }\n", 'Subagents'],
    ['a branch on one in the App', 'src/App.vue', script, `${script}const isOwn = (id: string) => id === 'context'\n`, 'context'],
    ['a class of the App’s, by a title', 'src/App.vue', '<DashboardView ', `<DashboardView class="[&_[aria-label='Usage']]:opacity-50" `, "[&_[aria-label='Usage']]:opacity-50"],
    ['a class of the App’s, by a title among other words', 'src/App.vue', '<DashboardView ', `<DashboardView class="[&_[aria-label='Usage,_37%']]:opacity-50" `, "[&_[aria-label='Usage,_37%']]:opacity-50"],
    ['a query of the App’s, by a title', 'src/App.vue', script, `${script}const own = () => document.querySelector("[aria-label='Usage']")\n`, "[aria-label='Usage']"],
    ['the beginning of an ID in the tile', 'src/components/PanelTile.vue', script, `${script}const isOwn = (id: string) => id.startsWith('subagent')\n`, 'subagent'],
    ['the beginning of an ID in the tile’s template', 'src/components/PanelTile.vue', '<template>\n', `<template>\n  <i v-if="glance.id?.startsWith('subagent')" />\n`, 'subagent'],
    ['the beginning of an ID in the App', 'src/App.vue', script, `${script}const isOwn = (id: string) => id.startsWith('subagent')\n`, 'subagent'],
    ['the beginning of a title in the App, by a pattern', 'src/App.vue', script, `${script}const isOwn = (title: string) => /^(?:Work|Recent f)/i.test(title)\n`, '/^(?:Work|Recent f)/i'],
    ['the beginning of an ID in the store, in a string that is a pattern', 'src/lib/store.ts', /$/, "\nexport const isOwn = (id: string) => id.search('^usa') === 0\n", '^usa'],
    ['an ID and what stands after it, in the store', 'src/lib/store.ts', /$/, "\nexport const isOwn = (key: string) => key.startsWith('queue-')\n", 'queue-'],
    ['a query of the App’s, by the beginning of an ID', 'src/App.vue', script, `${script}const own = () => document.querySelector('[data-panel^=subagent]')\n`, '[data-panel^=subagent]'],
    ['a class of the App’s, by the beginning of a title', 'src/App.vue', '<DashboardView ', `<DashboardView class="[&_[aria-label*='Usa']]:opacity-50" `, "[&_[aria-label*='Usa']]:opacity-50"],
    ['a rule of the theme’s, by the beginning of an ID', 'src/theme.css', /$/, '\n[data-panel^=subagent] {\n  opacity: 0.5;\n}\n', 'subagent'],
    ['a rule by a title among other words', 'src/theme.css', /$/, "\n[aria-label='Usage, 37%'] {\n  opacity: 0.5;\n}\n", 'Usage, 37%'],
    ['a rule by a class that is named for a panel', 'src/main.css', /$/, '\n.tile-queue {\n  opacity: 0.5;\n}\n', 'tile-queue'],
  ])('would be found out by %s', (_, file, there, line, said) => {
    const source = SRC.get(file).replace(there, () => line)
    expect(source).not.toBe(SRC.get(file))
    expect(saidOfOne(new Map(SRC).set(file, source))).toContain(`${file}: ${said}`)
  })

  // Each a new file that has panels, or their tiles, and imports nothing of the
  // dashboard.
  it.each([
    ['asks the server for the panels', "import { api } from './app'\nexport const own = async () => (await api.dashboard()).data.panels.find(({ id }) => id === 'memory')", 'memory'],
    ['is handed them by whoever provides them', "import { inject } from 'vue'\nexport const own = () => inject('panels').find((panel) => panel.title === 'Work queue')", 'Work queue'],
    ['asks for a tile by a selector in two strings, with the ID whole', "export const own = () => document.querySelector('[data-' + 'panel=' + 'queue]')", 'queue]'],
    ['asks for one with the ID cut as well', "export const own = () => document.querySelector('[data-panel=\"que' + 'ue\"]')", '[data-panel="que'],
    ['asks for one with the attribute cut', "export const own = () => document.querySelector('[data-pa' + 'nel=queue]')", 'nel=queue]'],
    ['knows a panel by the beginning of its ID', "export const isOwn = (id: string) => id.startsWith('subagent')", 'subagent'],
    ['knows a tool’s by a pattern', 'export const isAdded = (id: string) => /^connection:/.test(id)', 'connection:'],
  ])('would be found out by a new file that %s', (_, source, said) => {
    expect(saidOfOne(new Map(SRC).set('src/own.ts', source))).toEqual([`src/own.ts: ${said}`])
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

  it('leaves alone a file that is handed the one dashboard, asks for any tile, has the dashboard’s view or asks how another text begins', () => {
    const lines = ["const isPicture = (type: string) => type.startsWith('image/')", "const first = () => document.querySelector('[data-panel]')", 'const board = ref<InstanceType<typeof DashboardView> | null>(null)', "const later = () => import('./components/DashboardView.vue')"]
    const app = SRC.get('src/App.vue').replace("from './dashboard'", "from './handed'").replace(script, () => `${script}${lines.join('\n')}\n`)
    for (const line of ["from './handed'", ...lines]) expect(app).toContain(line)
    expect(saidOfOne(new Map(SRC).set('src/handed.ts', "export { dashboard } from './dashboard'").set('src/App.vue', app))).toEqual([])
  })

  it('leaves a sentence that names a panel, a rule for any tile and a comment in a stylesheet alone', () => {
    const files = new Map(SRC)
      .set(WORDS, SRC.get(WORDS).replace("    nothing: 'Nothing to show.',\n", `$&    unread: 'The ${NAMES[1].toLowerCase()} cannot be read.',\n    left: (count: number) => \`${NAMES[1]}: \${count} ${NAMES[10]}.\`,\n`))
      .set('src/theme.css', `${SRC.get('src/theme.css')}\n[data-panel] {\n  opacity: 1; /* ${NAMES[0]} */\n}\n`)
    expect([files.get(WORDS).includes('unread:'), files.get(WORDS).includes('left:')]).toEqual([true, true])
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
  it('has it followed into the helpers of lib that it runs, and theirs, but not into the App’s words', () => {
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

  // By a name among other words, which counts in what a panel is drawn from alone.
  it('would be found out by a new helper that the glance runs, and not by one it takes a type of', () => {
    const glance = SRC.get('src/lib/glance.ts')
    const taking = (words) => saidOfOne(new Map(SRC).set('src/lib/own.ts', "export const isOwn = (name: string) => name === 'context tile'\nexport type Own = string\n").set('src/lib/glance.ts', `${words}\n${glance}`))
    for (const words of ["import { isOwn } from './own'", "import { isOwn, type Own } from './own'", "export { isOwn } from './own'", "import './own'"]) expect(taking(words)).toEqual(['src/lib/own.ts: context tile'])
    for (const words of ["import type { Own } from './own'", "import { type Own } from './own'", "export type { Own } from './own'"]) expect(taking(words)).toEqual([])
  })

  it('may name one in a comment, and a component drawn with is read as well', () => {
    const words = `/* ${NAMES[1]} */ // ${NAMES[0]}`
    expect(saidOfOne(new Map(SRC).set('src/components/Tile.vue', tile(words, `<!-- ${NAMES[2]} --><p />`)))).toEqual([])
    const files = new Map(SRC).set('src/components/Tile.vue', tile("import Ring from './Ring.vue'", '<Ring />')).set('src/components/Ring.vue', `<template><p title="The ${NAMES[4]} ring" /></template>`)
    expect(saidOfOne(files)).toEqual([`src/components/Ring.vue: The ${NAMES[4]} ring`])
  })
})
