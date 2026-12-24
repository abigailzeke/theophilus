// A panel of a tool the App has never heard of, drawn: every one of those
// made-up-panels.ts makes, as a tile at each size (PanelTile) and as a
// capsule closed and open (PanelCapsule), with nothing written for it. Each
// draws the title, or its mark, and what leads; is heard by the title and
// the glance's sentence, or, opened, by the title over its blocks; and has
// no word on it that is neither the panel's nor the App's joining ones. One screen draws each in its turn, as the board does
// when it is read again. How they look is held in a browser, by e2e/kit.mjs.

import { h, nextTick, shallowRef } from 'vue'
import { afterEach, expect, it } from 'vitest'
import PanelCapsule from '../../src/components/PanelCapsule.vue'
import PanelTile from '../../src/components/PanelTile.vue'
import type { HeldPanel } from '../../src/lib/dashboard'
import { glanceOf, type Glance } from '../../src/lib/glance'
import { isolated } from '../../src/lib/words'
import { drawnRuns, heldPanel } from './held-panel'
import { mount } from './kit-mount'
import { NOW, UNHEARD, failed, madeUp, rule, strangeWords, type Given } from './made-up-panels'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

const SIZES = ['small', 'wide', 'tall'] as const
const AGENT = 'Lark'
// What the App says beside a panel's own words: the control that asks for it
// again; an opened status's name; and why it could not be filled, whole.
const ITS_OWN = ['Refresh', 'Status']

// What leads the panel, as its rule has it, in the words that must be drawn
// of it: for a time its hour, or its day where that is whole; for whoever
// wrote, the note too.
function leading(given: Given, { lead }: Glance): string[] {
  const { kind, by, title, note, text, label, name } = rule(given) as Record<string, string | null>
  const moment = (time: { day: string; hour: string | null } | null) => [time?.hour ?? time?.day ?? '']
  if (kind === 'item') return [title!, ...(by === 'who' && note ? [note] : []), ...(by === 'time' && lead.kind === 'item' ? moment(lead.time) : [])]
  if (kind === 'share') return [lead.kind === 'share' ? lead.says : label!]
  if (kind === 'pair') return [name!, ...(lead.kind === 'pair' ? (typeof lead.value === 'string' ? [lead.value] : moment(lead.value)) : [])]
  return [text!]
}

it('is drawn as a tile at every size and as a capsule, closed and open, in its own words and the joining words alone', { timeout: 240_000 }, async () => {
  const panel = shallowRef<HeldPanel>(heldPanel({}))
  made = await mount(() => [
    ...SIZES.map((size) => h('div', { 'data-as': `tile ${size}` }, h(PanelTile, { panel: panel.value, now: NOW, size }))),
    ...[false, true].map((open) => h('div', { 'data-as': open ? 'capsule open' : 'capsule closed' }, h(PanelCapsule, { panel: panel.value, now: NOW, agent: AGENT, open }))),
  ])
  const surfaces = [...made.root.querySelectorAll<HTMLElement>('[data-as]')]
  expect(surfaces.length).toBe(5)
  for (const each of UNHEARD) {
    const given = madeUp(each)
    panel.value = heldPanel(given)
    await nextTick()
    const glance = glanceOf(panel.value, NOW)
    const why = failed(given) ?? ''
    for (const surface of surfaces) {
      const as = surface.dataset.as!
      const told = `${as}: ${JSON.stringify(given)}`
      const runs = drawnRuns(surface)
      const control = surface.querySelector('[data-testid=tile-title], [data-testid=capsule-control]')!
      // The title, but for a closed capsule whose first line says when or
      // who, which has the panel's mark all the same, and is heard by it.
      const titled = as !== 'capsule closed' || !(glance.lead.kind === 'item' && glance.lead.by !== 'title' && (glance.lead.by === 'who' ? glance.lead.note !== null : glance.lead.time))
      if (titled) expect(runs, told).toContain(given.title)
      else expect(surface.querySelector<HTMLElement>('[data-testid=panel-mark]')?.dataset.mark, told).toBe(glance.mark)
      const words = runs.join('\n')
      for (const lead of leading(given, glance)) expect(words.toLowerCase(), told).toContain(lead.toLowerCase())
      if (rule(given).by === 'picture') expect(surface.querySelector('img')?.getAttribute('src'), told).toMatch(/^\/api\/outputs\/x/)
      expect(control.getAttribute('aria-label'), told).toBe(as === 'capsule open' ? isolated(given.title as string) : `${isolated(given.title as string)}: ${glance.sentence}`)
      // Why it is not newer is said once, and is the App's own sentence.
      expect(words.split(why || '\0').length - 1, told).toBe(why ? 1 : 0)
      const labels = [...surface.querySelectorAll('[aria-label]')].map((element) => element.getAttribute('aria-label')!)
      expect(strangeWords(given, [words, ...labels].join('\n').replaceAll(why || '\0', ' '), ITS_OWN), told).toEqual([])
    }
  }
})
