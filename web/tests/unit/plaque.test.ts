// What the request's plaque shows: a
// file write's first lines and all of them on asking, the time left in red
// under a minute and said to a screen reader once a minute is left and at
// once when it has expired, how many more wait beside it, and Deny and
// Allow in their row, Allow in the App's green.

import { createApp, h, nextTick, shallowRef } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import PermissionRequest from '../../src/components/PermissionRequest.vue'
import type { PermissionRequest as Request } from '../../src/lib/api'
import { preview, PREVIEW_LINES } from '../../src/lib/requests'
import type { Shown } from '../../src/lib/store'
import { W } from '../../src/lib/words'
import { request } from './fake'

afterEach(() => {
  document.body.innerHTML = ''
})

function shown(given: Request, deadline = 570000): Shown {
  return { request: given, deadline, answering: false, sentence: null, offered: given.grants.length > 0, after: null }
}

function mount(first: Shown, more = 0) {
  const root = document.createElement('div')
  document.body.append(root)
  const now = shallowRef(0)
  const app = createApp({ render: () => h(PermissionRequest, { shown: first, more, agent: 'Agent', now: now.value, onAnswer: () => {} }) })
  app.mount(root)
  return { root, app, now }
}

const write = (content: string): Request => ({ ...request('w1'), tool: 'Write', input: { file_path: '/Users/sample/Workspace/Florence.md', content } })
const TWELVE = Array.from({ length: 12 }, (_, i) => `line ${i + 1}`).join('\n') + '\n'

describe('a file write, in the request', () => {
  it('shows its first four lines, and all of them under "Show all"', async () => {
    const { root, app } = mount(shown(write(TWELVE)))
    await nextTick()
    const first = root.querySelector('[data-testid=thing-first]')?.textContent
    const more = root.querySelector('[data-testid=thing-more]')
    const summary = more?.querySelector('summary')?.textContent
    const whole = more?.querySelector('pre')?.textContent
    app.unmount()
    expect(first).toBe('line 1↵line 2↵line 3↵line 4')
    expect(summary).toBe('Show all 12 lines')
    expect(whole).toBe(`${TWELVE.trimEnd().split('\n').join('↵')}↵`)
  })

  it('hides its first lines while its whole content is open, and shows them again once it is closed', async () => {
    const { root, app } = mount(shown(write(TWELVE)))
    await nextTick()
    const first = root.querySelector('[data-testid=thing-first]') as HTMLElement
    const more = root.querySelector('[data-testid=thing-more]') as HTMLDetailsElement
    const toggle = async (open: boolean) => {
      more.open = open
      more.dispatchEvent(new Event('toggle'))
      await nextTick()
      return first.style.display
    }
    const seen = [first.style.display, await toggle(true), await toggle(false)]
    app.unmount()
    expect(seen).toEqual(['', 'none', ''])
  })

  it('shows a write of four lines or fewer whole, with nothing to open', async () => {
    const { root, app } = mount(shown(write('one\ntwo\nthree\nfour\n')))
    await nextTick()
    const first = root.querySelector('[data-testid=thing-first]')?.textContent
    const more = root.querySelector('[data-testid=thing-more]')
    app.unmount()
    expect(first).toBe('one↵two↵three↵four')
    expect(more).toBeNull()
  })

  it('counts lines as an editor does, a line feed at the very end starting none', () => {
    expect(PREVIEW_LINES).toBe(4)
    expect(preview('a\nb\nc\nd\ne\n')).toEqual({ first: 'a\nb\nc\nd', lines: 5 })
    expect(preview('a\nb')).toEqual({ first: 'a\nb', lines: 2 })
    expect(preview('')).toEqual({ first: '', lines: 1 })
    expect(preview('a\n\n')).toEqual({ first: 'a\n', lines: 2 })
  })
})

describe('the time left, in the request', () => {
  it('is in red under a minute, and is told to a screen reader once a minute is left, and at once when it has expired', async () => {
    const { root, app, now } = mount(shown(request('r1'), 600000))
    await nextTick()
    const state = () => ({
      time: root.querySelector('[data-testid=request-time]')?.textContent,
      urgent: root.querySelector('[data-testid=request-foot]')?.getAttribute('data-state') === 'urgent',
      polite: root.querySelector('[data-testid=permission-request] > [aria-live="polite"]')?.textContent,
      alert: root.querySelector('[data-testid=permission-request] > [role="alert"]')?.textContent,
    })
    const seen = [state()]
    now.value = 540000
    await nextTick()
    seen.push(state())
    now.value = 541000
    await nextTick()
    seen.push(state())
    now.value = 600000
    await nextTick()
    seen.push(state())
    app.unmount()
    expect(seen).toEqual([
      { time: 'Expires in 10:00', urgent: false, polite: '', alert: '' },
      { time: 'Expires in 1:00', urgent: false, polite: W.request.oneMinute, alert: '' },
      { time: 'Expires in 0:59', urgent: true, polite: W.request.oneMinute, alert: '' },
      { time: 'Expired', urgent: true, polite: '', alert: 'Expired' },
    ])
  })

  it('stands beside how many more requests wait, with the answers beside both', async () => {
    const { root, app } = mount(shown(request('r1')), 2)
    await nextTick()
    const meta = [...(root.querySelector('[data-testid=request-meta]')?.children ?? [])].map((part) => [part.getAttribute('data-testid'), part.textContent])
    const row = root.querySelector('[data-testid=request-row]')
    const answers = [...(row?.querySelectorAll('[data-testid=request-answers] button') ?? [])].map((button) => [button.textContent?.trim(), button.getAttribute('data-variant') === 'default'])
    app.unmount()
    expect(meta).toEqual([
      ['request-time', 'Expires in 9:30'],
      ['request-more', '2 more waiting'],
    ])
    expect(answers).toEqual([
      ['Deny', false],
      ['Allow', true],
    ])
  })
})

describe('a page whose host the URL writes differently, in the request', () => {
  const fetch = (url: string): Request => ({ ...request('f1'), tool: 'WebFetch', input: { url, prompt: 'Read it.' } })
  const drawn = (root: Element) =>
    [...root.querySelectorAll('[data-testid=request-warning], [data-testid=host-written]')].map((part) => [part.getAttribute('data-testid'), part.textContent?.trim()])

  it('says so in a sentence of its own, with the host as the URL writes it under it', async () => {
    const { root, app } = mount(shown(fetch('https://%65vil.example/')))
    await nextTick()
    const seen = drawn(root)
    app.unmount()
    expect(seen).toEqual([
      ['request-warning', 'The host above is written differently in the URL.'],
      ['host-written', '%65vil.example'],
    ])
  })

  it('says that no host is visible when the URL writes none', async () => {
    const { root, app } = mount(shown(fetch('https:evil.example/path')))
    await nextTick()
    const seen = drawn(root)
    app.unmount()
    expect(seen).toEqual([['request-warning', W.request.noWrittenHost]])
  })
})
