// A panel's blocks as jsdom sees them (DashboardBlock, with the kit's
// parts): each kind given to the part of its kind, in words by this device's
// calendar, whole, or in part with what the rest are, every string of it as
// text; a day in rows, whole and in part, by this device's clock; a question that can be pressed only where replies are taken; and an item
// that is a file, whoever's list it is in: what its row says, why it does not
// open where it does not, and what a press on it does, only where its block
// opens what it holds. How each looks is held in a browser, by e2e/kit.mjs.

import { h, nextTick, ref } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import DashboardBlock from '../../src/components/DashboardBlock.vue'
import { drawnBlocks, panelsOf } from '../../src/lib/dashboard'
import type { AttachedFile } from '../../src/lib/files'
import { isolated } from '../../src/lib/words'
import { mount, settle } from './kit-mount'
import { desktop, media } from './media'

const NOW = new Date(2026, 11, 23, 12, 0)
const here = (day: number, hour: number, minute = 0) => new Date(2026, 11, day, hour, minute).toISOString()
// Which version of a file is there, as the server tells it, and as its address
// names it.
const VERSION = { bytes: 2048, changed: '2026-12-23T19:31:07.123456789+00:00' }
const VERSIONED = '2048-1798054267123456789'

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
async function drawn(given: Record<string, unknown>, agent = 'Lark', more: { most?: number; count?: number | null; takesReplies?: boolean; quoted?: number[]; old?: boolean; asked?: Date; narrow?: boolean; opens?: boolean; onReply?: (number: number) => void; onMore?: () => void; onView?: (file: AttachedFile) => void; onRead?: (file: AttachedFile) => void } = {}) {
  const [panel] = panelsOf({ panels: [{ id: 'one', title: 'One', tool: null, state: null, shown: true, failure: null, ...given }] })!
  made?.unmount()
  made = await mount(() => h('div', drawnBlocks(panel).map((block) => h(DashboardBlock, { block, now: NOW, agent, ...more }))))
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
    // A line alone stands in the state's own row, under it.
    expect(made!.root.querySelector('dl > dd + dd')?.textContent?.trim()).toBe('Tomorrow at 04:00')
  })

  it('has a status in grey, on its way, where the panel could not be read again', async () => {
    const badge = async (old: boolean) => {
      await drawn({ blocks: [{ kind: 'status', tone: 'good', text: 'Updated' }] }, 'Lark', { old })
      return made!.root.querySelector<HTMLElement>('[data-slot=badge]')!.dataset.variant
    }
    expect([await badge(false), await badge(true)]).toEqual(['default', 'quiet'])
  })

  it('has how an item stands as a mark at its row’s start, hidden from a screen reader, which hears its words', async () => {
    await drawn({ blocks: [{ kind: 'list', items: [{ title: 'One', detail: 'Finished', tone: 'good' }, { title: 'Two', detail: 'Failed', tone: 'wrong' }, { title: 'Three' }] }] })
    const marks = [...made!.root.querySelectorAll('li')].map((row) => row.querySelector('[data-slot=block-tone]'))
    expect(marks.map((mark) => mark?.getAttribute('aria-hidden') ?? null)).toEqual(['true', 'true', null])
    expect(marks[0]!.innerHTML).not.toBe(marks[1]!.innerHTML)
  })

  it('has the room of a mark at the start of a row with none where another that is shown has one, and nowhere else', async () => {
    const items = [{ title: 'One' }, { title: 'Two' }, { title: 'Three', tone: 'good' }]
    const before = async (given: Record<string, unknown>[], most?: number) => {
      await drawn({ blocks: [{ kind: 'list', items: given }] }, 'Lark', { most })
      return [...made!.root.querySelectorAll('li [data-slot=item-content]')].map((words) => words.previousElementSibling !== null)
    }
    expect([await before(items), await before(items.slice(0, 2)), await before(items, 2)]).toEqual([[true, true, true], [false, false], [false, false]])
  })

  it('is shown in part where it is told how many rows: the first of them, and one more that says what is left and that it was pressed', async () => {
    const items = Array.from({ length: 5 }, (_, at) => ({ title: `Thing ${at + 1}` }))
    let pressed = 0
    const part = async (most?: number) => (await drawn({ blocks: [{ kind: 'list', items }] }, 'Lark', { most, onMore: () => (pressed += 1) }))[0].slice(1)
    expect([await part(2), await part(4)]).toEqual([['Thing 1', 'Thing 2', '3 more items'], ['Thing 1', 'Thing 2', 'Thing 3', 'Thing 4', '1 more item']])
    made!.root.querySelector('button')!.click()
    expect(pressed).toBe(1)
    for (const most of [5, 9, undefined]) expect([await part(most), made!.root.querySelector('button')]).toEqual([items.map(({ title }) => title), null])
  })

  it('counts what is left of all its source counts, where that is more than the block holds, and never fewer than it holds', async () => {
    const list = { blocks: [{ kind: 'list', items: Array.from({ length: 10 }, (_, at) => ({ title: `Thing ${at + 1}` })) }] }
    const rest = async (given: Record<string, unknown>, count: number | null, most = 3) => (await drawn(given, 'Lark', { most, count }))[0].at(-1)
    expect([await rest(list, 34), await rest(list, 1234), await rest(list, 10), await rest(list, 4), await rest(list, null)]).toEqual(['31 more items', '1,231 more items', '7 more items', '7 more items', '7 more items'])
    // Of questions, it counts those that wait: one answered is counted apart.
    const asked = { blocks: [{ kind: 'questions', items: Array.from({ length: 6 }, (_, at) => ({ number: at + 1, question: `Question ${at + 1}?`, answered: at < 2 })) }] }
    expect([await rest(asked, 4), await rest(asked, 20), await rest(asked, 20, 5)]).toEqual(['1 more question · 2 answered', '17 more questions · 2 answered', '1 question answered'])
  })

  it('says the tool’s state before its blocks only where it is not connected, or where they are a line alone', async () => {
    const tool = (state: string, blocks: unknown[]) => drawn({ tool: 'connection:trains', state, blocks })
    const pairs = { kind: 'pairs', pairs: [{ name: 'Trains', value: '4' }] }
    expect(await tool('connected', [pairs])).toEqual([['block-pairs', 'Trains', '4']])
    expect(await tool('needs sign-in', [pairs])).toEqual([['block-status', 'Status', 'Needs sign-in'], ['block-pairs', 'Trains', '4']])
    expect(await tool('connected', [{ kind: 'text', text: '7 tools' }])).toEqual([['block-status', 'Status', 'Connected'], ['block-text', '7 tools']])
  })

  it('has an item’s picture at its row’s start, hidden from a screen reader, whose place stays where it could not be loaded', async () => {
    await drawn({ blocks: [{ kind: 'list', items: [{ title: 'map.png', time: here(23, 8, 10), picture: 'trips/map.png', ...VERSION }, { title: 'plan.md', time: here(22, 19) }] }] })
    const [first, second] = [...made!.root.querySelectorAll('li')]
    const [place, words] = [...first.querySelector('[data-slot=item-link]')!.children]
    const picture = place.querySelector('img')!
    expect([place.getAttribute('aria-hidden'), picture.getAttribute('alt'), picture.getAttribute('src'), words.getAttribute('data-slot')]).toEqual(['true', '', `/api/outputs/trips%2Fmap.png?version=${VERSIONED}`, 'item-content'])
    expect(second.querySelector('img, [aria-hidden]')).toBeNull()
    picture.dispatchEvent(new Event('error'))
    await nextTick()
    expect([first.querySelector('img'), first.querySelector('[data-slot=picture]') === place]).toEqual([null, true])
  })

  it('isolates a stranger’s detail from the time beside it, so that a mark of direction in it turns none of the App’s own', async () => {
    const turned = 'שלום 12:30'
    expect((await drawn({ blocks: [{ kind: 'list', items: [{ title: 'It', note: 'Its note', detail: turned, time: here(24, 7, 10) }, { title: 'It', detail: turned }] }] }))[0]).toEqual(['block-list', 'It', 'Its note', `Tomorrow at 07:10 · \u2068${turned}\u2069`, 'It', turned])
  })

  it('tries a picture that could not be loaded again when the list is read again, though nothing in it changed, and not as time passes', async () => {
    const read = () => panelsOf({ panels: [{ id: 'one', title: 'One', shown: true, blocks: [{ kind: 'list', items: [{ title: 'map.png', time: here(23, 8, 10), picture: 'map.png' }, { title: 'plan.png', picture: 'plan.png' }] }] }] })![0].blocks[0]
    const [block, now] = [ref(read()), ref(NOW)]
    made = await mount(() => h(DashboardBlock, { block: block.value, now: now.value, agent: 'Lark' }))
    const pictures = () => [...made!.root.querySelectorAll('[data-slot=picture]')].map((place) => place.querySelector('img'))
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
      'Which night suits dinner with Nina?', 'To answer:', by, 'Tuesday at 20:00', '.', 'Wednesday is the night before your early train.',
      // A suggestion that ends by itself is given no stop.
      'Is this map ready to print?', 'To review:', by, 'Yes, print it.', 'map.md',
      'What is missing from the packing list?', 'To comment:', 'packing-list.md',
      'Where to?', 'To answer:',
    ])
    const said = [...made!.root.querySelectorAll('li p')].map((line) => line.textContent!.trim().replace(/\s+/g, ' '))
    expect(said).toEqual([`${by} Tuesday at 20:00. Wednesday is the night before your early train.`, `${by} Yes, print it.`, 'map.md', 'packing-list.md'])
    // The suggestion alone is in the text's colour, and each string of the
    // agent's is isolated from the words beside it.
    expect([...made!.root.querySelectorAll('bdi.text-foreground')].map((words) => words.textContent)).toEqual(['Tuesday at 20:00', 'Yes, print it.'])
    expect([...made!.root.querySelectorAll('bdi')].map((words) => words.textContent)).toEqual(expect.arrayContaining(['Which night suits dinner with Nina?', 'Wednesday is the night before your early train.', 'map.md', 'packing-list.md']))
  })

  it('is, of a reason with no suggestion, that reason as the agent’s, all of it in grey, before the file’s name', async () => {
    const why = 'The printer closes at 17:00.'
    const [block] = await drawn(questions({ asks: 'review', question: 'Is this map ready to print?', why, file: 'map.png', file_name: 'map.png' }))
    expect(block).toEqual(['block-questions', 'Is this map ready to print?', 'To review:', `${isolated('Lark')} says:`, why, 'map.png'])
    const lines = [...made!.root.querySelectorAll('li p')]
    expect(lines.map((line) => line.textContent!.trim())).toEqual([`${isolated('Lark')} says: ${why}`, 'map.png'])
    expect([lines[0].querySelector('bdi')!.textContent, made!.root.querySelector('li p .text-foreground')]).toEqual([why, null])
  })

  it('names the agent by no name where it is not known', async () => {
    const [block] = await drawn(questions({ suggestion: 'Tuesday' }, { why: 'It is free.' }), '')
    expect(block).toEqual(expect.arrayContaining(['The agent suggests:', 'The agent says:']))
  })

  const CONTROLS = 'a, button, input, textarea, select, [tabindex], [role=button], [role=link], [contenteditable]'
  it('has nothing in a question that can be pressed or focused, nor any sign of it, where no reply is taken', async () => {
    await drawn(questions({ suggestion: 'Tuesday', why: 'It is free.' }, { asks: 'review', file: 'a.png', file_name: 'a.png', picture: 'a.png' }, { asks: 'comment', file: 'b.md', file_name: 'b.md' }))
    expect([made!.root.querySelector(CONTROLS), made!.root.querySelector('[data-slot=block-reply]')]).toEqual([null, null])
    expect([...made!.root.querySelector('ol')!.children].map((row) => row.localName)).toEqual(['li', 'li', 'li'])
  })

  it('has, where a reply is taken, each question that waits as one control, heard as a reply to it and by what is under it, whose press says its number and does nothing else', async () => {
    const said: number[] = []
    const items = questions({ number: 4, suggestion: 'Tuesday', why: 'It is free.' }, { number: 5, question: 'Is this map ready?' }, { number: 6, answered: true })
    await drawn(items, 'Lark', { takesReplies: true, quoted: [5], onReply: (number) => said.push(number) })
    const controls = [...made!.root.querySelectorAll<HTMLElement>(CONTROLS)]
    expect(controls.map((control) => [control.localName, control.getAttribute('aria-label'), runs(document.getElementById(control.getAttribute('aria-describedby')!)!).join(' ')])).toEqual([
      ['button', `Reply: ${isolated('Which night suits dinner with Nina?')}`, `To answer: ${isolated('Lark')} suggests: Tuesday . It is free.`],
      ['button', `Reply: ${isolated('Is this map ready?')}`, 'In your message'],
    ])
    for (const control of controls) control.click()
    expect(said).toEqual([4, 5])
    expect(made!.root.querySelectorAll('li').length).toBe(3)
  })

  it('has those that wait before those answered, each with how it stands in place of what is under it, and an answered one with no control', async () => {
    const [block] = await drawn(questions({ number: 4, answered: true, suggestion: 'Tuesday' }, { number: 5, suggestion: 'Tuesday' }, { number: 6, suggestion: 'Tuesday' }), 'Lark', { quoted: [6], takesReplies: true })
    const asked = 'Which night suits dinner with Nina?'
    expect(block).toEqual(['block-questions', asked, 'To answer:', `${isolated('Lark')} suggests:`, 'Tuesday', '.', asked, 'In your message', asked, `Answered · Waiting for ${isolated('Lark')}`])
    expect([...made!.root.querySelectorAll('li')].map((row) => [row.dataset.state, row.querySelectorAll('button').length])).toEqual([['asked', 1], ['quoted', 1], ['answered', 0]])
    expect((await drawn(questions({ answered: true }), ''))[0].at(-1)).toBe('Answered · Waiting for the agent')
  })

  it('is in part each question in short, with one line under it, of what is suggested or else of its file, and what the rest are: how many more, and how many answered', async () => {
    const by = `${isolated('Lark')} suggests:`
    const items = questions({ suggestion: 'Tuesday', why: 'It is free.', file: 'a.png', file_name: 'a.png', picture: 'a.png' }, { asks: 'review', why: 'It closes at five.', file: 'b.png', file_name: 'b.png', picture: 'b.png' }, { why: 'It is late.' }, {}, { answered: true }, { answered: true })
    const asked = 'Which night suits dinner with Nina?'
    const part = async (most: number) => (await drawn(items, 'Lark', { most }))[0].slice(1)
    expect(await part(3)).toEqual([asked, 'To answer:', by, 'Tuesday', asked, 'To review:', 'b.png', asked, 'To answer:', '1 more question · 2 answered'])
    expect(made!.root.querySelector('img')).toBeNull()
    expect([(await part(4)).at(-1), (await part(5)).at(-1), (await part(2)).at(-1)]).toEqual(['2 questions answered', '1 question answered', '2 more questions · 2 answered'])
    expect((await part(6)).at(-1)).toBe(`Answered · Waiting for ${isolated('Lark')}`)
  })

  it('leaves the focus on the question it was on as the one before it leaves', async () => {
    const read = (...numbers: number[]) => panelsOf({ panels: [{ id: 'one', title: 'One', shown: true, ...questions(...numbers.map((number) => ({ number, question: `Question ${number}?` }))) }] })![0].blocks[0]
    const block = ref(read(1, 2, 3))
    made = await mount(() => h(DashboardBlock, { block: block.value, now: NOW, agent: 'Lark', takesReplies: true }))
    const focused = () => document.activeElement!.getAttribute('aria-label')
    made.root.querySelectorAll('button')[1].focus()
    expect(focused()).toBe(`Reply: ${isolated('Question 2?')}`)
    block.value = read(2, 3)
    await nextTick()
    expect(focused()).toBe(`Reply: ${isolated('Question 2?')}`)
    // One that leaves takes the focus with it, and gives it to no other.
    block.value = read(3)
    await nextTick()
    expect(document.activeElement).toBe(document.body)
  })

  it('has a question’s picture beside its file’s name, or a file’s icon, which stands in the picture’s place too where it could not be loaded', async () => {
    await drawn(questions({ asks: 'review', file: 'trips/map.png', file_name: 'map.png', picture: 'trips/map.png', ...VERSION }, { asks: 'comment', file: 'list.md', file_name: 'list.md' }))
    const parts = (row: Element) => [...row.querySelector('[data-slot=block-file]')!.children].map((part) => (part as HTMLElement).dataset.slot ?? part.localName)
    const [first, second] = [...made!.root.querySelectorAll('li')]
    expect([parts(first), parts(second)]).toEqual([['picture', 'bdi'], ['svg', 'bdi']])
    const picture = first.querySelector('img')!
    expect([picture.getAttribute('src'), picture.getAttribute('alt'), picture.parentElement!.getAttribute('aria-hidden')]).toEqual([`/api/outputs/trips%2Fmap.png?version=${VERSIONED}`, '', 'true'])
    picture.dispatchEvent(new Event('error'))
    await nextTick()
    expect([first.querySelector('img'), parts(first)[0], Boolean(first.querySelector('[data-slot=picture-lost]'))]).toEqual([null, 'picture', true])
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

  it('fetches nothing again as it is redrawn with the same numbers quoted, in an array of their own each time, and draws one that is quoted since', async () => {
    const [block] = panelsOf({ panels: [{ id: 'one', title: 'One', shown: true, ...questions(...[4, 5].map((number) => ({ number, asks: 'review', question: `Question ${number}`, picture: `${number}.png` }))) }] })![0].blocks
    const [numbers, redraws] = [ref([4]), ref(0)]
    made = await mount(() => h('div', { 'data-redraws': redraws.value }, h(DashboardBlock, { block, now: NOW, agent: 'Lark', takesReplies: true, quoted: [...numbers.value] })))
    const rows = () => [...made!.root.querySelectorAll('li')]
    rows()[1].querySelector('img')!.dispatchEvent(new Event('error'))
    await nextTick()
    redraws.value += 1
    await nextTick()
    expect([made!.root.querySelector('[data-redraws="1"]') !== null, rows().map((row) => row.dataset.state), rows()[1].querySelector('img')]).toEqual([true, ['quoted', 'asked'], null])
    numbers.value = [4, 5]
    await nextTick()
    expect(rows().map((row) => row.dataset.state)).toEqual(['quoted', 'quoted'])
  })

  it('draws a file’s name as text too, where its row is a link', async () => {
    const mark = '<img src=x onerror=alert(1)>'
    await drawn({ blocks: [{ kind: 'list', items: [{ title: mark, note: mark, file: 'a.md', media_type: 'text/markdown', ...VERSION }] }] }, 'Lark', { opens: true })
    expect([made!.root.querySelector('img'), made!.root.querySelector('a')!.textContent!.split(mark).length]).toEqual([null, 3])
  })

  it('draws every string as text, and none as markup', async () => {
    const mark = '<img src=x onerror=alert(1)>'
    const said = (await drawn({ blocks: [{ kind: 'text', text: mark }, { kind: 'list', items: [{ title: mark, note: mark, detail: mark }] }, { kind: 'pairs', pairs: [{ name: mark, value: mark }] }, { kind: 'meter', label: mark, share: 0.5 }, { kind: 'status', tone: 'good', text: mark, note: mark }, { kind: 'questions', items: [{ number: 1, question: mark, suggestion: mark, why: mark }, { number: 2, question: mark, why: mark, file_name: mark }] }] })).flat()
    expect([made!.root.querySelector('img'), said.filter((words) => words === mark).length]).toEqual([null, 15])
  })
})

describe('an item that is a file, in a list of a tool that nobody has heard of', () => {
  const AT = here(23, 8, 10)
  const file = (path: string, type: string, more: Record<string, unknown> = {}) => ({ title: path.split('/').at(-1), time: AT, file: path, media_type: type, ...VERSION, ...more })
  const MAP = file('trips/map.png', 'image/png', { picture: 'trips/map.png' })
  const PLAN = file('trips/day-2.md', 'text/markdown')
  const FARES = file('fares.pdf', 'application/pdf', { bytes: 1_363_149 })
  const lost = (word: unknown, more: Record<string, unknown> = {}) => ({ title: 'boat.zip', time: AT, file: 'boat.zip', refused: word, ...more })
  const plain = (text: string | null | undefined) => text?.replace(/[\u2068\u2069]/g, '').replace(/\s+/g, ' ').trim() ?? null

  // A list of these files in a panel of a tool made up as the test runs, in a
  // place that opens what it holds unless `opens` is false.
  async function list(items: Record<string, unknown>[], { opens = true, most }: { opens?: boolean; most?: number } = {}) {
    const said: [string, string][] = []
    const id = `connection:${Math.random().toString(36).slice(2)}`
    await drawn({ id, title: id, tool: id, state: 'connected', blocks: [{ kind: 'list', items }] }, 'Lark', { opens, most, onView: ({ address }) => said.push(['view', address]), onRead: ({ address }) => said.push(['read', address]) })
    const rows = () => [...made!.root.querySelectorAll<HTMLElement>('li')]
    const link = (at: number) => rows()[at].querySelector('a')
    return {
      said,
      rows,
      link,
      // The words of a row, a line at a time, and the sentence under it.
      lines: (at: number) => [...rows()[at].querySelector('[data-slot=item-content]')!.children].map((line) => plain(line.textContent)),
      sentence: (at: number) => plain(rows()[at].querySelector('[role=alert]')?.textContent),
      // Whether the press was stopped, so that the link opens no tab; a link
      // that is left to itself is stopped here, since jsdom goes nowhere.
      async press(at: number, more: MouseEventInit = {}) {
        let wasStopped = null
        const listens = (event: Event) => {
          wasStopped = event.defaultPrevented
          event.preventDefault()
        }
        document.addEventListener('click', listens, { once: true })
        link(at)!.dispatchEvent(new Event('pointerdown', { bubbles: true }))
        link(at)!.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, detail: 1, ...more }))
        await settle()
        return wasStopped
      },
    }
  }
  beforeEach(() => void media(desktop))
  afterEach(() => vi.unstubAllGlobals())

  it('is a link to its bytes, with its kind and its size in place of its time, and its picture, or the icon of its kind', async () => {
    const { rows, link, lines } = await list([MAP, file('large.png', 'image/png'), PLAN, FARES])
    expect([0, 1, 2, 3].map(lines)).toEqual([['map.png', 'PNG image · 2 KB'], ['large.png', 'PNG image · 2 KB'], ['day-2.md', 'Markdown · 2 KB'], ['fares.pdf', 'PDF · 1.3 MB']])
    expect(link(0)!.getAttribute('href')).toBe(`/api/outputs/trips%2Fmap.png?version=${VERSIONED}`)
    expect(rows()[0].querySelector('img')!.getAttribute('src')).toBe(link(0)!.getAttribute('href'))
    const icons = rows().map((row) => row.querySelector('[data-slot=block-icon]')?.innerHTML ?? null)
    // One for a picture that is too large to be shown small, and one for every
    // other.
    expect([icons[0], icons[1] !== icons[2], icons[2] !== null && icons[2] === icons[3]]).toEqual([null, true, true])
  })

  it('has a note or a detail that it has besides on the line above that, and both of them there, each isolated from the other', async () => {
    const turned = 'שלום 12:30'
    const { lines, rows } = await list([{ ...PLAN, note: 'A note' }, { ...PLAN, detail: 'A detail' }, { ...PLAN, note: 'A note', detail: turned }, lost('gone', { note: 'A note' })])
    expect([0, 1, 2, 3].map(lines)).toEqual([['day-2.md', 'A note', 'Markdown · 2 KB'], ['day-2.md', 'A detail', 'Markdown · 2 KB'], ['day-2.md', `A note · ${turned}`, 'Markdown · 2 KB'], ['boat.zip', 'A note', 'No longer on the server']])
    expect(rows()[2].querySelector('[data-slot=item-text]')!.textContent!.trim()).toBe(`${isolated('A note')} · ${isolated(turned)}`)
  })

  it.each([
    ['unsupported_type', 'Only JPEG, PNG and WebP images, PDFs and UTF-8 text files can be opened here.'],
    ['too_large', 'Too large to open here. The limit is 20 MB, or 8 MB for an image.'],
    ['not_read', 'The server cannot read this file, so it cannot be opened here.'],
    ['gone', 'No longer on the server'],
    // Those that it has no sentence for, none of which is ever drawn.
    ...['not_a_file', 'constructor', 'please_call_this_number', '', 7].map((word) => [word, 'This file cannot be opened here.']),
  ])('that is refused as %j is no link and says why in place of its time, in grey, though its type, its size and its picture are told besides', async (word, says) => {
    for (const given of [lost(word), { ...MAP, refused: word }, { title: 'boat.zip', refused: word }]) {
      const { link, lines, rows } = await list([given])
      expect([link(0), lines(0).at(-1), lines(0).length, rows()[0].dataset.state, rows()[0].querySelector('img'), rows()[0].querySelector('[data-slot=block-icon] svg') !== null]).toEqual([null, says, 2, 'lost', null, true])
    }
  })

  it('that has neither what it opens by nor why it does not is there to be read, as any other item is', async () => {
    const { link, lines, rows } = await list([{ title: 'a list.md', time: AT }, { title: 'plan.md', time: AT, file: 'plan.md' }, { ...PLAN, media_type: 'Markdown' }])
    for (const at of [0, 1, 2]) expect([link(at), lines(at)[1], rows()[at].dataset.state, rows()[at].querySelector('[data-slot=block-icon]')]).toEqual([null, 'Today at 08:10', undefined, null])
  })

  it('is read as it was where its block opens nothing, as on a tile: with its time, no link and no icon, and nothing said of why it does not open', async () => {
    for (const most of [undefined, 3]) {
      const { rows, lines } = await list([MAP, { ...PLAN, note: 'A note', detail: 'A detail' }, lost('unsupported_type')], { opens: false, most })
      expect([made!.root.querySelector('a, [data-slot=block-icon], [data-state]'), rows()[0].querySelector('img') !== null, [0, 1, 2].map(lines)]).toEqual([null, true, [['map.png', 'Today at 08:10'], ['day-2.md', 'A note', 'Today at 08:10 · A detail'], ['boat.zip', 'Today at 08:10']]])
    }
  })

  it('says at a press, with the file, that a picture is to be viewed, and Markdown and text to be read; and a press with a key held, and one on a PDF where the device shares none, is the link’s own', async () => {
    const { said, press } = await list([MAP, PLAN, file('notes.txt', 'text/plain'), FARES])
    expect([await press(0), await press(1), await press(2)]).toEqual([true, true, true])
    const addresses = ['trips%2Fmap.png', 'trips%2Fday-2.md', 'notes.txt'].map((path) => `/api/outputs/${path}?version=${VERSIONED}`)
    expect(said.splice(0)).toEqual([['view', addresses[0]], ['read', addresses[1]], ['read', addresses[2]]])
    expect([await press(0, { metaKey: true }), await press(1, { button: 1 }), await press(3), said]).toEqual([false, false, false, []])
  })

  it('has the focus as it is pressed, since a tap gives it to nothing on a phone, and draws no ring for a press by a pointer', async () => {
    const { link, press } = await list([MAP, PLAN])
    for (const at of [1, 0]) {
      ;(document.activeElement as HTMLElement | null)?.blur()
      const focus = vi.spyOn(link(at)!, 'focus')
      await press(at)
      expect([document.activeElement === link(at), focus.mock.calls]).toEqual([true, [[{ preventScroll: true, focusVisible: false }]]])
    }
  })

  it('is shared where the device shares it, its bytes read as the finger comes down; and where they could not be read says so under its own row, until the next press on any', async () => {
    media((query) => query.includes('coarse'))
    const shared = vi.fn(async () => {})
    vi.stubGlobal('navigator', Object.assign(Object.create(navigator), { canShare: () => true, share: shared }))
    const answers = [new Response('', { status: 500 }), new Response('', { status: 500 }), new Response('%PDF-1.4')]
    const asked = vi.fn(async (_input: string) => answers.shift()!)
    vi.stubGlobal('fetch', asked)
    const { said, press, sentence, link } = await list([FARES, MAP, file('rooms.pdf', 'application/pdf', { title: 'roo…' })])
    for (const at of [1, 0]) link(at)!.dispatchEvent(new Event('pointerdown', { bubbles: true }))
    expect([asked.mock.calls.length, shared.mock.calls.length]).toEqual([1, 0])
    const seen = []
    for (const at of [0, 1, 2, 2]) seen.push([await press(at), sentence(0), sentence(1), sentence(2)])
    expect(seen).toEqual([[true, 'Could not open fares.pdf.', null, null], [true, null, null, null], [true, null, null, 'Could not open rooms.pdf.'], [true, null, null, null]])
    expect([asked.mock.calls.length, shared.mock.calls.length, said.map(([what]) => what)]).toEqual([3, 1, ['view']])
  })

  it('keeps the focus as a new file comes to the top of its list', async () => {
    const read = (...items: Record<string, unknown>[]) => panelsOf({ panels: [{ id: 'one', title: 'One', shown: true, blocks: [{ kind: 'list', items }] }] })![0].blocks[0]
    const block = ref(read(MAP, PLAN))
    made = await mount(() => h(DashboardBlock, { block: block.value, now: NOW, agent: 'Lark', opens: true }))
    const links = () => [...made!.root.querySelectorAll('a')]
    links()[1].focus()
    block.value = read(FARES, MAP, PLAN)
    await nextTick()
    expect([links().indexOf(document.activeElement as HTMLAnchorElement), document.activeElement!.getAttribute('href')]).toEqual([2, `/api/outputs/trips%2Fday-2.md?version=${VERSIONED}`])
    // Written again it is at another address, and is the same row.
    block.value = read(MAP, { ...PLAN, bytes: 2049 })
    await nextTick()
    expect([links()[1] === document.activeElement, links()[1].getAttribute('href')]).toEqual([true, `/api/outputs/trips%2Fday-2.md?version=${VERSIONED.replace('2048', '2049')}`])
  })
})

describe('a day in rows', () => {
  // Wednesday 23 December 2026, at noon.
  const thing = (number: number, title: string, more: Record<string, unknown> = {}) => ({ number, title, ...more })
  const TIDES = [thing(1, 'Moor', { time: here(23, 9), until: here(23, 10), done: true }), thing(2, 'High tide', { time: here(23, 11, 30), until: here(23, 12, 15) }), thing(3, 'Low tide', { time: here(23, 18) })]
  const HULL = { title: 'No time set', items: [thing(4, 'Paint the hull', { time: '2026-12-23' }), thing(5, 'Dry the sails', { time: '2026-12-22', until: '2026-12-26' })] }
  const day = (groups: unknown[], more: Record<string, unknown> = {}) => ({ blocks: [{ kind: 'schedule', day: '2026-12-23', total: 5, groups, ...more }] })
  // Its words as they are drawn, and as they are heard, less the marks that
  // isolate a tool's own.
  const rows = (heard = false) => [...made!.root.querySelectorAll('[data-slot=block-scheduled]')].map((row) => {
    const copy = row.cloneNode(true) as HTMLElement
    for (const each of copy.querySelectorAll(heard ? '[aria-hidden=true]' : '.sr-only')) each.remove()
    return runs(copy).join(' ').replace(/[\u2068\u2069]/g, '').replace(/\s+/g, ' ')
  })

  it('is whole under the name of its day, each thing by when it is and when that ends, what it is and how it stands, and heard in that order', async () => {
    await drawn(day([{ items: TIDES }, HULL]))
    expect([...made!.root.querySelectorAll('h3, h4')].map((title) => title.textContent!.trim())).toEqual(['Today, Wednesday 23 December', 'No time set'])
    expect(rows()).toEqual(['09:00 10:00 Moor', '11:30 12:15 High tide Now', '18:00 Low tide', 'Paint the hull', '22 Dec 26 Dec Dry the sails'])
    expect(rows(true)).toEqual(['09:00 to 10:00, Moor Done', '11:30 to 12:15, High tide Now', '18:00, Low tide', 'Paint the hull', '22 December to 26 December, Dry the sails'])
    expect(made!.root.querySelector('button, a')).toBeNull()
  })

  it('names its day over its first group also where that has a title of its own, by its date where it is none beside today', async () => {
    const titles = async (more: Record<string, unknown>) => {
      await drawn(day([HULL], more))
      return [...made!.root.querySelectorAll('h3, h4')].map((title) => title.textContent!.trim())
    }
    expect([await titles({}), await titles({ day: '2026-12-22' }), await titles({ day: '2026-12-24' }), await titles({ day: '2026-12-20' }), await titles({ day: '2027-01-02' })]).toEqual(['Today, Wednesday 23 December', 'Yesterday, Tuesday 22 December', 'Tomorrow, Thursday 24 December', 'Sunday 20 December', 'Saturday 2 January 2027'].map((name) => [name, 'No time set']))
  })

  it('has the day over the end of one with no hour that ends on another, or at an hour with no beginning', async () => {
    await drawn(day([{ title: 'No time set', items: [thing(1, 'Sail home', { time: '2026-12-23', until: '2026-12-26' }), thing(2, 'Pay the fee', { until: here(23, 17) })] }]))
    expect([rows(), rows(true)]).toEqual([['Today 26 Dec Sail home', 'Today 17:00 Pay the fee'], ['Today to 26 December, Sail home', 'Today to 17:00, Pay the fee']])
  })

  it('is in part as many as there are lines for, two to each row, or one where it is narrow, with what the rest are and that this was pressed', async () => {
    let pressed = 0
    const part = async (most: number, more: Record<string, unknown> = {}, given: Record<string, unknown> = {}) => {
      await drawn(day([{ items: TIDES }, HULL], given), 'Lark', { most, onMore: () => (pressed += 1), ...more })
      return [rows(), made!.root.querySelector('button')?.textContent!.trim() ?? null]
    }
    expect(await part(3)).toEqual([['09:00 Moor', '11:30 High tide Now', '18:00 Low tide', 'Today Paint the hull', '22 Dec Dry the sails'], null])
    expect(await part(2)).toEqual([['11:30 High tide Now', '18:00 Low tide', 'Today Paint the hull'], '1 more item · 1 done'])
    made!.root.querySelector('button')!.click()
    expect(pressed).toBe(1)
    expect(rows(true)).toEqual(['11:30 to 12:15, High tide Now', '18:00, Low tide', 'No time set, Paint the hull'])
    expect(await part(3, { narrow: true })).toEqual([['11:30 High tide Now', '18:00 Low tide'], '2 more items · 1 done'])
    expect(await part(1, { narrow: true })).toEqual([['11:30 High tide Now'], '3 more items · 1 done'])
    expect(await part(3, {}, { total: 60 })).toEqual([['09:00 Moor', '11:30 High tide Now', '18:00 Low tide', 'Today Paint the hull', '22 Dec Dry the sails'], '55 more items'])
    expect(await part(2, { asked: new Date(2026, 11, 23, 8) })).toEqual([['09:00 Moor', '11:30 High tide Now', '18:00 Low tide'], '2 more items'])
    expect([made!.root.querySelector('h3, h4'), await part(2, { old: true })]).toEqual([null, [['11:30 High tide', '18:00 Low tide', 'Today Paint the hull'], '1 more item · 1 done']])
  })

  it('draws every string of it as text', async () => {
    const mark = '<img src=x onerror=alert(1)>'
    for (const most of [undefined, 1]) {
      await drawn(day([{ title: mark, items: [thing(1, mark)] }], { total: 1 }), 'Lark', { most })
      expect([made!.root.querySelector('img'), made!.root.textContent!.includes(mark)]).toEqual([null, true])
    }
  })
})
