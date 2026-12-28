// From a question on the dashboard to its answer in the message box, in the
// whole App, as jsdom sees it: a press on one, on its tile or in its panel,
// brings the conversation back with the question quoted and the caret in its
// answer, a panel that was open closed by it; a second one, while the first is
// half answered; one that is in the message already; an eleventh; and one while a
// reply is being written. Then the first moments of the dashboard and of the
// conversation it leads back to, those of whatever comes down as a question
// is taken out of the box, and those of the view that any other's way back leads
// to, in which the second tap of a double tap presses nothing. e2e/dashboard.mjs
// does each of the first by touch, in a browser, and e2e/reader.mjs the last.

import { createApp, nextTick, type App } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Outcome } from '../../src/lib/api'
import { desktop, media } from './media'
import { modalDialogs } from './modal-dialogs'
import { named } from './named'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  const { createLogApi } = await import('../../src/lib/api')
  const { createLogStore } = await import('../../src/lib/log')
  held.fake = fake()
  const logStore = createLogStore({ api: createLogApi(async () => Promise.reject(new Error('no server'))) })
  return { store: held.fake.store, api: held.fake.api, logStore }
})

const flush = async () => {
  for (let round = 0; round < 8; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
}
const question = (number: number, words: string) => ({ number, revision: 1, asks: 'answer', question: words })
const panel = (id: string, ...items: object[]) => ({ id, title: `The ${id}`, shown: true, size: 'wide', rows: 3, count: items.length, blocks: [{ kind: 'questions', items }] })
const thing = (number: number) => ({ panel: 'other', number, revision: 1, words: `Question ${number}?`, file: null, asks: { suggestion: null }, answer: '', accepted: null })

let dialogs: ReturnType<typeof modalDialogs>
let mounted: App | null = null
beforeEach(() => {
  // The clock by which a press is stamped, moved on by the test alone.
  vi.useFakeTimers({ toFake: ['performance'] })
  dialogs = modalDialogs()
  Object.assign(Element.prototype, { scrollIntoView: vi.fn(), getAnimations: () => [], animate: vi.fn() })
  media(desktop)
})
afterEach(async () => {
  mounted?.unmount()
  mounted = null
  document.body.innerHTML = ''
  for (const each of [...held.fake!.store.quoted.state.things]) held.fake!.store.quoted.remove(each)
  await flush()
  dialogs.end()
  vi.useRealTimers()
})

// The App, with the conversation in front and two panels that ask, one of whose
// questions has the other's number.
async function app() {
  await import('../../src/app')
  const { store, world } = held.fake!
  store.state.names = named()
  world.messages = { session: 's1', messages: [{ id: 'm1', sender: 'user', text: 'Hello.', time: '2026-12-21T09:00:00+08:00' }] }
  world.dashboard = { panels: [panel('one', question(1, 'Which night?'), question(2, 'Which train?')), panel('two', question(1, 'Which seats?'))] }
  const { default: Whole } = await import('../../src/App.vue')
  const root = document.createElement('div')
  document.body.append(root)
  mounted = createApp(Whole)
  mounted.mount(root)
  await flush()
  const part = <T extends HTMLElement>(selector: string) => root.querySelector<T>(selector)
  // A press as a finger makes one, begun so many milliseconds after the last, or,
  // with none, one by a key, at once; and whether what it fell on heard of it.
  const press = async (selector: string | Element, after: number | null = 1000) => {
    const element = typeof selector === 'string' ? part(selector)! : selector
    const heard = vi.fn()
    element.addEventListener('click', heard)
    vi.advanceTimersByTime(after ?? 0)
    for (const [type, Kind] of after === null ? [['click', MouseEvent] as const] : [['pointerdown', PointerEvent] as const, ['mousedown', MouseEvent] as const, ['click', MouseEvent] as const]) {
      const event = new Kind(type, { bubbles: true, cancelable: true, detail: after === null || type === 'pointerdown' ? 0 : 1 })
      Object.defineProperty(event, 'timeStamp', { value: performance.now() })
      element.dispatchEvent(event)
    }
    element.removeEventListener('click', heard)
    await flush()
    return heard.mock.calls.length === 1
  }
  const asked = (words: string, within = 'dashboard-view') => [...root.querySelectorAll(`[data-testid=${within}] [data-slot=block-question] button`)].find((each) => each.getAttribute('aria-label')!.includes(words))!
  return {
    root,
    part,
    press,
    asked,
    views: () => ({ dashboard: Boolean(part('[data-testid=dashboard-view]')), panel: Boolean(part('[data-testid=panel-dialog]')), conversation: part('[data-testid=conversation-view]')?.style.display !== 'none', box: part('[data-testid=composer]')!.style.display !== 'none' }),
    // Each thing quoted, with what stands under it, and where the caret is.
    box: () => [...root.querySelectorAll<HTMLTextAreaElement>('[data-testid=quoted-answer]')].map((field) => [field.getAttribute('aria-label'), field.value, field === document.activeElement]),
    type: async (words: string) => {
      const field = document.activeElement as HTMLTextAreaElement
      field.value = words
      field.dispatchEvent(new Event('input', { bubbles: true }))
      await nextTick()
    },
  }
}
const BACK = { dashboard: false, panel: false, conversation: true, box: true }

describe('a question pressed on the dashboard', () => {
  it.each([['on its tile', false], ['in its panel', true]])('%s brings the conversation back, with the question in the box and the caret in its answer; and a second one while the first is half answered', async (_where, inPanel) => {
    const { press, asked, views, box, type } = await app()
    const seen = []
    for (const [words, answer] of [['Which night?', 'Tuesday, if'], ['Which seats?', 'By the window'], ['Which night?', null]] as const) {
      await press('#open-dashboard')
      if (inPanel) await press(document.querySelectorAll('[data-testid=tile-title]')[words === 'Which seats?' ? 1 : 0])
      await press(asked(words, inPanel ? 'panel-dialog' : 'dashboard-view'))
      seen.push([views(), box()])
      if (answer) await type(answer)
    }
    expect(seen).toEqual([
      [BACK, [['Which night?', '', true]]],
      [BACK, [['Which night?', 'Tuesday, if', false], ['Which seats?', '', true]]],
      // It is in the message already, and leads to its answer.
      [BACK, [['Which night?', 'Tuesday, if', true], ['Which seats?', 'By the window', false]]],
    ])
  })

  it('past the tenth leads to the box all the same, with the caret in the field that is written in next and the sentence that says why it is not there', async () => {
    const { press, asked, views, box, part } = await app()
    for (let number = 1; number <= 10; number += 1) held.fake!.store.quoted.quote(thing(number))
    await press('#open-dashboard')
    await press(asked('Which night?'))
    expect([views(), box().length, box().at(-1), part('[data-testid=quoted-sentences]')!.textContent!.trim()]).toEqual([BACK, 10, ['Question 10?', '', true], 'A message can quote at most 10 items.'])
  })

  it('while a reply is being written is quoted, and only sending waits', async () => {
    const { press, asked, box, type, part } = await app()
    const { store, world } = held.fake!
    let end: (outcome: Outcome) => void = () => {}
    world.steps.push((_id, _text, handlers) => {
      handlers.started?.()
      return new Promise((resolve) => (end = resolve))
    })
    store.send('Hello')
    await flush()
    await press('#open-dashboard')
    await press(asked('Which night?'))
    await type('Tuesday')
    // Which the control is, and whether it is held.
    const send = () => [part('[data-testid=composer-send]')!.dataset.state, part('[data-testid=composer-send]')!.getAttribute('aria-disabled')]
    const during = [box(), send()]
    end({ kind: 'reply', text: 'Fine.', contextTokens: 1, contextWindow: 10 })
    await flush()
    expect([during, send()]).toEqual([[[['Which night?', 'Tuesday', true]], ['stop', null]], ['send', null]])
  })
})

describe('the first moments of a view', () => {
  const TILE = '[data-testid=tile-title]'
  const CIRCLE = '[data-testid=dashboard-back]'

  it('of the dashboard take no press, in it or in its row of the top, that begins within 400 ms of its coming, and any later one', async () => {
    const { press, views } = await app()
    await press('#open-dashboard')
    const early = [await press(TILE, 0), await press(TILE, 200), await press(CIRCLE, 199), views().dashboard, views().panel]
    expect([early, await press(TILE, 1), views().panel]).toEqual([[false, false, false, true, false], true, true])
  })

  it.each([
    ['by the circle', async ({ press }: Awaited<ReturnType<typeof app>>) => void (await press(CIRCLE))],
    ['by a question’s press', async ({ press, asked }: Awaited<ReturnType<typeof app>>) => void (await press(asked('Which night?')))],
  ])('of the conversation as it comes back from it %s take none either, on the agent where the circle was or in the box, and any later one', async (_how, leave) => {
    const it = await app()
    await it.press('#open-dashboard')
    await leave(it)
    const early = [await it.press('#open-agent', 0), await it.press('#open-dashboard', 200), await it.press('#open-settings', 199), it.views()]
    expect(early).toEqual([false, false, false, BACK])
    expect([await it.press('#open-dashboard', 1), it.views().dashboard]).toEqual([true, true])
  })

  it('hold no key back', async () => {
    const { press, views } = await app()
    await press('#open-dashboard')
    expect([await press(CIRCLE, null), views()]).toEqual([true, BACK])
  })

  it('of what comes down as a question is taken out of the box take none either, in the box or over it, and any later one, and hold no key back', async () => {
    const { press, root, box } = await app()
    for (const number of [1, 2, 3, 4]) held.fake!.store.quoted.quote(thing(number))
    await flush()
    const last = () => [...root.querySelectorAll('[data-testid=quoted-remove]')].at(-1)!
    const left = () => box().length
    const seen = [[await press(last()), left()], [await press(last(), 120), left()], [await press('#open-agent', 200), left()], [await press(last(), 79), left()], [await press(last(), 1), left()]]
    expect(seen).toEqual([[true, 3], [false, 3], [false, 3], [false, 3], [true, 2]])
    expect([await press(last(), null), left()]).toEqual([true, 1])
  })

  it('of what comes down leave out the box’s row, which stays where it was: Send, 200 ms after a question is taken out, sends what is left', async () => {
    const { press, root, part, box } = await app()
    const { store, sent } = held.fake!
    for (const number of [1, 2]) store.quoted.quote(thing(number))
    store.quoted.answer(thing(1), 'Tuesday')
    await flush()
    await press([...root.querySelectorAll('[data-testid=quoted-remove]')].at(-1)!)
    expect([await press('[data-testid=composer-send]', 200), box(), sent.at(-1)!.text]).toEqual([true, [], '> Question 1?\nTuesday'])
    // The row comes with the conversation, and then takes none either.
    await press('#open-dashboard')
    await press('[data-testid=dashboard-back]')
    expect([await press('#open-dashboard', 200), Boolean(part('[data-testid=dashboard-view]'))]).toEqual([false, false])
  })

  // The other views, each by the presses that open it from the conversation, the
  // one its way back leads to, and what that is named.
  const PLAN = '[data-testid=files-view] [data-output]'
  const VIEW_LOG = '[data-testid=settings-panel] #open-log'
  const HOME = 'Back to the conversation'
  const WAYS: Array<[string, string[], string, string]> = [
    ['Settings', ['#open-settings'], 'conversation', HOME],
    ['Files', ['#open-files'], 'conversation', HOME],
    ['the reader, out of Files', ['#open-files', PLAN], 'files', 'Back to files'],
    ['the log, out of Settings', ['#open-settings', '#settings-log', VIEW_LOG], 'settings', 'Back to Settings'],
    ['the log of a message', ['[data-testid=message-more]', '[data-testid=message-menu] button'], 'conversation', HOME],
  ]
  async function apart() {
    vi.stubGlobal('fetch', async () => new Response('# The week\n'))
    held.fake!.world.outputs[''] = { files: [{ id: 'a1b2c3d4e5f60718', name: 'plan.md', media_type: 'text/markdown', bytes: 11, width: null, height: null, direction: 'presented', folder: '', changed: '2026-12-21T09:01:00+08:00', cursor: '1797814860000000000.a1b2c3d4e5f60718', refused: null }], before: null }
    const it = await app()
    const VIEWS = { conversation: '#open-agent', settings: '[data-testid=settings-panel]', files: '[data-testid=files-view]', reader: '[data-testid=reader-view]', log: '[data-testid=log-screen]' }
    return {
      ...it,
      go: async (ways: string[]) => {
        // Each view's own opening takes the next press at once.
        for (const way of ways) expect([way, await it.press(way, 0)]).toEqual([way, true])
      },
      now: () => Object.entries(VIEWS).flatMap(([view, selector]) => (it.part(selector) ? [view] : [])).join(' and '),
      dialog: () => document.querySelector('[data-testid=agent-dialog][open]') !== null,
    }
  }
  const BACK_CIRCLE = '#back-to-conversation'
  afterEach(() => vi.unstubAllGlobals())

  it.each(WAYS)('of the view that the way back leads to take no press on what came there, nor on the way back where that stays, and any later one: from %s', async (_from, ways, to, name) => {
    const { go, press, now, dialog, part } = await apart()
    await go(ways)
    expect([part(BACK_CIRCLE)!.getAttribute('aria-label'), part(BACK_CIRCLE)!.title, part(BACK_CIRCLE)!.textContent]).toEqual([name, name, ''])
    // Past those of a view that a way back led to before.
    expect(await press(BACK_CIRCLE)).toBe(true)
    const there = to === 'conversation' ? ['#open-agent', '#open-settings', '#open-agent'] : [BACK_CIRCLE, BACK_CIRCLE, BACK_CIRCLE]
    const early = [await press(there[0], 0), await press(there[1], 200), await press(there[2], 199), now(), dialog()]
    expect(early).toEqual([false, false, false, to, false])
    expect([await press(there[1], 1), now()]).toEqual([true, to === 'conversation' ? 'settings' : 'conversation'])
    expect(part(BACK_CIRCLE) === null).toBe(to !== 'conversation')
  })

  it.each(WAYS.filter(([from]) => /Files|reader/.test(from)))('of the view that Escape leads back to take none either, and hold no key back: from %s', async (_from, ways, to) => {
    const { go, press, now } = await apart()
    await go(ways)
    const escape = () => document.activeElement!.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }))
    vi.advanceTimersByTime(1000)
    escape()
    await flush()
    const next = to === 'conversation' ? '#open-settings' : BACK_CIRCLE
    expect([now(), await press(next, 399), now()]).toEqual([to, false, to])
    expect([await press(next, null), now()]).toEqual([true, to === 'conversation' ? 'settings' : 'conversation'])
  })
})
