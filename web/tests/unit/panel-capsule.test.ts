// The capsule of a panel (PanelCapsule), as jsdom sees it: its two lines and
// what stands at their start, for each kind of thing that leads; one
// control, heard closed by the title and the glance's sentence and open by
// the title, that opens and closes it where its holder says; the panel
// whole once it is open, what is suggested in it as the agent's; and a
// panel being read for the first time, one that could not be read again,
// and one with nothing to say. That any tool at all is drawn is held by
// panel-unheard.test.ts, and how a capsule looks in a browser, by
// e2e/kit.mjs.

import { h, nextTick, ref, shallowRef } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import PanelCapsule from '../../src/components/PanelCapsule.vue'
import type { HeldPanel } from '../../src/lib/dashboard'
import { isolated } from '../../src/lib/words'
import { drawnRuns, heldPanel } from './held-panel'
import { mount } from './kit-mount'
import { NOW, type Given } from './made-up-panels'

const at = (day: number, hour: number, minute = 0) => new Date(2027, 3, day, hour, minute).toISOString()

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

async function capsule(given: Parameters<typeof heldPanel>[0], isOpen = false, agent = 'Lark') {
  made?.unmount()
  const panel = shallowRef<HeldPanel>(heldPanel({ mark: 'calendar', ...given }))
  const open = ref(isOpen)
  const said: string[] = []
  made = await mount(() => h(PanelCapsule, { panel: panel.value, now: NOW, agent, open: open.value, onToggle: () => said.push('toggle') }))
  const root = made.root
  const part = (name: string) => root.querySelector<HTMLElement>(`[data-testid=${name}]`)
  return { root, part, open, said, control: part('capsule-control')!, lines: () => drawnRuns(part('capsule-lines')!), start: () => startOf(part('capsule-control')!.firstElementChild as HTMLElement) }
}

// What stands at a capsule's start, by what it is, and what at its corner.
function startOf(element: HTMLElement): string {
  const part = (selector: string) => element.querySelector<HTMLElement>(selector)
  const mark = part('[data-testid=panel-mark]')?.dataset.mark
  const corner = part('[data-testid=capsule-corner]') ? `, ${mark}` : ''
  const [monogram, picture, ring] = ['[data-slot=monogram]', '[data-testid=panel-picture]', '[data-slot=progress]'].map(part)
  if (monogram) return `monogram ${monogram.textContent!.trim()}${corner}`
  if (picture) return `picture ${picture.querySelector('img')?.getAttribute('src') ?? 'lost'}${corner}`
  return ring ? `ring ${ring.getAttribute('aria-valuenow')}` : `mark ${mark}`
}

const list = (lead: string, ...items: Given[]): Given => ({ lead, blocks: [{ kind: 'list', items }] })
const LETTER = { title: 'Casa Lucerna', note: 'Your arrival on Monday', detail: 'Asks what time you arrive.', time: at(15, 7, 52) }
const TOOL = { title: 'Trains', tool: 'connection:trains' }

describe('a closed capsule', () => {
  it.each([
    ['an item by its time', list('time', { title: 'Call with Nina', time: at(15, 18, 30) }), ['Today at 18:30', 'Call with Nina'], 'mark calendar'],
    ['an item by a whole day', list('time', { title: 'Holiday', time: '2027-04-30' }), ['30 April', 'Holiday'], 'mark calendar'],
    ['an item by who wrote', list('who', LETTER), ['Casa Lucerna', 'Your arrival on Monday'], 'monogram CL, calendar'],
    ['an item by who wrote, about nothing', list('who', { title: 'Nina' }), ['One', 'Nina'], 'monogram N, calendar'],
    ['an item by its picture', list('picture', { title: 'map.png', time: at(15, 8, 10), picture: 'map.png' }), ['Today at 08:10', 'map.png'], `picture /api/outputs/map.png?version=${encodeURIComponent(at(15, 8, 10))}, calendar`],
    ['an item by its picture, with no time and so under the title', list('picture', { title: 'map.png', picture: 'map.png' }), ['One', 'map.png'], 'picture /api/outputs/map.png'],
    ['an item by its title, whose time is not what is worth knowing', list('title', { title: 'Which night?', time: at(15, 8) }), ['One', 'Which night?'], 'mark calendar'],
    ['a share', { blocks: [{ kind: 'meter', label: 'Week', share: 0.24, resets_at: at(18, 9) }] }, ['One', '24%'], 'ring 24'],
    ['a status', { blocks: [{ kind: 'status', tone: 'good', text: 'Updated', note: 'Next update', time: at(16, 4) }] }, ['One', 'Updated'], 'mark calendar'],
    ['a pair', { blocks: [{ kind: 'pairs', pairs: [{ name: 'Tools', value: '7' }] }] }, ['One', 'Tools:', '7'], 'mark calendar'],
    ['a pair of a name and a time', { blocks: [{ kind: 'pairs', pairs: [{ name: 'Last update', time: at(14, 4) }] }] }, ['One', 'Last update:', 'yesterday at 04:00'], 'mark calendar'],
    ['a line of text', { blocks: [{ kind: 'text', text: 'No files yet.' }] }, ['One', 'No files yet.'], 'mark calendar'],
    ['nothing', {}, ['One', 'Nothing to show.'], 'mark calendar'],
  ])('says %s in two lines, with what it is known by at their start', async (_, given, lines, start) => {
    const made = await capsule(given)
    expect([made.lines(), made.start(), made.part('capsule-whole')]).toEqual([lines, start, null])
  })

  it('is one control, heard by the title and the glance’s sentence, closed', async () => {
    const { root, control, part } = await capsule({ title: 'Mail of mine', ...list('who', LETTER) })
    expect([...root.querySelectorAll('button, a, [tabindex]')]).toEqual([control])
    expect([control.getAttribute('aria-label'), control.getAttribute('aria-expanded'), control.getAttribute('aria-controls')]).toEqual([`${isolated('Mail of mine')}: ${isolated('Casa Lucerna')}: ${isolated('Your arrival on Monday')}.`, 'false', null])
    expect(part('panel-capsule')!.dataset.open).toBeUndefined()
  })
})

describe('an open capsule', () => {
  it('opens and closes where its holder says, by one press each, and never by itself', async () => {
    const { control, open, said, part } = await capsule(list('who', LETTER))
    control.click()
    await nextTick()
    expect([said, control.getAttribute('aria-expanded'), part('capsule-whole')]).toEqual([['toggle'], 'false', null])
    open.value = true
    await nextTick()
    expect([part('capsule-control') === control, control.getAttribute('aria-expanded'), control.getAttribute('aria-controls') === part('capsule-whole')!.id, part('panel-capsule')!.dataset.open]).toEqual([true, 'true', true, ''])
    control.click()
    expect(said).toEqual(['toggle', 'toggle'])
  })

  it('is named by its title alone, since its blocks say the rest, and described by why it could not be read again, which they do not', async () => {
    const { control, part, open } = await capsule({ title: 'Mail of mine', ...list('who', LETTER) }, true)
    expect([control.getAttribute('aria-label'), control.getAttribute('aria-describedby')]).toEqual([isolated('Mail of mine'), null])
    open.value = false
    await nextTick()
    expect(control.getAttribute('aria-label')).toContain('Your arrival on Monday')
    const kept = await capsule({ title: 'Mail of mine', ...list('who', LETTER), failure: 'failed' }, true)
    expect([kept.control.getAttribute('aria-label'), document.getElementById(kept.control.getAttribute('aria-describedby')!)!.textContent!.trim()]).toEqual([isolated('Mail of mine'), 'Could not refresh.'])
    kept.open.value = false
    await nextTick()
    expect([kept.control.getAttribute('aria-describedby'), part('capsule-whole')]).toEqual([null, null])
  })

  it('has the title over the panel whole, a tool’s state among it, and the panel’s mark at its start', async () => {
    const { lines, start, part } = await capsule({ title: 'Mail of mine', ...list('who', LETTER, { title: 'Nina' }) }, true)
    expect([lines(), start(), drawnRuns(part('capsule-whole')!)]).toEqual([['Mail of mine'], 'mark calendar', ['Casa Lucerna', 'Your arrival on Monday', `Today at 07:52 · ${isolated('Asks what time you arrive.')}`, 'Nina']])
    expect(drawnRuns((await capsule({ ...TOOL, state: 'needs sign-in', blocks: [{ kind: 'text', text: '4 tools' }] }, true)).part('capsule-whole')!)).toEqual(['Status', 'Needs sign-in', '4 tools'])
    expect(drawnRuns((await capsule({}, true)).part('capsule-whole')!)).toEqual(['Nothing to show.'])
  })

  it('has each question whole, what is suggested in it and a reason given alone as the agent’s, by its name where it is known', async () => {
    const asked = { blocks: [{ kind: 'questions', items: [{ number: 1, asks: 'answer', question: 'Which night?', suggestion: 'Tuesday', why: 'It is free.' }, { number: 2, asks: 'review', question: 'Is this map ready?', why: 'The shop closes at 17:00.', file_name: 'map.png' }] }] }
    const whole = async (agent?: string) => drawnRuns((await capsule(asked, true, agent)).part('capsule-whole')!)
    expect(await whole()).toEqual(['Which night?', `${isolated('Lark')} suggests:`, 'Tuesday', '.', 'It is free.', 'Is this map ready?', `${isolated('Lark')} says:`, 'The shop closes at 17:00.', 'map.png'])
    expect((await whole('')).filter((run) => run.endsWith(':'))).toEqual(['The agent suggests:', 'The agent says:'])
  })
})

describe('a capsule whose panel', () => {
  it('is being read for the first time has a shape for its second line, and says once, outside its control, that it is loading', async () => {
    for (const open of [false, true]) {
      const { root, control, lines, start } = await capsule({ title: 'Mail of mine', at: null }, open)
      expect([lines(), start(), root.querySelectorAll('[data-slot=skeleton]').length > 0, control.getAttribute('aria-label')]).toEqual([['Mail of mine'], 'mark calendar', true, isolated('Mail of mine')])
      expect([...root.querySelectorAll('[role=status]')].map((each) => [each.textContent, control.contains(each)])).toEqual([[`${isolated('Mail of mine')} is loading`, false]])
    }
  })

  it('could not be read again keeps what it showed, with why beside it, closed and open', async () => {
    const kept = { title: 'Mail of mine', ...list('who', LETTER), failure: 'failed' }
    expect((await capsule(kept)).lines()).toEqual(['Casa Lucerna', 'Could not refresh.', 'Your arrival on Monday'])
    const { lines, part } = await capsule(kept, true)
    expect([lines(), drawnRuns(part('capsule-whole')!)[0]]).toEqual([['Mail of mine', 'Could not refresh.'], 'Casa Lucerna'])
  })

  it('could never be read says why in place of what it holds, and once', async () => {
    const never = { title: 'Mine', failure: 'memory_unavailable', at: null }
    expect((await capsule(never)).lines()).toEqual(['Mine', 'The memory is unavailable.'])
    expect(drawnRuns((await capsule(never, true)).root)).toEqual(['Mine', 'The memory is unavailable.'])
  })
})
