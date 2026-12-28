// The notices stream, which keeps every open App current.
//
// GET /api/notices reports only that something changed: a kind and an
// increasing number. createLive holds the stream and decides which reads
// to make again. The store makes each read through deps.read and reports
// it with began() and ended(). This module holds no content and does no
// drawing. READS_FOR maps each notice kind to the reads it needs.
//
// - Gathered: notices that arrive within GATHER ms of the first trigger
//   one read.
// - Waiting: a kind in MAY_WAIT, which comes often and is of little haste,
//   is read within the time it names there, and no sooner by itself, so that
//   what it needs is read for it once in that time at the most. The read
//   that any other notice asks for meanwhile holds it too. One whose time
//   is over while no stream is open waits on, and is read as one opens.
// - Numbered: a read covers every notice up to the number heard when it
//   began, or up to the Theophilus-Notice number of its response, so no
//   notice triggers two reads. One read of each kind runs at a time.
// - Held: between hold() and release(), while this device holds its own
//   reply or first-words stream, the kinds in HELD wait. After
//   release(after), the kinds in OWN numbered above `after`, up to the
//   turn's reply_ended, are passed over, but for the reads named in
//   AFTER_OWN; the rest are read.
// - Retried: a failed read that a notice asked for is retried after the
//   next delay of WAITS (lib/waits.ts), for as long as it is needed.
// - Hidden: sleep() closes the stream, and flush() reads nothing until
//   wake() opens it again.
// - Opened: the stream is first requested once a read has returned a
//   notice number. On open, every read in CAUGHT_UP not known to cover
//   that number is made again. A number lower than one already heard means
//   the server restarted, so all of them are. A stream that ends is
//   reopened after WAITS; the delays restart once a stream has stayed open
//   for LIVED ms. Each opening is told to deps.opened too, for a read that
//   this module only hands on, and so never hears the end of.

import type { Api } from './api'
import { WAITS } from './waits'

// The reads a notice may need. The store makes them.
export type Read = 'messages' | 'permissions' | 'unsaved' | 'names' | 'settings' | 'plaques' | 'updates' | 'models' | 'usage' | 'outputs' | 'dashboard'

// The account's usage changes with each run of the provider: a reply's,
// whose end reply_ended tells, and a memory task's, whose end memory tells.
// The files under outputs/ change with a reply, whose agent may write
// there, and with a file deleted from the App, which outputs tells. The
// names carry a setting, whether a reply's bubbles are paced.
// The dashboard shows what each of these changes, the open items of the
// work queue, which queue tells, the subagents of the latest reply that
// started any, each step of which subagents tells, and the panels the user
// has chosen and their order, which panels tells.
export const READS_FOR: Record<string, readonly Read[]> = {
  message: ['messages'],
  reply_begun: ['messages'],
  reply_ended: ['messages', 'usage', 'outputs', 'dashboard'],
  permission: ['permissions'],
  session: ['messages', 'unsaved', 'updates', 'dashboard'],
  names: ['names'],
  settings: ['names', 'settings', 'models', 'dashboard'],
  memory: ['unsaved', 'plaques', 'updates', 'usage', 'dashboard'],
  // The MCP servers reported by the agent's latest run. Settings, while
  // open, reads its Connections again.
  servers: ['settings', 'dashboard'],
  outputs: ['outputs', 'dashboard'],
  panels: ['dashboard'],
  queue: ['dashboard'],
  subagents: ['dashboard'],
}

// The reads a notice kind needs. A kind READS_FOR does not list needs none,
// including names every object inherits, such as "constructor".
function readsFor(kind: string): readonly Read[] {
  return Object.hasOwn(READS_FOR, kind) ? READS_FOR[kind] : []
}

// CAUGHT_UP: the reads made again when the stream opens, unless known to
// cover its number. OPENED: the opening, as a notice kind of the App's own.
const CAUGHT_UP: readonly Read[] = ['messages', 'permissions', 'unsaved', 'names', 'settings', 'updates', 'models', 'usage', 'outputs', 'dashboard']
const OPENED = '#open'

// OWN: the kinds of a turn that its own stream already showed, which the
// device that holds the stream passes over. AFTER_OWN: the reads still
// made for them there, which no stream shows: the usage, the files under
// outputs/, and the dashboard. A read added to an own kind in READS_FOR is
// made there only once named here.
// HELD: the kinds that wait while this device holds a stream, since they
// read the conversation. The queue's is none of them, nor the subagents': an
// item the agent adds during its reply is read then, and so is each step of
// what works for that reply, and stands in the dashboard beside the reply.
export const OWN: ReadonlySet<string> = new Set(['message', 'reply_begun', 'reply_ended', 'permission'])
export const AFTER_OWN: ReadonlySet<Read> = new Set(['usage', 'outputs', 'dashboard'])
const HELD = new Set(['message', 'reply_begun', 'reply_ended', 'permission', 'session', 'memory'])

// How long, in milliseconds, to gather notices after the first before
// reading.
export const GATHER = 50

// The kinds of notice that may wait longer to be read, each with how long at
// the most, in milliseconds; every other waits for GATHER alone. Several
// subagents each take a step every second or so, for many minutes, and each
// step is a notice, for which an open App reads the whole dashboard.
export const MAY_WAIT: Readonly<Record<string, number>> = { subagents: 1000 }

// How long a stream must stay open, in milliseconds, for the delays before it
// is reopened to restart from the first.
export const LIVED = 30000

export interface LiveDeps {
  api: Api
  now: () => number
  later: (milliseconds: number, call: () => void) => () => void
  // Starts one read and returns true; the read reports itself through
  // began() and ended(). Returns false when there is nothing to read now,
  // as for a screen not shown. A failed read reports through ended() and
  // never throws.
  read: (read: Read) => boolean
  // Told each time the stream opens, once, whatever waits meanwhile.
  opened: () => void
  // A stream silent for this many milliseconds is treated as broken.
  silence: number
  // Whether the page is hidden. If omitted, the page is never hidden.
  hidden?: () => boolean
}

export function createLive(deps: LiveDeps) {
  const reads: readonly Read[] = ['messages', 'permissions', 'unsaved', 'names', 'settings', 'plaques', 'updates', 'models', 'usage', 'outputs', 'dashboard']
  const none = () => Object.fromEntries(reads.map((read) => [read, -Infinity])) as Record<Read, number>
  // holds: the notice number each read is known to cover. needs: the
  // number each read is needed for.
  let holds = none()
  let needs = none()
  // Reads in flight, with a count per read.
  const flying = new Map<Read, number>()
  // The highest notice number heard. A read started now covers at least
  // this.
  let heard = -Infinity
  // holding counts hold() calls; held queues the notices that wait
  // meanwhile.
  let holding = 0
  let held: Array<[number, string]> = []
  // This device's own turn, once its stream has ended. Its notices are
  // numbered above `after`, up to its reply_ended.
  let own: { after: number } | null = null
  let gathering: (() => void) | null = null
  // The reads that a kind in MAY_WAIT has asked for and that wait, each with
  // the highest number it is needed for and what ends its timer. `needs` has
  // none of these numbers until the wait is over or a stream opens, so that
  // nothing else that is read or that fails meanwhile makes the read any
  // sooner.
  const waiting = new Map<Read, { number: number; cancel: () => void }>()
  // Consecutive failures per read, and the reads waiting out a delay
  // before a retry.
  const failures = new Map<Read, number>()
  const resting = new Set<Read>()

  // Stream state. The stream is first requested once a read has returned
  // a notice number (`numbered`).
  let numbered = false
  let running = false
  let current: { controller: AbortController; heard: number; opened: number | null } | null = null
  let tries = 0
  let cutWait: (() => void) | null = null
  // Set by wake(): the stream it aborts is reopened without a delay.
  let atOnce = false
  // True while the page is hidden: no stream is held or opened.
  let asleep = deps.hidden?.() === true

  // Records a read started anywhere in the App. Returns the highest number
  // heard, which the read covers at least; ended() may raise it to the
  // number in the response.
  function began(read: Read): number {
    flying.set(read, (flying.get(read) ?? 0) + 1)
    return heard
  }
  // Records how a read ended: `shown`, with the notice number its response
  // carried; `passed`, superseded by a newer read; or `failed`, retried
  // after the next delay while it is still needed.
  function ended(read: Read, from: number, how: 'shown' | 'passed' | 'failed', notice?: number | null): void {
    const left = (flying.get(read) ?? 1) - 1
    if (left > 0) flying.set(read, left)
    else flying.delete(read)
    if (how === 'shown') {
      holds[read] = Math.max(holds[read], from, notice ?? -Infinity)
      failures.delete(read)
    } else if (how === 'failed') {
      const count = failures.get(read) ?? 0
      failures.set(read, count + 1)
      if (needs[read] > holds[read] && !resting.has(read)) {
        resting.add(read)
        deps.later(WAITS[Math.min(count, WAITS.length - 1)], () => {
          resting.delete(read)
          flush()
        })
      }
    }
    if (how === 'shown' && typeof notice === 'number' && !numbered) {
      numbered = true
      start()
    }
    if (reads.some((each) => needs[each] > holds[each])) flush()
  }

  function flush(): void {
    gathering = null
    make(reads)
  }

  // Makes those of the reads given that are needed now.
  function make(given: readonly Read[]): void {
    // While hidden, nothing is read; once shown again, the App reads once.
    if (asleep) return
    for (const read of given) {
      if (needs[read] <= holds[read] || flying.has(read) || resting.has(read)) continue
      endWait(read)
      const begun = deps.read(read)
      // A read with nothing to do now counts as done.
      if (!begun && !flying.has(read)) holds[read] = Math.max(holds[read], needs[read])
    }
  }

  function need(read: Read, number: number): void {
    needs[read] = Math.max(needs[read], number)
    if (!gathering) gathering = deps.later(GATHER, flush)
  }

  // Has a read made for a notice that may wait, once `wait` milliseconds have
  // passed since the first such notice that no read has held.
  function needWithin(wait: number, read: Read, number: number): void {
    const before = waiting.get(read)
    if (before) {
      before.number = Math.max(before.number, number)
      return
    }
    const cancel = deps.later(wait, () => {
      endWait(read)
      make([read])
    })
    waiting.set(read, { number, cancel })
  }

  // Ends the wait of a read, if it has one: what it waited for is needed now.
  // While no stream is open the server is out of reach, and a read of it may
  // fail: it waits on, for opened().
  function endWait(read: Read): void {
    const over = waiting.get(read)
    if (!over || current === null || current.opened === null) return
    waiting.delete(read)
    over.cancel()
    needs[read] = Math.max(needs[read], over.number)
  }

  function noticed(number: number, kind: string): void {
    heard = Math.max(heard, number)
    if (holding > 0 && (HELD.has(kind) || kind === OPENED)) {
      held.push([number, kind])
      return
    }
    // On reopening, this device never hears the notices it missed of its
    // own turn, reply_ended included; the catch-up reads cover them.
    if (kind === OPENED) own = null
    if (own && number > own.after && OWN.has(kind)) {
      if (kind === 'reply_ended') own = null
      for (const read of readsFor(kind)) if (AFTER_OWN.has(read)) need(read, number)
      return
    }
    for (const read of kind === OPENED ? CAUGHT_UP : readsFor(kind)) {
      if (Object.hasOwn(MAY_WAIT, kind)) needWithin(MAY_WAIT[kind], read, number)
      else need(read, number)
    }
  }

  function opened(number: number): void {
    if (current) current.opened = deps.now()
    deps.opened()
    // A restarted server numbers notices from its start again, so what was
    // known of the previous numbering no longer applies.
    if (number < heard) {
      holds = none()
      needs = none()
      for (const { cancel } of waiting.values()) cancel()
      waiting.clear()
      held = held.filter(([, kind]) => kind !== OPENED)
      own = null
      heard = -Infinity
    }
    // What waits is read now, whatever read was made of it while no stream was
    // open, and by itself, since the opening may have to wait. That read ends
    // the wait, and not the opening, since the stream may be lost before it.
    for (const [read, { number: waited }] of waiting) {
      holds[read] = -Infinity
      need(read, waited)
    }
    // Treated as a notice, so it waits while this device holds a stream.
    noticed(number, OPENED)
  }

  // Numbers each run of the stream loop, so a loop stopped and restarted
  // before its last stream ended never runs beside the new one.
  let runs = 0

  async function run(): Promise<void> {
    const ours = ++runs
    const going = () => running && ours === runs
    while (going()) {
      const controller = new AbortController()
      const mine = { controller, heard: deps.now(), opened: null as number | null }
      current = mine
      // However the stream ends, it is reopened after a delay.
      await deps.api.notices(
        {
          heard: () => {
            mine.heard = deps.now()
          },
          open: (number) => {
            if (current === mine) opened(number)
          },
          notice: (number, kind) => {
            if (current === mine) noticed(number, kind)
          },
        },
        controller.signal,
      )
      const lived = mine.opened === null ? 0 : deps.now() - mine.opened
      if (current === mine) current = null
      if (!going()) return
      if (lived >= LIVED) tries = 0
      if (atOnce) {
        atOnce = false
        continue
      }
      const wait = WAITS[Math.min(tries, WAITS.length - 1)]
      tries += 1
      await new Promise<void>((resolve) => {
        const cancel = deps.later(wait, () => {
          cutWait = null
          resolve()
        })
        cutWait = () => {
          cancel()
          cutWait = null
          resolve()
        }
      })
    }
  }

  function start(): void {
    if (running || asleep || !numbered) return
    running = true
    void run()
  }

  // Whether the stream is open and has been heard from lately.
  function alive(): boolean {
    return current !== null && current.opened !== null && deps.now() - current.heard <= deps.silence
  }

  // Called when the App wakes, is shown again or comes back online.
  // Reopens a stream that is not alive at once, and restarts the delays.
  function wake(): void {
    tries = 0
    asleep = false
    if (!running) return start()
    if (alive()) return
    if (current) {
      atOnce = true
      current.controller.abort()
    } else cutWait?.()
  }

  // Aborts a stream silent for longer than `silence`, as broken. It
  // reopens after the next delay.
  function check(): void {
    if (current && deps.now() - current.heard > deps.silence) current.controller.abort()
  }

  function stop(): void {
    running = false
    current?.controller.abort()
    cutWait?.()
  }

  // Called when the page is hidden. Closes the stream and opens none until
  // wake(), so a hidden tab holds no connection.
  function sleep(): void {
    asleep = true
    stop()
  }

  // Called when this device starts a stream of its own. Notices that would
  // read the conversation wait until release().
  function hold(): void {
    holding += 1
    own = null
  }

  // Called when that stream has ended. `after` is given when the stream
  // ended whole: the turn's own notices, numbered above `after` up to its
  // reply_ended, are passed over but for the reads of AFTER_OWN, whether
  // held or still to come. The rest are read.
  function release(after: number | null = null): void {
    holding = Math.max(0, holding - 1)
    if (holding > 0) return
    // A stream opened while held is among the waiting notices, and clears
    // `own` when it is replayed.
    own = after === null ? null : { after }
    const queued = held
    held = []
    for (const [number, kind] of queued) noticed(number, kind)
  }

  return {
    start,
    stop,
    sleep,
    wake,
    check,
    alive,
    hold,
    release,
    began,
    ended,
  }
}

export type Live = ReturnType<typeof createLive>
