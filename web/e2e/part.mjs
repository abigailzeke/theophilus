// One part of the chain of drives, so that several machines can share it:
// prints the steps of `npm run e2e` that the part runs, in the chain's order,
// one to a line, each as its name, a tab and its command.
//
//   node e2e/part.mjs <part> <parts>
//
// The chain in package.json is the one list of the drives, so that a drive
// added to it is in a part with nothing changed here. A step that is no drive
// builds what the drives after it open, and is in every part. The parts are
// made to take the same time: the longest drive that is left goes to the part
// that has the least to do.

import { readFileSync } from 'node:fs'

// The minutes, on a GitHub runner, of the drives that take more than one. Any
// other counts as one: a wrong number costs time, and no drive.
const MINUTES = {
  kit: 17,
  'under-the-top': 10,
  files: 4.5,
  'files-view': 4.1,
  agent: 3.8,
  reader: 3.6,
  'log-edges': 3.3,
  log: 2.1,
  timing: 2,
  'loggia-edges': 2,
  'jump-to-latest': 1.8,
  modal: 1.7,
  run: 1.6,
  top: 1.5,
  'request-over': 1.3,
}

const DRIVE = /^node e2e\/([\w-]+)\.mjs$/

const [part, parts] = process.argv.slice(2).map(Number)
if (!(Number.isInteger(part) && Number.isInteger(parts) && part >= 1 && part <= parts)) {
  console.error('usage: part.mjs <part> <parts>')
  process.exit(2)
}

const { scripts } = JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8'))
const steps = scripts.e2e.split(' && ')
const drives = steps.flatMap((step) => DRIVE.exec(step)?.[1] ?? [])
const mine = shares(drives, parts)[part - 1]
for (const step of steps) {
  const drive = DRIVE.exec(step)?.[1]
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
