// A reply drawn as several tiles, as an instant messenger draws a run of
// messages, is still one message: one handle, one name to a screen reader
// and no role of a tile's own, and one time, its tiles appearing as its
// blocks arrive, and a tap on any of them a tap on it. No reply, in any
// state, carries a portrait: the conversation's one is its opening's.

import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { StreamHandlers } from '../../src/lib/api'
import type { Pending } from '../../src/lib/store'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

async function theFake() {
  await import('../../src/app')
  return held.fake!
}

afterEach(() => {
  document.body.innerHTML = ''
})

async function conversation() {
  const fake = await theFake()
  fake.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }
  const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(ConversationView)
  app.mount(root)
  return { fake, root, app }
}

const pending = (status: Pending['status'], reply: string): Pending => ({
  key: 'k-p1',
  id: 'p1',
  text: 'Plan my Friday.',
  status,
  reply,
  failure: null,
  afterWrapUp: false,
  waits: 0,
})

const REPLY = 'The Baptistery opens at 8:15.\n\nThen the Duomo:\n\n1. The dome\n2. The terraces\n\nShall I book the dome?'

describe('a reply of several tiles', () => {
  it('is one message, named once, with one time, and no tile speaks for itself', async () => {
    const { fake, root, app } = await conversation()
    fake.store.state.pending = [pending('answered', REPLY)]
    await nextTick()
    const reply = root.querySelector('[data-testid=agent-message]')!
    const seen = {
      replies: root.querySelectorAll('[data-testid=agent-message]').length,
      handles: reply.querySelectorAll('[data-testid=message-text]').length,
      tiles: [...reply.querySelectorAll('[data-testid=reply-tile]')].map((tile) => tile.textContent?.replace(/\s+/g, ' ').trim()),
      names: reply.querySelector('[data-testid=message-text]')?.textContent?.match(/Rowan: /g)?.length,
      roles: [...reply.querySelectorAll('[data-testid=reply-tile], [data-testid=reply-tile] *')].filter((each) => each.hasAttribute('role') || each.hasAttribute('aria-label')).length,
      stamps: reply.querySelectorAll('[data-testid=stamp]').length,
      said: reply.querySelector('[data-testid=message-text]')?.textContent?.replace(/\s+/g, ' ').trim(),
    }
    app.unmount()
    fake.store.state.pending = []
    expect(seen).toEqual({
      replies: 1,
      handles: 1,
      tiles: ['The Baptistery opens at 8:15.', 'Then the Duomo: The dome The terraces', 'Shall I book the dome?'],
      names: 1,
      roles: 0,
      stamps: 1,
      said: 'Rowan: The Baptistery opens at 8:15. Then the Duomo: The dome The terraces Shall I book the dome?',
    })
  })

  it('draws a tile only once its kind is sure, and keeps one typing indicator after the last tile and in none', async () => {
    const { fake, root, app } = await conversation()
    const grown: Array<{ tiles: number; after: boolean }> = []
    const indicators = new Set<Element | null>()
    for (const text of ['', 'The Baptistery', 'The Baptistery opens at 8:15.\n\nThen the Duomo:\n\n1. The do', 'The Baptistery opens at 8:15.\n\nThen the Duomo:\n\n1. The dome\n', REPLY]) {
      fake.store.state.pending = [pending('streaming', text)]
      await nextTick()
      const indicator = root.querySelector('[data-testid=agent-message] [data-testid=replying]')
      indicators.add(indicator)
      grown.push({
        tiles: root.querySelectorAll('[data-testid=agent-message] [data-testid=reply-tile]').length,
        after: indicator?.closest('[data-testid=reply-tile], [data-testid=reply-text]') === null && indicator?.parentElement?.lastElementChild === indicator,
      })
    }
    fake.store.state.pending = [pending('answered', REPLY)]
    await nextTick()
    const whole = root.querySelectorAll('[data-testid=agent-message] [data-testid=reply-tile]').length
    app.unmount()
    fake.store.state.pending = []
    expect(grown).toEqual([
      { tiles: 0, after: true },
      { tiles: 0, after: true },
      { tiles: 2, after: true },
      { tiles: 2, after: true },
      { tiles: 2, after: true },
    ])
    expect(indicators.size).toBe(1)
    expect(whole).toBe(3)
  })

  it('opens the reply’s menu by a tap on any of its tiles, and the same tap closes it', async () => {
    const { fake, root, app } = await conversation()
    fake.world.messages = {
      session: 's1',
      messages: [
        { id: null, sender: 'agent', text: REPLY, time: '2026-12-13T21:16:00+08:00' },
        { id: 'a1', sender: 'user', text: 'Plan my Friday.', time: '2026-12-13T21:15:00+08:00' },
      ],
    }
    await fake.store.readMessages()
    await nextTick()
    const second = root.querySelectorAll('[data-testid=agent-message] [data-testid=reply-tile]')[1] as HTMLElement
    second.querySelector('p')!.click()
    await nextTick()
    const opened = root.querySelector('[data-testid=agent-message] [data-testid=message-menu]') !== null
    second.click()
    await nextTick()
    const closed = root.querySelector('[data-testid=message-menu]') === null
    app.unmount()
    expect({ opened, closed }).toEqual({ opened: true, closed: true })
  })

  it('draws a reply of a link’s definition alone in one tile that holds its words', async () => {
    const { fake, root, app } = await conversation()
    fake.store.state.pending = [pending('answered', '[1]: https://example.com/a')]
    await nextTick()
    const reply = [...root.querySelectorAll('[data-testid=agent-message]')].at(-1)!
    const drawn = [...reply.querySelectorAll('[data-testid=reply-tile]')].map((tile) => tile.textContent?.trim())
    app.unmount()
    fake.store.state.pending = []
    expect(drawn).toEqual(['[1]: https://example.com/a'])
  })
})

describe('a reply, in every state', () => {
  it('holds no portrait, whole, empty, arriving or read back from an earlier session, and the opening holds the conversation’s one', async () => {
    const { fake, root, app } = await conversation()
    fake.world.messages = {
      session: 's2',
      messages: [
        { id: null, sender: 'agent', text: '', time: '2026-12-13T21:18:00+08:00' },
        { id: 'a2', sender: 'user', text: 'And Saturday?', time: '2026-12-13T21:17:00+08:00' },
        { id: null, sender: 'agent', text: REPLY, time: '2026-12-13T21:16:00+08:00' },
        { id: 'a1', sender: 'user', text: 'Plan my Friday.', time: '2026-12-13T21:15:00+08:00' },
      ],
      earlier: { messages: [{ session: 's1', sender: 'agent', text: 'Good morning.', time: '2026-12-12T09:00:00+08:00' }], sessions: {}, before: null },
    }
    await fake.store.readMessages()
    fake.store.state.pending = [pending('streaming', 'The Baptistery opens at 8:15.\n\n')]
    await nextTick()
    const kind = (reply: Element) =>
      reply.closest('[data-testid=earlier]') ? 'earlier' : reply.querySelector('[data-testid=empty-reply]') ? 'empty' : reply.querySelector('[data-testid=replying]') ? 'arriving' : 'whole'
    const seen = {
      replies: [...root.querySelectorAll('[data-testid=agent-message]')].map(kind),
      portraits: root.querySelectorAll('[data-testid=agent-message] [data-testid=agent-portrait]').length,
      opening: root.querySelectorAll('[data-testid=opening] [data-testid=agent-portrait]').length,
    }
    app.unmount()
    fake.store.state.pending = []
    expect(seen).toEqual({ replies: ['earlier', 'whole', 'empty', 'arriving'], portraits: 0, opening: 1 })
  })
})

describe('a portrait drawn later', () => {
  it('drawn after the photo failed to load in another portrait, shows the initial and asks for the photo no more until the next refresh', async () => {
    const fake = await theFake()
    fake.world.photo = 'd'.repeat(32)
    fake.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: 'd'.repeat(32) }
    const { default: AgentPortrait } = await import('../../src/components/AgentPortrait.vue')
    const drawn = (size: string) => {
      const root = document.createElement('div')
      document.body.append(root)
      const app = createApp(AgentPortrait, { name: 'Rowan', size })
      app.mount(root)
      return { root, app }
    }
    const top = drawn('top')
    top.root.querySelector('img[data-testid=portrait-photo]')!.dispatchEvent(new Event('error'))
    await nextTick()
    const request = drawn('request')
    const after = request.root.querySelector('img[data-testid=portrait-photo]')
    await fake.store.refresh()
    await nextTick()
    const refreshed = [top, request].map(({ root }) => root.querySelector('img[data-testid=portrait-photo]')?.getAttribute('src'))
    top.app.unmount()
    request.app.unmount()
    expect(after).toBeNull()
    expect(refreshed).toEqual([`/api/agent-photo?v=${'d'.repeat(32)}`, `/api/agent-photo?v=${'d'.repeat(32)}`])
  })
})

describe('a photo that failed to load', () => {
  it('is asked for again when this device sets the same file again', async () => {
    const fake = await theFake()
    fake.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: 'e'.repeat(32) }
    const { default: AgentPortrait } = await import('../../src/components/AgentPortrait.vue')
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp(AgentPortrait, { name: 'Rowan', size: 'top' })
    app.mount(root)
    root.querySelector('img[data-testid=portrait-photo]')!.dispatchEvent(new Event('error'))
    await nextTick()
    const failed = root.querySelector('img[data-testid=portrait-photo]')
    fake.store.photoChanged('e'.repeat(32))
    await nextTick()
    const again = root.querySelector('img[data-testid=portrait-photo]')?.getAttribute('src')
    app.unmount()
    expect(failed).toBeNull()
    expect(again).toBe(`/api/agent-photo?v=${'e'.repeat(32)}`)
  })
})

describe('a reply in progress, as a tile is added', () => {
  it('keeps its one typing indicator, moved to the new last tile rather than drawn again', async () => {
    const { fake, root, app } = await conversation()
    fake.store.state.pending = [pending('streaming', 'The Baptistery opens at 8:15.')]
    await nextTick()
    const before = root.querySelector('[data-testid=replying]')
    fake.store.state.pending = [pending('streaming', 'The Baptistery opens at 8:15.\n\nThen the Duomo')]
    await nextTick()
    const after = root.querySelector('[data-testid=replying]')
    app.unmount()
    fake.store.state.pending = []
    expect(after).toBe(before)
  })
})

describe('a reply waiting on a permission request', () => {
  // The agent's words before a tool call end with no newline: the next
  // block's "\n\n" comes only once the tool has run. While the request
  // waits for her answer, the words that say why it was made are drawn, as
  // they were at d3f8ef6.
  it('draws the words it said before the request, while the request waits', async () => {
    const { fake, root, app } = await conversation()
    const { request } = await import('./fake')
    fake.store.state.pending = [pending('streaming', 'I’ll look it up now.')]
    fake.store.state.requests.push({ request: request('r-wait'), deadline: Date.now() + 570000, answering: false, sentence: null, offered: false, after: null } as never)
    await nextTick()
    const reply = [...root.querySelectorAll('[data-testid=agent-message]')].at(-1)
    const drawn = reply?.querySelector('[data-testid=reply-text]')?.textContent?.trim() ?? null
    app.unmount()
    fake.store.state.pending = []
    fake.store.state.requests.splice(0)
    expect(drawn).toBe('I’ll look it up now.')
  })
})

describe('a reply whose request has arrived, by its stream', () => {
  const words = (root: Element) => [...root.querySelectorAll('[data-testid=agent-message]')].at(-1)?.querySelector('[data-testid=reply-text]')?.textContent?.trim() ?? null

  // Answered here, or settled by the server in the stream, as when the
  // request is answered on another device or withdrawn.
  for (const how of ['answered here', 'settled in the stream'] as const) {
    it(`draws every word that has arrived at once, and keeps them drawn once the request is ${how}, while its tool runs`, async () => {
      const { fake, root, app } = await conversation()
      const { request, settle } = await import('./fake')
      const id = `r-${how.split(' ')[0]}`
      let handlers: StreamHandlers = {}
      let ran = () => {}
      fake.world.steps.push(async (_id, _text, given) => {
        handlers = given
        given.started?.()
        // The second piece comes within the 100 ms between two drawings.
        given.text?.('I’ll look')
        given.text?.(' it up now.')
        given.permission?.(request(id))
        await new Promise<void>((resolve) => (ran = resolve))
        return { kind: 'reply', text: 'I’ll look it up now.\n\nThe 9:10 is €9.90.', contextTokens: 1, contextWindow: 10 }
      })
      fake.store.send('Check the fare.')
      await settle()
      await nextTick()
      const asked = words(root)
      if (how === 'answered here') await fake.store.answer(id, 'allow')
      else handlers.settled?.({ id, answer: 'allow', by: 'user', withdrawn: null })
      await nextTick()
      const running = { words: words(root), requests: fake.store.state.requests.length }
      ran()
      await settle()
      app.unmount()
      fake.store.state.pending = []
      fake.store.state.notes.splice(0)
      expect({ asked, running }).toEqual({ asked: 'I’ll look it up now.', running: { words: 'I’ll look it up now.', requests: 0 } })
    })
  }
})

describe('a reply whose stream falls quiet', () => {
  // A tool that asks for nothing runs with nothing in the stream, and the
  // words before it end with no newline.
  it('draws what has arrived once nothing more has arrived for a second, and holds what comes after it as before', async () => {
    const { fake, root, app } = await conversation()
    const { settle } = await import('./fake')
    const { QUIET } = await import('../../src/lib/store')
    let more: (piece: string) => void = () => {}
    let done = () => {}
    fake.world.steps.push(async (_id, _text, handlers) => {
      handlers.started?.()
      handlers.text?.('I’ll look it up now.')
      more = (piece) => handlers.text?.(piece)
      await new Promise<void>((resolve) => (done = resolve))
      return { kind: 'reply', text: 'I’ll look it up now.\n\nThe 9:10 from Santa Maria is €9.90.', contextTokens: 1, contextWindow: 10 }
    })
    fake.store.send('Check the fare.')
    await settle()
    const tiles = async () => {
      await nextTick()
      const reply = [...root.querySelectorAll('[data-testid=agent-message]')].at(-1)
      return [...(reply?.querySelectorAll('[data-testid=reply-tile]') ?? [])].map((tile) => tile.textContent?.trim())
    }
    const arrived = await tiles()
    fake.advance(QUIET - 1)
    const almost = await tiles()
    fake.advance(1)
    const quiet = await tiles()
    more('\n\nThe 9:10 from Santa')
    const after = await tiles()
    done()
    await settle()
    app.unmount()
    fake.store.state.pending = []
    expect({ arrived, almost, quiet, after, QUIET }).toEqual({ arrived: [], almost: [], quiet: ['I’ll look it up now.'], after: ['I’ll look it up now.'], QUIET: 1000 })
  })
})
