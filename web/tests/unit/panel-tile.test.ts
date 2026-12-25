// The tile of a panel (PanelTile, with TileLead), as jsdom sees it: one
// control, heard by the title and the glance's sentence, that only says it
// was pressed; what it draws of each kind of thing that leads; its head,
// with how many things wait and how old it is; its rows, and what a press on
// one says; one with no more to say than that it is there; a panel being
// read for the first time, one that could not be read again and one that
// could not be loaded; and that the failure's mark is on those two alone.
// That any tool at all is drawn is held by panel-unheard.ts, and how a tile looks in a browser, by e2e/kit.mjs.

import { h, nextTick, reactive, shallowRef } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import PanelTile from '../../src/components/PanelTile.vue'
import { PANEL_SIZES, type HeldPanel, type PanelSize } from '../../src/lib/dashboard'
import { glanceOf } from '../../src/lib/glance'
import { acrossOf, heightOf } from '../../src/lib/panel-glance'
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

async function tile(given: Parameters<typeof heldPanel>[0], size?: PanelSize, more: { agent?: string; takesReplies?: boolean; quoted?: number[]; told?: boolean; across?: number } = {}) {
  made?.unmount()
  const held = (one: Parameters<typeof heldPanel>[0]) => heldPanel({ ...(size ? { size } : {}), ...one })
  const panel = shallowRef<HeldPanel>(held(given))
  const others = shallowRef(more)
  const said: string[] = []
  made = await mount(() => h(PanelTile, { panel: panel.value, now: NOW, ...others.value, onPress: () => said.push('press'), onReply: (number: number) => said.push(`reply ${number}`) }))
  const root = made.root
  const part = (name: string) => root.querySelector<HTMLElement>(`[data-testid=${name}]`)
  return {
    root,
    part,
    said,
    lead: () => drawnRuns(part('tile-lead')!),
    async becomes(next: Parameters<typeof heldPanel>[0]) {
      panel.value = held(next)
      await nextTick()
      await nextTick()
    },
    // The same panel, given with other things beside it.
    async given(next: typeof more) {
      others.value = next
      await nextTick()
      await nextTick()
    },
  }
}
const list = (lead: string, ...items: Given[]): Given => ({ lead, blocks: [{ kind: 'list', items }] })
const EVENTS = [{ title: 'Call with Nina', time: at(15, 18, 30) }, { title: 'Flight to Florence', time: at(19, 7, 10) }, { title: 'Lunch' }]
const LETTER = { title: 'Casa Lucerna', note: 'Your arrival on Monday', detail: 'Asks what time you arrive.', time: at(15, 7, 52) }
const MAP = { title: 'map.png', time: at(15, 8, 10), picture: 'trips/map.png' }
const QUESTIONS = [{ number: 7, question: 'Which night?', suggestion: 'Tuesday', why: 'Wednesday is taken.' }, { number: 8, question: 'Is this map ready?', why: 'It is for Thursday.', file_name: 'map.png', picture: 'trips/map.png' }, { number: 9, question: 'Where to?' }]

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

  it('is of its panel’s size, small where the panel names none, and wears its glance’s ground', async () => {
    expect((await tile({})).part('panel-tile')!.dataset.size).toBe('small')
    for (const size of ['small', 'wide', 'tall']) expect((await tile({ size })).part('panel-tile')!.dataset.size).toBe(size)
    const status = (tone: string) => ({ blocks: [{ kind: 'status', tone, text: 'So' }] })
    const grounds = []
    for (const given of [status('good'), { tool: 'a', state: 'needs sign-in' }, { tool: 'a', state: 'failed' }, status('wrong'), status('waiting'), { tool: 'a', state: 'connected' }]) grounds.push((await tile(given)).part('panel-tile')!.dataset.ground)
    expect(grounds).toEqual(['well', 'wanting', 'wrong', 'wrong', 'plain', 'plain'])
    // While it is read for the first time it has no ground of its own.
    const never = { failure: 'failed', at: null }
    expect([(await tile(never)).part('panel-tile')!.dataset.ground, (await tile({ ...never, refreshing: true })).part('panel-tile')!.dataset.ground]).toEqual(['plain', 'plain'])
  })
})

// What a wall is told of a tile it holds, by the one owner of it, and what
// the tile then is.
describe('how high a tile stands', () => {
  const HELD: Record<string, Given> = {
    'a list whose rows are asked for': { rows: 2, ...list('time', ...EVENTS) },
    'a list of fewer rows than are asked for': { rows: 5, ...list('time', ...EVENTS) },
    'a list alone': list('time', ...EVENTS),
    'one line': { blocks: [{ kind: 'text', text: 'No files yet.' }] },
    'a connected tool': { tool: 'a', state: 'connected', blocks: [{ kind: 'text', text: '7 tools' }] },
    'one of which nothing could be loaded': { tool: 'a', state: 'connected', failure: 'failed', at: null },
    'one that wants the user, over rows': { tool: 'a', state: 'needs sign-in', rows: 2, ...list('time', ...EVENTS) },
  }
  const HEIGHTS: Record<string, Record<PanelSize, number>> = {
    'a list whose rows are asked for': { small: 2, wide: 3, tall: 4 },
    'a list of fewer rows than are asked for': { small: 2, wide: 4, tall: 4 },
    'a list alone': { small: 2, wide: 2, tall: 4 },
    'one line': { small: 1, wide: 1, tall: 2 },
    'a connected tool': { small: 1, wide: 1, tall: 2 },
    'one of which nothing could be loaded': { small: 2, wide: 2, tall: 4 },
    'one that wants the user, over rows': { small: 2, wide: 2, tall: 4 },
  }

  it.each(Object.keys(HELD))('is, of %s, so many rows of the wall, by its size and what kind of thing it shows, and the tile is as high as the wall is told', async (held) => {
    for (const size of ['small', 'wide', 'tall'] as const) {
      const height = heightOf(glanceOf(heldPanel(HELD[held]), NOW), size)
      expect([size, height]).toEqual([size, HEIGHTS[held][size]])
      const { part } = await tile(HELD[held], size)
      const { style, dataset } = part('panel-tile')!
      expect([style.getPropertyValue('--rows'), dataset.brief === '', part('tile-rows')?.querySelectorAll('li').length ?? null]).toEqual([String(height), height === 1, size === 'wide' && height > 2 ? height - 1 : null])
    }
  })

  it('is, while a wide one is read for the first time, what it is once the rows that its panel asks for are there, and it draws none of them yet', async () => {
    const items = Array.from({ length: 4 }, (_, at) => ({ title: `Item ${at}` }))
    for (const from of [{}, { tool: 'a', state: 'connected' }]) {
      const seen = []
      for (const read of [{ at: null }, list('title', ...items)]) {
        const { part } = await tile({ rows: 3, ...from, ...read }, 'wide')
        seen.push([part('panel-tile')!.style.getPropertyValue('--rows'), part('tile-loading') !== null, part('tile-rows') !== null])
      }
      expect(seen).toEqual([['4', true, false], ['4', false, true]])
    }
  })

  it('is the same however long its words are', () => {
    const long = 'A line of far more words than anyone would write to be read at a glance. '.repeat(3)
    for (const size of PANEL_SIZES) {
      const high = (words: string) => [{ rows: 2, ...list('time', { title: words, note: words, detail: words }, { title: words }) }, list('who', { title: words, note: words, detail: words }), { blocks: [{ kind: 'text', text: words }] }].map((given) => heightOf(glanceOf(heldPanel({ title: words, ...given }), NOW), size))
      expect(high(long)).toEqual(high('A word'))
    }
  })
})

describe('how many columns a tile spans', () => {
  it('is two where it is wide, and one where it is not', () => {
    expect(PANEL_SIZES.map((size) => [size, acrossOf(size)])).toEqual([['small', 1], ['wide', 2], ['tall', 1]])
  })
})

describe('a tile with fewer columns than its size spans', () => {
  it('is a wide one drawn as a small one, on a wall of one column, though it is still wide, and shows its rows as before', async () => {
    const drawn = async (size: PanelSize, across?: number) => {
      const { lead, part } = await tile(list('picture', MAP), size, { across })
      return [part('panel-tile')!.dataset.size, lead()]
    }
    expect([await drawn('wide'), await drawn('wide', 2), await drawn('wide', 1), await drawn('small', 1)]).toEqual([['wide', ['map.png', 'Today 08:10']], ['wide', ['map.png', 'Today 08:10']], ['wide', ['map.png']], ['small', ['map.png']]])
    const { part } = await tile({ rows: 2, ...list('time', ...EVENTS) }, 'wide', { across: 1 })
    expect([part('tile-lead'), part('tile-rows')!.querySelectorAll('li').length]).toEqual([null, 2])
  })
})

describe('what leads a tile', () => {
  it('is a time by its day, its hour and its title, the hour first where it is wide, so that the day stands beside it', async () => {
    expect((await tile(list('time', ...EVENTS))).lead()).toEqual(['Today', '18:30', 'Call with Nina'])
    expect((await tile(list('time', ...EVENTS), 'wide')).lead()).toEqual(['18:30', 'Today', 'Call with Nina'])
    expect((await tile(list('time', { title: 'Holiday', time: '2027-04-30' }))).lead()).toEqual(['30 April', 'Holiday'])
  })

  it('has what follows it at the foot of a tall tile alone, whatever leads: a list’s next items, the questions that wait after the first, or what a second block holds', async () => {
    const after = async (given: Given) => {
      expect((await tile(given)).part('tile-after')).toBeNull()
      return [...(await tile(given, 'tall')).root.querySelectorAll('[data-testid=tile-after]')].map(drawnRuns)
    }
    expect(await after(list('time', ...EVENTS))).toEqual([['Monday 07:10', 'Flight to Florence'], ['Lunch']])
    expect(await after(list('who', LETTER, { title: 'Nina' }))).toEqual([['Nina']])
    expect(await after({ blocks: [{ kind: 'questions', items: QUESTIONS }] })).toEqual([['Is this map ready?'], ['Where to?']])
    expect(await after({ blocks: [{ kind: 'status', tone: 'waiting', text: '2 working' }, { kind: 'list', items: [{ title: 'Compare hotels', detail: 'Working', time: at(15, 8) }] }] })).toEqual([['Working', 'Compare hotels']])
    expect(await after({ blocks: [{ kind: 'meter', label: 'Week', share: 0.2 }, { kind: 'pairs', pairs: [{ name: 'Used', value: '18,000' }] }] })).toEqual([['Used', '18,000']])
  })

  it('is a question by itself, and how many more wait', async () => {
    expect((await tile({ blocks: [{ kind: 'questions', items: QUESTIONS }] })).lead()).toEqual(['Which night?', '2 more'])
    expect((await tile({ blocks: [{ kind: 'questions', items: QUESTIONS.map((one) => ({ ...one, answered: true })) }] })).lead()).toEqual(['3 answered'])
  })

  it('is whoever wrote by the monogram, the name, when, the note and the detail, and on a small tile by the name, when and the note alone: the hour where it was today, and the day before that', async () => {
    const letters = () => made!.root.querySelector('[data-slot=monogram]')?.textContent!.trim() ?? null
    for (const size of ['wide', 'tall'] as const) {
      expect((await tile(list('who', LETTER), size)).lead()).toEqual(['Casa Lucerna', '07:52', 'Your arrival on Monday', 'Asks what time you arrive.'])
      expect(letters()).toBe('CL')
    }
    expect((await tile(list('who', LETTER))).lead()).toEqual(['Casa Lucerna', '07:52', 'Your arrival on Monday'])
    expect(letters()).toBeNull()
    expect((await tile(list('who', { ...LETTER, time: at(14, 7) }))).lead()[1]).toBe('Yesterday')
    expect((await tile(list('who', { title: 'Nina' }))).lead()).toEqual(['Nina'])
  })

  it('is a picture over its name, with when it was made on a wide tile, and a file’s icon where it cannot be loaded, until the panel is read again', async () => {
    expect((await tile(list('picture', MAP))).lead()).toEqual(['map.png'])
    expect((await tile(list('picture', MAP), 'wide')).lead()).toEqual(['map.png', 'Today 08:10'])
    const { root, becomes } = await tile(list('picture', MAP))
    const drawn = () => [root.querySelector('img')?.getAttribute('src') ?? null, Boolean(root.querySelector('[data-slot=picture-lost]'))]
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

  it('is a title over one line of its note, how many more there are and when it is, in the order in which they are kept', async () => {
    expect((await tile(list('title', { title: 'Which night?', note: 'Tuesday', time: at(15, 8) }, ...EVENTS))).lead()).toEqual(['Which night?', 'Tuesday', '·', '3 more', '·', 'Today 08:00'])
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

  it('is a status over its second line, with its mark behind it on a ground of its own, and not on a plain one', async () => {
    const status = (tone: string, more: Given = {}) => ({ mark: 'calendar', blocks: [{ kind: 'status', tone, text: 'Updated', ...more }] })
    const marks = () => [...made!.root.querySelectorAll<HTMLElement>('[data-testid=panel-mark]')].map((mark) => mark.dataset.mark)
    expect((await tile(status('good', { note: 'Next update', time: at(16, 4) }))).lead()).toEqual(['Updated', 'Next update', 'tomorrow at 04:00'])
    expect(marks()).toEqual(['calendar', 'calendar'])
    expect((await tile(status('waiting', { time: at(16, 4) }))).lead()).toEqual(['Updated', 'Tomorrow at 04:00'])
    expect(marks()).toEqual(['calendar'])
  })

  it('is a pair’s value over its name, and a line of text as it is', async () => {
    const pairs = (...given: Given[]) => ({ blocks: [{ kind: 'pairs', pairs: given }] })
    expect((await tile(pairs({ name: 'Tools', value: '7' }, { name: 'Servers', value: '2' }))).lead()).toEqual(['7', 'Tools'])
    expect((await tile(pairs({ name: 'Last update', time: at(14, 4) }))).lead()).toEqual(['Yesterday at 04:00', 'Last update'])
    expect((await tile({ tool: 'a', blocks: [{ kind: 'text', text: 'Rain from 15:00.' }] })).lead()).toEqual(['Rain from 15:00.'])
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
  it('for the first time has two shapes in place of the words, and says once that it is loading, its title its whole name', async () => {
    for (const given of [{ at: null }, { at: null, failure: 'memory_unavailable', refreshing: true }, { at: null, failure: 'failed', refreshing: true, count: 3 }]) {
      const { root, part } = await tile({ title: 'Calendar of mine', ...given })
      expect(part('tile-loading')!.querySelectorAll('[data-slot=skeleton]').length).toBe(2)
      // The shapes say that it is being read, asked for again or not.
      expect(root.querySelector('[data-slot=spinner]')).toBeNull()
      expect([part('tile-lead'), part('tile-failed'), part('tile-age'), part('tile-count'), part('panel-tile')!.dataset.ground]).toEqual([null, null, null, null, 'plain'])
      expect(part('tile-title')!.getAttribute('aria-label')).toBe(isolated('Calendar of mine'))
      expect([...root.querySelectorAll('[role=status]')].map((each) => each.textContent)).toEqual([`${isolated('Calendar of mine')} is loading`])
    }
  })

  it('for the first time still says a state of its tool that is news, and has no shape once it was read or could not be', async () => {
    expect((await tile({ at: null, tool: 'a', state: 'needs sign-in' })).lead()).toEqual(['Needs sign-in'])
    expect((await tile({ at: null, tool: 'a', state: 'connected' })).part('tile-loading')).not.toBeNull()
    expect((await tile({ at: null, failure: 'memory_unavailable' })).lead()).toEqual(['Could not load.', 'The memory is unavailable.'])
    expect((await tile({})).part('tile-status')!.textContent).toBe('')
  })

  it('for the first time is heard to say why where that fails', async () => {
    const { part, becomes } = await tile({ title: 'Mine', at: null })
    expect(part('tile-status')!.textContent).toBe(`${isolated('Mine')} is loading`)
    await becomes({ title: 'Mine', at: null, failure: 'memory_unavailable' })
    expect(part('tile-status')!.textContent).toBe('The memory is unavailable.')
  })
})

// jsdom lays nothing out, so how high the words that lead are drawn, and how
// high they would be whole, is as the test says, by how many lines the title
// may have.
describe('a tile’s title of two lines', () => {
  const words = (drawn: Record<1 | 2, number>, whole: number) => {
    const isLed = (element: Element) => element.className.includes('line-clamp-room')
    const linesOf = (element: Element) => (element.closest('[data-testid=panel-tile]')!.querySelector('[data-testid=tile-title] bdi')!.classList.contains('line-clamp-1') ? 1 : 2)
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return isLed(this) ? drawn[linesOf(this)] : 0
    })
    vi.spyOn(HTMLElement.prototype, 'scrollHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return isLed(this) ? whole : 0
    })
  }
  const settled = async () => {
    for (let turn = 0; turn < 4; turn += 1) await nextTick()
  }
  const drive = { title: 'Drive', tool: 'a', state: 'not seen', failure: 'failed', at: null }
  const linesOf = (part: (name: string) => HTMLElement | null) => (part('tile-title')!.querySelector('bdi')!.classList.contains('line-clamp-1') ? 1 : 2)
  afterEach(() => vi.restoreAllMocks())

  it('gives up its second before the words that lead lose one, and not where they are whole beside it, nor where that gains them none', async () => {
    const seen = []
    for (const [drawn, whole] of [[{ 1: 55, 2: 28 }, 55], [{ 1: 55, 2: 28 }, 110], [{ 1: 55, 2: 55 }, 55], [{ 1: 28, 2: 28 }, 110]] as const) {
      words(drawn, whole)
      const { part } = await tile(drive)
      await settled()
      seen.push(linesOf(part))
    }
    expect(seen).toEqual([1, 1, 2, 2])
  })

  it('has it back once the words that lead are others, or have the room', async () => {
    words({ 1: 55, 2: 28 }, 55)
    const { part, becomes } = await tile(drive)
    await settled()
    const seen = [linesOf(part)]
    words({ 1: 28, 2: 28 }, 28)
    await becomes({ ...drive, state: 'connected' })
    await settled()
    seen.push(linesOf(part))
    expect(seen).toEqual([1, 2])
  })

  it('gives up its second as soon as a question under it has a line more to say, and has it back once that is gone, whichever of what the tile is given says so', async () => {
    const asking = { title: 'Work queue', rows: 2, size: 'wide', blocks: [{ kind: 'questions', items: QUESTIONS }] }
    const seen = []
    for (const next of [{ quoted: [9] }, { takesReplies: true }]) {
      words({ 1: 60, 2: 60 }, 60)
      const { part, given } = await tile(asking)
      await settled()
      const before = linesOf(part)
      words({ 1: 60, 2: 40 }, 60)
      await given(next)
      await settled()
      const beside = linesOf(part)
      words({ 1: 60, 2: 60 }, 60)
      await given({})
      await settled()
      seen.push([before, beside, linesOf(part)])
    }
    expect(seen).toEqual([[2, 1, 2], [2, 1, 2]])
  })

  // The dashboard changes a panel it holds, and makes no other of it.
  it('is weighed again as its panel is made another size, in a place as high as before', async () => {
    words({ 1: 55, 2: 55 }, 55)
    const panel = reactive(heldPanel(drive))
    made = await mount(() => h(PanelTile, { panel, now: NOW }))
    const lines = () => linesOf((name) => made!.root.querySelector<HTMLElement>(`[data-testid=${name}]`))
    await settled()
    const before = lines()
    words({ 1: 55, 2: 28 }, 55)
    panel.size = 'tall'
    await settled()
    expect([before, lines()]).toEqual([2, 1])
  })

  it('is weighed again as the tile is made another size', async () => {
    const heard: Array<() => void> = []
    const observer = globalThis.ResizeObserver
    globalThis.ResizeObserver = class {
      constructor(changed: () => void) {
        heard.push(changed)
      }
      observe() {}
      unobserve() {}
      disconnect() {}
    } as unknown as typeof ResizeObserver
    words({ 1: 55, 2: 55 }, 55)
    const { part } = await tile(drive)
    await settled()
    const seen = [linesOf(part)]
    words({ 1: 55, 2: 28 }, 55)
    heard.forEach((changed) => changed())
    await settled()
    globalThis.ResizeObserver = observer
    expect([...seen, linesOf(part)]).toEqual([2, 1])
  })
})

describe('a tile’s head', () => {
  it('has the number its source gives beside the title, heard in the name, and no other: neither of rows it holds nor of none', async () => {
    const asked = { title: 'Mine', blocks: [{ kind: 'questions', items: QUESTIONS }] }
    const count = (part: (name: string) => HTMLElement | null) => [part('tile-count')?.textContent ?? null, /for you/.test(part('tile-title')!.getAttribute('aria-label')!)]
    for (const size of ['small', 'wide', 'tall'] as const) {
      expect(count((await tile({ ...asked, count: 34 }, size)).part)).toEqual(['34', true])
      expect(count((await tile(asked, size)).part)).toEqual([null, false])
    }
    const { part } = await tile({ title: 'Mail of mine', ...list('who', LETTER), count: 4 })
    expect([part('tile-head')!.contains(part('tile-count')), part('tile-count')!.getAttribute('aria-hidden')]).toEqual([true, 'true'])
    expect(part('tile-title')!.getAttribute('aria-label')).toBe(`${isolated('Mail of mine')}: 4 for you. ${isolated('Casa Lucerna')}: ${isolated('Your arrival on Monday')}.`)
  })

  it('has how old a reading is, where the server gives it with its time, and nothing of one of now', async () => {
    const week = { blocks: [{ kind: 'meter', label: 'Week', share: 0.12 }] }
    const { part } = await tile({ title: 'Mine', ...week, as_of: at(15, 6, 10) })
    expect([part('tile-age')!.textContent!.trim(), part('tile-failed'), part('tile-head')!.contains(part('tile-age'))]).toEqual(['2h ago', null, true])
    expect(part('tile-title')!.getAttribute('aria-label')).toMatch(/As of 2 hours ago\.$/)
    expect((await tile(week)).part('tile-age')).toBeNull()
  })

  it('has on every tile the sign that it opens, last, for the eye alone', async () => {
    for (const given of [{}, { count: 3 }, { failure: 'failed' }, list('picture', MAP), { tool: 'a', state: 'connected' }, { tool: 'a', state: 'needs sign-in' }]) {
      for (const size of ['small', 'wide', 'tall'] as const) {
        const { part } = await tile(given, size)
        expect([part('tile-head')!.lastElementChild === part('tile-opens'), part('tile-opens')!.getAttribute('aria-hidden')]).toEqual([true, 'true'])
      }
    }
  })
})

describe('a tile of a panel with no more to say than that it is there', () => {
  const drive = { title: 'Drive', tool: 'a', state: 'connected', blocks: [{ kind: 'text', text: '7 tools' }] }
  const isBrief = (part: (name: string) => HTMLElement | null) => part('panel-tile')!.dataset.brief === ''

  it('is brief: its title and its state, and, where it is wide, its line', async () => {
    const small = await tile(drive)
    expect([isBrief(small.part), drawnRuns(small.root), small.part('tile-lead')]).toEqual([true, ['Drive', 'Connected'], null])
    const wide = await tile(drive, 'wide')
    expect([isBrief(wide.part), drawnRuns(wide.root).join(' ').replace(/\s+/g, ' ')]).toEqual([true, 'Drive Connected · 7 tools'])
    const none = await tile({ title: 'Files', blocks: [{ kind: 'text', text: 'No files yet.' }] })
    expect([isBrief(none.part), drawnRuns(none.root)]).toEqual([true, ['Files', 'No files yet.']])
  })

  it('is whole where it is tall, where its tool wants the user or has failed, and where something in it waits', async () => {
    const tall = await tile(drive, 'tall')
    expect([isBrief(tall.part), tall.lead()]).toEqual([false, ['Connected', '7 tools']])
    for (const more of [{ state: 'needs sign-in' }, { state: 'failed' }, { count: 2 }]) expect(isBrief((await tile({ ...drive, ...more })).part)).toBe(false)
  })

  it('has the failure’s mark where it could not be read again, and one shape while it is read for the first time', async () => {
    const kept = await tile({ ...drive, failure: 'failed' })
    expect([isBrief(kept.part), Boolean(kept.part('tile-failed')), kept.part('tile-age')]).toEqual([true, true, null])
    expect(kept.part('tile-title')!.getAttribute('aria-label')).toMatch(/Could not refresh\.$/)
    // At its line's end, after its state, and the spinner there while it is
    // asked for again.
    const line = kept.part('tile-line')!
    expect([drawnRuns(line), line.lastElementChild!.contains(kept.part('tile-failed'))]).toEqual([['Connected'], true])
    await kept.becomes({ ...drive, failure: 'failed', refreshing: true })
    expect([kept.part('tile-failed'), line.lastElementChild!.querySelectorAll('[data-slot=spinner]').length]).toEqual([null, 1])
    const first = await tile({ ...drive, blocks: [], at: null })
    expect([isBrief(first.part), first.part('tile-line'), first.root.querySelectorAll('[data-slot=skeleton]').length, first.part('tile-failed')]).toEqual([true, null, 1, null])
  })
})

describe('a tile half as high whose line is of a time before', () => {
  it('says how old it is before that line, after the failure’s mark, on its second line and not beside its title', async () => {
    const { part } = await tile({ title: 'Files', blocks: [{ kind: 'text', text: 'No files yet.' }], failure: 'failed', at: new Date(2027, 3, 15, 7, 56) })
    expect([part('panel-tile')!.dataset.brief, drawnRuns(part('tile-line')!)]).toEqual(['', ['20m ago', '·', 'No files yet.']])
    expect([part('tile-line')!.firstElementChild === part('tile-age'), part('tile-age')!.firstElementChild === part('tile-failed'), part('tile-title')!.closest('h2')!.parentElement!.children.length]).toEqual([true, true, 2])
  })
})

describe('a tile that shows rows', () => {
  const asked = (...answered: number[]) => ({ title: 'Mine', rows: 2, count: 3, blocks: [{ kind: 'questions', items: QUESTIONS.map((one) => ({ ...one, answered: answered.includes(one.number) })) }] })
  const rowsOf = (part: (name: string) => HTMLElement | null) => [...part('tile-rows')!.querySelectorAll('li')]

  it('has the first of its first block’s in place of a lead, where it is wide, each in short, and what the rest are', async () => {
    const { root, part } = await tile(asked(), 'wide', { agent: 'Lark' })
    expect([part('tile-lead'), part('tile-rows')!.closest('[aria-hidden=true]')]).toEqual([null, null])
    expect(rowsOf(part).map((row) => drawnRuns(row))).toEqual([['Which night?', `${isolated('Lark')} suggests:`, 'Tuesday'], ['Is this map ready?', 'map.png']])
    expect(root.querySelector('[data-slot=block-more]')!.textContent!.trim()).toBe('1 more question')
    expect((await tile(asked(9), 'wide')).root.querySelector('[data-slot=block-more]')!.textContent!.trim()).toBe('1 question answered')
    for (const size of ['small', 'tall'] as const) expect([(await tile(asked(), size)).part('tile-rows'), made!.root.querySelector('[data-testid=tile-lead]') !== null]).toEqual([null, true])
  })

  it('counts the rest by its source’s number, wherever it says how many more there are, so that none it says is less than that beside its title', async () => {
    const letters = { rows: 3, count: 34, ...list('title', ...Array.from({ length: 10 }, (_, at) => ({ title: `Letter ${at + 1}` }))) }
    const { root, part } = await tile(letters, 'wide')
    expect([part('tile-count')!.textContent, rowsOf(part).length, root.querySelector('[data-slot=block-more]')!.textContent!.trim()]).toEqual(['34', 3, '31 more items'])
    expect((await tile(letters)).lead()).toEqual(['Letter 1', '33 more'])
  })

  it('has a head of one line, its age beside its title, where it shows one row of more, and of two where that row is all there is', async () => {
    const clamp = (part: (name: string) => HTMLElement | null) => [...part('tile-title')!.querySelector('bdi')!.classList].find((name) => name.startsWith('line-clamp-'))
    const seen = []
    for (const more of [{ rows: 1 }, { rows: 2 }, { rows: 1, blocks: [{ kind: 'questions', items: QUESTIONS.slice(0, 1) }] }, { rows: 1, ...list('time', ...EVENTS) }]) seen.push(clamp((await tile({ ...asked(), ...more }, 'wide')).part))
    // On a tile that shows its lead, a row is none of its head's concern.
    seen.push(clamp((await tile({ ...asked(), rows: 1 }, 'tall')).part))
    expect(seen).toEqual(['line-clamp-1', 'line-clamp-2', 'line-clamp-2', 'line-clamp-1', 'line-clamp-2'])
    const { part } = await tile({ ...asked(), rows: 1, failure: 'failed', at: new Date(2027, 3, 15, 7, 56) }, 'wide')
    expect(part('tile-age')!.previousElementSibling!.classList.contains('basis-32')).toBe(true)
  })

  it('is named by its title, how many wait and how it stands, since its rows are heard by themselves', async () => {
    const name = async (more: Given) => (await tile({ ...asked(), ...more }, 'wide')).part('tile-title')!.getAttribute('aria-label')
    expect(await name({})).toBe(`${isolated('Mine')}: 3 for you.`)
    expect(await name({ count: null })).toBe(isolated('Mine'))
    expect(await name({ failure: 'queue_unread', at: new Date(2027, 3, 15, 7, 56) })).toBe(`${isolated('Mine')}: 3 for you. The work queue cannot be read. As of 20 minutes ago.`)
  })

  it('says which question was pressed, where it takes replies, and that the tile was, by its title and by the row that counts the rest; and does nothing itself', async () => {
    const { root, part, said } = await tile(asked(), 'wide', { takesReplies: true })
    const controls = [...root.querySelectorAll<HTMLElement>('button')]
    expect(controls.map((control) => control.getAttribute('aria-label') ?? control.textContent!.trim())).toEqual([`${isolated('Mine')}: 3 for you.`, `Reply: ${isolated('Which night?')}`, `Reply: ${isolated('Is this map ready?')}`, '1 more question'])
    for (const control of controls) control.click()
    expect(said).toEqual(['press', 'reply 7', 'reply 8', 'press'])
    expect(rowsOf(part).length).toBe(2)
  })

  it('has its questions there to be read where it takes none, with nothing in them to press', async () => {
    const { root, part } = await tile(asked(), 'wide')
    expect([...root.querySelectorAll('button')].map((control) => control === part('tile-title') || control.dataset.slot === 'block-more')).toEqual([true, true])
    expect(root.querySelector('[data-slot=block-reply]')).toBeNull()
  })

  it('has those in the message and those answered as they stand', async () => {
    const { part } = await tile({ ...asked(9), rows: 3 }, 'wide', { agent: 'Lark', takesReplies: true, quoted: [8] })
    expect(rowsOf(part).map((row) => [row.dataset.state, drawnRuns(row).at(-1)])).toEqual([['asked', 'Tuesday'], ['quoted', 'In your message'], ['answered', `Answered · Waiting for ${isolated('Lark')}`]])
  })
})

// How a tile stands: its failure's mark, its age, its words as they are drawn
// under the title and as they are heard after it.
describe('a tile’s failure', () => {
  const stood = ({ root, part }: Awaited<ReturnType<typeof tile>>) => ({
    mark: Boolean(part('tile-failed')),
    age: part('tile-age')?.textContent!.trim() ?? null,
    drawn: drawnRuns(part('tile-line') ?? part('tile-lead') ?? root),
    heard: part('tile-title')!.getAttribute('aria-label')!.replace(/[\u2068\u2069]/g, '').replace(/^One: /, ''),
  })
  const READ = new Date(2027, 3, 15, 7, 56)
  const LINE = { blocks: [{ kind: 'text', text: '7 tools' }] }
  const [WHY, NOT_AGAIN, SILENT] = ['Could not load.', 'Could not refresh.', 'The server is not responding.']

  it('is its mark and its age where the panel was read before, and its mark, that it could not be loaded and then why, whole, where nothing of it was', async () => {
    const status = { blocks: [{ kind: 'status', tone: 'good', text: 'Updated' }] }
    expect(stood(await tile({ ...status, failure: 'failed', at: READ }))).toEqual({ mark: true, age: '20m ago', drawn: ['Updated'], heard: `Updated. ${NOT_AGAIN} As of 20 minutes ago.` })
    expect(stood(await tile({ failure: 'failed', at: null }))).toEqual({ mark: true, age: null, drawn: [WHY], heard: WHY })
    const shut = 'The conversation cannot be opened. Its key does not match it, or its file is damaged. Restore the key, or move conversation.db to another folder to rebuild the conversation from the memory.'
    for (const [given, heard] of [[{ failure: 'conversation_unavailable', reason: 'key_or_file' }, shut], [{ failure: 'memory_unavailable' }, 'The memory is unavailable.'], [{ failure: 'unreachable', unanswered: true }, SILENT]] as const) {
      expect(stood(await tile({ ...given, at: null }))).toEqual({ mark: true, age: null, drawn: [WHY, heard], heard })
      expect(stood(await tile({ ...given, at: READ }))).toEqual({ mark: true, age: null, drawn: [NOT_AGAIN, heard], heard })
      expect(stood(await tile({ ...status, ...given, at: READ }))).toEqual({ mark: true, age: '20m ago', drawn: ['Updated'], heard: `Updated. ${heard} As of 20 minutes ago.` })
    }
    expect(stood(await tile(status))).toEqual({ mark: false, age: null, drawn: ['Updated'], heard: 'Updated.' })
  })

  // Each state a tool can be in, by the words of its tile; `isWhy` where that
  // state is itself why a panel that came with it was not filled.
  const STATES: [state: string, words: string, isWhy: boolean][] = [['connected', 'Connected', false], ['not seen', 'Not checked yet', false], ['a state of no version', 'a state of no version', false], ['needs sign-in', 'Needs sign-in', true], ['failed', 'Failed', true], ['pending', 'Still connecting', true], ['disabled', 'Turned off', true]]
  it.each(STATES)('is, of a tool that is %s, that nothing of its panel could be loaded, or why it could not be refreshed, beside that state, and that alone where the state is why', async (state, words, isWhy) => {
    const given = { tool: 'a', state, failure: 'failed' }
    const alone = { mark: false, age: null, drawn: [words], heard: `${words}.` }
    expect(stood(await tile({ ...given, at: null }))).toEqual(isWhy ? alone : { mark: true, age: null, drawn: [words, WHY], heard: `${words}. ${WHY}` })
    expect(stood(await tile({ ...given, at: READ }))).toEqual(isWhy ? alone : { mark: true, age: null, drawn: [words], heard: `${words}. ${NOT_AGAIN}` })
    expect(stood(await tile({ ...given, failure: null }))).toEqual(alone)
    // No state is why the server was not reached.
    const silent = { ...given, failure: 'unreachable', unanswered: true }
    expect(stood(await tile({ ...silent, at: READ }))).toEqual({ mark: true, age: null, drawn: [words], heard: `${words}. ${SILENT}` })
    expect(stood(await tile({ ...silent, at: null }))).toEqual({ mark: true, age: null, drawn: [words, WHY, SILENT], heard: `${words}. ${SILENT}` })
  })

  // The room draws each of its parts whole or not at all, the first of them
  // kept longest (ui/room), so that one written last and with no end of its
  // own is the first to go, and is never cut: e2e/kit/dashboard-page.mjs sees it.
  it('has its cause as the last part of the room that what leads stands in, by itself, and with nothing in it that would end it sooner', async () => {
    for (const size of PANEL_SIZES) {
      for (const given of [{ failure: 'memory_unavailable', at: null }, { failure: 'memory_unavailable', at: READ }, { tool: 'a', state: 'not seen', failure: 'unreachable', unanswered: true, at: null }]) {
        const { part } = await tile(given, size)
        const [room, cause] = [part('tile-lead')!, part('tile-cause')!]
        expect([room.dataset.slot, room.lastElementChild === cause, room.children.length > 1, cause.children.length]).toEqual(['room', true, true, 0])
        expect(cause.className).not.toMatch(/clamp|truncate|ellipsis|overflow|max-h/)
      }
    }
    expect((await tile({ failure: 'failed', at: null })).part('tile-cause')).toBeNull()
  })

  it('leaves the state that came with it as large as any, on its ground and with its mark behind it, and makes one of before no larger than the words round it', async () => {
    const looks = async (given: Given, size?: PanelSize) => {
      const { root, part } = await tile({ tool: 'a', failure: 'failed', at: READ, ...given }, size)
      return [part('panel-tile')!.dataset.ground, part('tile-lead')!.firstElementChild!.classList.contains('text-lead'), root.querySelectorAll('[data-testid=panel-mark]').length]
    }
    expect([await looks({ state: 'needs sign-in' }), await looks({ state: 'failed', at: null }), await looks({ state: 'connected', ...LINE }, 'tall')]).toEqual([['wanting', true, 2], ['wrong', true, 2], ['plain', true, 1]])
    expect([await looks({ state: 'needs sign-in', unanswered: true }), await looks({ state: 'connected', unanswered: true, ...LINE }, 'tall')]).toEqual([['wanting', false, 1], ['plain', false, 1]])
  })

  it('has a spinner in the place of its mark while the panel is asked for again, beside its age or, where it has none, at its head’s end', async () => {
    for (const given of [{ blocks: [{ kind: 'text', text: 'One' }, { kind: 'text', text: 'Two' }] }, { tool: 'a', state: 'needs sign-in', unanswered: true }, { tool: 'a', state: 'not seen', at: null }]) {
      const { root, part, becomes } = await tile({ failure: 'failed', at: READ, ...given })
      const signs = () => [Boolean(part('tile-failed')), root.querySelectorAll('[data-testid=tile-head] [data-slot=spinner]').length]
      expect(signs()).toEqual([true, 0])
      await becomes({ failure: 'failed', at: READ, ...given, refreshing: true })
      expect(signs()).toEqual([false, 1])
    }
  })
})

describe('a tile whose panel could not be read again', () => {
  const kept = { title: 'Mail of mine', ...list('who', LETTER), failure: 'unreachable', at: new Date(2027, 3, 15, 7, 56) }

  it('keeps what it showed, with how old it is after the failure’s mark in its head, and why heard in its name alone', async () => {
    const { root, part, lead } = await tile(kept)
    expect(lead()[0]).toBe('Casa Lucerna')
    expect(drawnRuns(part('tile-head')!)).toEqual(['Mail of mine', '20m ago'])
    expect([part('tile-age')!.firstElementChild === part('tile-failed'), part('tile-age')!.getAttribute('aria-hidden')]).toEqual([true, 'true'])
    expect(part('tile-title')!.getAttribute('aria-label')).toMatch(/The server is not responding\. As of 20 minutes ago\.$/)
    // What asks for it again is the opened panel's and the page's.
    expect([...root.querySelectorAll('button')]).toEqual([part('tile-title')])
  })

  it('has that age and no mark on a page that says so once of every tile, and its name as before', async () => {
    const { part } = await tile(kept, 'small', { told: true })
    expect([part('tile-age')!.textContent!.trim(), part('tile-failed')]).toEqual(['20m ago', null])
    expect(part('tile-title')!.getAttribute('aria-label')).toMatch(/The server is not responding\. As of 20 minutes ago\.$/)
  })

  it('has a status in the size and the colour of the words round it, and no mark behind it', async () => {
    const good = { mark: 'calendar', blocks: [{ kind: 'status', tone: 'good', text: 'Updated' }] }
    const says = (root: Element) => root.querySelector('[data-testid=tile-lead]')!.firstElementChild!
    expect([...says((await tile(good)).root).classList]).toEqual(expect.arrayContaining(['text-lead']))
    const { root } = await tile({ ...good, failure: 'failed' })
    expect([...says(root).classList]).toEqual(expect.arrayContaining(['text-base', 'text-muted-foreground']))
    expect(root.querySelectorAll('[data-testid=panel-mark]').length).toBe(1)
  })

  it('says that it could not be loaded, and why, in place of what leads where it held nothing, and each once, with the failure’s mark in its head and no age', async () => {
    const { root, part, lead } = await tile({ failure: 'memory_unavailable', at: null })
    expect([lead(), Boolean(part('tile-failed')), part('tile-age')]).toEqual([['Could not load.', 'The memory is unavailable.'], true, null])
    expect(drawnRuns(root).slice(1)).toEqual(['Could not load.', 'The memory is unavailable.'])
  })

  it('says no more than that on a page that says why once for every tile, with no mark, and is heard to say why as before', async () => {
    const silent = { failure: 'unreachable', unanswered: true }
    for (const size of PANEL_SIZES) {
      for (const [given, drawn, heard] of [
        [{ ...silent, at: null }, ['Could not load.'], 'The server is not responding.'],
        [{ ...silent, at: NOW }, ['Could not refresh.'], 'The server is not responding.'],
        [{ ...silent, at: null, tool: 'a', state: 'not seen' }, ['Not checked yet', 'Could not load.'], 'Not checked yet. The server is not responding.'],
      ] as const) {
        const { part, lead } = await tile(given, size, { told: true })
        expect([lead(), part('tile-cause'), part('tile-failed')]).toEqual([drawn, null, null])
        expect(part('tile-title')!.getAttribute('aria-label')!.replace(/[\u2068\u2069]/g, '')).toBe(`One: ${heard}`)
      }
    }
  })

  it('says that it is being read where that was asked for, a spinner in the place of its mark', async () => {
    const { part, becomes } = await tile(kept)
    await becomes({ ...kept, refreshing: true })
    expect([part('tile-status')!.textContent, Boolean(part('tile-age')!.querySelector('[data-slot=spinner]')), part('tile-failed')]).toEqual(['Refreshing…', true, null])
    await becomes({ ...kept, failure: null })
    expect([part('tile-status')!.textContent, part('tile-age')]).toEqual(['', null])
  })

  it('says why again where a read that was asked for fails too, until the next is asked for or the panel is filled', async () => {
    const { part, becomes } = await tile(kept)
    const says = () => part('tile-status')!.textContent
    // One that failed with nobody asking says nothing.
    expect(says()).toBe('')
    const heard = []
    for (const next of [{ refreshing: true }, {}, { refreshing: true }, { failure: 'failed', refreshing: false }, { failure: null }, { failure: 'failed' }]) {
      await becomes({ ...kept, ...next })
      heard.push(says())
    }
    expect(heard).toEqual(['Refreshing…', 'The server is not responding.', 'Refreshing…', 'Could not refresh.', '', ''])
  })

  it('is heard to say why again, too, where it has never been read', async () => {
    const never = { title: 'Mine', failure: 'memory_unavailable', at: null }
    const { part, lead, becomes } = await tile(never)
    await becomes({ ...never, refreshing: true })
    expect([part('tile-status')!.textContent, part('tile-lead')]).toEqual([`${isolated('Mine')} is loading`, null])
    await becomes(never)
    expect([part('tile-status')!.textContent, lead()]).toEqual(['The memory is unavailable.', ['Could not load.', 'The memory is unavailable.']])
  })
})
