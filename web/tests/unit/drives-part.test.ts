// @ts-nocheck: run by Node, starting it, which the App's types do not cover.
// @vitest-environment node
//
// The parts that several machines share the chain of drives by: a drive that
// was in none of them, or a page of the kit, would never run there, and nothing
// would say so.

import { execFileSync, spawnSync } from 'node:child_process'
import { readFileSync, readdirSync } from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'

const WEB = path.resolve(__dirname, '../..')
const KIT = 'node e2e/kit.mjs'
const pages = readdirSync(path.join(WEB, 'kit/pages')).map((file) => path.basename(file, '.vue')).sort()
// The chain, the kit's drive once for each of its pages.
const chain = JSON.parse(readFileSync(path.join(WEB, 'package.json'), 'utf8')).scripts.e2e.split(' && ').flatMap((step) => (step === KIT ? pages.map((page) => `${KIT} ${page}`) : step))
const isDrive = (step) => step.startsWith('node e2e/')

const partOf = (part, parts) =>
  execFileSync(process.execPath, [path.join(WEB, 'e2e/part.mjs'), String(part), String(parts)], { encoding: 'utf8' })
    .trimEnd()
    .split('\n')
    .map((line) => line.split('\t')[1])

describe('the parts of the chain of drives', () => {
  it.each([1, 7])('hold each drive once, and that of each page of the kit, when there are %i', (parts) => {
    const steps = Array.from({ length: parts }, (_, index) => partOf(index + 1, parts))
    expect(steps.flat().filter(isDrive).toSorted()).toEqual(chain.filter(isDrive).toSorted())
  })

  it('hold every build, in the chain’s order with their drives', () => {
    const steps = partOf(3, 7)
    expect(steps).toEqual(chain.filter((step) => !isDrive(step) || steps.includes(step)))
  })
})

// What it was given would else be no page, and the drive of it would pass.
it('the kit’s drive refuses a page that the kit has not', () => {
  const { status, stderr } = spawnSync(process.execPath, [path.join(WEB, 'e2e/kit.mjs'), pages[0], 'nothing'], { encoding: 'utf8', timeout: 4_000 })
  expect([status, stderr]).toEqual([2, 'no page of the kit is named nothing\n'])
})

// What the workflow leaves out is said by the tests of tests/deploy, and so
// that they are left out is said here.
describe('the workflow', () => {
  it('runs the tests of what it runs', () => {
    const workflow = readFileSync(path.join(WEB, '../.github/workflows/whole.yml'), 'utf8')
    expect(/^ +sets: \[(.+)\]$/m.exec(workflow)[1].split(/,? /)).toContain('deploy')
  })
})
