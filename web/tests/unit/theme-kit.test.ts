// @ts-nocheck: run by Node, which reads the theme and compiles it with Tailwind's own compiler.
// @vitest-environment node
//
// The kit's parts as they stand in src/components/ui (shadcn-vue, style
// reka-maia, restyled to Direction A's names when a slice copies them),
// held to the theme as Tailwind compiles it: no part uses a class of a
// scale the theme clears that then makes no rule, as a part copied in
// unedited from the registry would; and the base rule the kit's own setup
// gives every element is there; and what the theme makes of a class of its
// own.

import { readdir, readFile } from 'node:fs/promises'
import path from 'node:path'
import { compile } from 'tailwindcss'
import { describe, expect, it } from 'vitest'

const WEB = process.cwd()
const PARTS = path.join(WEB, 'src/components/ui')

// A stylesheet the theme imports: its own files by path, a package's by the
// style its package.json names.
async function loadStylesheet(id, base) {
  let file = path.resolve(base, id)
  if (!id.startsWith('.')) {
    const folder = path.join(WEB, 'node_modules', id)
    const manifest = JSON.parse(await readFile(path.join(folder, 'package.json'), 'utf8'))
    file = path.join(folder, manifest.style ?? manifest.exports['.'].style)
  }
  return { path: file, base: path.dirname(file), content: await readFile(file, 'utf8') }
}

// A plugin the theme names, as Tailwind's Vite plugin loads it: its
// package's module.
async function loadModule(id, base) {
  return { path: id, base, module: (await import(id)).default }
}

const compiler = await compile(await readFile(path.join(WEB, 'src/theme.css'), 'utf8'), { base: path.join(WEB, 'src'), loadStylesheet, loadModule })

// The CSS Tailwind writes for one class, without the rest of the page.
function rulesFor(name) {
  const css = compiler.build([name])
  const escaped = `.${name.replace(/[^\w-]/g, (character) => `\\${character}`)}`
  return css.includes(escaped) ? css : ''
}

// What the base layer holds: Tailwind's preflight, then the theme's own.
function baseLayer() {
  const css = compiler.build(['border'])
  const blocks = []
  for (let open = css.indexOf('@layer base {'); open !== -1; open = css.indexOf('@layer base {', open + 1)) {
    let depth = 0
    for (let at = css.indexOf('{', open); at < css.length; at += 1) {
      if (css[at] === '{') depth += 1
      if (css[at] === '}' && --depth === 0) {
        blocks.push(css.slice(open, at))
        break
      }
    }
  }
  return blocks.join('\n')
}

// The utilities that read a scale the theme clears for A's own: colour,
// face, weight, size of text, letter spacing, radius, shadow and easing;
// a few of them also stand bare.
const CLEARED = /^-?((rounded|shadow|border|outline|ring)$|(rounded|shadow|text|font|tracking|ease|bg|border|ring|outline|fill|stroke|decoration|caret|accent|divide|placeholder|from|via|to)-)/

// A class without its variants: what follows its last colon outside brackets.
function utility(name) {
  let depth = 0
  let start = 0
  for (let at = 0; at < name.length; at += 1) {
    if ('[('.includes(name[at])) depth += 1
    if ('])'.includes(name[at])) depth -= 1
    if (name[at] === ':' && depth === 0) start = at + 1
  }
  return name.slice(start).replace(/^!/, '')
}

// Every word of every part's files that is a class of a cleared scale, with
// the file it is in. An attribute's name, which ends in =, is no class.
async function clearedClasses() {
  const found = []
  for (const entry of await readdir(PARTS, { recursive: true, withFileTypes: true })) {
    if (!entry.isFile() || !/\.(vue|ts)$/.test(entry.name)) continue
    const file = path.join(entry.parentPath, entry.name)
    for (const word of (await readFile(file, 'utf8')).split(/[\s'"`]+/)) {
      if (!word.endsWith('=') && CLEARED.test(utility(word))) found.push({ name: word, file: path.relative(PARTS, file) })
    }
  }
  return found
}

describe('the kit’s parts on the theme', () => {
  it('use no class of a scale the theme clears that makes no rule', async () => {
    const found = await clearedClasses()
    expect(found.length).toBeGreaterThan(50)
    expect(found.filter(({ name }) => rulesFor(name) === '').map(({ name, file }) => `${name} in ${file}`)).toEqual([])
  })

  it('would be caught copied in unedited: the registry’s pill, rounded-4xl, is a step A lacks', () => {
    expect(rulesFor('rounded-4xl')).toBe('')
    expect(rulesFor('rounded-control')).not.toBe('')
  })

  it('gives every element the theme’s border colour, as the kit’s own base layer does', () => {
    // shadcn-vue's setup writes `* { @apply border-border outline-ring/50 }`
    // into the base layer; Alert, and a FieldLabel holding a Field, draw a
    // bare `border` and take its colour from it.
    expect(baseLayer()).toMatch(/(^|[\s,{])\*[^{]*\{[^}]*border-color:\s*var\(--color-border\)/)
  })

  it('counts the lines of words in a room by their own height, one at the least, leaving what is asked for to what stands beside them, and ends them by no part of a line', () => {
    const rule = rulesFor('line-clamp-room-4/3').replace(/\s+/g, ' ')
    expect(rule).toContain('--room: calc(100cqh - calc(var(--spacing) * 4) + 0.5px);')
    expect(rule).toContain('max-height: max(1lh, min(3 * 1lh, round(down, var(--room), 1lh)));')
    expect(rule).toContain('-webkit-line-clamp: max(1, min(3, round(down, var(--room) / 1lh, 1)));')
  })
})
