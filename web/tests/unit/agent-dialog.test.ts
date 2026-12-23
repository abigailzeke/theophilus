// The agent's dialog in the App, as jsdom sees it: opened by the agent's
// portrait at the top of the conversation, a button named for it, once the
// bio is answered, or 400 ms after the press, and over the conversation
// alone; its portrait, its name, which names it, the controls of its photo
// and its bio, in order; the bio read at each press, and never before,
// drawn under its heading as the reader draws Markdown, the profile's own
// headings under that one; each state of the reading in its own sentence,
// and Retry, which reads it again and gives the focus to the heading; a
// photo changed here in every portrait at once; and, once it closes, the
// focus on the portrait, where the browser leaves it on the page too. How
// it looks, and what a browser alone does, is held by e2e/agent.mjs.

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Result } from '../../src/lib/api'
import { OPENS_WITHIN } from '../../src/lib/bio'
import { isolated, W } from '../../src/lib/words'
import { heard } from './forms'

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
  await new Promise((resolve) => setTimeout(resolve, 2))
}
// Past the longest a press waits for the bio.
const pastTheWait = async () => {
  await new Promise((resolve) => setTimeout(resolve, OPENS_WITHIN + 20))
  await flush()
}

const PROFILE = '## Facts\n\n- Rowan keeps Ines’s diary.\n- Rowan writes <b>short</b> letters.\n\n## State\n\nNothing recorded.'

// The browser's modal dialog, as far as the App needs it here: it gives no
// focus back, as a browser where a tap focuses nothing gives none.
const kept = { showModal: HTMLDialogElement.prototype.showModal, close: HTMLDialogElement.prototype.close }
beforeEach(() => {
  HTMLDialogElement.prototype.showModal = function (this: HTMLDialogElement) {
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close = function (this: HTMLDialogElement) {
    if (!this.open) return
    this.removeAttribute('open')
    this.dispatchEvent(new Event('close'))
  }
})
let mounted: ReturnType<typeof createApp> | null = null
afterEach(() => {
  mounted?.unmount()
  mounted = null
  HTMLDialogElement.prototype.showModal = kept.showModal
  HTMLDialogElement.prototype.close = kept.close
  document.body.innerHTML = ''
})

async function app() {
  await import('../../src/app')
  const made = held.fake!
  made.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }
  made.world.photo = null
  made.world.messages = { session: 's1', messages: [], first_words: false }
  made.world.profile = { profile: PROFILE }
  made.world.profileAnswers.length = 0
  made.world.profilesRead = 0
  window.matchMedia = ((query: string) => ({ matches: query.includes('hover') || query.includes('fine'), media: query })) as unknown as typeof window.matchMedia
  // The fake's names are Agent and User's.
  made.api.names = async () => ({ ok: true, data: { confirmed: true, agent: 'Rowan', user: 'Ines', photo: made.world.photo } })
  const { default: App } = await import('../../src/App.vue')
  const root = document.createElement('div')
  document.body.append(root)
  mounted = createApp(App)
  mounted.mount(root)
  await flush()
  const find = (testid: string) => root.querySelector(`[data-testid=${testid}]`)
  const portrait = () => root.querySelector('#open-agent') as HTMLButtonElement
  const open = async () => {
    portrait().click()
    await flush()
  }
  const says = (testid: string) => find(testid)?.textContent?.replace(/\s+/g, ' ').trim() ?? null
  // The next answer of the bio, held until the test gives it.
  const holdAnswer = () => {
    let answer: (result: Result<unknown>) => void = () => {}
    made.world.profileAnswers.push(new Promise((resolve) => (answer = resolve)))
    return (result: Result<unknown>) => answer(result)
  }
  return { root, made, find, portrait, open, says, holdAnswer, dialog: find('agent-dialog') as HTMLDialogElement }
}

describe('the agent’s dialog', () => {
  it('opens from the agent at the top, one button named for it and by the agent, the portrait in it, which reads nothing until it is pressed', async () => {
    const { made, portrait, open, dialog, find } = await app()
    const control = { tag: portrait().tagName, name: heard(portrait())?.startsWith(`${W.header.openAgent}: Rowan`), opens: portrait().getAttribute('aria-haspopup'), holds: portrait().firstElementChild?.getAttribute('data-size') }
    const before = [dialog.open, made.world.profilesRead]
    await open()
    expect({ control, before }).toEqual({ control: { tag: 'BUTTON', name: true, opens: 'dialog', holds: 'top' }, before: [false, 0] })
    expect([dialog.open, made.world.profilesRead, document.getElementById(dialog.getAttribute('aria-labelledby') ?? '')?.querySelector('bdi')?.textContent, document.activeElement === find('agent-name')]).toEqual([true, 1, 'Rowan', true])
  })

  it('holds the portrait, the name, the photo’s controls and the bio, in this order', async () => {
    const { open, dialog, find } = await app()
    await open()
    const parts = ['agent-close', 'agent-portrait', 'agent-name', 'photo-control', 'agent-bio'].map((testid) => dialog.querySelector(`[data-testid=${testid}]`))
    expect(parts.every((part) => part !== null)).toBe(true)
    expect(parts.slice(1).every((part, at) => Boolean(parts[at]!.compareDocumentPosition(part!) & Node.DOCUMENT_POSITION_FOLLOWING))).toBe(true)
    expect([dialog.querySelector('[data-testid=agent-portrait]')?.getAttribute('data-size'), find('photo-control')?.textContent?.trim(), find('names-hint')]).toEqual(['dialog', W.photo.choose, null])
  })

  it('draws the bio as Markdown under its heading, the profile’s own headings under that one, no tag of its own an element, and nothing to change it by', async () => {
    const { open, find } = await app()
    await open()
    const bio = find('agent-bio')!
    expect([...bio.querySelectorAll('h1, h2, h3, h4, h5, h6')].map((heading) => [heading.tagName, heading.textContent])).toEqual([['H3', W.agent.bio], ['H4', 'Facts'], ['H4', 'State']])
    expect([...bio.querySelectorAll('li')].map((line) => line.textContent)).toEqual(['Rowan keeps Ines’s diary.', 'Rowan writes <b>short</b> letters.'])
    expect(bio.querySelectorAll('b, button, input, textarea, [contenteditable]').length).toBe(0)
  })

  it('reads the bio again each time it opens', async () => {
    const { made, open, find, says } = await app()
    await open()
    ;(find('agent-close') as HTMLButtonElement).click()
    await flush()
    made.world.profile = { profile: '## Facts\n\n- Rowan keeps the accounts.' }
    await open()
    expect([made.world.profilesRead, says('bio-text')]).toEqual([2, 'Facts Rowan keeps the accounts.'])
  })

  it('opens once the bio is answered, whole, whether with a profile, with none or with a failure', async () => {
    const { open, find, dialog, holdAnswer } = await app()
    const seen: string[] = []
    const answers: Array<Result<unknown>> = [{ ok: true, data: { profile: PROFILE } }, { ok: true, data: { profile: null } }, { ok: false, kind: 'unreachable' }]
    for (const result of answers) {
      const answer = holdAnswer()
      await open()
      const before = dialog.open
      let loaded = false
      const watch = new MutationObserver(() => (loaded ||= find('bio-loading') !== null))
      watch.observe(dialog, { childList: true, subtree: true })
      answer(result)
      await flush()
      watch.disconnect()
      seen.push([before, dialog.open, loaded, ['bio-text', 'bio-none', 'bio-failed'].find((testid) => find(testid))].join(' '))
      dialog.close()
      await flush()
    }
    expect(seen).toEqual(['false true false bio-text', 'false true false bio-none', 'false true false bio-failed'])
  })

  it('asks once and opens once for two presses while the first waits', async () => {
    const { made, portrait, open, dialog, holdAnswer } = await app()
    const answer = holdAnswer()
    await open()
    portrait().click()
    answer({ ok: true, data: { profile: PROFILE } })
    await flush()
    const opened = [dialog.open, made.world.profilesRead]
    dialog.close()
    await pastTheWait()
    expect([opened, dialog.open, made.world.profilesRead]).toEqual([[true, 1], false, 1])
  })

  it('does not open over what has come since the press, another view or a permission request', async () => {
    const { made, root, open, dialog, holdAnswer } = await app()
    const after: boolean[] = []
    const profile: Result<unknown> = { ok: true, data: { profile: PROFILE } }
    let answer = holdAnswer()
    await open()
    made.store.state.requests.push({ request: { id: 'r1', tool: 'Bash', input: { command: 'npm test' }, grants: [], seconds_left: 570 }, deadline: 1e9, answering: false, sentence: null, offered: false, after: null } as unknown as (typeof made.store.state.requests)[number])
    await flush()
    answer(profile)
    await flush()
    after.push(dialog.open)
    made.store.state.requests.splice(0)
    await flush()
    after.push(dialog.open)
    answer = holdAnswer()
    await open()
    ;(root.querySelector('#open-settings') as HTMLButtonElement).click()
    await flush()
    answer(profile)
    await flush()
    after.push(dialog.open)
    expect(after).toEqual([false, false, false])
  })

  it('opens 400 ms after the press where no answer is in, saying that it loads, and with no profile yet then says so and what writes one, each in the container that stays, a status', async () => {
    const { open, find, says, holdAnswer, dialog } = await app()
    const answer = holdAnswer()
    await open()
    expect(dialog.open).toBe(false)
    await pastTheWait()
    expect(dialog.open).toBe(true)
    const outcome = find('bio-outcome')
    const loading = [outcome?.getAttribute('role'), says('bio-outcome'), find('bio-text')]
    answer({ ok: true, data: { profile: null } })
    await flush()
    expect(loading).toEqual(['status', W.agent.bioLoading, null])
    expect([find('bio-outcome') === outcome, says('bio-outcome'), find('bio-text'), find('bio-failed')]).toEqual([true, `No bio. Memory updates write it from what you say about ${isolated('Rowan')}.`, null, null])
  })

  it('says why the bio could not be read, and reads it again at Retry, the focus on its heading', async () => {
    const { made, open, find, says } = await app()
    const refused = (error: string): Result<unknown> => ({ ok: false, kind: 'refused', status: 503, error, message: '' })
    made.world.profileAnswers.push(refused('memory_unavailable'), { ok: false, kind: 'unreachable' }, refused('failed'))
    await open()
    const said: Array<string | null> = []
    for (let round = 0; round < 3; round += 1) {
      said.push(find('bio-failed')?.querySelector('[data-slot=alert-description]')?.textContent ?? null)
      expect(find('bio-failed')?.getAttribute('role')).toBe('alert')
      ;(find('bio-failed')?.querySelector('button') as HTMLButtonElement).click()
      await flush()
      expect(document.activeElement?.textContent).toBe(W.agent.bio)
    }
    expect(said).toEqual([W.agent.bioMemory, W.agent.bioUnreachable, W.agent.bioFailed])
    expect([find('bio-failed'), says('bio-text')]).toEqual([null, 'Facts Rowan keeps Ines’s diary. Rowan writes <b>short</b> letters. State Nothing recorded.'])
  })

  it('shows a photo changed here in every portrait at once', async () => {
    const { made, root, open } = await app()
    await open()
    made.store.photoChanged('a'.repeat(32))
    await flush()
    const shown = [...root.querySelectorAll('[data-testid=agent-portrait]')].map((portrait) => [portrait.getAttribute('data-size'), portrait.querySelector('img')?.getAttribute('src')])
    expect(shown.length).toBeGreaterThan(1)
    expect(shown.map(([size]) => size)).toEqual(expect.arrayContaining(['top', 'dialog']))
    expect(shown.every(([, src]) => src === `/api/agent-photo?v=${'a'.repeat(32)}`)).toBe(true)
  })

  it('is held open while the photo is being changed, and says its failure, and then closes', async () => {
    const { made, open, find, dialog } = await app()
    made.store.photoChanged('a'.repeat(32))
    await open()
    let answer: (response: Response) => void = () => {}
    vi.stubGlobal('fetch', () => new Promise<Response>((resolve) => (answer = resolve)))
    ;(find('photo-remove') as HTMLButtonElement).click()
    await flush()
    const close = find('agent-close') as HTMLButtonElement
    const during = close.getAttribute('aria-disabled')
    close.click()
    await flush()
    const still = dialog.open
    answer(new Response(JSON.stringify({ error: 'failed', message: '' }), { status: 500 }))
    await flush()
    const said = [find('photo-control')?.querySelector('[role=alert]')?.textContent, close.getAttribute('aria-disabled')]
    close.click()
    await flush()
    vi.unstubAllGlobals()
    expect({ during, still, said, open: dialog.open }).toEqual({ during: 'true', still: true, said: [W.photo.failed, null], open: false })
  })

  it('closes by its control and by the browser, the focus on the portrait that opened it', async () => {
    const { open, find, dialog, portrait } = await app()
    const after: Array<[boolean, boolean]> = []
    for (const how of ['control', 'browser']) {
      await open()
      if (how === 'control') (find('agent-close') as HTMLButtonElement).click()
      else dialog.close()
      await flush()
      after.push([dialog.open, document.activeElement === portrait()])
    }
    expect(after).toEqual([[false, true], [false, true]])
  })
})
