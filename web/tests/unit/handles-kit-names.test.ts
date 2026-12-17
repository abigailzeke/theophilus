// @ts-nocheck: run by Node, reading files, which the App's types do not cover.
// @vitest-environment node
//
// The App's handles against shadcn-vue's parts. `data-slot` is the kit's:
// its parts carry one, and its styles and its parts' own classes select by
// it. The App's own handles are `data-testid`, so no file of the App's
// outside the kit's folder writes a `data-slot`, and none can be styled or
// found as one of the kit's parts by mistake.

import { readdirSync, readFileSync, statSync } from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'

const SRC = path.resolve(__dirname, '../../src')
const KIT = path.join(SRC, 'components', 'ui')

function sources(folder: string): string[] {
  return readdirSync(folder).flatMap((name) => {
    const at = path.join(folder, name)
    if (at === KIT) return []
    if (statSync(at).isDirectory()) return sources(at)
    return /\.(vue|ts)$/.test(name) ? [at] : []
  })
}

describe('the App’s handles', () => {
  it('are no data-slot outside the kit’s own parts', () => {
    const written = sources(SRC).filter((file) => /data-slot/.test(readFileSync(file, 'utf8'))).map((file) => path.relative(SRC, file))
    expect(written).toEqual([])
  })
})
