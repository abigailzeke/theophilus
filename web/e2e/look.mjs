// The look tool: whether two builds of the App look the same, to the
// pixel, and whether a screen rebuilt keeps every word and control a user
// had. It is not part of `npm run e2e`.
//
//   node e2e/look.mjs capture <folder> [--app <built App>] [--only <regex>]
//     drives the built App (by default the one `vite build` writes) on the
//     stub through every state of look-states.mjs, and records each into
//     the folder, which must be new or empty: its DOM, every element's
//     computed style and box, and a picture for a person's eyes; and once,
//     the build's CSS as an ordered list of rules.
//
//   node e2e/look.mjs compare <before> <after> [--declare <file>]
//     for two builds of the App, one slice apart: prints every difference
//     between two finished captures, a count for each state and a total,
//     and ends 0 when there is none, 1 when there is any that the declare
//     file does not expect, or a line of it that expects none.
//     look-declare.mjs says how to write one.
//
//   node e2e/look.mjs words <before> <after> [--only <regex>]
//     for the old App and the new, where a screen was rebuilt: prints, for
//     each state of two finished captures, or each that --only matches, the
//     words and controls in one and not the other, a count for each state
//     and a total, and ends 0 when there is none, 1 when there is any.
//     look-words.mjs says what it reads.
//
// Each ends 2, saying why, when it cannot do its work: a command line it
// does not take, an --only that matches no state, a capture not finished,
// not whole or of no states, a declare file it cannot read, or a capture
// that fails.

import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseArgs } from 'node:util'
import { capture } from './look-capture.mjs'
import { compare } from './look-compare.mjs'
import { Refusal } from './look-refusal.mjs'
import { words } from './look-words.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const BUILT = path.resolve(HERE, '../../src/theophilus/app_files')
const USAGE = [
  'usage: look.mjs capture <folder> [--app <built App>] [--only <regex>]',
  '       look.mjs compare <before> <after> [--declare <file>]',
  '       look.mjs words <before> <after> [--only <regex>]',
].join('\n')

const regex = (source) => (source === undefined ? undefined : new RegExp(source))

// Each command: how many folders it takes, the options it takes, and what
// it does, ending in the code to exit with.
const COMMANDS = {
  capture: {
    folders: 1,
    options: ['app', 'only'],
    run: async ([out], { app, only }) => {
      await capture({ app: path.resolve(app ?? BUILT), out, only: regex(only) })
      return 0
    },
  },
  compare: { folders: 2, options: ['declare'], run: ([before, after], { declare }) => compare(before, after, declare && path.resolve(declare)) },
  words: { folders: 2, options: ['only'], run: ([before, after], { only }) => words(before, after, regex(only)) },
}

const given = commandLine(process.argv.slice(2))
if (!given) {
  console.error(USAGE)
  process.exit(2)
}
try {
  process.exit(await given.command.run(given.folders, given.values))
} catch (error) {
  console.error(error instanceof Refusal ? error.message : error)
  process.exit(2)
}

// The command, its folders and its options, or null for a command line
// that no command takes.
function commandLine(args) {
  const options = { app: { type: 'string' }, only: { type: 'string' }, declare: { type: 'string' } }
  try {
    const { positionals, values } = parseArgs({ args, allowPositionals: true, options })
    const [name, ...folders] = positionals
    const command = Object.hasOwn(COMMANDS, name) ? COMMANDS[name] : null
    const taken = command && folders.length === command.folders && Object.keys(values).every((option) => command.options.includes(option))
    return taken ? { command, folders: folders.map((folder) => path.resolve(folder)), values } : null
  } catch {
    return null
  }
}
