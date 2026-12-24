// A panel of a tool the App has never heard of, drawn: every one of those
// made-up-panels.ts makes, as a tile at each size (PanelTile) and opened, by
// its blocks (DashboardBlock), with nothing written for it. A tile draws the
// title and what leads, and is heard by the title and the glance's sentence.
// Opened, it draws what leads, or the questions themselves where it is how
// many there are that leads, and nothing where it holds nothing; its title,
// and why it could not be filled, are whoever opens it's to say. Neither has
// a word on it, drawn or heard in a block, that is neither the panel's nor
// the App's joining ones. One screen draws each in its turn, as the board
// does when it is read again. How they look is held in a browser, by
// e2e/kit.mjs.

import { h, nextTick, shallowRef } from 'vue'
import { afterEach, expect, it } from 'vitest'
import DashboardBlock from '../../src/components/DashboardBlock.vue'
import PanelTile from '../../src/components/PanelTile.vue'
import { drawnBlocks, type HeldPanel } from '../../src/lib/dashboard'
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
const OPENED = 'opened'
const AGENT = 'Lark'
// What the App says beside a panel's own words: the control that asks for it
// again; an opened status's name; and why it could not be filled, whole. Of
// an opened question, what it asks for, an answer where the App does not
// know, and whose a suggestion or a reason is.
const ITS_OWN = ['Refresh', 'Status']
const OF_A_QUESTION = ['To', 'answer', AGENT, 'suggests', 'says']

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

// The words an opened panel must draw of every question it holds: what is
// asked, what is suggested and why, the name of its file, and whose the
// suggestion, or the reason alone, is.
function asked({ blocks }: Given): string[] {
  const questions = (blocks as Given[]).flatMap(({ kind, items }) => (kind === 'questions' ? (items as Record<string, string>[]) : [])).filter(({ number, question }) => number && question)
  return questions.flatMap(({ question, suggestion, why, file_name: name }) => [question, suggestion, why, name, suggestion ? `${isolated(AGENT)} suggests:` : why && `${isolated(AGENT)} says:`].filter(Boolean))
}

it('is drawn as a tile at every size, and opened by its blocks, in its own words and the joining words alone', { timeout: 240_000 }, async () => {
  const panel = shallowRef<HeldPanel>(heldPanel({}))
  made = await mount(() => [
    ...SIZES.map((size) => h('div', { 'data-as': `tile ${size}` }, h(PanelTile, { panel: panel.value, now: NOW, size }))),
    h('div', { 'data-as': OPENED }, drawnBlocks(panel.value).map((block) => h(DashboardBlock, { block, now: NOW, agent: AGENT }))),
  ])
  const surfaces = [...made.root.querySelectorAll<HTMLElement>('[data-as]')]
  expect(surfaces.length).toBe(4)
  for (const each of UNHEARD) {
    const given = madeUp(each)
    panel.value = heldPanel(given)
    await nextTick()
    const glance = glanceOf(panel.value, NOW)
    const leads = rule(given)
    const why = failed(given) ?? ''
    for (const surface of surfaces) {
      const as = surface.dataset.as!
      const isOpened = as === OPENED
      const told = `${as}: ${JSON.stringify(given)}`
      const runs = drawnRuns(surface)
      const words = runs.join('\n')
      // How many questions wait is a tile's to say; opened, each is there.
      const isCounted = / for you$/.test(String(leads.text))
      const isEmpty = leads.kind === 'nothing'
      if (isOpened) {
        expect(runs.length === 0, told).toBe(isEmpty)
        for (const said of asked(given)) expect(runs, told).toContain(said)
        if (isCounted) expect([asked(given).length > 0, runs.includes(String(leads.text))], told).toEqual([true, false])
      } else {
        expect(runs, told).toContain(given.title)
        expect(surface.querySelector('[data-testid=tile-title]')!.getAttribute('aria-label'), told).toBe(`${isolated(given.title as string)}: ${glance.sentence}`)
      }
      for (const lead of isOpened && (isCounted || isEmpty) ? [] : leading(given, glance)) expect(words.toLowerCase(), told).toContain(lead.toLowerCase())
      if (leads.by === 'picture') expect(surface.querySelector('img')?.getAttribute('src'), told).toMatch(/^\/api\/outputs\/x/)
      // Why it is not newer is said once, and is the App's own sentence.
      expect(words.split(why || '\0').length - 1, told).toBe(why && !isOpened ? 1 : 0)
      const labels = [...surface.querySelectorAll('[aria-label]')].map((element) => element.getAttribute('aria-label')!)
      const hidden = [...surface.querySelectorAll('[data-testid^=block-] .sr-only')].map((element) => element.textContent!)
      expect(strangeWords(given, [words, ...labels, ...hidden].join('\n').replaceAll(why || '\0', ' '), isOpened ? [...ITS_OWN, ...OF_A_QUESTION] : ITS_OWN), told).toEqual([])
    }
  }
})
