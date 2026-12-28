// One part of the chain of drives, so that several machines can share it:
// prints the steps of `npm run e2e` that the part runs, in the chain's order,
// one to a line, each as its name, a tab and its command.
//
//   node e2e/part.mjs <part> <parts>
//
// The chain in package.json is the one list of the drives, so that a drive
// added to it is in a part with nothing changed here. The kit's is shared out
// as a drive for each of its pages, since all of them together take longer than
// a part may. A step that is no drive builds what the drives after it open, and
// is in every part. The parts are made to take the same time: the longest drive
// that is left goes to the part that has the least to do.

import { readFileSync } from 'node:fs'
import { KIT_PAGES } from './kit-pages.mjs'

// The minutes, on a GitHub runner, of the drives that take more than one. Any
// other counts as one: a wrong number costs time, and no drive.
const MINUTES = {
  dashboard: 44.4,
  'kit-panel-dialog': 30,
  'kit-dashboard-page': 20.5,
  'module-panels': 12,
  'under-the-box': 10.8,
  'under-the-top': 10,
  'kit-wall': 8,
  'kit-panel-tile': 7.5,
  stop: 7.6,
  files: 4.5,
  'jump-to-latest': 4.4,
  'files-view': 4.1,
  agent: 3.8,
  reader: 3.6,
  'log-edges': 3.3,
  'kit-glass': 2.6,
  log: 2.1,
  timing: 2,
  'loggia-edges': 2,
  modal: 1.7,
  run: 1.6,
  'kit-controls': 1.5,
  top: 1.5,
  'request-over': 1.3,
}

const KIT = 'node e2e/kit.mjs'
const DRIVE = /^node e2e\/([\w-]+)\.mjs(?: ([\w-]+))?$/
const nameOf = (step) => DRIVE.exec(step)?.slice(1).filter(Boolean).join('-')

const [part, parts] = process.argv.slice(2).map(Number)
if (!(Number.isInteger(part) && Number.isInteger(parts) && part >= 1 && part <= parts)) {
  console.error('usage: part.mjs <part> <parts>')
  process.exit(2)
}

const { scripts } = JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8'))
const steps = scripts.e2e.split(' && ').flatMap((step) => (step === KIT ? KIT_PAGES.map((page) => `${step} ${page}`) : step))
const drives = steps.flatMap((step) => nameOf(step) ?? [])
const mine = shares(drives, parts)[part - 1]
for (const step of steps) {
  const drive = nameOf(step)
  if (!drive || mine.includes(drive)) console.log(`${drive ?? step.replace(/\W+/g, '-')}\t${step}`)
}

// The drives, shared out among so many parts.
function shares(drives, parts) {
  const minutes = (drive) => MINUTES[drive] ?? 1
  const shared = Array.from({ length: parts }, () => ({ minutes: 0, drives: [] }))
  for (const drive of drives.toSorted((a, b) => minutes(b) - minutes(a))) {
    const least = shared.reduce((one, other) => (other.minutes < one.minutes ? other : one))
    least.minutes += minutes(drive)
    least.drives.push(drive)
  }
  return shared.map((share) => share.drives)
}
