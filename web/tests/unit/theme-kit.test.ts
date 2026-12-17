// @ts-nocheck: run by Node, which reads the theme and compiles it with Tailwind's own compiler.
// @vitest-environment node
//
// What the kit's parts (shadcn-vue, style reka-maia, as K1 and K2 copy them
// from its registry) take from the theme, held to the theme as Tailwind
// compiles it: each class they use makes a rule, and the base rule the
// kit's own setup gives every element is there.

import { readFile } from 'node:fs/promises'
import path from 'node:path'
import { compile } from 'tailwindcss'
import { describe, expect, it } from 'vitest'

const WEB = process.cwd()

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

const compiler = await compile(await readFile(path.join(WEB, 'src/theme.css'), 'utf8'), { base: path.join(WEB, 'src'), loadStylesheet })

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

describe('the kit’s parts on the theme', () => {
  // Each class a registry part uses that reads a scale of the theme, by the
  // parts that use it. rounded-4xl is the pill of Button, Badge, Input and
  // NativeSelect.
  it.each([
    ['rounded-4xl', 'button, badge, input, native-select'],
    ['rounded-2xl', 'card, item'],
    ['rounded-xl', 'textarea, field'],
    ['rounded-lg', 'alert, item'],
    ['rounded-md', 'item'],
    ['rounded-full', 'switch, radio-group'],
    ['shadow-lg', 'dropdown-menu'],
    ['text-xs', 'badge, button'],
    ['text-sm', 'most parts'],
    ['text-base', 'card, input, textarea'],
    ['font-medium', 'most parts'],
    ['font-normal', 'field, item'],
    ['leading-snug', 'field, item'],
    ['bg-input/30', 'button, input, native-select, badge'],
    ['ring-foreground/10', 'card'],
    ['data-checked:bg-primary', 'switch, checkbox, radio-group'],
    ['data-unchecked:bg-input', 'switch'],
    ['data-disabled:opacity-50', 'switch, dropdown-menu'],
    ['group-has-data-horizontal/field:text-balance', 'field'],
  ])('makes a rule for %s, which %s use', (name) => {
    expect(rulesFor(name)).not.toBe('')
  })

  it('gives every element the theme’s border colour, as the kit’s own base layer does', () => {
    // shadcn-vue's setup writes `* { @apply border-border outline-ring/50 }`
    // into the base layer; Alert, and a FieldLabel holding a Field, draw a
    // bare `border` and take its colour from it.
    expect(baseLayer()).toMatch(/(^|[\s,{])\*[^{]*\{[^}]*border-color:\s*var\(--color-border\)/)
  })
})
