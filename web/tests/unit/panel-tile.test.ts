// The tile of a panel (PanelTile, with TileLead and PanelPicture), as jsdom
// sees it: one control, heard by the title and the glance's sentence, that
// only says it was pressed; what it draws of each kind of thing that leads;
// a panel being read for the first time, one that could not be read again,
// and one with nothing to say. That any tool at all is drawn is held by
// panel-unheard.test.ts, and how a tile looks in a browser, by e2e/kit.mjs.

import { h, nextTick, shallowRef } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import PanelTile from '../../src/components/PanelTile.vue'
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

type Size = 'small' | 'wide' | 'tall'
async function tile(given: Parameters<typeof heldPanel>[0], size?: Size) {
  made?.unmount()
  const panel = shallowRef<HeldPanel>(heldPanel(given))
  const said: string[] = []
  made = await mount(() => h(PanelTile, { panel: panel.value, now: NOW, ...(size ? { size } : {}), onPress: () => said.push('press'), onRetry: () => said.push('retry') }))
  const root = made.root
  const part = (name: string) => root.querySelector<HTMLElement>(`[data-testid=${name}]`)
  return {
    root,
    part,
    said,
    lead: () => drawnRuns(part('tile-lead')!),
    async becomes(next: Parameters<typeof heldPanel>[0]) {
      panel.value = heldPanel(next)
      await nextTick()
      await nextTick()
    },
  }
}
const list = (lead: string, ...items: Given[]): Given => ({ lead, blocks: [{ kind: 'list', items }] })
const EVENTS = [{ title: 'Call with Nina', time: at(15, 18, 30) }, { title: 'Flight to Florence', time: at(19, 7, 10) }, { title: 'Lunch' }]
const LETTER = { title: 'Casa Lucerna', note: 'Your arrival on Monday', detail: 'Asks what time you arrive.', time: at(15, 7, 52) }
const MAP = { title: 'map.png', time: at(15, 8, 10), picture: 'trips/map.png' }

describe('a tile', () => {
  it('has one control, the title, heard by it and the glance’s sentence, which says it was pressed and does nothing itself', async () => {
    const { root, part, said } = await tile({ title: 'Calendar of mine', ...list('time', ...EVENTS) })
    const controls = [...root.querySelectorAll<HTMLElement>('button, a, [tabindex]')]
    expect(controls).toEqual([part('tile-title')])
    expect([controls[0].parentElement!.localName, controls[0].textContent!.trim(), controls[0].getAttribute('aria-label')]).toEqual(['h2', 'Calendar of mine', `${isolated('Calendar of mine')}: ${isolated('Call with Nina')}, today at 18:30. Next: ${isolated('Flight to Florence')}, Monday at 07:10.`])
    controls[0].click()
    expect(said).toEqual(['press'])
    // What is drawn under it is for the eye alone.
    expect(part('tile-lead')!.closest('[aria-hidden=true]')).not.toBeNull()
  })

  it('is small unless it is given a size, and wears its glance’s ground', async () => {
    expect((await tile({})).part('panel-tile')!.dataset.size).toBe('small')
    const status = (tone: string) => ({ blocks: [{ kind: 'status', tone, text: 'So' }] })
    const grounds = []
    for (const given of [status('good'), { tool: 'a', state: 'needs sign-in' }, { tool: 'a', state: 'failed' }, status('wrong'), status('waiting'), { tool: 'a', state: 'connected' }]) grounds.push((await tile(given)).part('panel-tile')!.dataset.ground)
    expect(grounds).toEqual(['well', 'wanting', 'wrong', 'wrong', 'plain', 'plain'])
    // While it is read for the first time it has no ground of its own.
    const never = { failure: 'failed', at: null }
    expect([(await tile(never)).part('panel-tile')!.dataset.ground, (await tile({ ...never, refreshing: true })).part('panel-tile')!.dataset.ground]).toEqual(['wrong', 'plain'])
  })
})

describe('what leads a tile', () => {
  it('is a time by its day, its hour and its title, with the items after it on a tall tile alone', async () => {
    expect((await tile(list('time', ...EVENTS))).lead()).toEqual(['Today', '18:30', 'Call with Nina'])
    expect(made!.root.querySelector('[data-testid=tile-after]')).toBeNull()
    const { part } = await tile(list('time', ...EVENTS), 'tall')
    expect([...part('tile-after')!.children].map(drawnRuns)).toEqual([['Monday 07:10', 'Flight to Florence'], ['Lunch']])
    expect((await tile(list('time', { title: 'Holiday', time: '2027-04-30' }))).lead()).toEqual(['30 April', 'Holiday'])
  })

  it('is whoever wrote by the monogram, the name, when, the note and the detail: the hour where it was today, and the day before that', async () => {
    for (const size of ['small', 'wide', 'tall'] as const) {
      expect((await tile(list('who', LETTER), size)).lead()).toEqual(['Casa Lucerna', '07:52', 'Your arrival on Monday', 'Asks what time you arrive.'])
      expect(made!.root.querySelector('[data-slot=monogram]')!.textContent!.trim()).toBe('CL')
    }
    expect((await tile(list('who', { ...LETTER, time: at(14, 7) }))).lead()[1]).toBe('Yesterday')
    expect((await tile(list('who', { title: 'Nina' }))).lead()).toEqual(['Nina'])
  })

  it('is a picture over its name, with when it was made on a wide tile, and a file’s icon where it cannot be loaded, until the panel is read again', async () => {
    expect((await tile(list('picture', MAP))).lead()).toEqual(['map.png'])
    expect((await tile(list('picture', MAP), 'wide')).lead()).toEqual(['map.png', 'Today 08:10'])
    const { root, becomes } = await tile(list('picture', MAP))
    const drawn = () => [root.querySelector('img')?.getAttribute('src') ?? null, Boolean(root.querySelector('[data-testid=panel-picture-lost]'))]
    const address = `/api/outputs/trips%2Fmap.png?version=${encodeURIComponent(at(15, 8, 10))}`
    expect(drawn()).toEqual([address, false])
    root.querySelector('img')!.dispatchEvent(new Event('error'))
    await nextTick()
    expect(drawn()).toEqual([null, true])
    // A read that failed keeps what there is, and one that did not tries it
    // again.
    await becomes({ ...list('picture', MAP), failure: 'failed' })
    expect(drawn()).toEqual([null, true])
    await becomes({ ...list('picture', MAP), at: new Date(2027, 3, 15, 8, 17) })
    expect(drawn()).toEqual([address, false])
  })

  it('is a title with its note, when it is and how many more there are', async () => {
    expect((await tile(list('title', { title: 'Which night?', note: 'Tuesday', time: at(15, 8) }, ...EVENTS))).lead()).toEqual(['Which night?', 'Tuesday', 'Today 08:00 · 3 more'])
    expect((await tile(list('title', { title: 'Which night?' }, ...EVENTS))).lead()).toEqual(['Which night?', '3 more'])
    expect((await tile(list('title', { title: 'Which night?', time: '2027-04-14' }))).lead()).toEqual(['Which night?', 'Yesterday'])
    expect((await tile(list('title', { title: 'Which night?' }))).lead()).toEqual(['Which night?'])
  })

  it('is a share by its figure, its ring and its second line, or its label where it has none', async () => {
    const meter = (more: Given) => ({ blocks: [{ kind: 'meter', label: 'Week', share: 0.244, ...more }] })
    expect((await tile(meter({ resets_at: at(18, 9) }))).lead()).toEqual(['24%', 'Resets', 'Sunday at 09:00'])
    expect(made!.root.querySelector('[data-slot=progress]')!.getAttribute('aria-valuenow')).toBe('24')
    expect((await tile(meter({}))).lead()).toEqual(['24%', 'Week'])
    // Under one per cent the ring still has its sliver.
    expect((await tile(meter({ share: 0.001 }))).lead()).toEqual(['<1%', 'Week'])
    expect(made!.root.querySelector('[data-slot=progress]')!.getAttribute('aria-valuenow')).toBe('1')
  })

  it('is a status over its second line, with its mark behind it on a ground of its own, and not on a plain one or under a control in its head', async () => {
    const status = (tone: string, more: Given = {}) => ({ mark: 'calendar', blocks: [{ kind: 'status', tone, text: 'Updated', ...more }] })
    const marks = () => [...made!.root.querySelectorAll<HTMLElement>('[data-testid=panel-mark]')].map((mark) => mark.dataset.mark)
    expect((await tile(status('good', { note: 'Next update', time: at(16, 4) }))).lead()).toEqual(['Updated', 'Next update', 'tomorrow at 04:00'])
    expect(marks()).toEqual(['calendar', 'calendar'])
    expect((await tile(status('waiting', { time: at(16, 4) }))).lead()).toEqual(['Updated', 'Tomorrow at 04:00'])
    expect(marks()).toEqual(['calendar'])
    await tile({ ...status('good'), failure: 'failed' })
    expect([marks(), Boolean(made!.root.querySelector('[data-testid=tile-retry]'))]).toEqual([['calendar'], true])
  })

  it('is a pair’s value over its name, and a line of text as it is', async () => {
    const pairs = (...given: Given[]) => ({ blocks: [{ kind: 'pairs', pairs: given }] })
    expect((await tile(pairs({ name: 'Tools', value: '7' }, { name: 'Servers', value: '2' }))).lead()).toEqual(['7', 'Tools'])
    expect((await tile(pairs({ name: 'Last update', time: at(14, 4) }))).lead()).toEqual(['Yesterday at 04:00', 'Last update'])
    expect((await tile({ blocks: [{ kind: 'text', text: 'No files yet.' }] })).lead()).toEqual(['No files yet.'])
    expect((await tile({})).lead()).toEqual(['Nothing to show.'])
  })

  it('is drawn as text, and none of it as markup', async () => {
    const mark = '<img src=x onerror=alert(1)>'
    for (const size of ['small', 'wide', 'tall'] as const) {
      for (const given of [list('who', { title: mark, note: mark, detail: mark }), list('title', { title: mark, note: mark }), { blocks: [{ kind: 'status', tone: 'good', text: mark, note: mark }] }, { blocks: [{ kind: 'pairs', pairs: [{ name: mark, value: mark }] }] }]) {
        const { root, lead } = await tile({ title: mark, ...given }, size)
        expect([root.querySelector('img'), lead().every((words) => words === mark)]).toEqual([null, true])
      }
    }
  })
})

describe('a tile whose panel is being read', () => {
  it('for the first time has a shape in place of the words, and says once that it is loading, its title its whole name', async () => {
    for (const given of [{ at: null }, { at: null, failure: 'memory_unavailable', refreshing: true }, { at: null, failure: 'failed', refreshing: true, tool: 'a', state: 'connected' }]) {
      const { root, part } = await tile({ title: 'Calendar of mine', ...given })
      expect(root.querySelectorAll('[data-slot=skeleton]').length).toBeGreaterThan(2)
      expect([part('tile-lead'), part('tile-kept'), part('panel-tile')!.dataset.ground]).toEqual([null, null, 'plain'])
      expect(part('tile-title')!.getAttribute('aria-label')).toBe(isolated('Calendar of mine'))
      expect([...root.querySelectorAll('[role=status]')].map((each) => each.textContent)).toEqual([`${isolated('Calendar of mine')} is loading`])
    }
  })

  it('for the first time still says a state of its tool that is news, and has no shape once it was read or could not be', async () => {
    expect((await tile({ at: null, tool: 'a', state: 'needs sign-in' })).lead()).toEqual(['Needs sign-in'])
    expect((await tile({ at: null, tool: 'a', state: 'connected' })).part('tile-loading')).not.toBeNull()
    expect((await tile({ at: null, failure: 'memory_unavailable' })).lead()).toEqual(['The memory is unavailable.'])
    expect((await tile({})).part('tile-status')!.textContent).toBe('')
  })
})

describe('a tile whose panel could not be read again', () => {
  const kept = { title: 'Mail of mine', ...list('who', LETTER), failure: 'unreachable' }

  it('keeps what it showed, says why in its head, once, and asks for it again by a control of its own that is no press of the tile', async () => {
    const { root, part, lead, said } = await tile(kept)
    expect(lead()[0]).toBe('Casa Lucerna')
    expect(drawnRuns(part('tile-head')!)).toEqual(['Mail of mine', 'The server is not responding.'])
    // Heard at the end of the tile's own name, and not again.
    expect(part('tile-title')!.getAttribute('aria-label')).toMatch(/The server is not responding\.$/)
    expect(part('tile-kept')!.getAttribute('aria-hidden')).toBe('true')
    const retry = part('tile-retry')!
    expect([retry.getAttribute('aria-label'), part('tile-head')!.contains(retry), root.querySelector('[data-testid=tile-lead]')!.contains(retry)]).toEqual([`Refresh ${isolated('Mail of mine')}`, true, false])
    retry.click()
    expect(said).toEqual(['retry'])
  })

  it('says why in place of what leads where it held nothing, and once', async () => {
    const { root, part, lead } = await tile({ failure: 'memory_unavailable', at: null })
    expect([lead(), part('tile-kept'), Boolean(part('tile-retry'))]).toEqual([['The memory is unavailable.'], null, true])
    expect(drawnRuns(root).filter((words) => words === 'The memory is unavailable.')).toHaveLength(1)
  })

  it('holds that control while it is read, says so, and gives the focus it had to the title once it has gone', async () => {
    const { part, said, becomes } = await tile(kept)
    const retry = part('tile-retry')!
    retry.focus()
    await becomes({ ...kept, refreshing: true })
    expect([part('tile-retry') === retry, retry.getAttribute('aria-disabled'), document.activeElement === retry, part('tile-status')!.textContent, Boolean(retry.querySelector('[data-slot=spinner]'))]).toEqual([true, 'true', true, 'Refreshing…', true])
    retry.click()
    expect(said).toEqual([])
    await becomes({ ...kept, failure: null })
    expect([part('tile-retry'), document.activeElement === part('tile-title'), part('tile-status')!.textContent]).toEqual([null, true, ''])
  })

  it('says why again where a read that was asked for fails too, with the focus kept, and until the next is asked for or the panel is filled', async () => {
    const { part, becomes } = await tile(kept)
    const says = () => part('tile-status')!.textContent
    // One that failed with nobody asking says nothing.
    expect(says()).toBe('')
    part('tile-retry')!.focus()
    const heard = []
    for (const next of [{ refreshing: true }, {}, { refreshing: true }, { failure: 'failed', refreshing: false }, { failure: null }, { failure: 'failed' }]) {
      await becomes({ ...kept, ...next })
      heard.push([says(), document.activeElement === part('tile-retry')])
    }
    expect(heard).toEqual([['Refreshing…', true], ['The server is not responding.', true], ['Refreshing…', true], ['Could not refresh.', true], ['', false], ['', false]])
  })

  it('says why again, too, where it has never been read', async () => {
    const never = { title: 'Mine', failure: 'memory_unavailable', at: null }
    const { part, lead, becomes } = await tile(never)
    await becomes({ ...never, refreshing: true })
    expect([part('tile-status')!.textContent, part('tile-lead')]).toEqual([`${isolated('Mine')} is loading`, null])
    await becomes(never)
    expect([part('tile-status')!.textContent, lead()]).toEqual(['The memory is unavailable.', ['The memory is unavailable.']])
  })

  it('takes the focus from nothing else as that control goes', async () => {
    const { part, becomes } = await tile(kept)
    part('tile-title')!.blur()
    await becomes({ ...kept, failure: null })
    expect(document.activeElement).toBe(document.body)
  })
})
