// @ts-nocheck: run by Node, reading files, which the App's types do not cover.
// @vitest-environment node
//
// No style block in the App's source or the kit page's. The App's policy
// takes styles from its own files alone, and a style block in a component
// breaks no policy at all: the bundler moves it into the stylesheet, out
// of the reach of every drive that listens for a violation. The theme and
// the utilities are the App's styles, and nothing else is.

import { readdirSync, readFileSync, statSync } from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'

const WEB = path.resolve(__dirname, '../..')
const ROOTS = [path.join(WEB, 'src'), path.join(WEB, 'kit')]
const BUILT = path.join(WEB, 'kit', 'dist')

function sources(folder: string): string[] {
  return readdirSync(folder).flatMap((name) => {
    const at = path.join(folder, name)
    if (at === BUILT) return []
    if (statSync(at).isDirectory()) return sources(at)
    return /\.(vue|html|ts)$/.test(name) ? [at] : []
  })
}

describe('the App’s source and the kit page’s', () => {
  it('hold no style block', () => {
    const files = ROOTS.flatMap(sources)
    expect(files.length).toBeGreaterThan(50)
    const found = files.filter((file) => /<style[\s>]/i.test(readFileSync(file, 'utf8'))).map((file) => path.relative(WEB, file))
    expect(found).toEqual([])
  })
})
