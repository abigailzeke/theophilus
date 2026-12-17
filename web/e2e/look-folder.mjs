// A capture's folder, as the compare and words read it. Its look.json
// names the Chrome that drew it, the --only pattern it was made with, and
// every state it set out to record, in order, and is marked finished once
// the last is recorded. A capture is refused, by its folder and what is
// wrong, unless it is marked finished, lists at least one state, and holds
// the rule list and a record of each of its states and of nothing else.

import { readdir, readFile } from 'node:fs/promises'
import path from 'node:path'
import zlib from 'node:zlib'
import { Refusal } from './look-refusal.mjs'

const RECORD = '.json.br'
const RULES = 'rules'

export async function openCapture(folder) {
  const look = await readLook(folder)
  const wrong = whatIsWrong(look, await recordsIn(folder))
  if (wrong) throw new Refusal(`${folder}: ${wrong}`)
  return {
    chrome: look.chrome,
    states: look.states,
    record: (state) => readRecord(folder, state),
    rules: () => readRecord(folder, RULES),
  }
}

// What keeps a capture from being read, or null.
function whatIsWrong(look, records) {
  if (look.finished !== true) return 'look.json does not mark it finished: it stopped early, or was made before captures were marked'
  if (!Array.isArray(look.states)) return 'look.json does not list its states'
  if (!look.states.length) return 'look.json lists no states: the capture set out to record nothing'
  if (!records.includes(RULES)) return `no rule list, ${RULES}${RECORD}`
  const missing = look.states.filter((state) => !records.includes(state))
  const extra = records.filter((name) => name !== RULES && !look.states.includes(name))
  const parts = [missing.length ? `no record of ${missing.join(', ')}` : '', extra.length ? `a record of ${extra.join(', ')}, not among its states` : '']
  return parts.filter(Boolean).join('; ') || null
}

async function readLook(folder) {
  const file = path.join(folder, 'look.json')
  try {
    return JSON.parse(await readFile(file, 'utf8'))
  } catch (error) {
    throw new Refusal(error.code === 'ENOENT' ? `${folder}: no look.json, so not a capture, or one that never began` : `${file} cannot be read: ${error.message}`)
  }
}

async function recordsIn(folder) {
  return (await readdir(folder)).filter((name) => name.endsWith(RECORD)).map((name) => name.slice(0, -RECORD.length))
}

async function readRecord(folder, name) {
  const file = path.join(folder, `${name}${RECORD}`)
  try {
    return JSON.parse(zlib.brotliDecompressSync(await readFile(file)))
  } catch (error) {
    throw new Refusal(`${file} cannot be read: ${error.message}`)
  }
}
