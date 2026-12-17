// @ts-nocheck: the look tool is plain JavaScript run by Node, with no types.
// Records built by hand for the look tool, in the shape look-record.mjs's
// snapshot() gives; captures of them, finished unless a test says
// otherwise; and the compare, words and the command line run on them.

import { spawnSync } from 'node:child_process'
import { mkdtemp, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import zlib from 'node:zlib'
import { vi } from 'vitest'
import { compare } from '../../e2e/look-compare.mjs'
import { words } from '../../e2e/look-words.mjs'

const LOOK = fileURLToPath(new URL('../../e2e/look.mjs', import.meta.url))

export const PROPERTIES = ['color', 'margin-left', 'width', 'display', 'visibility', 'opacity']
const STYLE = ['rgb(0, 0, 0)', '0px', '10px', 'block', 'visible', '1']

export function el(tag, attributes = {}, children = [], extra = {}) {
  return { tag, attributes, style: [...STYLE], box: [0, 0, 10, 10], children, ...extra }
}

export const text = (data) => ({ text: data })

// The element, with the computed style it has for each property named.
export function styled(element, style) {
  for (const [name, value] of Object.entries(style)) element.style[PROPERTIES.indexOf(name)] = value
  return element
}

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

// A declare file holding `lines`.
export async function declareFileOf(lines) {
  const folder = await mkdtemp(path.join(tmpdir(), 'look-declare-'))
  folders.push(folder)
  const file = path.join(folder, 'expected.txt')
  await writeFile(file, lines)
  return file
}

// The compare of two captures, with the lines it printed and its exit code.
export async function compareOf(before, after, declare = null) {
  const [was, is] = [await captureOf(before), await captureOf(after)]
  return compareFolders(was, is, declare === null ? undefined : await declareFileOf(declare))
}

export function compareFolders(before, after, declareFile) {
  return printed(() => compare(before, after, declareFile))
}

// words on two captures, with the lines it printed and its exit code.
export async function wordsOf(before, after, only) {
  const [was, is] = [await captureOf(before), await captureOf(after)]
  return printed(() => words(was, is, only))
}

// The look tool's command line, run in a process of its own.
export function look(...args) {
  const { status, stdout, stderr } = spawnSync(process.execPath, [LOOK, ...args], { encoding: 'utf8' })
  return { code: status, stdout, stderr }
}

async function printed(run) {
  const lines = []
  const log = vi.spyOn(console, 'log').mockImplementation((line) => lines.push(String(line)))
  try {
    const code = await run()
    return { code, lines, differences: lines.filter((line) => line.startsWith('  ')) }
  } finally {
    log.mockRestore()
  }
}

export async function removeFolders() {
  await Promise.all(folders.splice(0).map((folder) => rm(folder, { recursive: true, force: true })))
}
