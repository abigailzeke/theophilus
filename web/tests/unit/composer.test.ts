// The box to type in, on its own: it keeps its place in what is
// written while the focus is elsewhere, and gives it back when it has the
// focus again, as when the permission request's dialog closes. A press on
// the dialog moves the page's selection, after which a browser gives the
// box the focus back with its caret at the start; e2e/modal-edges.mjs
// drives that in Chrome, and here the box's caret is put at the start by
// hand, while the focus is elsewhere. In its row, the control that opens
// the dashboard: its name, its count, and what a press on it says. And with
// questions quoted in it: each over a field of its own, which keeps its own
// place; when the message's own field gives way to them, and when it does not;
// what makes a message to send, and from where; where a press on the card and a
// suggested first answer lead; and what a question that is taken out leaves.
// While a reply can be stopped, Stop in Send's place: what Enter then does, and
// that the focus and the caret stay where they are. And where the box says what
// went wrong with it, a stop that failed and a model that was not saved, and that
// it is scrolled for that, and not as a reply begins or ends.

import { createApp, h, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { buttonVariants } from '../../src/components/ui/button'
import type { Outcome } from '../../src/lib/api'
import type { Quoted } from '../../src/lib/quoted'
import { W } from '../../src/lib/words'
import { settle } from './fake'
import { classes, mount, pastTheMountingMillisecond } from './kit-mount'
import { desktop, media } from './media'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

const GLASS_ROUND = buttonVariants({ variant: 'glass', size: 'round' }).split(' ')

let unmount = () => {}
afterEach(async () => {
  unmount()
  unmount = () => {}
  document.body.innerHTML = ''
  const { store } = held.fake!
  for (const each of [...store.quoted.state.things]) store.quoted.remove(each)
  for (const item of [...store.tray.state.items]) store.tray.remove(item.key)
  store.state.modelSentence = null
  await settle()
})

describe('the box to type in', () => {
  it('gives back its caret, or what was selected, when it has the focus again', async () => {
    const { default: MessageComposer } = await import('../../src/components/MessageComposer.vue')
    const root = document.createElement('div')
    const elsewhere = document.createElement('button')
    document.body.append(root, elsewhere)
    const app = createApp({ render: () => h(MessageComposer, { agent: 'Rowan' }) })
    app.mount(root)
    await nextTick()
    const box = root.querySelector('textarea') as HTMLTextAreaElement
    box.focus()
    box.value = 'and then the trains to Pisa'
    box.dispatchEvent(new Event('input'))
    await nextTick()
    const places: Array<[number, number, string]> = []
    for (const [start, end, direction] of [[9, 9, 'forward'], [4, 8, 'backward']] as const) {
      box.focus()
      box.setSelectionRange(start, end, direction)
      elsewhere.focus()
      box.setSelectionRange(0, 0)
      box.focus()
      places.push([box.selectionStart, box.selectionEnd, box.selectionDirection])
    }
    const text = box.value
    app.unmount()
    expect(text).toBe('and then the trains to Pisa')
    expect(places).toEqual([
      [9, 9, 'forward'],
      [4, 8, 'backward'],
    ])
  })
})

describe('the two round controls before the model', () => {
  it('ask for the kit’s glass, which the box is their ground of, and for nothing else of a look', async () => {
    const { default: MessageComposer } = await import('../../src/components/MessageComposer.vue')
    const { root, unmount } = await mount(() => h(MessageComposer, { agent: 'Rowan' }))
    const look = (control: string) => {
      const button = root.querySelector<HTMLElement>(`[data-testid=${control}]`)!
      return { variant: button.dataset.variant, own: classes(button).filter((name) => !GLASS_ROUND.includes(name)), on: button.closest<HTMLElement>('[data-testid=composer-card]')?.dataset.slot }
    }
    const seen = ['composer-attach', 'open-dashboard'].map(look)
    unmount()
    const bare = { variant: 'glass', own: [], on: 'glass-pane' }
    expect(seen).toEqual([bare, bare])
  })
})

describe('the control that opens the dashboard', () => {
  it('stands after the one that attaches files, says how many things wait, to 99, and is named by how many, whole, or by the dashboard alone where nothing does', async () => {
    const { default: MessageComposer } = await import('../../src/components/MessageComposer.vue')
    const seen = []
    for (const waiting of [0, 3, 128]) {
      const root = document.createElement('div')
      document.body.append(root)
      const app = createApp({ render: () => h(MessageComposer, { agent: 'Rowan', waiting }) })
      app.mount(root)
      await nextTick()
      const controls = [...root.querySelectorAll<HTMLElement>('[data-testid=composer-row] button')]
      const button = root.querySelector<HTMLElement>('#open-dashboard')!
      seen.push([controls.map((control) => control.dataset.testid), button.getAttribute('aria-label'), button.querySelector('[data-slot=count-badge]')?.textContent ?? null, button.title, button.getAttribute('type')])
      app.unmount()
    }
    const ROW = ['composer-attach', 'open-dashboard', 'composer-send']
    expect(seen).toEqual([
      [ROW, 'Dashboard', null, 'Dashboard', 'button'],
      [ROW, 'Dashboard, 3 for you', '3', 'Dashboard', 'button'],
      [ROW, 'Dashboard, 128 for you', '99+', 'Dashboard', 'button'],
    ])
  })

  it('says that it was pressed, once, and leaves the box and what is written as they are', async () => {
    const { default: MessageComposer } = await import('../../src/components/MessageComposer.vue')
    const root = document.createElement('div')
    document.body.append(root)
    const said: string[] = []
    const app = createApp({ render: () => h(MessageComposer, { agent: 'Rowan', waiting: 3, onOpenDashboard: () => said.push('open') }) })
    app.mount(root)
    await nextTick()
    const box = root.querySelector('textarea')!
    box.value = 'and then the trains'
    box.dispatchEvent(new Event('input'))
    await new Promise((resolve) => setTimeout(resolve, 2))
    root.querySelector<HTMLElement>('#open-dashboard')!.click()
    await nextTick()
    const seen = [said, box.value, document.activeElement === box]
    app.unmount()
    expect(seen).toEqual([['open'], 'and then the trains', false])
  })
})

const thing = (number: number, words: string, more: Partial<Quoted> = {}): Quoted => ({ panel: 'one', number, revision: 1, words, file: null, asks: { suggestion: null }, answer: '', accepted: null, ...more })
const [NIGHT, TRAIN] = [thing(1, 'Which night?', { asks: { suggestion: 'Tuesday at 20:00' } }), thing(2, 'Which train?')]
// What asks nothing, which no block has today.
const BOOK = thing(3, 'A made-up book', { asks: null })

// The box with what is quoted in it, on a device with a keyboard and a pointer.
async function box(...things: Quoted[]) {
  media(desktop)
  const { default: MessageComposer } = await import('../../src/components/MessageComposer.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const composer: { value: InstanceType<typeof MessageComposer> | null } = { value: null }
  const said: unknown[] = []
  const app = createApp({ render: () => h(MessageComposer, { ref: (it) => void (composer.value = it as typeof composer.value), agent: 'Rowan', onView: (file: unknown) => said.push(['view', file]), onRead: (...given: unknown[]) => said.push(['read', ...given]) }) })
  app.mount(root)
  unmount = () => app.unmount()
  for (const each of things) held.fake!.store.quoted.quote(each)
  await nextTick()
  await pastTheMountingMillisecond()
  const part = <T extends HTMLElement>(selector: string) => root.querySelector<T>(selector)
  const answers = () => [...root.querySelectorAll<HTMLTextAreaElement>('[data-testid=quoted-answer]')]
  const type = async (field: HTMLTextAreaElement, words: string) => {
    field.focus()
    field.value = words
    field.dispatchEvent(new Event('input', { bubbles: true }))
    await nextTick()
  }
  return {
    root,
    composer: () => composer.value!,
    said,
    own: () => part<HTMLTextAreaElement>('#composer-text'),
    answers,
    type,
    send: () => part<HTMLButtonElement>('[data-testid=composer-send]')!,
    isHeld: () => part('[data-testid=composer-send]')!.getAttribute('aria-disabled') === 'true',
    press: async (element: Element, detail = 1) => {
      element.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true, detail }))
      element.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, detail }))
      await settle()
    },
    enter: async (field: Element, more: KeyboardEventInit = {}) => {
      const event = new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true, ...more })
      field.dispatchEvent(event)
      await settle()
      return event.defaultPrevented
    },
    // Where the caret is: in the message's own field or in an answer's, by its
    // place, and how far into the text.
    caret: () => {
      const at = document.activeElement
      return at instanceof HTMLTextAreaElement ? [at.id || answers().indexOf(at), at.selectionStart, at.selectionEnd] : (at as HTMLElement | null)?.getAttribute('aria-label') ?? at?.localName
    },
  }
}
const heard = (name: string | null | undefined) => name?.replace(/[\u2068\u2069]/g, '')

describe('two fields in the box', () => {
  it('each keep their own words and their own caret while the focus is in the other or elsewhere', async () => {
    const { own, answers, type } = await box(NIGHT, BOOK)
    const elsewhere = document.body.appendChild(document.createElement('button'))
    const [answer, message] = [answers()[0], own()!]
    await type(answer, 'Tuesday, if it is dry')
    answer.setSelectionRange(7, 7)
    await type(message, 'and the trains to Pisa')
    message.setSelectionRange(4, 14, 'backward')
    const seen = []
    for (const field of [answer, message, answer, message]) {
      elsewhere.focus()
      // As a browser has it once a press elsewhere has moved the selection.
      field.setSelectionRange(0, 0)
      field.focus()
      seen.push([field.value, field.selectionStart, field.selectionEnd])
    }
    const [one, two] = [['Tuesday, if it is dry', 7, 7], ['and the trains to Pisa', 4, 14]]
    expect(seen).toEqual([one, two, one, two])
  })

  it('each take a word that is still being composed as it comes, so that the copy that sizes the field is never behind', async () => {
    const { own, answers } = await box(NIGHT, BOOK)
    for (const field of [answers()[0], own()!]) {
      field.value = 'fir'
      field.dispatchEvent(new InputEvent('input', { bubbles: true, isComposing: true }))
      await nextTick()
      expect([field.value, field.parentElement!.lastElementChild!.textContent]).toEqual(['fir', 'fir'])
    }
  })
})

describe('the message’s own field', () => {
  it('gives way where all that is quoted asks something and nothing is written in it, and comes back once nothing is quoted', async () => {
    const { own, answers } = await box()
    const { quoted } = held.fake!.store
    const seen = [[Boolean(own()), answers().length]]
    for (const change of [() => quoted.quote(NIGHT), () => quoted.quote(TRAIN), () => quoted.quote(BOOK), () => quoted.remove(BOOK), () => quoted.remove(NIGHT), () => quoted.remove(TRAIN)]) {
      change()
      await nextTick()
      seen.push([Boolean(own()), answers().length])
    }
    expect(seen).toEqual([[true, 0], [false, 1], [false, 2], [true, 2], [false, 2], [false, 1], [true, 0]])
  })

  it('stays with the words that were there', async () => {
    const { own, type, answers } = await box()
    await type(own()!, 'And the trains.')
    held.fake!.store.quoted.quote(NIGHT)
    await nextTick()
    expect([own()?.value, answers()[0].value]).toEqual(['And the trains.', ''])
  })

  it('stays under the caret as the user empties it, and gives way once the caret is in an answer', async () => {
    const { own, type, answers, caret } = await box()
    await type(own()!, 'x')
    held.fake!.store.quoted.quote(NIGHT)
    await nextTick()
    await type(own()!, '')
    const emptied = [Boolean(own()), caret()]
    answers()[0].focus()
    await nextTick()
    expect([emptied, Boolean(own()), caret()]).toEqual([[true, ['composer-text', 0, 0]], false, [0, 0, 0]])
  })

  it('takes a suggested first answer, with the caret at its end, though it had given way', async () => {
    const { composer, own, answers, caret } = await box(NIGHT)
    composer().fill(W.suggest.answers[0])
    await settle()
    const { length } = W.suggest.answers[0]
    expect([own()?.value, answers()[0].value, caret()]).toEqual([W.suggest.answers[0], '', ['composer-text', length, length]])
  })
})

describe('Send', () => {
  it('is there to be pressed for an answer, for words and for a file, and not for a question that has no answer', async () => {
    const { isHeld, answers, type, own } = await box(NIGHT)
    const seen = [isHeld()]
    await type(answers()[0], '  ')
    seen.push(isHeld())
    await type(answers()[0], 'Tuesday')
    seen.push(isHeld())
    await type(answers()[0], '')
    seen.push(isHeld())
    held.fake!.store.tray.add([new File(['# Notes'], 'notes.md', { type: 'text/markdown' })])
    await settle()
    seen.push(isHeld())
    held.fake!.store.tray.remove(held.fake!.store.tray.state.items[0].key)
    // What asks nothing is what the message is about, and nothing to send yet.
    held.fake!.store.quoted.quote(BOOK)
    await nextTick()
    seen.push(isHeld())
    await type(own()!, 'I have read it.')
    seen.push(isHeld())
    expect(seen).toEqual([true, true, false, true, false, true, false])
  })

  it('sends by Enter from an answer as from the message’s own field, and the caret goes on to the field that is written in next', async () => {
    const { answers, own, type, enter, caret } = await box(NIGHT, TRAIN)
    const { sent } = held.fake!
    const before = sent.length
    await type(answers()[1], 'The early one')
    expect(await enter(answers()[1], { shiftKey: true })).toBe(false)
    expect(await enter(answers()[1], { isComposing: true })).toBe(false)
    expect([await enter(answers()[1]), caret()]).toEqual([true, [0, 0, 0]])
    await type(answers()[0], 'Tuesday')
    expect([await enter(answers()[0]), caret()]).toEqual([true, ['composer-text', 0, 0]])
    await type(own()!, 'Thank you.')
    expect([await enter(own()!), caret(), own()!.value]).toEqual([true, ['composer-text', 0, 0], ''])
    expect(sent.slice(before).map(({ text, quotes }) => [text, quotes])).toEqual([
      ['> Which train?\nThe early one', [{ panel: 'one', number: 2, revision: 1 }]],
      ['> Which night?\nTuesday', [{ panel: 'one', number: 1, revision: 1 }]],
      ['Thank you.', undefined],
    ])
  })

  it('waits while a reply is written, with an answer to go, and is back once that is whole', async () => {
    const { answers, own, type, enter, send, isHeld } = await box()
    let end: (outcome: Outcome) => void = () => {}
    held.fake!.world.steps.push((_id, _text, handlers) => {
      handlers.started?.()
      return new Promise((resolve) => (end = resolve))
    })
    await type(own()!, 'Hello')
    await enter(own()!)
    held.fake!.store.quoted.quote(NIGHT)
    await nextTick()
    await type(answers()[0], 'Tuesday')
    await enter(answers()[0])
    const during = [send().dataset.state, answers()[0].value]
    end({ kind: 'reply', text: 'Fine.', contextTokens: 1, contextWindow: 10 })
    await settle()
    const after = [send().dataset.state, isHeld()]
    await enter(answers()[0])
    expect([during, after, held.fake!.sent.at(-1)!.text]).toEqual([['stop', 'Tuesday'], ['send', false], '> Which night?\nTuesday'])
  })
})

describe('while a reply can be stopped', () => {
  // The box while a reply to a message of this device's is written, with a
  // question quoted since; and what ends it.
  async function replying(...things: Quoted[]) {
    const it = await box()
    let end: (outcome: Outcome) => void = () => {}
    // The next message's turn, which end() ends.
    const turn = () =>
      held.fake!.world.steps.push((_id, _text, handlers) => {
        handlers.started?.()
        return new Promise((resolve) => (end = resolve))
      })
    turn()
    await it.type(it.own()!, 'Hello')
    await it.enter(it.own()!)
    for (const each of things) held.fake!.store.quoted.quote(each)
    await nextTick()
    return {
      ...it,
      turn,
      end: async (outcome: Partial<Extract<Outcome, { kind: 'reply' }>> = {}) => {
        end({ kind: 'reply', text: 'Fine.', contextTokens: 1, contextWindow: 10, ...outcome })
        await settle()
      },
    }
  }

  it('Enter sends nothing and stops nothing, from the message’s own field or from an answer’s, whichever device sent the message, and leaves what is written', async () => {
    const { own, answers, type, enter, end } = await replying(NIGHT)
    const { sent, stops, store, world } = held.fake!
    const [before, stopped] = [sent.length, stops.length]
    await type(answers()[0], 'Tuesday')
    own() ?? store.quoted.quote(BOOK)
    await nextTick()
    await type(own()!, 'And the trains.')
    const words = () => [answers()[0].value, own()!.value, store.tray.state.items.length]
    store.tray.add([new File(['# Notes'], 'notes.md', { type: 'text/markdown' })])
    await settle()
    const seen: unknown[] = []
    const enters = async () => {
      for (const field of [own()!, answers()[0]]) await enter(field)
      seen.push([words(), sent.length - before, stops.length - stopped])
    }
    await enters()
    await end()
    // And while the server answers a message of another device's.
    world.messages = { session: 's1', messages: [{ id: 'b1', sender: 'user', text: 'Hi.', time: '2026-12-27T10:00:00.000+08:00' }], answering: 'b1' }
    await store.readMessages()
    await nextTick()
    await enters()
    world.messages = { session: 's1', messages: [] }
    await store.readMessages()
    const waiting = [['Tuesday', 'And the trains.', 1], 0, 0]
    expect(seen).toEqual([waiting, waiting])
    await enter(own()!)
    expect(sent.at(-1)!.text).toBe('> Which night?\nTuesday\n\n> A made-up book\n\nAnd the trains.')
  })

  it('the focus stays on the control from Send to Stop to Send, and on a field with its caret', async () => {
    const { own, type, send, caret, turn, end } = await replying()
    const { store } = held.fake!
    // Where the focus is through a reply that is sent for, stopped and ended.
    const through = async (where: () => unknown) => {
      const seen = [[send().dataset.state, where()]]
      const look = async () => {
        await nextTick()
        seen.push([send().dataset.state, where()])
      }
      turn()
      store.send('Once more')
      await look()
      await store.stop()
      await look()
      await end({ text: 'Fi', ended: 'stopped' })
      await look()
      return seen
    }
    await type(own()!, 'And the trains.')
    own()!.setSelectionRange(4, 7)
    await end()
    const field = await through(caret)
    send().focus()
    const control = await through(() => document.activeElement === send())
    const states = ['send', 'stop', 'stopping', 'send']
    expect([field, control]).toEqual([states.map((state) => [state, ['composer-text', 4, 7]]), states.map((state) => [state, true])])
  })

  it.each([
    ['nothing quoted', [], [[], ['grow-field']]],
    ['a question, where the message’s own field has given way', [NIGHT], [['composer-quoted'], []]],
    ['a question and what asks nothing', [NIGHT, BOOK], [['composer-quoted'], ['grow-field']]],
  ])('a stop that failed and a model that was not saved are each said in the box, on a band of its own that is heard as it comes, under all that is quoted and right over the message’s own field, the stop’s first: with %s', async (_name, things, [over, under]) => {
    const { root, own, end } = await replying()
    const { store, world } = held.fake!
    own()!.blur()
    root.querySelector<HTMLElement>('#open-dashboard')!.focus()
    // The field that the message was written in gives way once the caret is in
    // another.
    for (const each of things) store.quoted.quote(each)
    await nextTick()
    root.querySelector<HTMLTextAreaElement>('[data-testid=quoted-answer]')?.focus()
    await nextTick()
    const [says, saysModel] = ['composer-not-stopped', 'model-sentence'].map((name) => () => root.querySelector<HTMLElement>(`[data-testid=${name}]`))
    const inTheBox = () => [...root.querySelector('[data-testid=composer-above]')!.children].map((each) => (each as HTMLElement).dataset.testid).filter((name) => name && name !== 'file-tray')
    const band = (each: HTMLElement | null) => [each?.textContent?.trim(), each?.getAttribute('role'), each?.dataset.slot, each?.parentElement?.dataset.testid]
    const notSaved = () => {
      world.modelWrites.push({ ok: false, kind: 'unreachable' })
      return store.chooseModel('haiku')
    }
    await notSaved()
    await nextTick()
    expect([band(saysModel()), inTheBox()]).toEqual([['Could not change the model.', 'alert', 'alert', 'composer-above'], [...over!, 'model-sentence', ...under!]])
    await store.chooseModel('haiku')
    await nextTick()
    expect([saysModel(), inTheBox()]).toEqual([null, [...over!, ...under!]])
    const seen = []
    for (const [answer, sentence] of [
      [{ ok: false, kind: 'refused', status: 500, error: 'failed', message: '' }, 'Could not stop the reply.'],
      [{ ok: false, kind: 'unreachable' }, 'Could not stop the reply. The server is not responding.'],
    ] as const) {
      world.stopAnswers.push(answer)
      await store.stop()
      await nextTick()
      expect(band(says())).toEqual([sentence, 'alert', 'alert', 'composer-above'])
      seen.push(inTheBox())
    }
    const order = [...over!, 'composer-not-stopped', ...under!]
    expect(seen).toEqual([order, order])
    await notSaved()
    await nextTick()
    expect(inTheBox()).toEqual([...over!, 'composer-not-stopped', 'model-sentence', ...under!])
    await end()
    expect([says(), band(saysModel())[0]]).toEqual([null, 'Could not change the model.'])
  })

  // What of the box is scrolled as something happens, in turn, each by its handle:
  // a part that is brought into view, and what scrolls in the card where a place is
  // set there.
  async function scrolled(root: Element, happens: () => unknown) {
    await settle()
    const seen: string[] = []
    const native = Element.prototype.scrollIntoView
    Element.prototype.scrollIntoView = function (this: HTMLElement) {
      if (root.contains(this) && this.dataset.testid) seen.push(this.dataset.testid)
    }
    const above = root.querySelector<HTMLElement>('[data-testid=composer-above]')!
    Object.defineProperty(above, 'scrollTop', { configurable: true, get: () => 0, set: () => seen.push('composer-above') })
    try {
      await happens()
      await settle()
    } finally {
      Element.prototype.scrollIntoView = native
      Reflect.deleteProperty(above, 'scrollTop')
    }
    return seen
  }

  it('each of the two is brought into view as it comes, and then the field that has the caret', async () => {
    const { root, type, answers, end } = await replying(NIGHT)
    const { store, world } = held.fake!
    await type(answers()[0], 'Tuesday')
    const seen = []
    for (const fail of [() => (world.stopAnswers.push({ ok: false, kind: 'unreachable' }), store.stop()), () => (world.modelWrites.push({ ok: false, kind: 'unreachable' }), store.chooseModel('haiku'))]) {
      const shown = await scrolled(root, fail)
      seen.push(shown.filter((name) => ['composer-not-stopped', 'model-sentence'].includes(name)), shown.at(-1))
    }
    await end()
    expect(seen).toEqual([['composer-not-stopped'], 'quoted-answer', ['composer-not-stopped', 'model-sentence'], 'quoted-answer'])
  })

  it('and again as its words change, however often, and nothing of it once it has gone', async () => {
    const { root, type, answers, end } = await replying(NIGHT)
    const { store } = held.fake!
    await type(answers()[0], 'Tuesday')
    const seen = []
    for (const sentence of ['It was not saved.', 'It was not saved. The server is not responding.', 'It was not saved.', null]) {
      const shown = await scrolled(root, () => (store.state.modelSentence = sentence))
      seen.push([root.querySelector('[data-testid=model-sentence]')?.textContent?.trim() ?? null, shown.filter((name) => name === 'model-sentence').length])
    }
    await end()
    expect(seen).toEqual([['It was not saved.', 1], ['It was not saved. The server is not responding.', 1], ['It was not saved.', 1], [null, 0]])
  })

  it.each([
    ['an answer', [NIGHT], 'quoted-answer'],
    ['the message’s own field', [NIGHT, BOOK], 'composer-text'],
  ])('with nothing wrong nothing in the box is scrolled as a reply ends, nor as another device’s begins and ends, with the caret in %s', async (_where, things, field) => {
    const { root, type, end, send } = await replying(...things)
    const { store, world } = held.fake!
    await type(root.querySelector<HTMLTextAreaElement>(`[data-testid=${field}]`)!, 'Tuesday')
    const theirs = (answering: string | null) => () => {
      world.messages = { session: 's1', messages: answering ? [{ id: answering, sender: 'user', text: 'Hi.', time: '2026-12-27T10:00:00.000+08:00' }] : [], answering }
      return store.readMessages()
    }
    const seen = []
    for (const happens of [end, theirs('b1'), theirs(null)]) seen.push([await scrolled(root, happens), send().dataset.state])
    expect(seen).toEqual([[[], 'send'], [[], 'stop'], [[], 'send']])
  })
})

describe('a press on the card', () => {
  it('beside its fields goes to the end of the message’s own field, or, where that has given way, of the last answer, wherever the caret was left there', async () => {
    const { root, answers, own, type, press, caret } = await box(NIGHT, TRAIN)
    await type(answers()[1], 'The early one')
    answers()[1].setSelectionRange(3, 3)
    const row = root.querySelector('[data-testid=composer-row]')!
    const seen = []
    for (const on of [row, root.querySelector('[data-slot=glass-pane]')!, root.querySelectorAll('[data-testid=quoted-words]')[0]]) {
      ;(document.activeElement as HTMLElement).blur()
      await press(on)
      seen.push(caret())
    }
    held.fake!.store.quoted.quote(BOOK)
    await nextTick()
    await type(own()!, 'And this')
    ;(document.activeElement as HTMLElement).blur()
    await press(row)
    seen.push(caret())
    expect(seen).toEqual([[1, 13, 13], [1, 13, 13], [1, 13, 13], ['composer-text', 8, 8]])
  })

  it('on a link in it is the link’s, as one on a button is the button’s', async () => {
    const file = { name: 'plan.pdf', path: 'plan.pdf', mediaType: 'application/pdf', bytes: 9, changed: null, picture: null }
    const { root, press, caret, said } = await box(thing(1, 'Is it ready?', { file }))
    ;(document.activeElement as HTMLElement | null)?.blur()
    const link = root.querySelector('[data-testid=quoted-file]')!
    link.addEventListener('click', (event) => event.preventDefault())
    await press(link)
    await press(link.querySelector('svg')!)
    expect([caret(), said]).toEqual(['body', []])
  })

  it('on the answer’s control for what is suggested puts it there as the user’s own words, with the caret at its end', async () => {
    const { root, press, answers, caret, isHeld } = await box(NIGHT, TRAIN)
    await press(root.querySelector('[data-testid=quoted-suggestion]')!)
    expect([answers()[0].value, caret(), isHeld(), root.querySelector('[data-testid=quoted-suggestion]')]).toEqual(['Tuesday at 20:00', [0, 16, 16], false, null])
  })
})

describe('the caret, where the App leads the user back to the box', () => {
  // The caret left at a place, and the focus lost, as by a press elsewhere, which
  // moves the selection, or with no word of it to the field.
  function leave(field: HTMLTextAreaElement, at: number, isTold = true) {
    field.focus()
    field.setSelectionRange(at, at)
    const quiet = (event: Event) => event.stopImmediatePropagation()
    if (!isTold) field.addEventListener('blur', quiet, { capture: true, once: true })
    field.blur()
    if (isTold) field.setSelectionRange(0, 0)
  }

  it('stands where it was left, in the field that was left or in the answer that is asked for, though the field was not told that it lost it', async () => {
    const { composer, answers, type, caret } = await box(NIGHT, TRAIN)
    await type(answers()[0], 'Tuesday, if it is dry')
    await type(answers()[1], 'The early one')
    const seen = []
    for (const [at, isTold] of [[7, true], [4, false]] as const) {
      leave(answers()[1], 3)
      leave(answers()[0], at, isTold)
      composer().toField()
      await settle()
      seen.push(caret())
      composer().toAnswer(TRAIN)
      await settle()
      seen.push(caret())
    }
    expect(seen).toEqual([[0, 7, 7], [1, 3, 3], [0, 4, 4], [1, 3, 3]])
  })

  it('stands where the user moved it last after a suggestion too, taken while the field had the focus, though the field was not told that it lost it', async () => {
    const { root, composer, answers, type, caret } = await box(NIGHT, TRAIN)
    const [answer] = answers()
    answer.focus()
    // A press that moves no focus, as a finger's on a button may.
    root.querySelector<HTMLElement>('[data-testid=quoted-suggestion]')!.click()
    await settle()
    const seen = [caret()]
    answer.setSelectionRange(3, 3)
    await type(answer, `TueXY${answer.value.slice(3)}`)
    leave(answer, 5, false)
    composer().toAnswer(NIGHT)
    await settle()
    seen.push(caret())
    expect([answer.value, seen]).toEqual(['TueXYsday at 20:00', [[0, 16, 16], [0, 5, 5]]])
  })

  it('stands behind the words of a message that came back, and of an answer that did, wherever it was left there before', async () => {
    const { composer, own, answers, type, caret } = await box()
    const { store } = held.fake!
    await type(own()!, 'And the trains.')
    leave(own()!, 3)
    store.tray.giveBack('The itinerary.', [])
    await settle()
    composer().toField()
    await settle()
    const words = 'The itinerary.\nAnd the trains.'
    const seen = [[own()!.value, caret()]]
    store.quoted.quote(NIGHT)
    await nextTick()
    leave(answers()[0], 0)
    store.quoted.giveBack([{ ...NIGHT, answer: 'Tuesday' }])
    await settle()
    composer().toAnswer(NIGHT)
    await settle()
    seen.push([answers()[0].value, caret()])
    expect(seen).toEqual([[words, ['composer-text', words.length, words.length]], ['Tuesday', [0, 7, 7]]])
  })
})

describe('the cross', () => {
  const cross = (root: Element, at: number) => root.querySelectorAll('[data-testid=quoted-remove]')[at]

  it.each([
    ['with words there already', 'And the trains.\n', 'And the trains.\nTuesday, if it is dry'],
    ['with the field given way', '', 'Tuesday, if it is dry'],
  ])('a question taken out leaves its answer in the message’s own field, after what stands there, with the caret behind it: %s', async (_how, there, then) => {
    const { root, own, type, answers, press, caret } = await box()
    if (there) await type(own()!, there)
    held.fake!.store.quoted.quote(NIGHT)
    held.fake!.store.quoted.quote(TRAIN)
    await nextTick()
    await type(answers()[0], 'Tuesday, if it is dry')
    expect(Boolean(own())).toBe(Boolean(there))
    await press(cross(root, 0))
    expect([own()!.value, caret(), answers().length]).toEqual([then, ['composer-text', then.length, then.length], 1])
  })

  it('takes a suggestion that nobody changed with it, and leaves the message’s own field as it was, and the keyboard down', async () => {
    const { root, own, press, caret } = await box(NIGHT)
    await press(root.querySelector('[data-testid=quoted-suggestion]')!)
    ;(document.activeElement as HTMLElement).blur()
    await press(cross(root, 0))
    expect([own()!.value, caret()]).toEqual(['', 'body'])
  })

  it('pressed by a key, gives the focus to the next one’s, else to the one’s before it, else to the message’s own field', async () => {
    const { root, press, caret } = await box(NIGHT, TRAIN, thing(4, 'Which seats?'))
    const seen = []
    for (const at of [1, 1, 0]) {
      await press(cross(root, at), 0)
      const now = caret()
      seen.push(typeof now === 'string' ? heard(now) : now)
    }
    expect(seen).toEqual(['Remove Which seats?', 'Remove Which night?', ['composer-text', 0, 0]])
  })
})

describe('what the box says of what is quoted', () => {
  it('stands on a band under the tray of files and over all that is quoted, heard as an alert, for as long as it is so', async () => {
    const { root } = await box()
    const { quoted } = held.fake!.store
    const says = () => root.querySelector('[data-testid=quoted-sentences]')
    const seen = [says()?.textContent ?? null]
    for (let number = 1; number <= 11; number += 1) quoted.quote(thing(number, `Question ${number}?`))
    await nextTick()
    seen.push(says()!.textContent!.trim(), says()!.getAttribute('role'), (says() as HTMLElement).dataset.slot!, (says()!.nextElementSibling as HTMLElement).dataset.testid!, String(root.querySelectorAll('[data-testid=quoted]').length))
    quoted.remove(thing(1, ''))
    await nextTick()
    expect([...seen, says()]).toEqual([null, 'A message can quote at most 10 items.', 'alert', 'alert', 'composer-quoted', '10', null])
  })
})
