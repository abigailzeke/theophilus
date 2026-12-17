// The look tool: whether two builds of the App look the same, to the
// pixel. It is not part of `npm run e2e`.
//
//   node e2e/look.mjs capture <folder> [--app <built App>] [--only <regex>]
//     drives the built App (by default the one `vite build` writes) on the
//     stub through every state of look-states.mjs, and records each into
//     the folder, which must be new or empty: its DOM, every element's
//     computed style and box, and a picture for a person's eyes; and once,
//     the build's CSS as an ordered list of rules.
//
//   node e2e/look.mjs compare <before> <after> [--declare <file>]
//     prints every difference between two captures, a count for each
//     state and a total, and ends 0 when there is none, 1 when there is
//     any that the declare file does not expect. look-declare.mjs says how
//     to write one.

import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseArgs } from 'node:util'
import { capture } from './look-capture.mjs'
import { compare } from './look-compare.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const BUILT = path.resolve(HERE, '../../src/theophilus/app_files')
const USAGE = 'usage: look.mjs capture <folder> [--app <built App>] [--only <regex>]\n       look.mjs compare <before> <after> [--declare <file>]'

const { positionals, values } = parseArgs({
  allowPositionals: true,
  options: { app: { type: 'string' }, only: { type: 'string' }, declare: { type: 'string' } },
})
const [command, ...folders] = positionals

if (command === 'capture' && folders.length === 1) {
  const only = values.only === undefined ? undefined : new RegExp(values.only)
  await capture({ app: path.resolve(values.app ?? BUILT), out: path.resolve(folders[0]), only })
  process.exit(0)
} else if (command === 'compare' && folders.length === 2) {
  process.exit(await compare(path.resolve(folders[0]), path.resolve(folders[1]), values.declare && path.resolve(values.declare)))
} else {
  console.error(USAGE)
  process.exit(2)
}
