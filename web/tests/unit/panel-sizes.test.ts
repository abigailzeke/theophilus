// @ts-nocheck: reads the server's own list from its file, which the App's types do not cover.
//
// The sizes of a panel's tile: the App draws every size the server may give,
// read from the server's own list, and has no other, so that none it gives is
// drawn as small for want of being known. A server whose definitions say
// nothing of a size gives none, and has no list of them.

import { readFileSync } from 'node:fs'
import path from 'node:path'
import { expect, it } from 'vitest'
import { PANEL_SIZES, panelsOf } from '../../src/lib/dashboard'

const DEFINITIONS = readFileSync(path.resolve(process.cwd(), '../src/theophilus/panel_definitions.py'), 'utf8')
const listed = /^SIZES = \(([^)]*)\)/m.exec(DEFINITIONS)
const given = listed && [...listed[1].matchAll(/"([^"]*)"/g)].map(([, word]) => word)

const sizeOf = (size) => panelsOf({ panels: [{ id: 'one', title: 'One', shown: true, blocks: [], size }] })[0].size

it('are the server’s, each and no other, where its definitions have one', () => {
  if (given) expect([...given].sort()).toEqual([...PANEL_SIZES].sort())
  else expect(DEFINITIONS).not.toMatch(/\bsizes?\b/i)
})

it('are each taken as given, and one of no version is small', () => {
  expect(PANEL_SIZES.map(sizeOf)).toEqual([...PANEL_SIZES])
  expect(['a size of no version', 'constructor', '', 7, null, undefined].map(sizeOf)).toEqual(Array(6).fill('small'))
})
