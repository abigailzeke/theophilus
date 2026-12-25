// A server of a made-up dashboard, for the kit's page of it as the App's own
// store holds one (lib/dashboard.ts). It keeps the panels it is given, and
// each change it is asked for, as the API server does, but answers only as it
// is told to, one request at a time, so that a drive says how late an answer
// is, and whether the server kept the change, refused it or was not reached.
import type { Result } from '@/lib/api'
import { createDashboard, type HeldPanel } from '@/lib/dashboard'
import { NOW } from './panels'

export type Fate = 'kept' | 'refused' | 'lost'

// Panels that are held, as a server sends them that can fill again each that
// was ever read, but without their times and their pictures, which it says
// otherwise: no tile is as large as it is by either.
const sent = (panels: readonly HeldPanel[]): HeldPanel[] =>
  JSON.parse(JSON.stringify(panels.map((panel) => (panel.at ? { ...panel, failure: null, reason: null } : panel)), (name, value) => (name === 'time' || name === 'picture' ? null : value)))

export function madeUpServer(panels: readonly HeldPanel[]) {
  let kept = sent(panels)
  // What it was asked for, in turn, and what answers each that has no answer.
  const heard: string[] = []
  const waiting: ((fate: Fate) => void)[] = []
  function hear(request: string, keep = () => {}) {
    heard.push(request)
    return new Promise<Result<unknown>>((resolve) => waiting.push((fate) => {
      if (fate === 'kept') keep()
      resolve(fate === 'lost' ? { ok: false, kind: 'unreachable' } : fate === 'refused' ? { ok: false, kind: 'refused', status: 500, error: 'failed', message: '' } : { ok: true, data: { panels: kept.map((panel) => (panel.shown ? panel : { ...panel, blocks: [], count: null })) } })
    }))
  }
  const dashboard = createDashboard(
    () => hear('read'),
    (id, shown) => hear(`choose ${id} ${shown}`, () => (kept = kept.map((panel) => (panel.id === id ? { ...panel, shown } : panel)))),
    (order) => hear(`arrange ${order}`, () => (kept = order.map((id) => kept.find((panel) => panel.id === id)!))),
    () => NOW,
  )
  const answer = (fate: Fate) => waiting.shift()?.(fate)
  dashboard.open()
  answer('kept')
  return { dashboard, heard, answer, waits: () => waiting.length, kept: () => kept.map(({ id, shown }) => ({ id, shown })) }
}
export type MadeUpServer = ReturnType<typeof madeUpServer>
