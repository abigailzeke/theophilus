// The conversation, as one long one: under the agent's first
// message, while it is the only one, the answers the App suggests, which
// fill the box to type in and send nothing; the line where the memory was
// updated, saying who updated it where the memory keeps who, with its
// time under it as a message's, and the day's label above it where the
// day changes; the failed line and the line after a retry, word for
// word; and "Update now", which asks first and then updates the memory
// through the route New session calls, and as it ends leaves the caret to
// whoever is writing in the box, or gives it back where it was left there.

import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { EarlierMessage, ServerMessage } from '../../src/lib/api'
import { clockTime, sessionWhen } from '../../src/lib/when'
import { W } from '../../src/lib/words'
import { request } from './fake'
import { eye } from './forms'
import { desktop, media } from './media'
import { named } from './named'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api, logStore: null }
})

const flush = async () => {
  for (let round = 0; round < 8; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
}

afterEach(() => {
  document.body.innerHTML = ''
})

const FIRST: ServerMessage = { id: 'first_words', sender: 'agent', text: 'Good evening, Ines. I’m Rowan.', time: '2026-12-13T21:14:00+08:00' }
const AT_FOUR = '2026-12-13T04:00:00+08:00'

async function app(set: (made: NonNullable<typeof held.fake>) => void) {
  await import('../../src/app')
  const made = held.fake!
  made.store.state.names = named()
  made.store.state.earlier = null
  made.store.state.pending = []
  made.store.state.notes = []
  made.world.unsaved = []
  set(made)
  media(desktop)
  const { default: App } = await import('../../src/App.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const mounted = createApp(App)
  mounted.mount(root)
  await flush()
  return { root, mounted, made }
}

const text = (root: Element, where: string) => [...root.querySelectorAll(where)].map((element) => element.textContent?.replace(/\s+/g, ' ').trim())

describe('the answers the App suggests', () => {
  it('stand under the first message while it is the only one, word for word, and a tap fills the box and sends nothing', async () => {
    const { root, mounted, made } = await app((made) => {
      made.world.messages = { session: 's1', messages: [FIRST], first_words: false }
    })
    const seen = { says: text(root, '[data-testid=suggest-says]'), answers: text(root, '[data-testid=suggested-answers] button'), label: root.querySelector('[data-testid=suggested-answers]')?.getAttribute('aria-label') }
    const box = root.querySelector('#composer-text') as HTMLTextAreaElement
    ;(root.querySelectorAll('[data-testid=suggested-answers] button')[1] as HTMLButtonElement).click()
    await flush()
    const filled = { value: box.value, caret: [box.selectionStart, box.selectionEnd], focus: document.activeElement?.id }
    // Another answer takes its place; the user's own words are kept.
    ;(root.querySelectorAll('[data-testid=suggested-answers] button')[0] as HTMLButtonElement).click()
    await flush()
    const swapped = box.value
    box.value = 'Call me Ines.'
    box.dispatchEvent(new Event('input'))
    ;(root.querySelectorAll('[data-testid=suggested-answers] button')[2] as HTMLButtonElement).click()
    await flush()
    const added = box.value
    mounted.unmount()
    expect(seen).toEqual({
      says: ['Answer in your own words, or start from one of these.'],
      answers: [
        'Brief and direct. Ask me before anything you can’t undo.',
        'Warm and thorough. Explain what you’re doing as you go.',
        'Plain, like a colleague. Show me a plan before you start.',
      ],
      label: 'Suggested answers',
    })
    const words = W.suggest.answers[1]
    expect(filled).toEqual({ value: words, caret: [words.length, words.length], focus: 'composer-text' })
    expect(swapped).toBe(W.suggest.answers[0])
    expect(added).toBe(`Call me Ines. ${W.suggest.answers[2]}`)
    expect(made.sent).toEqual([])
  })

  it('are answers drawn as buttons, so that Enter and Space press them, and unlike a message', async () => {
    const { root, mounted } = await app((made) => {
      made.world.messages = { session: 's1', messages: [FIRST], first_words: false }
    })
    const answers = [...root.querySelectorAll('[data-testid=suggested-answers] button')]
    const kinds = answers.map((answer) => [answer.tagName, answer.getAttribute('type'), answer.closest(':is([data-testid=user-message], [data-testid=agent-message]), [data-testid=message-text]') === null])
    mounted.unmount()
    expect(kinds).toEqual([
      ['BUTTON', 'button', true],
      ['BUTTON', 'button', true],
      ['BUTTON', 'button', true],
    ])
  })

  it('go once the conversation holds another message, and never stand under any other', async () => {
    const reply: ServerMessage = { id: 'm1', sender: 'user', text: 'Brief and direct.', time: '2026-12-13T21:15:00+08:00' }
    const { root, mounted } = await app((made) => {
      made.world.messages = { session: 's1', messages: [reply, FIRST], first_words: false }
    })
    const none = root.querySelector('[data-testid=suggested-answers]')
    mounted.unmount()
    expect(none).toBeNull()
    const earlier = await app((made) => {
      made.world.messages = {
        session: 's2',
        messages: [FIRST],
        earlier: { messages: [{ session: 's1', sender: 'user', text: 'Hello.', time: AT_FOUR, id: 'u1' }], sessions: { s1: { consolidation: 'done', wrapped_up_at: AT_FOUR } }, before: null },
      }
    })
    const alsoNone = earlier.root.querySelector('[data-testid=suggested-answers]')
    earlier.mounted.unmount()
    expect(alsoNone).toBeNull()
  })
})

// The messages of a session, oldest first.
function run(session: string, at: string[]): EarlierMessage[] {
  return at.map((time, index) => (index % 2 ? { session, sender: 'agent', text: `${session} ${index}`, time } : { session, sender: 'user', text: `${session} ${index}`, time, id: `${session}-${index}` }))
}

describe('the line where the memory was updated', () => {
  it('says who updated it, with no time in its sentence, its time under it, and the day’s label above it where the day changes', async () => {
    const said = [...run('s-a', ['2026-12-11T21:00:00+08:00', '2026-12-11T21:01:00+08:00']), ...run('s-b', ['2026-12-12T09:00:00+08:00', '2026-12-12T09:01:00+08:00']), ...run('s-c', ['2026-12-12T20:00:00+08:00', '2026-12-12T20:01:00+08:00'])]
    const { root, mounted } = await app((made) => {
      made.world.messages = {
        session: 'open',
        messages: [{ id: 't1', sender: 'user', text: 'Morning.', time: '2026-12-13T10:02:00+08:00' }],
        earlier: {
          messages: [...said].reverse(),
          sessions: {
            's-a': { consolidation: 'done', wrapped_up_at: '2026-12-12T04:00:00+08:00', wrapped_up_by: 'schedule' },
            's-b': { consolidation: 'done', wrapped_up_at: '2026-12-12T10:12:00+08:00', wrapped_up_by: 'user' },
            's-c': { consolidation: 'pending', wrapped_up_at: AT_FOUR, wrapped_up_by: 'schedule' },
          },
          before: null,
        },
      }
    })
    const ends = [...root.querySelectorAll('[data-testid=session-end]')].map((end) => ({
      says: end.querySelector('[data-testid=session-says]')?.textContent?.trim(),
      stamp: end.querySelector('[data-testid=stamp] time')?.textContent,
      datetime: end.querySelector('[data-testid=stamp] time')?.getAttribute('datetime'),
      day: end.querySelector('[data-testid=day]') !== null,
    }))
    const days = text(root, '[data-testid=day]').length
    mounted.unmount()
    const at = (iso: string) => clockTime(new Date(iso), undefined, false)
    expect(ends).toEqual([
      { says: 'Memory updated automatically', stamp: at('2026-12-12T04:00:00+08:00'), datetime: new Date('2026-12-12T04:00:00+08:00').toISOString(), day: expect.any(Boolean) },
      { says: 'Memory updated by you', stamp: at('2026-12-12T10:12:00+08:00'), datetime: new Date('2026-12-12T10:12:00+08:00').toISOString(), day: expect.any(Boolean) },
      { says: 'Updating memory…', stamp: at(AT_FOUR), datetime: new Date(AT_FOUR).toISOString(), day: expect.any(Boolean) },
    ])
    for (const end of ends) expect(end.says).not.toMatch(/\d\d:\d\d|December/)
    // One label for each day that begins, across the whole conversation,
    // plaques among it: the 11th, the 12th, the 13th, in the device's zone.
    const dayKeys = new Set(['2026-12-11T21:00:00+08:00', '2026-12-12T04:00:00+08:00', '2026-12-12T09:00:00+08:00', '2026-12-12T10:12:00+08:00', '2026-12-12T20:00:00+08:00', AT_FOUR, '2026-12-13T10:02:00+08:00'].map((iso) => new Date(iso).toDateString()))
    expect(days).toBe(dayKeys.size)
  })

  it('says only that it was updated where the memory keeps no one, and no time where none was given', async () => {
    const { root, mounted } = await app((made) => {
      made.world.messages = {
        session: 'open',
        messages: [{ id: 't1', sender: 'user', text: 'Morning.', time: '2026-12-13T10:02:00+08:00' }],
        earlier: { messages: [...run('s-z', [AT_FOUR, AT_FOUR])].reverse(), sessions: { 's-z': { consolidation: 'done', wrapped_up_at: null } }, before: null },
      }
    })
    const says = text(root, '[data-testid=session-end] [data-testid=session-says]')
    const stamps = root.querySelectorAll('[data-testid=session-end] [data-testid=stamp]').length
    mounted.unmount()
    expect(says).toEqual(['Memory updated'])
    expect(stamps).toBe(0)
  })

  it('keeps the failed line and the line after a retry word for word, with their times in the sentence', () => {
    const when = sessionWhen(AT_FOUR, 'Asia/Singapore')
    expect(W.unsaved.line(when)).toBe('The memory update of Sunday 13 December at 04:00 failed.')
    expect(W.unsaved.retried(when)).toBe('Retrying the memory update of Sunday 13 December at 04:00.')
    expect([W.unsaved.retry, W.unsaved.retrying]).toEqual(['Retry', 'Retrying…'])
  })
})

describe('"Update now", in the App', () => {
  const opened = (made: NonNullable<typeof held.fake>) => {
    made.world.messages = { session: 's1', messages: [{ id: 'm1', sender: 'user', text: 'Plan Saturday.', time: '2026-12-13T09:00:00+08:00' }] }
    made.world.memory = { latest: 'done', updated_at: AT_FOUR, day_start_hour: 4, next_update_at: '2026-12-14T04:00:00+08:00' }
  }

  it('asks first, and Cancel leaves everything as it was', async () => {
    const { root, mounted, made } = await app(opened)
    const before = made.calls.newSession
    ;(root.querySelector('#update-now') as HTMLButtonElement).click()
    await flush()
    const asked = { sheet: root.querySelector('#update-question') !== null, focus: document.activeElement?.id, box: (root.querySelector('[data-testid=composer]') as HTMLElement).style.display }
    ;(root.querySelector('#update-cancel') as HTMLButtonElement).click()
    await flush()
    const after = { sheet: root.querySelector('#update-question'), focus: document.activeElement?.id, calls: made.calls.newSession - before }
    mounted.unmount()
    expect(asked).toEqual({ sheet: true, focus: 'update-cancel', box: 'none' })
    expect(after).toEqual({ sheet: null, focus: 'update-now', calls: 0 })
  })

  it('updates the memory through the route New session calls, says so while it works, and counts from it once it is done', async () => {
    const { root, mounted, made } = await app(opened)
    const before = made.calls.newSession
    ;(root.querySelector('#update-now') as HTMLButtonElement).click()
    await flush()
    made.world.messages = { session: null, messages: [] }
    // The memory's tasks of the update are still working.
    made.world.memory = { latest: 'pending', updated_at: AT_FOUR, day_start_hour: 4, next_update_at: '2026-12-14T04:00:00+08:00' }
    ;(root.querySelector('#update-go') as HTMLButtonElement).click()
    await flush()
    const top = () => ({
      line: eye(root.querySelector('[data-testid=memory-line]')),
      control: root.querySelector('#update-now'),
    })
    const working = { calls: made.calls.newSession - before, ...top() }
    // A message of the user's comes while it works: still no Update now.
    made.store.state.server = [{ id: 'm2', sender: 'user', text: 'And Sunday.', time: new Date().toISOString() }]
    await flush()
    const stillWorking = top()
    made.world.memory = { latest: 'done', updated_at: new Date().toISOString(), day_start_hour: 4, next_update_at: '2026-12-14T04:00:00+08:00' }
    await made.store.readMemory()
    await flush()
    const doneNow = top()
    made.store.state.server = []
    mounted.unmount()
    expect(working).toEqual({ calls: 1, line: 'Updating memory…', control: null })
    expect(stillWorking.control).toBeNull()
    expect(doneNow.line).toBe('Updated just now')
    expect(doneNow.control).not.toBeNull()
  })

  // The App with things quoted in the box, and an update of the memory that is
  // under way until the test lets it end.
  async function updating(...quoted: string[]) {
    const { root, mounted, made } = await app(opened)
    quoted.forEach((words, at) => made.store.quoted.quote({ panel: 'one', number: at + 1, revision: 1, words, file: null, asks: { suggestion: null }, answer: '', accepted: null }))
    let end = () => {}
    vi.spyOn(made.api, 'newSession').mockReturnValueOnce(new Promise((resolve) => (end = () => resolve({ ok: true, data: { wrapped_up: 's1' } }))))
    ;(root.querySelector('#update-now') as HTMLButtonElement).click()
    await flush()
    ;(root.querySelector('#update-go') as HTMLButtonElement).click()
    await flush()
    const fields = [...root.querySelectorAll<HTMLTextAreaElement>('[data-testid=composer] textarea')]
    return {
      fields,
      type: async (field: HTMLTextAreaElement, words: string, caret: number) => {
        field.focus()
        field.value = words
        field.dispatchEvent(new Event('input', { bubbles: true }))
        await nextTick()
        field.setSelectionRange(caret, caret)
      },
      // As a browser has it once a press elsewhere has moved the selection.
      leave: (field: HTMLTextAreaElement) => {
        field.blur()
        field.setSelectionRange(0, 0)
      },
      ends: async () => {
        made.world.messages = { session: null, messages: [] }
        made.world.memory = { latest: 'pending', updated_at: AT_FOUR, day_start_hour: 4, next_update_at: '2026-12-14T04:00:00+08:00' }
        end()
        await flush()
        const at = document.activeElement as HTMLTextAreaElement
        const seen = [root.querySelector('#update-now'), fields.indexOf(at), at.selectionStart, at.selectionEnd]
        mounted.unmount()
        made.store.quoted.state.things = []
        return seen
      },
    }
  }

  it.each([
    ['the message’s own field, among the words there', []],
    ['the first of two answers', ['Which night?', 'Which train?']],
  ])('as it ends leaves the caret where the user is writing: in %s', async (_where, quoted) => {
    const { fields, type, ends } = await updating(...quoted)
    await type(fields[0], 'Friday, by the early train', 8)
    expect(await ends()).toEqual([null, 0, 8, 8])
  })

  it.each([
    ['the message’s own field, among the words there', []],
    ['the first of two answers', ['Which night?', 'Which train?']],
  ])('as it ends gives the caret back where the user left it, once the user has pressed outside the box: in %s', async (_where, quoted) => {
    const { fields, type, leave, ends } = await updating(...quoted)
    await type(fields[0], 'We leave on Monday.', 3)
    leave(fields[0])
    expect(await ends()).toEqual([null, 0, 3, 3])
  })

  it('as it ends gives the caret to the field that is written in next, where the user has been in none', async () => {
    const { ends } = await updating('Which night?', 'Which train?')
    expect(await ends()).toEqual([null, 1, 0, 0])
  })

  it('closes its question when a reply begins, and is held while it is written', async () => {
    const { root, mounted, made } = await app(opened)
    const before = made.calls.newSession
    ;(root.querySelector('#update-now') as HTMLButtonElement).click()
    await flush()
    made.store.state.streaming = true
    await flush()
    const gone = root.querySelector('#update-question')
    ;(root.querySelector('#update-now') as HTMLButtonElement).click()
    await flush()
    const again = root.querySelector('#update-question')
    const held = root.querySelector('#update-now')?.getAttribute('aria-disabled')
    made.store.state.streaming = false
    mounted.unmount()
    expect([gone, again, held]).toEqual([null, null, 'true'])
    expect(made.calls.newSession).toBe(before)
  })

  // A permission request is the browser's modal dialog, over
  // the conversation, so the question stays where it is, under it, and is
  // there to give the focus back to once the request is answered. jsdom has
  // no modal dialog: showModal and close stand in for the browser's. That
  // nothing under the dialog can be pressed is the browser's, driven in
  // Chrome by e2e/modal.mjs.
  it('stays where it is when a permission request comes, and once the request has gone', async () => {
    const kept = { showModal: HTMLDialogElement.prototype.showModal, close: HTMLDialogElement.prototype.close }
    HTMLDialogElement.prototype.showModal = function (this: HTMLDialogElement) {
      this.setAttribute('open', '')
    }
    HTMLDialogElement.prototype.close = function (this: HTMLDialogElement) {
      this.removeAttribute('open')
    }
    try {
      const { root, mounted, made } = await app(opened)
      ;(root.querySelector('#update-now') as HTMLButtonElement).click()
      await flush()
      const seen = () => ({ question: root.querySelector('#update-question') !== null, request: (root.querySelector('dialog[data-testid=request-dialog]') as HTMLDialogElement).open })
      made.world.permissions = [request('r1')]
      await made.store.readPermissions()
      await flush()
      const waiting = seen()
      made.world.permissions = []
      await made.store.readPermissions()
      await flush()
      const gone = seen()
      mounted.unmount()
      expect(waiting).toEqual({ question: true, request: true })
      expect(gone).toEqual({ question: true, request: false })
    } finally {
      HTMLDialogElement.prototype.showModal = kept.showModal
      HTMLDialogElement.prototype.close = kept.close
    }
  })
})
