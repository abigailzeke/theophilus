// @ts-nocheck: reads the server's own table from its file, which the App's types do not cover.
//
// The kinds of block: the App shapes every kind the server may give, read from
// the server's own table, and has no other, so that none it gives is passed over
// for want of being known.

import { readFileSync } from 'node:fs'
import path from 'node:path'
import { expect, it } from 'vitest'
import { panelsOf } from '../../src/lib/dashboard'

const BLOCKS = readFileSync(path.resolve(process.cwd(), '../src/theophilus/panel_blocks.py'), 'utf8')
const [, table] = /^KINDS: [^=]*= \{\n([\s\S]*?)^\}/m.exec(BLOCKS)
const given = [...table.matchAll(/^ {4}([A-Z]+): Kind\(/gm)].map(([, name]) => new RegExp(`^${name} = "(.*)"$`, 'm').exec(BLOCKS)[1])

// One of each kind that the App has, as small as its kind allows.
const LEAST = {
  text: { text: 'A line.' },
  list: { items: [{ title: 'One' }] },
  questions: { items: [{ number: 1, question: 'Which?' }] },
  pairs: { pairs: [{ name: 'One', value: '1' }] },
  meter: { label: 'One', share: 0 },
  status: { tone: 'good', text: 'Well' },
  schedule: { day: '2027-04-15', total: 1, groups: [{ items: [{ number: 1, title: 'One' }] }] },
}
const shapedOf = (...kinds) => panelsOf({ panels: [{ id: 'one', title: 'One', shown: true, blocks: kinds.map((kind) => ({ kind, ...LEAST[kind] })) }] })[0].blocks.map(({ kind }) => kind)

it('are the server’s, each and no other', () => {
  expect(given.length).toBeGreaterThan(5)
  expect(Object.keys(LEAST).sort()).toEqual([...given].sort())
})

it('are each shaped, and one of no version is passed over', () => {
  expect(shapedOf(...given)).toEqual(given)
  expect(shapedOf('a kind of no version', 'constructor', '', 7, null, undefined)).toEqual([])
})
