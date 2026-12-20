// @ts-nocheck: run by Node, reading files, which the App's types do not cover.
// @vitest-environment node
//
// The App's scan for Tailwind, read from the files: the App's stylesheet,
// main.css, leaves out of it exactly the kit's parts that no file of the
// App imports, by itself or through a part it imports, so that the App's
// CSS holds no rule only a page of the kit needs. The kit page's
// stylesheet still reads them.

import { readdirSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'

const SRC = path.resolve(__dirname, '../../src')
const UI = path.join(SRC, 'components/ui')

const files = (folder: string): string[] =>
  readdirSync(folder, { withFileTypes: true }).flatMap((entry) => (entry.isDirectory() ? files(path.join(folder, entry.name)) : [path.join(folder, entry.name)]))
const read = (file: string) => readFileSync(file, 'utf8')

// Each part a folder of the kit exports by name, as its index.ts names it.
const exported = new Map<string, string>()
for (const index of files(UI).filter((file) => path.basename(file) === 'index.ts')) {
  for (const [, name, file] of read(index).matchAll(/export \{ default as (\w+) \} from '\.\/(\w+\.vue)'/g)) exported.set(`${path.dirname(index)}:${name}`, path.join(path.dirname(index), file))
}

// The parts a file imports: by name from a folder of the kit, or by its
// own .vue file, through the alias or a relative path, in an import, an
// export or a dynamic import.
function partsOf(file: string): string[] {
  const text = read(file)
  const named = [...text.matchAll(/import \{([^}]*)\} from '@\/components\/ui\/([\w-]+)'/g)].flatMap(([, names, folder]) =>
    names.split(',').map((name) => exported.get(`${path.join(UI, folder)}:${name.trim().split(/\s+as\s+/)[0]}`)),
  )
  const direct = [...text.matchAll(/(?:from|import\s*\()\s*['"]([^'"]+\.vue)['"]/g)].map(([, given]) =>
    given.startsWith('@/') ? path.join(SRC, given.slice(2)) : path.resolve(path.dirname(file), given),
  )
  return [...named, ...direct].filter((part): part is string => part !== undefined && part.startsWith(UI))
}

const PARTS = files(UI).filter((file) => file.endsWith('.vue'))
const drawn = new Set<string>()
const reach = (file: string) => {
  for (const part of partsOf(file)) {
    if (drawn.has(part)) continue
    drawn.add(part)
    reach(part)
  }
}
for (const file of files(SRC).filter((each) => /\.(vue|ts)$/.test(each) && !each.startsWith(UI))) reach(file)

const leftOut = [...read(path.join(SRC, 'main.css')).matchAll(/@source not '\.\/([^']+)'/g)].map(([, relative]) => path.join(SRC, relative))

describe('the App’s scan', () => {
  it('leaves out exactly the kit’s parts that no file of the App imports', () => {
    const name = (file: string) => path.relative(SRC, file)
    expect(drawn.size).toBeGreaterThan(40)
    expect(leftOut.map(name).sort()).toEqual(PARTS.filter((part) => !drawn.has(part)).map(name).sort())
  })

  it('is the theme’s, which the kit page’s stylesheet imports without them', () => {
    expect(read(path.join(SRC, 'main.css'))).toMatch(/^@import '\.\/theme\.css';$/m)
    expect(read(path.resolve(__dirname, '../../kit/kit.css'))).not.toMatch(/@source not/)
  })
})
