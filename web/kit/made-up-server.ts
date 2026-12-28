// A server of a made-up dashboard, for the kit's page of it as the App's own
// store holds one (lib/dashboard.ts). It keeps the panels it is given, and
// each change it is asked for, as the API server does, but answers only as it
// is told to, one request at a time, so that a drive says how late an answer
// is, and whether the server kept the change, refused it, was not reached, or
// kept it and its answer was lost. The store's clock stands still but as the
// drive has it `pass`, so that a read which failed is made again no sooner.
import type { Result } from '@/lib/api'
import { createDashboard, type HeldPanel } from '@/lib/dashboard'
import { NOW } from './panels'

export type Fate = 'kept' | 'refused' | 'lost' | 'unheard'

// Panels that are held, as a server sends them that can fill again each that
// was ever read, but without their times and their pictures, which it says
// otherwise: no tile is as large as it is by either.
const sent = (panels: readonly HeldPanel[]): HeldPanel[] =>
  JSON.parse(JSON.stringify(panels.map((panel) => (panel.at ? { ...panel, failure: null, reason: null } : panel)), (name, value) => (name === 'time' || name === 'picture' ? null : value)))

export function madeUpServer(panels: readonly HeldPanel[]) {
  let kept = sent(panels)
  // What answers each request that has no answer yet, in turn.
  const waiting: ((fate: Fate) => void)[] = []
  const ANSWERS: Record<Fate, () => Result<unknown>> = {
    kept: () => ({ ok: true, data: { panels: kept.map((panel) => (panel.shown ? panel : { ...panel, blocks: [], count: null })) } }),
    refused: () => ({ ok: false, kind: 'refused', status: 500, error: 'failed', message: '' }),
    lost: () => ({ ok: false, kind: 'unreachable' }),
    unheard: () => ({ ok: false, kind: 'unreachable' }),
  }
  const hear = (keep = () => {}) =>
    new Promise<Result<unknown>>((resolve) => waiting.push((fate) => {
      if (fate === 'kept' || fate === 'unheard') keep()
      resolve(ANSWERS[fate]())
    }))
  // What the store waits to do, the first asked for first.
  const due = new Set<() => void>()
  const dashboard = createDashboard(
    () => hear(),
    (id, change) => hear(() => (kept = kept.map((panel) => (panel.id === id ? { ...panel, ...change } : panel)))),
    (order) => hear(() => (kept = order.map((id) => kept.find((panel) => panel.id === id)!))),
    (_milliseconds, call) => {
      due.add(call)
      return () => void due.delete(call)
    },
    () => NOW,
  )
  const answer = (fate: Fate) => waiting.shift()?.(fate)
  // Every wait that there is, over at once.
  const pass = () => {
    const calls = [...due]
    due.clear()
    for (const call of calls) call()
  }
  dashboard.open()
  answer('kept')
  return { dashboard, answer, pass, waits: () => waiting.length, kept: () => kept.map(({ id, shown, size }) => ({ id, shown, size })) }
}
export type MadeUpServer = ReturnType<typeof madeUpServer>
