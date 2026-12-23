// An opened panel's blocks as jsdom sees them (DashboardBlock, with the
// kit's five parts): each kind given to the part of its kind, in words by
// this device's calendar, whole, every string of it as text. How each looks
// is held in a browser, by e2e/kit.mjs.

import { h, nextTick } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import DashboardBlock from '../../src/components/DashboardBlock.vue'
import { drawnBlocks, panelsOf } from '../../src/lib/dashboard'
import { mount } from './kit-mount'

const NOW = new Date(2026, 11, 23, 12, 0)
const here = (day: number, hour: number, minute = 0) => new Date(2026, 11, day, hour, minute).toISOString()

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

// The words of an element, a run at a time, in the document's order.
function runs(element: Node): string[] {
  const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT)
  const found: string[] = []
  while (walker.nextNode()) if (walker.currentNode.nodeValue?.trim()) found.push(walker.currentNode.nodeValue.trim())
  return found
}

// What an opened panel of these blocks draws, each block by its handle and
// its words.
async function drawn(given: Record<string, unknown>) {
  const [panel] = panelsOf({ panels: [{ id: 'one', title: 'One', tool: null, state: null, shown: true, failure: null, ...given }] })!
  made?.unmount()
  made = await mount(() => h('div', drawnBlocks(panel).map((block) => h(DashboardBlock, { block, now: NOW }))))
  return [...made.root.querySelectorAll('[data-testid^=block-]')].map((block) => [(block as HTMLElement).dataset.testid, ...runs(block)])
}

describe('a block of an opened panel', () => {
  it('is drawn by the part of its kind, its times and its share in words', async () => {
    expect(
      await drawn({
        blocks: [
          { kind: 'text', text: 'No files yet.' },
          { kind: 'list', items: [{ title: 'Flight', note: 'Gatwick', time: here(24, 7, 10) }, { title: 'Nina', note: 'Dinner', detail: 'Which night?' }, { title: 'Holiday', time: '2026-12-25' }] },
          { kind: 'pairs', pairs: [{ name: 'Tools', value: '7' }, { name: 'Last update', time: here(23, 4, 2) }] },
          { kind: 'meter', label: 'Week', share: 0.244, resets_at: here(27, 9) },
        ],
      }),
    ).toEqual([
      ['block-text', 'No files yet.'],
      ['block-list', 'Flight', 'Tomorrow at 07:10 · Gatwick', 'Nina', 'Dinner', 'Which night?', 'Holiday', 'Friday 25 December'],
      ['block-pairs', 'Tools', '7', 'Last update', 'Today at 04:02'],
      ['block-meter', 'Week', '24%', 'Resets', 'Sunday 27 December at 09:00'],
    ])
  })

  it('has under a meter that never resets nothing at all', async () => {
    expect(await drawn({ blocks: [{ kind: 'meter', label: 'Context', share: 0.09 }] })).toEqual([['block-meter', 'Context', '9%']])
  })

  it('has under a status its second line, what is said of a time beside the time, or either alone', async () => {
    const status = async (more: Record<string, unknown>) => (await drawn({ blocks: [{ kind: 'status', tone: 'good', text: 'Updated', ...more }] }))[0].slice(1)
    expect(await status({})).toEqual(['Status', 'Updated'])
    expect(await status({ note: 'Next update', time: here(24, 4) })).toEqual(['Status', 'Updated', 'Next update', 'Tomorrow at 04:00'])
    expect(made!.root.querySelector('dl + dl > div > dt')?.textContent?.trim()).toBe('Next update')
    expect(await status({ note: 'Open to see where' })).toEqual(['Status', 'Updated', 'Open to see where'])
    expect(await status({ time: here(24, 4) })).toEqual(['Status', 'Updated', 'Tomorrow at 04:00'])
  })

  it('says the tool’s state before its blocks only where it is not connected, or where they are a line alone', async () => {
    const tool = (state: string, blocks: unknown[]) => drawn({ tool: 'connection:trains', state, blocks })
    const pairs = { kind: 'pairs', pairs: [{ name: 'Trains', value: '4' }] }
    expect(await tool('connected', [pairs])).toEqual([['block-pairs', 'Trains', '4']])
    expect(await tool('needs sign-in', [pairs])).toEqual([['block-status', 'Status', 'Needs sign-in'], ['block-pairs', 'Trains', '4']])
    expect(await tool('connected', [{ kind: 'text', text: '7 tools' }])).toEqual([['block-status', 'Status', 'Connected'], ['block-text', '7 tools']])
  })

  it('has an item’s picture at its row’s start, hidden from a screen reader, whose place stays where it could not be loaded', async () => {
    await drawn({ blocks: [{ kind: 'list', items: [{ title: 'map.png', time: here(23, 8, 10), picture: 'trips/map.png' }, { title: 'plan.md', time: here(22, 19) }] }] })
    const [first, second] = [...made!.root.querySelectorAll('li')]
    const [place, words] = [...first.querySelector('[data-slot=item-link]')!.children]
    const picture = place.querySelector('img')!
    expect([place.getAttribute('aria-hidden'), picture.getAttribute('alt'), picture.getAttribute('src'), words.getAttribute('data-slot')]).toEqual(['true', '', `/api/outputs/trips%2Fmap.png?version=${encodeURIComponent(here(23, 8, 10))}`, 'item-content'])
    expect(second.querySelector('img, [aria-hidden]')).toBeNull()
    picture.dispatchEvent(new Event('error'))
    await nextTick()
    expect([first.querySelector('img'), first.querySelector('[data-slot=block-picture]') === place]).toEqual([null, true])
  })

  it('draws every string as text, and none as markup', async () => {
    const mark = '<img src=x onerror=alert(1)>'
    const said = (await drawn({ blocks: [{ kind: 'text', text: mark }, { kind: 'list', items: [{ title: mark, note: mark, detail: mark }] }, { kind: 'pairs', pairs: [{ name: mark, value: mark }] }, { kind: 'meter', label: mark, share: 0.5 }, { kind: 'status', tone: 'good', text: mark, note: mark }] })).flat()
    expect([made!.root.querySelector('img'), said.filter((words) => words === mark).length]).toEqual([null, 9])
  })
})
