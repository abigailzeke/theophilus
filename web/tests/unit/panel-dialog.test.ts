// A panel opened (PanelDialog, with PanelSays and PanelShapes), as jsdom sees
// it, whose modal dialogs are a stand-in's (modal-dialogs.ts): what leads it,
// large, under its mark, and the line under that, by where it comes from; an
// old state, and old blocks under one that is not; why it could not be read
// and how old it is, each once and in its place, drawn and heard, and the
// control that asks for it again; its shapes while it is read for the first
// time; that it holds nothing; one that has gone; where the focus is once that control has gone;
// which of its questions takes a press, by what of it is in the open as it is
// scrolled and as it is read again; what it says, once each, as it closes,
// is asked for again, or has a question or a file pressed; the row of a file
// that it is brought back to; a day in rows, whole, and what is heard of it as it
// changes; and a panel of a service, with nothing in it and where it could not be
// read, before and after that was asked for again for nothing. That any tool at all is opened so is held by
// panel-unheard.ts, and how it looks, with what a browser alone does, by
// e2e/kit.mjs.

import { h, nextTick, ref, shallowRef } from 'vue'
import { afterEach, beforeEach, describe, expect, it, onTestFinished, vi } from 'vitest'
import PanelDialog from '../../src/components/PanelDialog.vue'
import type { Result } from '../../src/lib/api'
import { createDashboard, goneFrom, type HeldPanel } from '../../src/lib/dashboard'
import { isolated } from '../../src/lib/words'
import { drawnRuns, heldPanel } from './held-panel'
import { classes, mount, settle } from './kit-mount'
import { lineBoxes } from './line-boxes'
import { NOW, type Given } from './made-up-panels'
import { desktop, media } from './media'
import { modalDialogs } from './modal-dialogs'

const at = (day: number, hour: number, minute = 0) => new Date(2027, 3, day, hour, minute).toISOString()
const EARLIER = new Date(2027, 3, 15, 7, 56)

let made: Awaited<ReturnType<typeof mount>> | null = null
let dialogs: ReturnType<typeof modalDialogs>
beforeEach(() => {
  dialogs = modalDialogs()
})
afterEach(() => {
  made?.unmount()
  made = null
  dialogs.end()
})

type Panel = Parameters<typeof heldPanel>[0]
// A panel opened, whose dialog is taken off the page once it says that it has
// closed, as its caller does.
async function opened(given: Panel, more: { takesReplies?: boolean; quoted?: number[] } = {}) {
  made?.unmount()
  const panel = shallowRef<HeldPanel>(heldPanel(given))
  const isOpen = ref(true)
  const retries = ref(true)
  const said: string[] = []
  const it = ref<InstanceType<typeof PanelDialog> | null>(null)
  const close = () => {
    said.push('close')
    isOpen.value = false
  }
  made = await mount(() => (isOpen.value ? [h(PanelDialog, { ref: it, panel: panel.value, now: NOW, agent: 'Lark', retries: retries.value, ...more, onClose: close, onRetry: () => said.push('retry'), onReply: (number: number) => said.push(`reply ${number}`), onView: (file) => said.push(`view ${file.id}`), onRead: (file, scrolled) => said.push(`read ${file.id}, scrolled ${scrolled}`) })] : []))
  const { root } = made
  const part = (name: string) => root.querySelector<HTMLElement>(`[data-testid=${name}]`)
  const words = (name: string) => part(name) && drawnRuns(part(name)!).join(' ')
  return {
    root,
    part,
    words,
    said,
    it: () => it.value!,
    // What is said large and the line under it, or null; and each block by its
    // handle.
    says: () => part('panel-says') && drawnRuns(part('panel-says')!),
    blocks: () => [...root.querySelectorAll<HTMLElement>('[data-testid^=block-]')].map(({ dataset }) => dataset.testid),
    // The head's words, less the title; how old the blocks are, over them; and
    // whether it can be asked for again.
    told: () => [drawnRuns(part('panel-head')!).slice(1).join(' '), root.querySelector('[data-testid=panel-says] ~ div [data-testid=panel-age]')?.textContent ?? null, part('panel-refresh') !== null],
    async becomes(next: Panel) {
      panel.value = heldPanel(next)
      await nextTick()
    },
    // It goes, and is as whoever holds it gives it then.
    async goes() {
      panel.value = goneFrom(panel.value)
      retries.value = false
      await nextTick()
    },
  }
}

// How often a screen reader finds some words in it.
function timesHeard(root: HTMLElement, words: string): number {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT)
  let found = ''
  while (walker.nextNode()) if (!walker.currentNode.parentElement!.closest('[aria-hidden=true]')) found += `${walker.currentNode.nodeValue}\n`
  return found.split(words).length - 1
}

const line = (text: string): Given => ({ kind: 'text', text })
const LIST = { kind: 'list', items: [{ title: 'Call with Nina', time: at(15, 18, 30) }] }
const PAIRS = { kind: 'pairs', pairs: [{ name: 'Last update', value: 'Today' }] }
const WELL = { kind: 'status', tone: 'good', text: 'Up to date', note: 'Next update', time: at(16, 4) }
const trains = (state: string, more: Given = {}): Given => ({ title: 'Trains', tool: 'connection:trains', kind: 'connection', state, ...more })

describe('an opened panel’s title', () => {
  it('is isolated, so that one written the other way turns nothing beside it', async () => {
    const title = (await opened({ title: 'مكتبة' })).root.querySelector('h2')!
    expect([title.childElementCount, title.firstElementChild!.localName, title.firstElementChild!.textContent]).toEqual([1, 'bdi', 'مكتبة'])
  })
})

describe('what leads an opened panel', () => {
  it('is its tool’s state, large, over where that tool comes from and the panel’s one line', async () => {
    const said = async (given: Given) => {
      const { says, blocks } = await opened(given)
      return [says(), blocks()]
    }
    const tools = isolated('4 tools')
    expect(await said(trains('needs sign-in', { blocks: [line('4 tools')] }))).toEqual([['Needs sign-in', `Connection · ${tools}`], []])
    expect(await said(trains('connected', { blocks: [line('4 tools')] }))).toEqual([['Connected', `Connection · ${tools}`], []])
    const kinds = []
    for (const kind of ['module', 'account', 'connection', 'built-in', 'own', 'of a later version', null]) kinds.push((await said(trains('connected', { kind })))[0])
    expect(kinds).toEqual([['Connected', 'Installed service'], ['Connected', 'Account connector'], ['Connected', 'Connection'], ['Connected', 'Built-in tool'], ['Connected', 'Theophilus'], ['Connected'], ['Connected']])
    expect(await said(trains('disabled', { kind: 'of a later version', blocks: [line('4 tools')] }))).toEqual([['Turned off', tools], []])
    // A state of more than one line, whose lines are blocks under it.
    expect(await said(trains('failed', { blocks: [line('4 tools'), line('2 servers')] }))).toEqual([['Failed', 'Connection'], ['block-text', 'block-text']])
  })

  it('is under the panel’s mark, by where its tool comes from where it is about nothing but that', async () => {
    const markOf = async (given: Given) => (await opened(given)).part('panel-says')!.querySelector('[data-testid=panel-mark]')!.outerHTML
    const marks = []
    for (const kind of [null, 'module', 'account', 'connection', 'built-in', 'own']) marks.push(await markOf(trains('connected', { kind })))
    expect([new Set(marks).size, await markOf(trains('connected', { kind: 'of a later version' })) === marks[0]]).toEqual([6, true])
    // One that says what it is about has one mark, wherever its tool is from.
    expect(await markOf(trains('connected', { mark: 'mail', kind: 'account' }))).toBe(await markOf(trains('connected', { mark: 'mail', kind: 'connection' })))
  })

  it('is its first block, where that is a status, over what is said of a time and the time; a connected tool’s too, whose own state is no news', async () => {
    for (const given of [{}, { tool: 'connection:trains', kind: 'connection', state: 'connected' }]) {
      const { says, blocks } = await opened({ ...given, blocks: [WELL, PAIRS] })
      expect([says(), blocks()]).toEqual([['Up to date', `${isolated('Next update')} tomorrow at 04:00`], ['block-pairs']])
    }
    const under = async (more: Given) => (await opened({ blocks: [{ ...WELL, ...more }] })).says()
    expect([await under({ note: null }), await under({ time: null }), await under({ note: null, time: null })]).toEqual([['Up to date', 'Tomorrow at 04:00'], ['Up to date', isolated('Next update')], ['Up to date']])
  })

  it('is one line of text that is all it holds, with nothing under it, and nothing where it holds anything else', async () => {
    const one = await opened({ blocks: [line('No files yet.')] })
    expect([one.says(), one.blocks()]).toEqual([['No files yet.'], []])
    const more = []
    for (const blocks of [[line('One.'), line('Two.')], [LIST], [PAIRS, WELL], [{ kind: 'questions', items: [{ number: 1, question: 'Which night?', answered: true }] }]]) {
      const { says, blocks: drawn } = await opened({ blocks })
      more.push([says(), drawn().length])
    }
    expect(more).toEqual([[null, 2], [null, 1], [null, 2], [null, 1]])
  })

  it('is on its glance’s ground, and in grey once it is old: a status that could not be read again, or a tool’s state where nothing answered', async () => {
    const look = async (given: Panel) => {
      const { ground, old } = (await opened(given)).part('panel-says')!.dataset
      return [ground, old === '']
    }
    const kept = { failure: 'failed', at: EARLIER }
    expect([await look({ blocks: [WELL] }), await look({ blocks: [WELL], ...kept })]).toEqual([['well', false], ['plain', true]])
    expect([await look(trains('needs sign-in')), await look({ ...trains('needs sign-in'), ...kept }), await look({ ...trains('needs sign-in'), ...kept, unanswered: true })]).toEqual([['wanting', false], ['wanting', false], ['wanting', true]])
  })
})

describe('an opened panel that could not be read', () => {
  const kept = { failure: 'memory_unavailable', at: EARLIER }

  it('says why at its head, whole and once, and then how old it is, over a control that asks for it again; and how old one is that the server gave of another time, alone', async () => {
    const { told, root } = await opened({ title: 'Notes', blocks: [LIST], ...kept })
    expect(told()).toEqual(['The memory is unavailable. As of today at 07:56', null, true])
    expect(root.textContent!.split('The memory is unavailable.').length).toBe(2)
    expect((await opened({ blocks: [WELL], ...kept })).told()).toEqual(['The memory is unavailable. As of today at 07:56', null, true])
    expect((await opened({ blocks: [LIST], as_of: at(15, 6, 10) })).told()).toEqual(['As of today at 06:10', null, false])
    expect((await opened({ blocks: [LIST] })).told()).toEqual(['', null, false])
  })

  it('has how old it is over its blocks and not at its head where its tool’s state leads, those old and the state not, and nowhere where no block is left', async () => {
    // Of the one it is known that it could not be read; and why the other could
    // not be is its state.
    for (const [state, isReady] of [['not seen', true], ['needs sign-in', false]] as const) {
      const { told, root, part } = await opened({ ...trains(state, { blocks: [WELL, PAIRS] }), failure: 'failed', at: EARLIER })
      expect(told()).toEqual([isReady ? 'Could not refresh.' : '', 'As of today at 07:56', isReady])
      // The state is as large as one of now, and the status under it is grey.
      expect([part('panel-says')!.dataset.old, root.querySelector<HTMLElement>('[data-testid=block-status] [data-slot=badge]')!.dataset.variant]).toEqual([undefined, 'quiet'])
    }
    expect((await opened({ ...trains('not seen', { blocks: [line('4 tools')] }), failure: 'failed', at: EARLIER })).told()).toEqual(['Could not refresh.', null, true])
    expect((await opened(trains('connected', { blocks: [line('4 tools')], as_of: at(15, 6, 10) }))).told()).toEqual(['', null, false])
  })

  it('has no reason and no control where how its tool stands is why', async () => {
    for (const state of ['needs sign-in', 'failed', 'pending', 'disabled']) {
      const { told, says } = await opened({ ...trains(state), failure: 'failed', at: null })
      expect([told(), says()!.length]).toEqual([['', null, false], 2])
    }
  })

  it('and never was says so by its reason alone, and under its tool’s state by nothing more; and one that was, and held nothing, does not say that it holds nothing now', async () => {
    for (const at of [null, EARLIER]) {
      const { told, says, blocks, part } = await opened({ failure: 'memory_unavailable', at })
      expect([told(), says(), blocks(), part('panel-nothing'), part('panel-shapes')]).toEqual([['The memory is unavailable.', null, true], null, [], null, null])
    }
    const { told, says } = await opened({ ...trains('connected'), failure: 'failed', at: null })
    expect([told(), says()]).toEqual([['Could not load.', null, true], ['Connected', 'Connection']])
  })
})

describe('an opened panel that is being read', () => {
  it('for the first time has the shapes of what it will hold in place of that, as many rows as its definition asks for or three, and says that it is loading', async () => {
    const shapes = async (given: Panel) => {
      const { part, says, words } = await opened({ title: 'Notes', at: null, ...given })
      const shape = part('panel-shapes')!
      expect([says(), words('panel-head'), words('panel-shapes'), shape.getAttribute('aria-hidden'), part('panel-status')!.textContent]).toEqual([null, 'Notes', '', 'true', `${isolated('Notes')} is loading`])
      return [shape.dataset.awaits, shape.childElementCount]
    }
    expect([await shapes({ lead: 'time' }), await shapes({ lead: 'who', rows: 5 }), await shapes({ rows: 2 }), await shapes({ lead: 'picture' }), await shapes({}), await shapes({ tool: 'a', state: 'connected', lead: 'time' })]).toEqual([['rows', 3], ['rows', 5], ['rows', 2], ['pictures', 3], ['reading', 2], ['rows', 3]])
  })

  it('again, never having been loaded, has them too, its head as it was until the answer', async () => {
    const never = { title: 'Notes', lead: 'time', failure: 'memory_unavailable', at: null }
    const { told, part, becomes } = await opened(never)
    const before = told()
    await becomes({ ...never, refreshing: true })
    expect([told(), part('panel-shapes')!.dataset.awaits]).toEqual([before, 'rows'])
    await becomes({ ...never, failure: null, at: NOW, blocks: [LIST] })
    expect([told(), part('panel-shapes')]).toEqual([['', null, false], null])
  })

  it('keeps what it showed, and its control, which is held and asks for nothing, until the answer says how it went', async () => {
    const kept = { title: 'Notes', failure: 'memory_unavailable', at: EARLIER, blocks: [LIST] }
    const { part, blocks, said, becomes } = await opened(kept)
    const control = part('panel-refresh')!
    const look = () => [control.getAttribute('aria-disabled'), control.querySelector('[data-slot=spinner]') !== null, part('panel-status')!.textContent, blocks().length]
    expect([control.getAttribute('aria-label'), ...look()]).toEqual([`Refresh ${isolated('Notes')}`, null, false, '', 1])
    control.click()
    await becomes({ ...kept, refreshing: true })
    expect(look()).toEqual(['true', true, 'Refreshing…', 1])
    control.click()
    await becomes(kept)
    expect([look(), said]).toEqual([[null, false, 'The memory is unavailable.', 1], ['retry']])
  })

  it('is heard to say why once, by whichever of its head and its answer says it, with how old it is after that', async () => {
    const WHY = 'The memory is unavailable.'
    const kept = { title: 'Notes', failure: 'memory_unavailable', at: EARLIER, blocks: [LIST] }
    const { root, part, told, becomes } = await opened(kept)
    const heard = [timesHeard(root, WHY)]
    for (const refreshing of [true, false, true, false]) {
      await becomes({ ...kept, refreshing })
      heard.push(timesHeard(root, WHY))
      expect(told()[0]).toBe(`${WHY} As of today at 07:56`)
    }
    expect([heard, timesHeard(root, 'As of today at 07:56'), part('panel-status')!.closest('[data-testid=panel-head]') !== null]).toEqual([[1, 1, 1, 1, 1], 1, true])
    // Refused again with nobody asking, and for another cause.
    await becomes({ ...kept, failure: 'queue_unread' })
    expect([timesHeard(root, WHY), timesHeard(root, 'The work queue cannot be read.')]).toEqual([0, 1])
  })

  it('for the first time is heard to say why where that fails, once', async () => {
    const { root, part, becomes } = await opened({ title: 'Notes', at: null })
    expect(part('panel-status')!.textContent).toBe(`${isolated('Notes')} is loading`)
    await becomes({ title: 'Notes', at: null, failure: 'memory_unavailable' })
    expect([part('panel-status')!.textContent, timesHeard(root, 'The memory is unavailable.')]).toEqual(['The memory is unavailable.', 1])
  })
})

describe('an opened panel that holds nothing', () => {
  it('says so', async () => {
    const { words, says, blocks } = await opened({})
    expect([words('panel-nothing'), says(), blocks()]).toEqual(['Nothing to show.', null, []])
  })
})

describe('an opened panel that has gone', () => {
  const GONE = `${isolated('Notes')} is no longer on the dashboard.`

  it('says so at its head by its own title, once, with how old what it showed last is, and has no control, nor room for one, whatever the panel was: of the server’s own, of a tool in any state, read or not', async () => {
    const line = { kind: 'text', text: 'A line' }
    const states = ['connected', 'needs sign-in', 'failed', 'pending', 'disabled', 'not seen'].map((state) => ({ tool: 'connection:notes', kind: 'connection', state, blocks: [LIST] }))
    for (const given of [{ blocks: [LIST] }, { blocks: [line] }, { blocks: [], failure: 'memory_unavailable' }, { blocks: [LIST], failure: 'conversation_unavailable', reason: 'key_missing' }, ...states]) {
      const { root, part, told, goes } = await opened({ title: 'Notes', at: EARLIER, ...given })
      await goes()
      const [head, over, hasControl] = told()
      // Under a state that comes first, how old they are stands over the blocks.
      const isOver = 'state' in given && given.state !== 'connected'
      expect([given, head, over, hasControl, timesHeard(root, GONE)]).toEqual([given, `${GONE}${isOver || !given.blocks.length ? '' : ' As of today at 07:56'}`, isOver ? 'As of today at 07:56' : null, false, 1])
      expect(classes(part('panel-head')).filter((each) => each.includes('--beside'))).toEqual(['md:pr-(--beside)'])
    }
  })

  it('keeps what it held, a state of its tool as one of before, and is asked for again no more, its spinner gone', async () => {
    const { part, says, blocks, goes, root } = await opened({ title: 'Notes', tool: 'connection:notes', kind: 'connection', state: 'connected', at: EARLIER, refreshing: true, failure: 'failed', blocks: [LIST, PAIRS] })
    const before = blocks()
    await goes()
    expect([before, blocks(), says(), root.querySelector('[data-slot=spinner]'), part('panel-status')!.textContent]).toEqual([['block-list', 'block-pairs'], ['block-list', 'block-pairs'], null, null, GONE])
  })

  it('has the focus on its title where the control that asks for it again had it', async () => {
    const { root, part, goes } = await opened({ title: 'Notes', at: EARLIER, failure: 'failed', blocks: [LIST] })
    part('panel-refresh')!.focus()
    await goes()
    expect(document.activeElement).toBe(root.querySelector('h2'))
    const other = await opened({ title: 'Notes', at: EARLIER, failure: 'failed', blocks: [LIST] })
    other.part('panel-close')!.focus()
    await other.goes()
    expect(document.activeElement).toBe(other.part('panel-close'))
  })
})

describe('the focus in an opened panel', () => {
  const kept = { failure: 'failed', at: EARLIER, blocks: [LIST] }

  it('is on its title once the control it was on has gone with the answer, by way of nothing else and scrolling nothing, and stays where it was anywhere else', async () => {
    const { root, part, becomes } = await opened(kept)
    const title = root.querySelector('h2')!
    const been: (EventTarget | null)[] = []
    part('panel-refresh')!.focus()
    root.addEventListener('focusout', (event) => been.push(event.relatedTarget))
    const scrolls: unknown[] = []
    title.focus = (options) => {
      scrolls.push(options)
      HTMLElement.prototype.focus.call(title, options)
    }
    await becomes({ ...kept, refreshing: true })
    expect(document.activeElement).toBe(part('panel-refresh'))
    await becomes({ blocks: [LIST] })
    expect([document.activeElement === title, been, scrolls]).toEqual([true, [title], [{ preventScroll: true }]])
    const other = await opened(kept)
    other.part('panel-close')!.focus()
    await other.becomes({ blocks: [LIST] })
    expect(document.activeElement).toBe(other.part('panel-close'))
  })

  it('comes to one cross, last, after the control that asks again and the questions', async () => {
    const { root } = await opened({ ...kept, blocks: [{ kind: 'questions', items: [{ number: 4, question: 'Which night?' }, { number: 5, question: 'Where to?' }] }] }, { takesReplies: true })
    const controls = [...root.querySelectorAll('button, a, input, [tabindex="0"]')].map((control) => control.getAttribute('aria-label'))
    expect(controls).toEqual([`Refresh ${isolated('One')}`, `Reply: ${isolated('Which night?')}`, `Reply: ${isolated('Where to?')}`, 'Close'])
  })
})

describe('a question on an opened panel that is scrolled', () => {
  const ten = (...numbers: number[]) => ({ blocks: [{ kind: 'questions', items: numbers.map((number) => ({ number, question: `Question ${number}` })) }] })

  it('takes a press where its words are between the rows at its edges, or its own edge where nothing has passed under one; and one that takes another’s place takes what stands there', async () => {
    // The panel's body, 600 high, of 1000; its rows, 66 and 80 high; and the
    // questions, by how far from its start each stands, whatever its number.
    const PLACES = [40, 545, 970]
    const { root, part, becomes } = await opened(ten(4, 5, 6), { takesReplies: true })
    const body = part('panel-body')!
    Object.defineProperties(body, { scrollHeight: { value: 1000 }, clientHeight: { value: 600 } })
    const box = (top: number, bottom: number) => () => new DOMRect(0, top, 100, bottom - top)
    body.getBoundingClientRect = box(0, 600)
    part('panel-head-fade')!.parentElement!.getBoundingClientRect = box(0, 66)
    part('panel-foot-fade')!.parentElement!.getBoundingClientRect = box(520, 600)
    const questions = () => [...root.querySelectorAll<HTMLElement>('ol button')]
    const named = (control: HTMLElement) => control.nextElementSibling!.textContent!
    const boxes = lineBoxes((words) => {
      const at = questions().map(named).indexOf(words)
      return at < 0 ? undefined : [PLACES[at] - body.scrollTop, 20]
    })
    const taking = () => questions().flatMap((control) => (classes(control).includes('pointer-events-none') ? [] : [named(control)]))
    const found: Record<number, string[]> = {}
    for (const top of [0, 60, 390, 400]) {
      body.scrollTop = top
      body.dispatchEvent(new Event('scroll'))
      await nextTick()
      found[top] = taking()
    }
    expect(found).toEqual({ 0: ['Question 4'], 60: ['Question 5'], 390: ['Question 5'], 400: ['Question 5', 'Question 6'] })
    await becomes(ten(14, 15, 16))
    expect(taking()).toEqual(['Question 15', 'Question 16'])
    boxes.end()
  })
})

describe('what an opened panel says', () => {
  const asking = { blocks: [{ kind: 'questions', items: [{ number: 4, question: 'Which night?' }, { number: 5, question: 'Where to?' }] }] }

  it('is that a question was pressed, by its number, once, quoted already or not, and it stays open; and without replies a question is there to be read', async () => {
    const { root, said, part } = await opened(asking, { takesReplies: true, quoted: [5] })
    for (const question of root.querySelectorAll<HTMLElement>('ol button')) question.click()
    expect([said, part('panel-dialog') !== null]).toEqual([['reply 4', 'reply 5'], true])
    expect([...root.querySelectorAll<HTMLElement>('[data-slot=block-question]')].map(({ dataset }) => dataset.state)).toEqual(['asked', 'quoted'])
    expect((await opened(asking)).root.querySelectorAll('ol button').length).toBe(0)
  })

  const FILE = { bytes: 2048, changed: '2027-04-15T00:10:00.123456789+00:00', time: at(15, 8, 10) }
  const files = (...paths: [path: string, type: string][]) => ({ blocks: [line('A line over them.'), { kind: 'list', items: paths.map(([path, type]) => ({ title: path, file: path, media_type: type, ...FILE })) }] })
  const MAP: [string, string] = ['trips/map.png', 'image/png']
  const PLAN: [string, string] = ['trips/day-2.md', 'text/markdown']

  it('is that a file was pressed, a picture to be viewed, and Markdown and text to be read with how far it was scrolled, and nothing of a PDF, whose link is its own; and it stays open', async () => {
    media(desktop)
    const { root, said, part } = await opened(files(MAP, PLAN, ['notes.txt', 'text/plain'], ['fares.pdf', 'application/pdf']))
    part('panel-body')!.scrollTop = 140
    const links = [...root.querySelectorAll('a')]
    links[3].addEventListener('click', (event) => event.preventDefault())
    for (const link of links) link.click()
    await settle()
    expect([said, part('panel-dialog') !== null]).toEqual([['view trips/map.png', 'read trips/day-2.md, scrolled 140', 'read notes.txt, scrolled 140'], true])
  })

  it('is brought back to the row of a file as it was scrolled, with the focus on it and it in the open, by the file’s path; and to its title where that file is there no more, or opens no more', async () => {
    const scrollIntoView = vi.fn()
    Object.assign(Element.prototype, { scrollIntoView })
    const { root, part, it, becomes } = await opened(files(MAP, PLAN))
    const back = () => {
      scrollIntoView.mockClear()
      root.querySelector<HTMLElement>('h2')!.focus()
      it().backToRow({ file: PLAN[0], scrolled: 140 })
      return [part('panel-body')!.scrollTop, document.activeElement === root.querySelector('h2') ? 'title' : document.activeElement!.querySelector('bdi')?.textContent, scrollIntoView.mock.calls, scrollIntoView.mock.contexts[0] === document.activeElement]
    }
    expect(back()).toEqual([140, 'trips/day-2.md', [[{ block: 'nearest' }]], true])
    // One that came above it, and that file written again, are nothing to it.
    await becomes({ blocks: [{ kind: 'list', items: [{ title: 'new.md', file: 'new.md', media_type: 'text/markdown', ...FILE }, { title: PLAN[0], file: PLAN[0], media_type: PLAN[1], ...FILE, bytes: 1 }] }] })
    expect(back()[1]).toBe('trips/day-2.md')
    await becomes({ blocks: [{ kind: 'list', items: [{ title: PLAN[0], file: PLAN[0], refused: 'not_read' }] }] })
    expect(back()).toEqual([140, 'title', [], false])
    await becomes(files(MAP))
    expect(back()).toEqual([140, 'title', [], false])
  })

  it('is brought back to that row where it stands, as what was over it closes, by the same rule; and neither way is it scrolled by the focus, which a browser brings into its middle unless it is told not to', async () => {
    Object.assign(Element.prototype, { scrollIntoView: vi.fn() })
    const { root, part, it, becomes } = await opened(files(MAP, PLAN))
    const { focus } = HTMLElement.prototype
    vi.spyOn(HTMLElement.prototype, 'focus').mockImplementation(function (this: HTMLElement, options) {
      focus.call(this, options)
      if (!options?.preventScroll) part('panel-body')!.scrollTop = 900
    })
    const ways = () => [() => it().toRow(PLAN[0]), () => it().backToRow({ file: PLAN[0], scrolled: 140 })].map((back) => {
      part('panel-body')!.scrollTop = 60
      ;(document.activeElement as HTMLElement).blur()
      back()
      return [part('panel-body')!.scrollTop, document.activeElement === root.querySelector('h2') ? 'title' : document.activeElement!.querySelector('bdi')?.textContent]
    })
    const seen = [ways()]
    await becomes(files(MAP))
    seen.push(ways())
    vi.restoreAllMocks()
    expect(seen).toEqual([[[60, PLAN[0]], [140, PLAN[0]]], [[60, 'title'], [140, 'title']]])
  })

  it('is that it has closed, once, by its cross, by the browser and by the page round it alike', async () => {
    const ways: Record<string, (dialog: HTMLDialogElement) => unknown> = {
      cross: (dialog) => dialog.querySelector<HTMLElement>('[data-testid=panel-close]')!.click(),
      browser: (dialog) => dialog.close(),
      page: async (dialog) => {
        dialog.getBoundingClientRect = () => new DOMRect(50, 50, 100, 100)
        const event = new MouseEvent('pointerdown', { bubbles: true, clientX: 10, clientY: 10 })
        Object.defineProperty(event, 'timeStamp', { value: performance.now() + 1000 })
        dialog.dispatchEvent(event)
        dialog.dispatchEvent(new MouseEvent('click', { bubbles: true, clientX: 10, clientY: 10 }))
      },
    }
    for (const [way, closes] of Object.entries(ways)) {
      const { root, said, part } = await opened(asking)
      const before = dialogs.closed
      await closes(root.querySelector('dialog')!)
      await settle()
      expect([way, said, part('panel-dialog'), dialogs.closed - before]).toEqual([way, ['close'], null, 1])
    }
  })
})

// A day of a tool nobody has heard of, on Thursday 15 April at 08:16.
const thing = (number: number, title: string, more: Given = {}): Given => ({ number, title, ...more })
const HIGH = thing(1, 'High tide', { time: at(15, 8), until: at(15, 8, 45) })
const LOW = thing(2, 'Low tide', { time: at(15, 9, 30) })
const HULL = thing(4, 'Paint the hull')
const day = (items: Given[], untimed: Given[] = [], more: Given = {}): Given => ({ blocks: [{ kind: 'schedule', day: '2027-04-15', total: items.length + untimed.length, groups: [...(items.length ? [{ items }] : []), ...(untimed.length ? [{ title: 'No time set', items: untimed }] : [])], ...more }] })
const none = { service: 'Almanac', empty: ['No tides today.', 'Tell Lark where you sail.'] }

describe('a day in rows, opened', () => {
  const rowsIn = (root: HTMLElement) => [...root.querySelectorAll<HTMLElement>('[data-slot=block-scheduled]')].map((row) => [drawnRuns(row).join(' '), row.dataset.stands ?? null])

  it('is whole, under the name of its day, with what is under way by this device’s clock, and how many more there are than it is given', async () => {
    const { root, says } = await opened(day([thing(9, 'Moor', { time: at(15, 7), until: at(15, 7, 30), done: true }), HIGH, LOW], [HULL], { total: 7 }))
    expect([...root.querySelectorAll('h3, h4')].map((title) => [title.localName, title.textContent!.trim()])).toEqual([['h3', 'Today, Thursday 15 April'], ['h4', 'No time set']])
    expect(rowsIn(root)).toEqual([['07:00 07:30 Moor', 'done'], ['08:00 08:45 High tide Now', 'now'], ['09:30 Low tide', null], ['Paint the hull', null]])
    expect([root.querySelector('[data-slot=block-rest]')!.textContent!.trim(), root.querySelector('[data-slot=block-more]'), says()]).toEqual(['3 more items are not shown.', null, null])
    expect((await opened(day([HIGH], [], { total: 2 }))).root.querySelector('[data-slot=block-rest]')!.textContent!.trim()).toBe('1 more item is not shown.')
    expect((await opened(day([HIGH]))).root.querySelector('[data-slot=block-rest]')).toBeNull()
  })

  it('is, once it could not be read again, as it was, with how old it is and with nothing under way; and once it has ended under its own date', async () => {
    const old = { ...none, failure: 'service_unavailable', reason: 'no_answer', at: EARLIER }
    const { root, told } = await opened({ ...day([HIGH, LOW]), ...old })
    expect([told()[0], rowsIn(root)]).toEqual([`${isolated('Almanac')} is not responding. As of today at 07:56`, [['08:00 08:45 High tide', null], ['09:30 Low tide', null]]])
    const past = await opened({ ...day([thing(1, 'High tide', { time: at(14, 17) })], [], { day: '2027-04-14' }), ...old, at: new Date(2027, 3, 14, 22, 5) })
    expect([past.told()[0], past.root.querySelector('h3')!.textContent!.trim(), rowsIn(past.root)]).toEqual([`${isolated('Almanac')} is not responding. As of yesterday at 22:05`, 'Yesterday, Wednesday 14 April', [['17:00 High tide', null]]])
  })
})

describe('what is heard of a day while it is open', () => {
  // What its one status line says as each is read, one after another.
  async function heard(...readings: Panel[]) {
    const { root, part, becomes } = await opened(readings[0]!)
    const said = []
    for (const next of readings.slice(1)) {
      await becomes(next)
      expect(root.querySelectorAll('[role=status]').length).toBe(1)
      said.push(part('panel-status')!.textContent!.replace(/[\u2068\u2069]/g, ''))
    }
    return said
  }
  const LATER = { ...HIGH, time: at(15, 9, 15), until: at(15, 10) }

  it('is one thing by its name, with when it is where that is news: added, changed, done and removed', async () => {
    expect(await heard(day([LOW]), day([HIGH, LOW]), day([LOW, LATER]), day([LOW, { ...LATER, done: true }]), day([LOW]))).toEqual(['Added: High tide, 08:00.', 'Changed: High tide, 09:15.', 'Done: High tide.', 'Removed: High tide.'])
    expect(await heard(day([LOW]), day([LOW], [HULL]), day([LOW, { ...HULL, time: at(14, 9), until: at(17, 9) }]), day([LOW, thing(4, 'Is it dry?', { time: at(15, 9) })]), day([LOW]))).toEqual(['Added: Paint the hull, No time set.', 'Changed: Paint the hull, 14 April.', 'Changed: Is it dry? 09:00.', 'Removed: Is it dry?'])
  })

  it('is, of several at once, how many', async () => {
    expect(await heard(day([HIGH]), day([LATER, LOW]), day([], [HULL]))).toEqual(['2 items changed.', '3 items changed.'])
  })

  it('is, of the first thing of an empty day, that it was added, and of the last to go that it was removed', async () => {
    expect(await heard({ ...none }, { ...none, ...day([HIGH]) }, { ...none })).toEqual(['Added: High tide, 08:00.', 'Removed: High tide.'])
  })

  it('is nothing of a day that says the same, that is read for the first time, that could not be read, or whose dashboard only changed about it; and what was said is said once', async () => {
    const same = day([HIGH])
    expect(await heard({ ...same, at: null, blocks: [] }, same, day([HIGH]), { ...same, failure: 'failed' }, same)).toEqual(['', '', '', ''])
    const { part, becomes } = await opened(day([LOW]))
    await becomes(day([HIGH, LOW]))
    const [line] = [part('panel-status')!.firstChild!]
    const changed = vi.fn()
    new MutationObserver(changed).observe(line.parentElement!, { characterData: true, childList: true, subtree: true })
    // It stays, and is not said again, as nothing more is changed.
    await becomes(day([HIGH, LOW]))
    await becomes(day([HIGH, LOW]))
    expect([part('panel-status')!.textContent, changed.mock.calls]).toEqual([`Added: ${isolated('High tide')}, 08:00.`, []])
  })

  it('is nothing of a new day, with a day in both, or in one alone', async () => {
    const [before, after] = [{ ...none, at: new Date(2027, 3, 14, 22) }, { ...none, at: new Date(2027, 3, 15, 0, 1) }]
    const yesterday = day([HIGH], [], { day: '2027-04-14' })
    expect(await heard({ ...before, ...yesterday }, { ...after, ...day([LOW]) })).toEqual([''])
    expect(await heard({ ...before, ...yesterday }, after)).toEqual([''])
    // The new day was asked for at midnight for nothing, and is read a while after.
    expect(await heard({ ...before }, { ...before, asked: new Date(2027, 3, 15, 0), failure: 'failed' }, { ...after, ...day([LOW]) })).toEqual(['', ''])
  })

  it('leaves the line to that it is being asked for again, and to why that failed', async () => {
    const kept = { ...none, ...day([LOW]) }
    expect(await heard(kept, { ...kept, ...day([HIGH, LOW]) }, { ...kept, ...day([HIGH, LOW]), refreshing: true }, { ...kept, ...day([HIGH, LOW]), failure: 'service_unavailable', reason: 'no_answer' })).toEqual(['Added: High tide, 08:00.', 'Refreshing…', 'Almanac is not responding.'])
  })

  // What its status line comes to say as the App's own dashboard is read again,
  // which keeps the very blocks that it had where a read fails: at each reading
  // every line in turn, those of a read that its own control asked for among them. One
  // that is asked for twice at once is read twice, one after the other.
  async function saidOver(first: Given, ...readings: [given: Given, ...isRetried: boolean[]][]) {
    made?.unmount()
    let answer: (given: Given) => Promise<void>
    const read = () => new Promise<Result<unknown>>((resolve) => {
      answer = (given) => {
        resolve({ ok: true, data: { panels: [{ id: 'one', title: 'One', tool: null, state: null, shown: true, failure: null, blocks: [], ...none, ...given }] } })
        return settle()
      }
    })
    const { state, open, refresh } = createDashboard(read, read, read, () => () => {}, () => NOW)
    onTestFinished(open())
    await answer!(first)
    made = await mount(() => h(PanelDialog, { panel: state.panels[0]!, now: NOW }))
    const line = made.root.querySelector('[data-testid=panel-status]')!
    const said: string[] = []
    new MutationObserver(() => said.push(line.textContent!.replace(/[\u2068\u2069]/g, '').trim())).observe(line, { characterData: true, childList: true, subtree: true })
    const seen = []
    for (const [given, ...isRetried] of readings) {
      const asks = isRetried.length ? isRetried : [false]
      for (const isRetry of asks) refresh(isRetry ? 'one' : undefined)
      await settle()
      for (let read = 0; read < asks.length; read += 1) await answer!(given)
      seen.push(said.splice(0).filter(Boolean))
    }
    return seen
  }
  const without = (reason: string): Given => ({ failure: 'service_unavailable', reason })

  it('is what changed once, and never again after why it could not be read was said', async () => {
    const both = day([HIGH, LOW])
    expect(await saidOver(day([LOW]), [both], [without('no_answer'), true], [without('key_refused')], [without('no_answer'), true], [without('not_understood')], [both], [day([HIGH])])).toEqual([['Added: High tide, 08:00.'], ['Refreshing…', 'Almanac is not responding.'], [], ['Refreshing…', 'Almanac is not responding.'], [], [], ['Removed: Low tide.']])
  })

  it('is what changed in the first of two readings that overlap, a notice’s and one that its own control asked for, whichever was first', async () => {
    const both = day([HIGH, LOW])
    expect(await saidOver(day([LOW]), [both, true, false], [day([LOW]), false, true])).toEqual([['Refreshing…', 'Added: High tide, 08:00.'], ['Refreshing…', 'Removed: High tide.']])
  })

  it('is each of several changes in a row that have the same words', async () => {
    const until = (minute: number) => day([{ ...HIGH, until: at(15, 9, minute) }])
    expect(await saidOver(day([HIGH]), [until(10)], [until(20)], [until(30)], [until(30)], [until(40)])).toEqual([['Changed: High tide, 08:00.'], ['Changed: High tide, 08:00.'], ['Changed: High tide, 08:00.'], [], ['Changed: High tide, 08:00.']])
    expect(await saidOver(day([HIGH]), [day([LATER, LOW])], [day([HIGH])], [day([LATER, LOW])])).toEqual([['2 items changed.'], ['2 items changed.'], ['2 items changed.']])
  })
})

describe('an opened panel of a service', () => {
  const ICON = 'data:image/svg+xml;base64,PHN2Zy8+'

  it('says while it holds nothing its own two lines, large, under its icon', async () => {
    const { says, part, blocks } = await opened({ ...none, icon: ICON })
    expect([says(), part('panel-nothing'), blocks(), part('panel-says')!.querySelector<HTMLElement>('[data-testid=panel-mark]')!.dataset.mark]).toEqual([none.empty, null, [], 'icon'])
    expect((await opened({ service: 'Almanac' })).words('panel-nothing')).toBe('Nothing to show.')
  })

  const REINSTALL = 'If this continues, reinstall Theophilus. Your data is kept.'
  const WHY: [reason: string, says: string, advice: string][] = [
    ['no_answer', 'Almanac is not responding.', REINSTALL],
    ['key_missing', 'The key for Almanac is missing.', REINSTALL],
    ['key_refused', 'Almanac refused the key from Theophilus.', REINSTALL],
    ['not_understood', 'The response from Almanac could not be read.', REINSTALL],
    ['store_unavailable', 'Almanac cannot use its data.', 'Its file is locked.'],
  ]
  it.each(WHY)('that could not be read for the reason %s says so, and what to do, at once where asking again gets the same or where there is nothing else to show, and else once that was asked for in vain', async (reason, says, advice) => {
    const failed = { ...none, failure: 'service_unavailable', reason, ...(reason === 'store_unavailable' ? { why: 'Its file is locked.' } : {}) }
    const plain = (words: string | null) => words?.replace(/[\u2068\u2069]/g, '') ?? null
    const never = await opened({ ...failed, at: null })
    expect([plain(never.words('panel-why')), never.words('panel-advice'), never.says(), never.part('panel-nothing')]).toEqual([says, advice, null, null])
    const kept = { ...failed, ...day([HIGH]), at: EARLIER }
    const { words, becomes, part } = await opened(kept)
    const waits = reason === 'no_answer'
    const seen = [words('panel-advice')]
    for (const next of [{ refreshing: true }, {}, { refreshing: true }, {}, { at: NOW, failure: null, reason: null }]) {
      await becomes({ ...kept, ...next })
      seen.push(words('panel-advice'))
    }
    expect(seen).toEqual([waits ? null : advice, waits ? null : advice, advice, advice, advice, null])
    // Failed again with nobody asking.
    await becomes(kept)
    expect([words('panel-advice'), part('panel-status')!.textContent]).toEqual([waits ? null : advice, ''])
  })

  it('says what to do once more only after another Retry where why it could not be read has changed meanwhile', async () => {
    const kept = { ...none, failure: 'service_unavailable', reason: 'no_answer', ...day([HIGH]), at: EARLIER }
    const { words, becomes } = await opened(kept)
    await becomes({ ...kept, refreshing: true })
    await becomes(kept)
    await becomes({ ...kept, failure: 'unreachable', reason: null, unanswered: true })
    const silent = words('panel-advice')
    await becomes(kept)
    expect([silent, words('panel-advice')]).toEqual([null, null])
  })
})
