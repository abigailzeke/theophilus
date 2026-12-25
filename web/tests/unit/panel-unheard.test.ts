// @ts-nocheck: run by Node, reading files, which the App's types do not cover.
// @vitest-environment node
//
// Every panel that made-up-panels.ts makes is drawn by some test: each kind of
// first block has a file of its own, which draws all those of its kind
// (panel-unheard.ts), so that a kind added there is not left undrawn.

import { existsSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { expect, it } from 'vitest'
import { UNHEARD } from './made-up-panels'

it('the panels of tools the App has never heard of are drawn whole, each kind of first block in a file of its own', () => {
  const kinds = [...new Set(UNHEARD.map(({ kind }) => kind))]
  const drawn = kinds.filter((kind) => {
    const file = path.join(__dirname, `panel-unheard-${kind}.test.ts`)
    return existsSync(file) && readFileSync(file, 'utf8').includes(`\nit(...drawsUnheard('${kind}'))\n`)
  })
  expect([kinds.length > 6, drawn]).toEqual([true, kinds])
})
