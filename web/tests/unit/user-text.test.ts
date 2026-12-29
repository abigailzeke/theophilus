// A message of the user's, drawn with a reply's formatting in the one tile
// it is, wherever the conversation draws one: recorded, being sent, held by
// a memory update, failed, sent with files, and an earlier session's. What
// each mark means is held in markdown.test.ts, and the look in a browser,
// by e2e/words.mjs.

import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Pending } from '../../src/lib/store'
import { W } from '../../src/lib/words'
import { attached } from './attached'
import { named } from './named'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

type State = NonNullable<typeof held.fake>['store']['state']
let unmount = () => {}
afterEach(() => {
  unmount()
  document.body.innerHTML = ''
  Object.assign(held.fake!.store.state, { server: [], pending: [], earlier: null })
})

async function conversation(set: (state: State) => void) {
  await import('../../src/app')
  const { state } = held.fake!.store
  state.names = named()
  set(state)
  const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(ConversationView)
  app.mount(root)
  unmount = () => app.unmount()
  await nextTick()
  return root
}

const TYPED = 'The **Duomo**, *early*:\nat `8:15`.\n\n- Water\n- [The site](https://example.com/a)\n\n> Open daily.'
const TIME = '2026-12-21T09:00:00+08:00'
const PLAN = attached({ id: 'd1', name: 'plan.pdf', media_type: 'application/pdf', bytes: 812, width: null, height: null, direction: 'sent' })

const pending = (status: Pending['status'], failure: Pending['failure'] = null): Pending => ({ key: 'k-p1', id: 'p1', text: TYPED, status, reply: '', failure, afterWrapUp: false, waits: 0 })

// Her message as it is drawn: its tiles, and the marks in the first.
function drawn(root: Element) {
  const message = root.querySelector('[data-testid=user-message]')!
  const tiles = [...message.querySelectorAll('[data-testid=message-text]')]
  return {
    tiles: tiles.length,
    marks: ['strong', 'em', 'p > code', 'ul > li', 'li a[target=_blank]', 'blockquote'].map((mark) => tiles[0].querySelectorAll(mark).length),
    said: message.textContent!.match(/You: /g)?.length,
    words: tiles[0].querySelector('p')?.textContent,
  }
}
const FORMATTED = { tiles: 1, marks: [1, 1, 1, 2, 1, 1], said: 1, words: 'The Duomo, early:\nat 8:15.' }

describe('a message of the user’s is one tile with a reply’s formatting', () => {
  it('recorded by the server, from this device or another', async () => {
    expect(drawn(await conversation((state) => (state.server = [{ id: 'm1', sender: 'user', text: TYPED, time: TIME }])))).toEqual(FORMATTED)
  })

  it('being sent, answered, and held by a memory update', async () => {
    const root = await conversation((state) => (state.pending = [pending('sending')]))
    expect(root.querySelector('[data-testid=message-status]')?.textContent).toBe(W.conversation.sending)
    expect(drawn(root)).toEqual(FORMATTED)
    for (const each of [pending('streaming'), pending('waiting', { sentence: W.failure.wrapping_up, action: null })]) {
      held.fake!.store.state.pending = [each]
      await nextTick()
      expect(drawn(root), each.status).toEqual(FORMATTED)
    }
  })

  it('failed, and what is sent again is what was typed, its marks and all', async () => {
    const root = await conversation((state) => (state.pending = [pending('failed', { sentence: W.failure.unreachable, action: 'send_again' })]))
    expect(drawn(root)).toEqual(FORMATTED)
    ;[...root.querySelectorAll('button')].find((button) => button.textContent?.trim() === W.failure.sendAgain)!.click()
    await nextTick()
    expect(held.fake!.store.state.pending.map((each) => each.text)).toEqual([TYPED])
  })

  it('sent with files, under them', async () => {
    expect(drawn(await conversation((state) => (state.server = [{ id: 'm1', sender: 'user', text: TYPED, time: TIME, files: [PLAN] }])))).toEqual(FORMATTED)
  })

  it('of an earlier session', async () => {
    const root = await conversation((state) => {
      state.earlier = { messages: [{ session: 's0', sender: 'user', id: 'e1', text: TYPED, time: TIME }], sessions: { s0: { consolidation: 'done', wrappedUpAt: null, wrappedUpBy: 'user' } }, before: null, loading: false, sentence: null, generation: 1 }
    })
    expect(root.querySelector('[data-testid=earlier] [data-testid=user-message]')).not.toBeNull()
    expect(drawn(root)).toEqual(FORMATTED)
  })
})

// Whose look only WebKit tells: where an item had its own words' direction, it
// drew the mark of one in Arabic or Hebrew over its words, or outside the tile.
describe('the direction of a line of a message of the user’s', () => {
  it('is its own words’, but for an item of a list, whose words stand beside its mark', async () => {
    const root = await conversation((state) => (state.server = [{ id: 'm1', sender: 'user', text: '- نعم\n\nنعم\n\n1. כן\n\n2. > לא', time: TIME }]))
    const said = root.querySelector('[data-testid=user-text]')!
    // An item's words stand in either, by themselves or in what is quoted there.
    expect([...said.querySelectorAll('li')].map((item) => item.querySelector('p, div')!.outerHTML)).toEqual(['<div>نعم</div>', '<p>כן</p>', '<p>לא</p>'])
    expect([...said.classList].filter((name) => name.includes('unicode-bidi'))).toEqual(['prose-p:[unicode-bidi:plaintext]', '[&_div]:[unicode-bidi:plaintext]', 'prose-li:[&_p]:[unicode-bidi:normal]', 'prose-li:[&_div]:[unicode-bidi:normal]'])
  })
})

describe('a tap on a message of the user’s', () => {
  it('opens its menu from any of its words, and leaves a link in it to open', async () => {
    const root = await conversation((state) => (state.server = [{ id: 'm1', sender: 'user', text: TYPED, time: TIME }]))
    const menu = () => root.querySelector('[data-testid=message-menu]') !== null
    const link = root.querySelector<HTMLAnchorElement>('[data-testid=user-message] a')!
    link.addEventListener('click', (event) => event.preventDefault())
    link.click()
    await nextTick()
    const byLink = menu()
    root.querySelector<HTMLElement>('[data-testid=user-message] strong')!.click()
    await nextTick()
    expect({ byLink, byWords: menu() }).toEqual({ byLink: false, byWords: true })
  })
})
