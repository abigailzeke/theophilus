// @ts-nocheck: the look tool is plain JavaScript run by Node, with no types.
// Records built by hand for the look tool's compare, in the shape
// look-record.mjs's snapshot() gives; captures of them, finished unless a
// test says otherwise; and two captures of them compared.

import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import zlib from 'node:zlib'
import { vi } from 'vitest'
import { compare } from '../../e2e/look-compare.mjs'

export const PROPERTIES = ['color', 'margin-left', 'width']
const STYLE = ['rgb(0, 0, 0)', '0px', '10px']

export function el(tag, attributes = {}, children = [], extra = {}) {
  return { tag, attributes, style: [...STYLE], box: [0, 0, 10, 10], children, ...extra }
}

export const text = (data) => ({ text: data })

// A state's record: a page whose body holds `children`.
export function page(...children) {
  return { properties: PROPERTIES, document: el('html', {}, [el('body', {}, children)]) }
}

export function rule(selector, declarations, around = []) {
  return { around, selector, declarations }
}

// look.json as a capture writes it, marked finished unless `finished` is
// false.
export function lookOf(states, { finished = true } = {}) {
  return { chrome: 'test', only: null, states, ...(finished && { finished: true }) }
}

const folders = []

// A capture folder holding look.json, unless `look` is false; each state's
// record; and the rule list, unless `rules` is null.
export async function captureOf({ states = {}, rules = [], look = lookOf(Object.keys(states)) } = {}) {
  const folder = await mkdtemp(path.join(tmpdir(), 'look-'))
  folders.push(folder)
  if (look) await writeFile(path.join(folder, 'look.json'), `${JSON.stringify(look)}\n`)
  const write = (name, record) => writeFile(path.join(folder, `${name}.json.br`), zlib.brotliCompressSync(JSON.stringify(record)))
  for (const [name, record] of Object.entries(states)) await write(name, record)
  if (rules) await write('rules', rules)
  return folder
}

// The compare of two captures, with the lines it printed and its exit code.
export async function compareOf(before, after, declare = null) {
  const [was, is] = [await captureOf(before), await captureOf(after)]
  let declareFile
  if (declare !== null) {
    await mkdir(path.join(was, 'declare'), { recursive: true })
    declareFile = path.join(was, 'declare', 'expected.txt')
    await writeFile(declareFile, declare)
  }
  return compareFolders(was, is, declareFile)
}

export async function compareFolders(before, after, declareFile) {
  const lines = []
  const log = vi.spyOn(console, 'log').mockImplementation((line) => lines.push(String(line)))
  try {
    const code = await compare(before, after, declareFile)
    return { code, lines, differences: lines.filter((line) => line.startsWith('  ')) }
  } finally {
    log.mockRestore()
  }
}

export async function removeFolders() {
  await Promise.all(folders.splice(0).map((folder) => rm(folder, { recursive: true, force: true })))
}
