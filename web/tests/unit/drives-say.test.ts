// @ts-nocheck: run by Node, reading files, which the App's types do not cover.
// @vitest-environment node
//
// The kit's drive says each check that it counts, read from its own source:
// one function counts a result and writes its line, and nothing else counts
// one, so that a run that ends with a failure has a line that says which.

import { readFileSync } from 'node:fs'
import path from 'node:path'
import { expect, it } from 'vitest'

it('the kit’s drive counts no check that it does not say', () => {
  const source = readFileSync(path.resolve(__dirname, '../../e2e/kit.mjs'), 'utf8')
  const [record] = /^function record\([\s\S]*?^\}$/m.exec(source)
  const counts = /results\.push\(/g
  expect([source.match(counts).length, record.match(counts).length, /console\.log\(.*FAIL.*name/.test(record)]).toEqual([1, 1, true])
})
