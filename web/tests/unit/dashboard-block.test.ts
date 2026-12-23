// An opened panel's blocks as jsdom sees them (DashboardBlock, with the
// kit's six parts): each kind given to the part of its kind, in words by
// this device's calendar, whole, every string of it as text. How each looks
// is held in a browser, by e2e/kit.mjs.

import { h, nextTick, ref } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import DashboardBlock from '../../src/components/DashboardBlock.vue'
import { drawnBlocks, panelsOf } from '../../src/lib/dashboard'
import { isolated } from '../../src/lib/words'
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
// its words, its agent named Lark.
async function drawn(given: Record<string, unknown>, agent = 'Lark') {
  const [panel] = panelsOf({ panels: [{ id: 'one', title: 'One', tool: null, state: null, shown: true, failure: null, ...given }] })!
  made?.unmount()
  made = await mount(() => h('div', drawnBlocks(panel).map((block) => h(DashboardBlock, { block, now: NOW, agent }))))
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
      ['block-list', 'Flight', `Tomorrow at 07:10 · ${isolated('Gatwick')}`, 'Nina', 'Dinner', 'Which night?', 'Holiday', 'Friday 25 December'],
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

  it('isolates a stranger’s detail from the time beside it, so that a mark of direction in it turns none of the App’s own', async () => {
    const turned = 'שלום 12:30'
    expect((await drawn({ blocks: [{ kind: 'list', items: [{ title: 'It', note: 'Its note', detail: turned, time: here(24, 7, 10) }, { title: 'It', detail: turned }] }] }))[0]).toEqual(['block-list', 'It', 'Its note', `Tomorrow at 07:10 · \u2068${turned}\u2069`, 'It', turned])
  })

  it('tries a picture that could not be loaded again when the list is read again, though nothing in it changed, and not as time passes', async () => {
    const read = () => panelsOf({ panels: [{ id: 'one', title: 'One', shown: true, blocks: [{ kind: 'list', items: [{ title: 'map.png', time: here(23, 8, 10), picture: 'map.png' }, { title: 'plan.png', picture: 'plan.png' }] }] }] })![0].blocks[0]
    const [block, now] = [ref(read()), ref(NOW)]
    made = await mount(() => h(DashboardBlock, { block: block.value, now: now.value, agent: 'Lark' }))
    const pictures = () => [...made!.root.querySelectorAll('[data-slot=block-picture]')].map((place) => place.querySelector('img'))
    const [first, second] = pictures()
    first!.dispatchEvent(new Event('error'))
    now.value = new Date(2026, 11, 23, 12, 1)
    await nextTick()
    expect(pictures()).toEqual([null, second])
    block.value = read()
    await nextTick()
    // The one that was loaded is the same element still.
    expect([pictures()[0]?.getAttribute('src'), pictures()[1] === second]).toEqual([first!.getAttribute('src'), true])
  })

  const questions = (...items: Record<string, unknown>[]) => ({ blocks: [{ kind: 'questions', items: items.map((item, at) => ({ number: at + 1, asks: 'answer', question: 'Which night suits dinner with Nina?', time: here(23, 8), ...item })) }] })

  it('is, of what the agent asks, each question with whose suggestion follows and why, the name of its file on a line of its own, and never when it was asked', async () => {
    const [block] = await drawn(questions(
      { suggestion: 'Tuesday at 20:00', why: 'Wednesday is the night before your early train.' },
      { asks: 'review', question: 'Is this map ready to print?', suggestion: 'Yes, print it.', file: 'trips/map.md', file_name: 'map.md' },
      // A name alone, of a file whose path no block takes.
      { asks: 'comment', question: 'What is missing from the packing list?', file_name: 'packing-list.md' },
      { question: 'Where to?' },
    ))
    const by = `${isolated('Lark')} suggests:`
    expect(block).toEqual([
      'block-questions',
      'To answer:', 'Which night suits dinner with Nina?', by, 'Tuesday at 20:00', '.', 'Wednesday is the night before your early train.',
      // A suggestion that ends by itself is given no stop.
      'To review:', 'Is this map ready to print?', by, 'Yes, print it.', 'map.md',
      'To comment on:', 'What is missing from the packing list?', 'packing-list.md',
      'To answer:', 'Where to?',
    ])
    const said = [...made!.root.querySelectorAll('[data-slot=item-description]')].map((line) => line.textContent!.trim().replace(/\s+/g, ' '))
    expect(said).toEqual([`${by} Tuesday at 20:00. Wednesday is the night before your early train.`, `${by} Yes, print it.`, 'map.md', 'packing-list.md'])
    // The suggestion alone is in the text's colour, and each string of the
    // agent's is isolated from the words beside it.
    expect([...made!.root.querySelectorAll('bdi.text-foreground')].map((words) => words.textContent)).toEqual(['Tuesday at 20:00', 'Yes, print it.'])
    expect([...made!.root.querySelectorAll('bdi')].map((words) => words.textContent)).toEqual(expect.arrayContaining(['Which night suits dinner with Nina?', 'Wednesday is the night before your early train.', 'map.md', 'packing-list.md']))
  })

  it('is, of a reason with no suggestion, that reason as the agent’s, all of it in grey, before the file’s name', async () => {
    const why = 'The printer closes at 17:00.'
    const [block] = await drawn(questions({ asks: 'review', question: 'Is this map ready to print?', why, file: 'map.png', file_name: 'map.png' }))
    expect(block).toEqual(['block-questions', 'To review:', 'Is this map ready to print?', `${isolated('Lark')} says:`, why, 'map.png'])
    const lines = [...made!.root.querySelectorAll('[data-slot=item-description]')]
    expect(lines.map((line) => line.textContent!.trim())).toEqual([`${isolated('Lark')} says: ${why}`, 'map.png'])
    expect([lines[0].querySelector('bdi')!.textContent, made!.root.querySelector('[data-slot=item-description] .text-foreground')]).toEqual([why, null])
  })

  it('names the agent by no name where it is not known', async () => {
    const [block] = await drawn(questions({ suggestion: 'Tuesday' }, { why: 'It is free.' }), '')
    expect(block).toEqual(expect.arrayContaining(['The agent suggests:', 'The agent says:']))
  })

  it('has nothing in a question that can be pressed or focused, and the mark of what it asks hidden from a screen reader, one for each', async () => {
    await drawn(questions({ suggestion: 'Tuesday', why: 'It is free.' }, { asks: 'review', file: 'a.png', file_name: 'a.png', picture: 'a.png' }, { asks: 'comment', file: 'b.md', file_name: 'b.md' }))
    expect(made!.root.querySelector('a, button, input, textarea, select, [tabindex], [role=button], [role=link], [contenteditable]')).toBeNull()
    const marks = [...made!.root.querySelectorAll('[data-slot=block-asks]')]
    expect([marks.map((mark) => mark.getAttribute('aria-hidden')), new Set(marks.map((mark) => mark.innerHTML)).size]).toEqual([['true', 'true', 'true'], 3])
    expect([...made!.root.querySelector('ol')!.children].map((row) => row.localName)).toEqual(['li', 'li', 'li'])
  })

  it('has a question’s picture at its row’s end, before the room kept there, with its place kept where it could not be loaded', async () => {
    await drawn(questions({ asks: 'review', file: 'trips/map.png', file_name: 'map.png', picture: 'trips/map.png', changed: here(23, 9) }, { asks: 'comment', file: 'list.md', file_name: 'list.md' }))
    const parts = (row: Element) => [...row.querySelector('[data-slot=item-link]')!.children].map((part) => (part as HTMLElement).dataset.slot)
    const [first, second] = [...made!.root.querySelectorAll('li')]
    expect([parts(first), parts(second)]).toEqual([['block-asks', 'item-content', 'block-picture', 'block-room'], ['block-asks', 'item-content', 'block-room']])
    const picture = first.querySelector('img')!
    expect([picture.getAttribute('src'), picture.getAttribute('alt'), picture.parentElement!.getAttribute('aria-hidden')]).toEqual([`/api/outputs/trips%2Fmap.png?version=${encodeURIComponent(here(23, 9))}`, '', 'true'])
    picture.dispatchEvent(new Event('error'))
    await nextTick()
    expect([first.querySelector('img'), parts(first)[2]]).toEqual([null, 'block-picture'])
  })

  it('keeps each question’s row its own as another is settled, and tries a lost picture again when they are read again and not as time passes', async () => {
    const read = (...numbers: number[]) => panelsOf({ panels: [{ id: 'one', title: 'One', shown: true, ...questions(...numbers.map((number) => ({ number, asks: 'review', question: `Question ${number}`, picture: `${number}.png` }))) }] })![0].blocks[0]
    const [block, now] = [ref(read(1, 2)), ref(NOW)]
    made = await mount(() => h(DashboardBlock, { block: block.value, now: now.value, agent: 'Lark' }))
    const rows = () => [...made!.root.querySelectorAll('li')]
    const second = rows()[1]
    second.querySelector('img')!.dispatchEvent(new Event('error'))
    now.value = new Date(2026, 11, 23, 12, 1)
    await nextTick()
    expect([rows()[1] === second, second.querySelector('img')]).toEqual([true, null])
    block.value = read(2)
    await nextTick()
    expect([rows().length, rows()[0] === second, second.querySelector('img') !== null]).toEqual([1, true, true])
  })

  it('draws every string as text, and none as markup', async () => {
    const mark = '<img src=x onerror=alert(1)>'
    const said = (await drawn({ blocks: [{ kind: 'text', text: mark }, { kind: 'list', items: [{ title: mark, note: mark, detail: mark }] }, { kind: 'pairs', pairs: [{ name: mark, value: mark }] }, { kind: 'meter', label: mark, share: 0.5 }, { kind: 'status', tone: 'good', text: mark, note: mark }, { kind: 'questions', items: [{ number: 1, question: mark, suggestion: mark, why: mark }, { number: 2, question: mark, why: mark, file_name: mark }] }] })).flat()
    expect([made!.root.querySelector('img'), said.filter((words) => words === mark).length]).toEqual([null, 15])
  })
})
