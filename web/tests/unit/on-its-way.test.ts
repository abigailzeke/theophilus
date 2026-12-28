// A message and its reply on their way, as this device draws them from the
// press on Send to the reply's end: "Sending…" under her message until the
// server says that it is recorded; from then on her message's time, and the
// three dots where his reply will stand, and then under what is drawn of
// it, his words or a card, to its end; and one status, on the page
// throughout, whose words change, and which is there empty before it is
// given any, in a view mounted in the middle of a reply too; and which says
// that a reply is being stopped, and why one was ended, on the device that sent
// its message and on the one that pressed Stop. A message that
// failed, and one a memory update holds, keep their words.

import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Outcome, StreamHandlers } from '../../src/lib/api'
import { W } from '../../src/lib/words'
import { attached } from './attached'
import { named } from './named'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

// The turn of the message last sent ends with its test, since the store is
// the one all of them share.
let unmount = () => {}
let ended = async () => {}
afterEach(async () => {
  vi.useRealTimers()
  await ended()
  unmount()
  const state = held.fake!.store.state
  state.pending = []
  state.requests.splice(0)
  state.notes.splice(0)
  document.body.innerHTML = ''
})

const reply = (text: string): Outcome => ({ kind: 'reply', text, contextTokens: 1, contextWindow: 10 })
// The time the server recorded a reply with, which it says before the reply.
const RECORDED = '2020-01-03T00:04:05.678+08:00'

// How long, in milliseconds, the status stands empty before it is given words.
const STOOD = 100

// The conversation's view, mounted, on a clock that stands still.
async function view() {
  const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(ConversationView)
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
  app.mount(root)
  unmount = () => app.unmount()
  return root
}

// The conversation, with one message sent whose turn the test drives.
async function sent() {
  await import('../../src/app')
  const fake = held.fake!
  const { settle } = await import('./fake')
  fake.store.state.names = named()
  const root = await view()
  vi.advanceTimersByTime(STOOD)
  vi.useRealTimers()
  const status = root.querySelector('[role=status]')
  const before = { status, said: status?.textContent }
  let turn: StreamHandlers = {}
  let end: (outcome: Outcome) => void = () => {}
  fake.world.steps.push((_id, _text, handlers) => {
    turn = handlers
    return new Promise((resolve) => (end = resolve))
  })
  ended = async () => {
    end(reply('Fine.'))
    await settle()
  }
  fake.store.send('Plan my Friday.')
  await nextTick()
  const all = (selector: string) => [...root.querySelectorAll<HTMLElement>(selector)]
  // What is drawn now, of hers and of his.
  const drawn = async (act: () => void = () => {}) => {
    act()
    await settle()
    await nextTick()
    return {
      sending: all('[data-testid=user-message] [data-testid=message-status]').map((each) => each.textContent),
      timed: all('[data-testid=user-message] [data-testid=stamp]').length === 1,
      dots: all('[data-testid=agent-message] [data-slot=typing-dot]').length,
      tiles: all('[data-testid=agent-message] [data-testid=reply-tile]').length,
      cards: all('[data-testid=agent-message] [data-testid=file-card]').length,
      ended: all('[data-testid=agent-message] [data-testid=stamp]').length === 1,
      said: all('[role=status]').map((each) => each.textContent),
    }
  }
  return { fake, before, root, all, drawn, turn: () => turn, end: (outcome: Outcome) => end(outcome) }
}

const REPLYING = ['Rowan is replying']
const PLAN = attached({ id: 'a1b2c3d4e5f60718', name: 'plan.md', media_type: 'text/markdown', bytes: 41, width: null, height: null, direction: 'presented' })

describe('a message on its way', () => {
  it('says that it is sending until the server has it recorded, and from then on shows its time, with the dots on his side', async () => {
    const { drawn, turn } = await sent()
    const none = { tiles: 0, cards: 0, ended: false }
    expect(await drawn()).toEqual({ sending: [W.conversation.sending], timed: false, dots: 0, ...none, said: [W.conversation.sending] })
    // A keep-alive of a stream that is open: heard, and no word of it.
    expect(await drawn(() => turn().heard?.())).toEqual({ sending: [W.conversation.sending], timed: false, dots: 0, ...none, said: [W.conversation.sending] })
    expect(await drawn(() => turn().started?.())).toEqual({ sending: [], timed: true, dots: 3, ...none, said: REPLYING })
  })

  it('that the server never had keeps its failure’s words, with no time and no dots', async () => {
    const { drawn, all, end } = await sent()
    expect(await drawn(() => end({ kind: 'unreachable' }))).toMatchObject({ sending: [], timed: false, dots: 0, said: [''] })
    expect(all('[data-testid=message-failure] p').map((each) => each.textContent?.trim())).toEqual([W.failure.unreachable])
  })

  it('that a memory update holds keeps its own words, with no time and no dots', async () => {
    const { drawn, all, fake } = await sent()
    const held = () => Object.assign(fake.store.state.pending[0], { status: 'waiting', failure: { sentence: W.failure.wrapping_up, action: null } })
    expect(await drawn(held)).toMatchObject({ sending: [], timed: false, dots: 0, said: [''] })
    expect(all('[data-testid=message-failure]').map((each) => [each.dataset.state, each.textContent?.trim()])).toEqual([['waiting', W.failure.wrapping_up]])
  })
})

describe('the dots on his side', () => {
  it('are the reply’s first tile, and give their place to its first words', async () => {
    const { root, drawn, turn, end } = await sent()
    await drawn(() => turn().started?.())
    const typing = root.querySelector('[data-testid=typing]')
    const first = typing?.className.includes('rounded-tl-tile-tail')
    await drawn(() => turn().text?.('The Baptistery opens at 8:15.\n\n'))
    const tiles = [...root.querySelectorAll('[data-testid=reply-text] > *')].map((each) => [each.getAttribute('data-testid'), each.className.includes('rounded-tl-tile-tail')])
    expect(first).toBe(true)
    // What comes next is still on its way, so the dots stand for it.
    expect(tiles).toEqual([['reply-tile', true], ['typing', false]])
    expect(await drawn(() => (turn().recorded?.('agent', RECORDED), end(reply('The Baptistery opens at 8:15.'))))).toMatchObject({ dots: 0, tiles: 1, ended: true, said: [''] })
  })

  it('stand under a card while the reply still arrives, as under his words, and go at its end, when its time comes', async () => {
    const { root, drawn, turn, end } = await sent()
    await drawn(() => turn().started?.())
    expect(await drawn(() => turn().file?.(PLAN))).toMatchObject({ dots: 3, cards: 1, tiles: 0, ended: false, said: REPLYING })
    const parts = () => [...root.querySelectorAll('[data-testid=agent-message] :is([data-testid=reply-tile], [data-testid=file-card], [data-testid=typing])')].map((each) => each.getAttribute('data-testid'))
    expect(parts()).toEqual(['file-card', 'typing'])
    // They follow a card, and so are no reply's first tile.
    expect(root.querySelector('[data-testid=typing]')?.className.includes('rounded-tl-tile-tail')).toBe(false)
    expect(await drawn(() => turn().text?.('Here is the plan.\n\n'))).toMatchObject({ dots: 3, cards: 1, tiles: 1, ended: false })
    expect(parts()).toEqual(['reply-tile', 'file-card', 'typing'])
    expect(await drawn(() => (turn().recorded?.('agent', RECORDED), end(reply('Here is the plan.'))))).toMatchObject({ dots: 0, cards: 1, tiles: 1, ended: true, said: [''] })
  })

  it('stand under a reply of a card alone, whose time comes once it has ended', async () => {
    const { drawn, turn, end } = await sent()
    await drawn(() => turn().started?.())
    expect(await drawn(() => turn().file?.(PLAN))).toMatchObject({ dots: 3, cards: 1, ended: false })
    expect(await drawn(() => (turn().recorded?.('agent', RECORDED), end(reply(''))))).toMatchObject({ dots: 0, cards: 1, tiles: 0, ended: true, said: [''] })
  })

  it('give way to a permission request, under his words and under a card, and stand again once it is settled', async () => {
    const { drawn, turn } = await sent()
    const { request } = await import('./fake')
    await drawn(() => turn().started?.())
    expect(await drawn(() => turn().permission?.(request('r-1')))).toMatchObject({ dots: 0, said: REPLYING })
    expect(await drawn(() => turn().settled?.({ id: 'r-1', answer: 'allow', by: 'user', withdrawn: null }))).toMatchObject({ dots: 3, said: REPLYING })
    await drawn(() => turn().file?.(PLAN))
    expect(await drawn(() => turn().permission?.(request('r-3')))).toMatchObject({ dots: 0, cards: 1, said: REPLYING })
    expect(await drawn(() => turn().settled?.({ id: 'r-3', answer: 'allow', by: 'user', withdrawn: null }))).toMatchObject({ dots: 3, cards: 1 })
  })

  it('stand with no time in the menu that a tap on them opens, until the reply has its own', async () => {
    const { root, drawn, turn, end } = await sent()
    await drawn(() => (turn().started?.(), turn().text?.('It opens at 8:15.\n\n')))
    const menu = () => [...root.querySelectorAll('[data-testid=agent-message] [data-testid=message-menu] > *')].map((each) => each.getAttribute('datetime') ?? each.textContent?.trim())
    await drawn(() => root.querySelector<HTMLElement>('[data-testid=agent-message] [data-testid=message-text]')?.click())
    expect(menu()).toEqual([W.log.whatHappened])
    await drawn(() => (turn().recorded?.('agent', RECORDED), end(reply('It opens at 8:15.'))))
    expect(menu()).toEqual(['2020-01-02T16:04:05.678Z', W.log.whatHappened])
  })

  it('give way to the App’s own words where the reply was empty, with no time under them or in their menu, since it has no record', async () => {
    const { root, all, drawn, turn, end } = await sent()
    await drawn(() => turn().started?.())
    expect(await drawn(() => end(reply('')))).toMatchObject({ timed: true, dots: 0, tiles: 0, cards: 0, ended: false, said: [''] })
    expect(all('[data-testid=empty-reply]').map((each) => each.textContent)).toEqual([W.conversation.emptyReply])
    await drawn(() => root.querySelector<HTMLElement>('[data-testid=agent-message] [data-testid=message-text]')?.click())
    expect(all('[data-testid=agent-message] [data-testid=message-menu] > *').map((each) => each.textContent?.trim())).toEqual([W.log.whatHappened])
  })

  it('come and go with one status, on the page before her message and after the reply, and never inside the words that are busy', async () => {
    const { before, root, drawn, turn, end } = await sent()
    const { request } = await import('./fake')
    const seen = new Set<Element | null>([before.status])
    expect(before.said).toBe('')
    const look = () => {
      const status = root.querySelector('[role=status]')
      expect(status?.closest('[aria-busy]')).toBeNull()
      seen.add(status)
    }
    look()
    for (const act of [
      () => turn().started?.(),
      () => turn().text?.('I’ll look it up.'),
      () => turn().permission?.(request('r-2')),
      () => turn().settled?.({ id: 'r-2', answer: 'allow', by: 'user', withdrawn: null }),
      () => turn().text?.('\n\nThe dome is free on Friday.\n\n'),
    ]) {
      await drawn(act)
      look()
    }
    expect((await drawn(() => end(reply('I’ll look it up.\n\nThe dome is free on Friday.')))).said).toEqual([''])
    look()
    expect([...seen]).toEqual([before.status])
  })
})

describe('the status of a message whose reply is ended', () => {
  const ended = (text: string): Outcome => ({ ...reply(text), ended: 'stopped' }) as Outcome
  const T = ['2026-12-25T10:00:00.000+08:00', '2026-12-25T10:00:01.000+08:00', '2026-12-25T10:00:02.000+08:00']
  // The message as the server has it, with what it kept of the reply.
  const asked = (id: string, text: string, why: string | null = null) => ({ id, sender: 'user' as const, text, time: T[0], ended: why })
  const kept = { id: null, sender: 'agent' as const, text: 'The dome', time: T[1], ended: 'stopped' }

  it.each([
    ['something was kept', 'The dome', W.ended.kept.stopped],
    ['nothing was kept', '', W.ended.nothingKept.stopped],
  ])('says why on the device that sent it, where %s, and nothing else alarms', async (_name, text, line) => {
    const { root, drawn, turn, end } = await sent()
    await drawn(() => turn().started?.())
    if (text) await drawn(() => turn().text?.(text))
    expect((await drawn(() => end(ended(text)))).said).toEqual([line])
    expect(root.querySelector('[data-testid=message-failure] p, [data-testid=reply-ended]')?.textContent?.trim()).toBe(line)
    expect(root.querySelector('[role=alert]')).toBeNull()
  })

  it('goes on saying it once the server’s own message is drawn, and no more once another is on its way, from here or from elsewhere', async () => {
    const { fake, drawn, turn, end } = await sent()
    const { id } = fake.store.state.pending[0]
    await drawn(() => turn().text?.('The dome'))
    await drawn(() => end(ended('The dome')))
    fake.world.messages = { session: 's1', messages: [kept, asked(id, 'Plan my Friday.')] }
    await fake.store.readMessages()
    expect(fake.store.state.pending).toEqual([])
    expect((await drawn()).said).toEqual([W.ended.kept.stopped])
    fake.world.messages = { session: 's1', messages: [asked('b1', 'And Saturday?'), kept, asked(id, 'Plan my Friday.')], answering: 'b1' }
    await fake.store.readMessages()
    expect((await drawn()).said).toEqual(REPLYING)
    fake.world.messages = { session: 's1', messages: [{ ...kept, text: 'Free.', time: T[2], ended: null }, asked('b1', 'And Saturday?'), kept, asked(id, 'Plan my Friday.')] }
    await fake.store.readMessages()
    expect((await drawn()).said).toEqual([''])
    fake.store.state.server = []
    fake.world.messages = { session: 's1', messages: [] }
  })

  // Each thing that the status says from now on, in turn.
  function saying(root: HTMLElement) {
    const status = root.querySelector('[data-testid=conversation-status]')!
    const said = [status.textContent]
    new MutationObserver(() => {
      if (said.at(-1) !== status.textContent) said.push(status.textContent)
    }).observe(status, { childList: true, characterData: true, subtree: true })
    return said
  }

  it.each([
    ['something was kept', 'The dome', W.ended.kept.stopped],
    ['nothing was kept', '', W.ended.nothingKept.stopped],
  ])('says that it is being stopped, and then why, once each, on the device that sent it, where %s', async (_name, text, line) => {
    const { fake, root, drawn, turn, end } = await sent()
    const said = saying(root)
    await drawn(() => void fake.store.stop())
    await drawn(() => turn().started?.())
    if (text) await drawn(() => turn().text?.(text))
    await drawn(() => end(ended(text)))
    // As the messages are read again, and as nothing changes.
    await drawn(() => void fake.store.refresh())
    expect(said).toEqual([W.conversation.sending, 'Stopping…', line])
  })

  it('says the same on the device that pressed Stop on another’s, and why on no other that only reads', async () => {
    await import('../../src/app')
    const fake = held.fake!
    fake.store.state.names = named()
    const seen = []
    for (const presses of [true, false]) {
      fake.world.messages = { session: 's1', messages: [asked('b1', 'Plan my Friday.')], answering: 'b1' }
      await fake.store.readMessages()
      const root = await view()
      vi.advanceTimersByTime(STOOD)
      vi.useRealTimers()
      await nextTick()
      const said = saying(root)
      if (presses) await fake.store.stop()
      await nextTick()
      fake.world.messages = { session: 's1', messages: [asked('b1', 'Plan my Friday.', 'stopped')] }
      await fake.store.readMessages()
      await fake.store.readMessages()
      await nextTick()
      seen.push([said, root.querySelector('[data-testid=reply-ended]')?.textContent?.trim()])
      unmount()
    }
    fake.store.state.server = []
    fake.world.messages = { session: 's1', messages: [] }
    const why = W.ended.nothingKept.stopped
    expect(seen).toEqual([
      [[...REPLYING, 'Stopping…', why], why],
      [[...REPLYING, ''], why],
    ])
  })

  it('says nothing of one that the server’s messages tell of, as on another device or after a reload', async () => {
    await import('../../src/app')
    const fake = held.fake!
    fake.store.state.names = named()
    fake.world.messages = { session: 's1', messages: [kept, asked('b1', 'Plan my Friday.')], answering: null }
    await fake.store.readMessages()
    const root = await view()
    vi.advanceTimersByTime(STOOD)
    await nextTick()
    const seen = [root.querySelector('[data-testid=reply-ended]')?.textContent, root.querySelector('[data-testid=conversation-status]')?.textContent]
    fake.store.state.server = []
    fake.world.messages = { session: 's1', messages: [] }
    expect(seen).toEqual([W.ended.kept.stopped, ''])
  })
})

describe('the status of a view mounted in the middle of a reply', () => {
  // The view left and come back to, as for the log, Settings or Files, or
  // opened again with the App.
  async function back() {
    const { drawn, turn, end } = await sent()
    await drawn(() => turn().started?.())
    unmount()
    const root = await view()
    const status = root.querySelector('[data-testid=conversation-status]')
    const said = async (milliseconds: number) => {
      vi.advanceTimersByTime(milliseconds)
      await nextTick()
      return status?.isConnected && status.textContent
    }
    return { status, said, end }
  }

  it('is on the page, empty, before it says who is replying, and says nothing once the reply has ended', async () => {
    const { status, said, end } = await back()
    expect(status?.textContent).toBe('')
    expect(await said(0)).toBe('')
    expect(await said(STOOD - 1)).toBe('')
    expect(await said(1)).toBe('Rowan is replying')
    vi.useRealTimers()
    end(reply('Fine.'))
    await vi.waitFor(() => expect(status?.textContent).toBe(''))
  })

  it('leaves no wait behind when the view is left before it speaks', async () => {
    await back()
    expect(vi.getTimerCount()).toBe(1)
    unmount()
    expect(vi.getTimerCount()).toBe(0)
  })
})
